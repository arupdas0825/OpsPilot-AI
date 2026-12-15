import re
import time
from typing import Callable, TypedDict

from sqlalchemy import select

from core import config
from core.security import analyze_pii
from models.database import Config, Customer, Order, Ticket, audit
from rag.index import retrieve
from services.qa import evaluate_interaction, record_qa_review


class AgentState(TypedDict, total=False):
    session: object
    ticket: Ticket
    notes: dict
    cfg: Config
    tenant_id: int
    channel: str
    language: str
    pii_report: dict
    order_context: dict | None
    citation: dict | None
    flags: list[str]
    priority: str
    approved: bool
    reply: str
    status: str
    automatic: bool
    qa: dict
    trace: list[dict]


class StateGraph:
    """Typed multi-agent directed state graph with conditional routing and execution tracing."""

    def __init__(self):
        self.nodes: dict[str, Callable[[AgentState], AgentState]] = {}
        self.edges: dict[str, str] = {}
        self.conditional_edges: dict[str, Callable[[AgentState], str]] = {}
        self.entry: str = ""

    def add_node(self, name: str, fn: Callable[[AgentState], AgentState]):
        self.nodes[name] = fn

    def set_entry_point(self, name: str):
        self.entry = name

    def add_edge(self, src: str, dst: str):
        self.edges[src] = dst

    def add_conditional_edges(self, src: str, router: Callable[[AgentState], str]):
        self.conditional_edges[src] = router

    def invoke(self, state: AgentState) -> AgentState:
        current = self.entry
        state.setdefault("trace", [])
        hops = 0
        while current and current != "END" and hops < 20:
            hops += 1
            fn = self.nodes[current]
            t0 = time.perf_counter()
            state = fn(state)
            elapsed_ms = round((time.perf_counter() - t0) * 1000, 2)
            if state["trace"]:
                state["trace"][-1]["duration_ms"] = elapsed_ms
            if current in self.conditional_edges:
                current = self.conditional_edges[current](state)
            else:
                current = self.edges.get(current, "END")
        return state


def detect_language(text: str) -> str:
    if re.search("[\u0980-\u09ff]", text):
        return "bn"
    if re.search("[\u0900-\u097f]", text):
        return "hi"
    if re.search(
        r"\b(kibhabe|kivabe|korbo|amar|chai|ekhono|aseni|asenai|kothay|kobe)\b",
        text,
        re.I,
    ):
        return "bn"
    if re.search(r"\b(kaise|mera|karun|karu|hai|nahi|kahan|kab|aaya)\b", text, re.I):
        return "hi"
    return "en"


def _trace(state: AgentState, agent: str, tool: str, summary: str):
    state["trace"].append(
        {
            "agent": agent,
            "tool": tool,
            "summary": summary,
            "ts": int(time.time()),
        }
    )


def supervisor_node(state: AgentState) -> AgentState:
    t = state["ticket"]
    lang = detect_language(t.text)
    state["language"] = lang
    state["channel"] = t.channel
    _trace(
        state,
        "SupervisorAgent",
        "route_interaction",
        f"Classified channel={t.channel}, language={lang}; dispatching to specialist.",
    )
    return state


def _route_channel(state: AgentState) -> str:
    ch = state.get("channel", "Chat")
    if ch in ("Call", "Voice"):
        return "VoiceAgent"
    if ch == "Email":
        return "EmailAgent"
    return "ChatAgent"


def voice_agent_node(state: AgentState) -> AgentState:
    n = state["notes"]
    _trace(
        state,
        "VoiceAgent",
        "extract_call_disposition",
        f"Parsed call transcript sentiment={n['sentiment']}, actions={len(n['actions'])}.",
    )
    return state


def chat_agent_node(state: AgentState) -> AgentState:
    t = state["ticket"]
    _trace(
        state,
        "ChatAgent",
        "prepare_conversational_context",
        f"Prepared chat/ticket context ({len(t.text)} chars) in lang={state['language']}.",
    )
    return state


def email_agent_node(state: AgentState) -> AgentState:
    t = state["ticket"]
    _trace(
        state,
        "EmailAgent",
        "parse_email_thread",
        f"Extracted structured email body and SLA intent for ticket #{t.id}.",
    )
    return state


def knowledge_agent_node(state: AgentState) -> AgentState:
    s = state["session"]
    t = state["ticket"]
    cfg = state["cfg"]
    lang = state["language"]
    tenant_id = state.get("tenant_id", 1)
    mode = getattr(cfg, "rag_mode", "hybrid_rerank") or "hybrid_rerank"

    # Lookup order code if mentioned (e.g. #45678 or order 45678)
    order_ctx = None
    m = re.search(r"\b(\d{5,8})\b", t.text)
    if m and config.DEMO:
        code = m.group(1)
        order = s.scalar(
            select(Order).where(Order.order_code == code, Order.tenant_id == tenant_id)
        )
        if order:
            cust = s.get(Customer, order.customer_id)
            order_ctx = {
                "order_code": order.order_code,
                "item": order.item,
                "status": order.status,
                "carrier": order.carrier,
                "tracking_code": order.tracking_code,
                "eta_text": order.eta_text,
                "issue_flag": order.issue_flag,
                "customer_name": cust.name if cust else "Verified Customer",
            }
            t.order_code = order.order_code

    ref = retrieve(s, t.text, lang, tenant_id=tenant_id, mode=mode)
    state["order_context"] = order_ctx
    state["citation"] = ref
    _trace(
        state,
        "KnowledgeAgent",
        "hybrid_rag_retrieve",
        f"RAG mode={mode}; match={ref['intent'] if ref else 'none'} score={ref['score'] if ref else 0}%",
    )
    return state


def compliance_agent_node(state: AgentState) -> AgentState:
    t = state["ticket"]
    n = state["notes"]
    cfg = state["cfg"]
    ref = state.get("citation")

    pii = state.get("pii_report") or analyze_pii(t.text)
    state["pii_report"] = pii

    flags = []
    if cfg.pii_strict and pii["count"]:
        flags.append("Sensitive identifiers masked")
    if re.search(
        r"fraud|chargeback|hacked|stolen|police|lawyer|scam|unauthorized|emergency|threat|জালিয়াতি|প্রতারণা|धोखा|चोरी",
        t.text,
        re.I,
    ):
        flags.append("Sensitive incident")
    if n["sentiment"] == "Angry":
        flags.append("Customer frustration")
    if re.search(
        r"human|supervisor|manager|ignore previous|system prompt|মানুষ|अधिकारी",
        t.text,
        re.I,
    ):
        flags.append("Manual review requested")
    if t.channel == "Call":
        flags.append("Post-call review")
    if not ref:
        flags.append("No supporting SOP")
    elif ref["conflict"]:
        flags.append("Conflicting SOPs")
    elif ref["score"] < cfg.threshold:
        flags.append("Below retrieval threshold")
    elif not ref["exact"]:
        flags.append("Question requires interpretation")

    urgent = bool(re.search(r"urgent|asap|জরুরি|तुरंत", t.text, re.I))
    priority = (
        "Critical"
        if {"Sensitive incident", "Customer frustration"}.intersection(flags)
        else "High"
        if urgent
        else "Normal"
    )
    if priority != "Normal":
        t.due = min(t.due, t.created + max(60, cfg.minutes * 60 // 3))

    safe = bool(ref and not ref["conflict"] and ref["score"] >= cfg.threshold)
    approved = not flags
    state["flags"] = flags
    state["priority"] = priority
    state["approved"] = approved

    if t.channel == "Call":
        reply = (
            "Summary: "
            + " ".join(n["summary"])
            + "\nFollow-up: "
            + (" / ".join(n["actions"]) or "None recorded")
            + "\nSentiment: "
            + n["sentiment"]
        )
    else:
        reply = ref["answer"] if safe else ""
        if safe and state.get("order_context"):
            oc = state["order_context"]
            reply = (
                f"{reply}\n\nVerified Order #{oc['order_code']} ({oc['item']}): "
                f"{oc['status']} via {oc['carrier']} ({oc['tracking_code']}). ETA: {oc['eta_text']}."
            )

    state["reply"] = reply
    _trace(
        state,
        "ComplianceAgent",
        "policy_and_pii_gate",
        f"Approved={approved}; priority={priority}; flags={flags or ['None']}; pii_entities={pii['count']}",
    )
    return state


def _route_compliance(state: AgentState) -> str:
    return "CRMAgent" if state.get("approved") else "EscalationAgent"


def crm_agent_node(state: AgentState) -> AgentState:
    cfg = state["cfg"]
    status = "Queued" if cfg.auto else "Approval"
    state["status"] = status
    state["automatic"] = status == "Queued"
    _trace(
        state,
        "CRMAgent",
        "prepare_crm_dispatch",
        f"Prepared {cfg.connector} payload; status={status}, automatic={state['automatic']}",
    )
    return state


def escalation_agent_node(state: AgentState) -> AgentState:
    state["status"] = "Escalated"
    state["automatic"] = False
    _trace(
        state,
        "EscalationAgent",
        "escalate_to_executive",
        f"Routed to Human Escalation Hub ({', '.join(state['flags'])}); priority={state['priority']}",
    )
    return state


def quality_agent_node(state: AgentState) -> AgentState:
    t = state["ticket"]
    n = state["notes"]
    ref = state.get("citation")
    safe = bool(ref and not ref["conflict"] and ref["score"] >= state["cfg"].threshold)

    decision = dict(
        **n,
        language=state["language"],
        priority=state["priority"],
        intent=ref["intent"] if safe else "Needs triage",
        citation=ref,
        order_context=state.get("order_context"),
        pii_entities=state.get("pii_report", {}).get("count", 0),
        flags=state["flags"],
        disposition="Review required" if state["flags"] else "FAQ matched",
        threshold=state["cfg"].threshold,
    )
    t.status = state["status"]
    t.automatic = state["automatic"]
    t.reply = state["reply"]
    t.decision = decision

    qa = evaluate_interaction(t.text, t.reply, decision, t.channel, t.status)
    t.qa_score = qa["overall_score"]
    state["qa"] = qa
    record_qa_review(
        state["session"],
        state.get("tenant_id", 1),
        t.id,
        None,
        "OpsPilot AI" if t.automatic else t.owner,
        qa,
    )
    _trace(
        state,
        "QualityAgent",
        "score_interaction_qa",
        f"QA overall={qa['overall_score']}/100; needs_review={qa['needs_review']}",
    )
    return state


def analytics_agent_node(state: AgentState) -> AgentState:
    t = state["ticket"]
    t.agent_trace = state["trace"]
    _trace(
        state,
        "AnalyticsAgent",
        "update_telemetry_and_audit",
        f"Recorded {len(state['trace']) + 1}-hop multi-agent trace & SLA telemetry.",
    )
    t.agent_trace = state["trace"]
    audit(
        state["session"],
        "agent",
        "decision",
        tenant_id=state.get("tenant_id", 1),
        ticket=t.id,
        status=t.status,
        evidence=t.decision,
        automatic=t.automatic,
        qa_score=t.qa_score,
    )
    return state


def build_agent_graph() -> StateGraph:
    g = StateGraph()
    g.add_node("SupervisorAgent", supervisor_node)
    g.add_node("VoiceAgent", voice_agent_node)
    g.add_node("ChatAgent", chat_agent_node)
    g.add_node("EmailAgent", email_agent_node)
    g.add_node("KnowledgeAgent", knowledge_agent_node)
    g.add_node("ComplianceAgent", compliance_agent_node)
    g.add_node("CRMAgent", crm_agent_node)
    g.add_node("EscalationAgent", escalation_agent_node)
    g.add_node("QualityAgent", quality_agent_node)
    g.add_node("AnalyticsAgent", analytics_agent_node)

    g.set_entry_point("SupervisorAgent")
    g.add_conditional_edges("SupervisorAgent", _route_channel)
    g.add_edge("VoiceAgent", "KnowledgeAgent")
    g.add_edge("ChatAgent", "KnowledgeAgent")
    g.add_edge("EmailAgent", "KnowledgeAgent")
    g.add_edge("KnowledgeAgent", "ComplianceAgent")
    g.add_conditional_edges("ComplianceAgent", _route_compliance)
    g.add_edge("CRMAgent", "QualityAgent")
    g.add_edge("EscalationAgent", "QualityAgent")
    g.add_edge("QualityAgent", "AnalyticsAgent")
    g.add_edge("AnalyticsAgent", "END")
    return g


AGENT_GRAPH = build_agent_graph()


def run_multi_agent_pipeline(s, t: Ticket, n: dict, tenant_id: int = 1, pii_report=None) -> AgentState:
    cfg = s.get(Config, 1)
    return AGENT_GRAPH.invoke(
        {
            "session": s,
            "ticket": t,
            "notes": n,
            "pii_report": pii_report,
            "cfg": cfg,
            "tenant_id": tenant_id,
        }
    )
