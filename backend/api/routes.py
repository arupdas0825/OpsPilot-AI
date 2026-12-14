import datetime as dt
import hmac
import json
import secrets
import threading
from collections import defaultdict
from typing import Literal

from fastapi import (
    APIRouter,
    Depends,
    Header,
    HTTPException,
    Request,
    Response,
    UploadFile,
    WebSocket,
    WebSocketDisconnect,
)
from pydantic import BaseModel, ConfigDict, Field, ValidationError
from sqlalchemy import case, delete, func, select
from starlette.concurrency import run_in_threadpool

from core import config
from core.security import (
    analyze_pii,
    build_oidc_auth_url,
    digest,
    generate_mfa_secret,
    mfa_uri,
    password,
    redact,
    sign_oidc_assertion,
    verify_hook,
    verify_oidc_assertion,
    verify_totp,
)
from models.database import (
    Audit,
    Config,
    CrmSyncLog,
    EvalRun,
    Order,
    QaReview,
    Sop,
    Tenant,
    Ticket,
    Token,
    TrainingSession,
    User,
    VoiceSession,
    asdict,
    audit,
    db,
    export_audit_checkpoint,
    integrity,
    now,
)
from rag.index import (
    detect_expired_sops,
    detect_knowledge_gaps,
    detect_sop_conflicts,
    extract_pdf_pages,
    normalize,
    retrieve,
)
from services.agent import ingest, notes
from services.agents import detect_language
from services.delivery import deliver, mock
from services.eval_lab import TARGETS, run_benchmark
from services.integrations import configure_connector, dispatch_connector_sync, list_connectors
from services.ml_analytics import compute_predictive_intelligence
from services.reports import day, report
from services.roi import calculate_roi
from services.training import SCENARIOS, reply_training, start_training
from services.voice import complete_voice_session, process_voice_turn, start_session

router = APIRouter(prefix="/api")
attempts = defaultdict(list)
lock = threading.Lock()


def fail(code, msg):
    raise HTTPException(code, msg)


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class Login(Input):
    username: str = Field(max_length=48)
    password: str = Field(max_length=256)
    mfa_code: str = Field(default="", max_length=12)


class Message(Input):
    channel: Literal["Email", "Chat", "Call", "Ticket", "WhatsApp"]
    text: str = Field(min_length=2, max_length=16000)
    external: str = Field(
        default_factory=lambda: secrets.token_hex(12),
        pattern=r"^[A-Za-z0-9_.:-]{1,96}$",
    )
    tenant_id: int = Field(default=1, ge=1, le=100)


class Settings(Input):
    auto: bool
    threshold: int = Field(ge=50, le=100)
    minutes: int = Field(ge=1, le=1440)
    connector: Literal["Salesforce", "Zendesk", "Freshdesk"]
    rag_mode: Literal["hybrid_rerank", "lexical"] = "hybrid_rerank"
    voice_enabled: bool = True
    pii_strict: bool = True


class Action(Input):
    action: Literal["approve", "override", "confirmed", "unsent"]
    version: int
    reply: str = Field(default="", max_length=4000)
    reason: str = Field(default="", max_length=500)


class Rule(Input):
    intent: str = Field(min_length=2, max_length=80)
    language: Literal["en", "hi", "bn"]
    questions: list[str] = Field(min_length=1, max_length=30)
    answer: str = Field(min_length=4, max_length=3000)


class Publication(Input):
    rules: list[Rule] = Field(min_length=1, max_length=80)
    expires_days: int | None = Field(default=None, ge=1, le=3650)


class SopExpiryInput(Input):
    expires_in_days: int | None = Field(default=None, ge=-30, le=3650)


class RagQueryInput(Input):
    query: str = Field(min_length=2, max_length=1000)
    mode: Literal["hybrid_rerank", "lexical"] = "hybrid_rerank"
    tenant_id: int = Field(default=1, ge=1, le=100)


class VoiceStartInput(Input):
    caller_ref: str = Field(default="", max_length=64)
    language: Literal["en", "hi", "bn"] = "bn"
    noise_reduction: bool = True
    tenant_id: int = Field(default=1, ge=1, le=100)


class VoiceTurnInput(Input):
    utterance: str = Field(min_length=1, max_length=4000)
    barge_in: bool = False
    noise_floor_db: float | None = None


class VoiceEndInput(Input):
    transfer: bool = False
    target_agent: str = Field(default="executive", max_length=48)


class QaDecisionInput(Input):
    supervisor_status: Literal["Approved", "Coaching Assigned", "Flagged"]
    supervisor_note: str = Field(default="", max_length=1000)


class EvalRunInput(Input):
    name: str = Field(default="1000-Case Multilingual Benchmark", max_length=120)
    model_profile: str = Field(default="OpsPilot-Hybrid-RAG-v2", max_length=80)
    prompt_version: str = Field(default="v2.4-strict-citation", max_length=40)
    rag_mode: Literal["hybrid_rerank", "lexical"] = "hybrid_rerank"
    threshold: int = Field(default=82, ge=50, le=100)
    sample_size: int = Field(default=1000, ge=50, le=2000)


class ConnectorConfigInput(Input):
    mode: Literal["sandbox", "live"] = "sandbox"
    base_url: str = Field(default="", max_length=300)
    account_label: str = Field(default="", max_length=120)
    secret_token: str = Field(default="", max_length=500)
    enabled: bool = True


class ConnectorTestPayload(Input):
    subject: str = Field(default="OpsPilot AI Integration Health Check", max_length=160)
    body: str = Field(default="End-to-end sandbox/live verification event from OpsPilot AI 2.0.", max_length=1000)
    ticket_id: int | None = None


class TrainingStartInput(Input):
    scenario_id: str = Field(max_length=60)


class TrainingReplyInput(Input):
    message: str = Field(min_length=2, max_length=2000)


class TrainingReviewInput(Input):
    supervisor_approved: bool = True
    supervisor_note: str = Field(default="", max_length=1000)


class RoiInput(Input):
    employees: int = Field(default=100, ge=1, le=50000)
    daily_interactions: int = Field(default=5000, ge=10, le=2000000)
    aht_minutes: float = Field(default=6.0, ge=0.5, le=120.0)
    working_days_per_month: int = Field(default=26, ge=1, le=31)
    eligible_routine_pct: float = Field(default=70.0, ge=0.0, le=100.0)
    routine_automation_pct: float = Field(default=85.0, ge=0.0, le=100.0)
    hourly_agent_cost_usd: float = Field(default=6.5, ge=0.5, le=200.0)
    api_cost_per_1k_interactions_usd: float = Field(default=1.8, ge=0.0, le=200.0)
    monthly_server_cost_usd: float = Field(default=650.0, ge=0.0, le=100000.0)
    human_review_pct: float = Field(default=12.0, ge=0.0, le=100.0)
    human_review_minutes: float = Field(default=1.5, ge=0.1, le=30.0)
    monthly_maintenance_cost_usd: float = Field(default=900.0, ge=0.0, le=100000.0)


class PiiTestInput(Input):
    text: str = Field(min_length=1, max_length=8000)


class MfaVerifyInput(Input):
    code: str = Field(min_length=6, max_length=12)


class OidcDemoLoginInput(Input):
    username: Literal["manager", "executive", "supervisor", "auditor"] = "manager"


@router.get("/health")
def health():
    return {"ok": True, "demo": config.DEMO, "version": "2.0.0"}


@router.post("/login")
def login(data: Login, request: Request):
    key = request.client.host if request.client else "local"
    with lock:
        attempts[key] = [x for x in attempts[key] if now() - x < 60]
        if len(attempts[key]) >= 20:
            fail(429, "Wait one minute before trying again")
        attempts[key].append(now())
    with db(True) as s:
        user = s.get(User, data.username)
        saved = (user or s.get(User, "executive")).password
        valid = hmac.compare_digest(password(data.password, saved.split(":")[0]), saved)
        if user and valid:
            if user.mfa_enabled and not verify_totp(user.mfa_secret, data.mfa_code):
                fail(401, "Valid 6-digit MFA code required")
            token = secrets.token_urlsafe(36)
            s.execute(delete(Token).where(Token.expires <= now()))
            s.add(
                Token(
                    key=digest(token),
                    expires=now() + 28800,
                    name=user.name,
                    tenant_id=user.tenant_id or 1,
                    mfa_verified=True,
                )
            )
            user.seen = now()
            audit(s, user.name, "login", tenant_id=user.tenant_id or 1)
            return {
                "token": token,
                "role": user.role,
                "name": user.name,
                "tenant_id": user.tenant_id or 1,
                "mfa_enabled": bool(user.mfa_enabled),
            }
        audit(s, "anonymous", "failed login")
    fail(401, "Incorrect credentials")


def current(authorization: str = Header(default="")):
    with db() as s:
        session = s.get(Token, digest(authorization.removeprefix("Bearer ")))
        if not session or session.expires <= now():
            fail(401, "Sign in again")
        return s.get(User, session.name)


def manager(u=Depends(current)):
    if u.role != "manager":
        fail(403, "Manager access required")
    return u


def supervisor_or_manager(u=Depends(current)):
    if u.role not in ("manager", "supervisor"):
        fail(403, "Supervisor or Manager access required")
    return u


def _resolve_tenant(u: User, requested_tenant: int | None) -> int:
    if requested_tenant and u.role in ("manager", "auditor"):
        return requested_tenant
    return u.tenant_id or 1


@router.post("/logout")
def logout(u=Depends(current), authorization: str = Header()):
    with db(True) as s:
        s.execute(
            delete(Token).where(
                Token.key == digest(authorization.removeprefix("Bearer "))
            )
        )
        audit(s, u.name, "logout", tenant_id=u.tenant_id or 1)
    return {"ok": True}


@router.post("/shift")
def shift(u=Depends(current)):
    with db(True) as s:
        person = s.get(User, u.name)
        person.shift = 0 if person.shift else now()
        audit(
            s,
            u.name,
            "shift start" if person.shift else "shift end",
            tenant_id=person.tenant_id or 1,
        )
        return {"shift": person.shift}


@router.get("/tenants")
def list_tenants(u=Depends(current)):
    with db() as s:
        if u.role in ("manager", "auditor"):
            rows = list(s.scalars(select(Tenant).order_by(Tenant.id)))
        else:
            rows = [s.get(Tenant, u.tenant_id or 1)]
        return [asdict(t) for t in rows if t]


@router.get("/workspace")
def workspace(u=Depends(current), executive: bool = False, tenant_id: int | None = None):
    limited = u.role not in ("manager", "supervisor") or executive
    tid = _resolve_tenant(u, tenant_id)
    with db(True) as s:
        person = s.get(User, u.name)
        if person.seen < now() - 30:
            person.seen = now()
        q = select(Ticket).where(Ticket.tenant_id == tid)
        if limited:
            q = q.where(
                Ticket.owner == ("executive" if u.role == "manager" else u.name),
                Ticket.status.in_(["Approval", "Escalated"]),
            )
        q = q.order_by(
            case((Ticket.status == "Resolved", 1), else_=0),
            case((Ticket.status == "Resolved", -Ticket.closed), else_=Ticket.due),
            Ticket.id.desc(),
        )
        cfg = asdict(s.get(Config, 1))
        return {
            "tickets": [asdict(t) for t in s.scalars(q.limit(500))],
            "settings": cfg,
            "shift": person.shift,
            "tenant_id": tid,
            "mfa_enabled": bool(person.mfa_enabled),
            "now": now(),
            "llm": bool(config.KEY),
            "team": []
            if limited
            else [
                {
                    "name": x.name,
                    "seen": x.seen,
                    "shift": x.shift,
                    "role": x.role,
                    "skills": x.skills or [],
                    "languages": x.languages or ["en"],
                    "tenant_id": x.tenant_id or 1,
                }
                for x in s.scalars(select(User).where(User.tenant_id == tid))
            ],
        }


@router.get("/metrics")
def metrics(u=Depends(manager), tenant_id: int | None = None):
    tid = _resolve_tenant(u, tenant_id)
    with db() as s:
        resolved = (Ticket.tenant_id == tid) & Ticket.closed.is_not(None)
        auto = resolved & Ticket.automatic.is_(True)
        elapsed = Ticket.closed - Ticket.created
        ts = now()
        total, closed, automatic, late, aht, auto_aht, avg_qa = s.execute(
            select(
                func.count(Ticket.id),
                func.count(Ticket.closed),
                func.count(case((auto, 1))),
                func.count(case((func.coalesce(Ticket.closed, ts) > Ticket.due, 1))),
                func.avg(elapsed),
                func.avg(case((auto, elapsed))),
                func.avg(Ticket.qa_score),
            ).where(Ticket.tenant_id == tid)
        ).one()
        volumes = {
            name: (received, done)
            for name, received, done in s.execute(
                select(Ticket.channel, func.count(Ticket.id), func.count(Ticket.closed))
                .where(Ticket.tenant_id == tid, Ticket.created >= ts - 86400)
                .group_by(Ticket.channel)
            )
        }
        return dict(
            total=total,
            closed=closed,
            auto=automatic,
            late=late,
            aht=round(aht or 0),
            auto_aht=round(auto_aht or 0),
            avg_qa=round(avg_qa or 0, 1),
            channels=[
                dict(
                    name=c,
                    received=volumes.get(c, (0, 0))[0],
                    resolved=volumes.get(c, (0, 0))[1],
                )
                for c in ["Chat", "Email", "Ticket", "Call", "WhatsApp"]
            ],
        )


def accept(msg, actor):
    tid = getattr(msg, "tenant_id", 1) or 1
    with db() as s:
        old = s.scalar(select(Ticket).where(Ticket.external == msg.external))
        if old:
            if old.text != redact(msg.text) or old.channel != msg.channel:
                fail(409, "Event ID was already used")
            return asdict(old)
    ts = now()
    n = notes(redact(msg.text))
    with db(True) as s:
        old = s.scalar(select(Ticket).where(Ticket.external == msg.external))
        if old:
            if old.text != redact(msg.text) or old.channel != msg.channel:
                fail(409, "Event ID was already used")
            return asdict(old)
        t = ingest(s, msg.external, msg.channel, msg.text, n, ts, tenant_id=tid)
        audit(s, actor, "intake", tenant_id=tid, ticket=t.id)
    deliver(t.id)
    with db() as s:
        return asdict(s.get(Ticket, t.id))


@router.post("/tickets")
def create(msg: Message, u=Depends(manager)):
    if not config.DEMO:
        fail(403, "Use signed intake outside the demo")
    return accept(msg, u.name)


@router.post("/webhook")
async def hook(
    request: Request, x_timestamp: str = Header(), x_signature: str = Header()
):
    body = await request.body()
    verify_hook(x_timestamp, x_signature, body)
    try:
        msg = Message.model_validate_json(body)
    except ValidationError:
        fail(422, "Invalid message")
    if "external" not in msg.model_fields_set:
        fail(422, "An immutable external event ID is required")
    t = await run_in_threadpool(accept, msg, "webhook")
    return {"id": t["id"], "status": t["status"]}


@router.post("/tickets/{tid}/action")
def action(tid: int, data: Action, u=Depends(current)):
    with db(True) as s:
        t = s.get(Ticket, tid)
        if not t:
            fail(404, "Ticket missing")
        if u.role != "manager" and t.owner != u.name:
            fail(403, "Not assigned")
        if data.version != t.version:
            fail(409, "Ticket changed. Refresh to continue.")
        if t.status == "Reconcile":
            if u.role != "manager":
                fail(403, "Manager access required")
            if data.action not in ("confirmed", "unsent") or not data.reason:
                fail(422, "Provider evidence required")
            t.status = "Resolved" if data.action == "confirmed" else "Escalated"
            if t.status == "Resolved":
                t.receipt = redact(data.reason)
                t.closed = now()
            else:
                t.automatic = False
        else:
            if t.status not in ("Escalated", "Approval"):
                fail(409, "Case is not actionable")
            if data.action == "override":
                if not data.reply or not data.reason:
                    fail(422, "Enter a reply and reason")
                t.reply = redact(data.reply)
            elif data.action == "approve":
                ref = t.decision["citation"]
                if not t.reply or (
                    t.channel != "Call"
                    and (not ref or not s.get(Sop, ref["doc"]).active)
                ):
                    fail(409, "Review the SOP and write an override")
            else:
                fail(409, "Unexpected action")
            t.status = "Queued"
            t.automatic = False
        t.version += 1
        audit(
            s,
            u.name,
            data.action,
            tenant_id=t.tenant_id or 1,
            ticket=tid,
            reason=redact(data.reason),
            reply=t.reply,
        )
    deliver(tid)
    with db() as s:
        return asdict(s.get(Ticket, tid))


@router.get("/sops")
def sops(u=Depends(manager), tenant_id: int | None = None):
    tid = _resolve_tenant(u, tenant_id)
    with db() as s:
        return [
            asdict(x)
            for x in s.scalars(
                select(Sop).where(Sop.tenant_id == tid).order_by(Sop.id.desc())
            )
        ]


@router.post("/sops")
def upload(file: UploadFile, u=Depends(manager), tenant_id: int = 1):
    raw = file.file.read(5_000_001)
    if len(raw) > 5_000_000 or not raw.startswith(b"%PDF-"):
        fail(422, "Use a text PDF up to 5 MB")
    try:
        parsed = extract_pdf_pages(raw)
        source = redact(parsed["source"]).strip()
        if not 4 <= len(source) <= 100000:
            raise ValueError()
        page_map = [
            {**p, "text": redact(p["text"])} for p in parsed["page_map"]
        ]
    except Exception:
        fail(422, "Use an unencrypted text PDF, up to 60 pages and 100,000 characters")
    tid = _resolve_tenant(u, tenant_id)
    with db(True) as s:
        title = redact(file.filename or "Policy")[:120]
        prior = s.scalar(
            select(Sop)
            .where(Sop.tenant_id == tid, Sop.title == title)
            .order_by(Sop.id.desc())
            .limit(1)
        )
        doc = Sop(
            tenant_id=tid,
            source=source,
            title=title,
            created=now(),
            rules=[],
            version_num=(prior.version_num + 1) if prior else 1,
            parent_id=prior.id if prior else None,
            effective_from=now(),
            page_count=parsed["page_count"],
            ocr_used=parsed["ocr_used"],
            page_map=page_map,
        )
        s.add(doc)
        s.flush()
        audit(
            s,
            u.name,
            "uploaded draft",
            tenant_id=tid,
            doc=doc.id,
            version_num=doc.version_num,
            checksum=digest(source),
        )
        return asdict(doc)


@router.post("/sops/{sid}/publish")
def publish(sid: int, data: Publication, u=Depends(manager)):
    with db(True) as s:
        doc = s.get(Sop, sid)
        if not doc or doc.rules:
            fail(409, "Upload a new revision to change published rules")
        for r in data.rules:
            if any(not normalize(q) or len(q) > 300 for q in r.questions):
                fail(422, "Invalid question")
            if redact(r.model_dump_json()) != r.model_dump_json():
                fail(422, "Remove sensitive data")
            if " ".join(r.answer.split()) not in " ".join(doc.source.split()):
                fail(422, "Copy the exact answer from the extracted PDF")
        doc.rules = [r.model_dump() for r in data.rules]
        doc.active = True
        if data.expires_days:
            doc.expires_at = now() + data.expires_days * 86400
        audit(s, u.name, "published", tenant_id=doc.tenant_id or 1, doc=sid, rules=doc.rules)
        return asdict(doc)


@router.post("/sops/{sid}/retire")
def retire(sid: int, u=Depends(manager)):
    with db(True) as s:
        doc = s.get(Sop, sid)
        if not doc or not doc.active:
            fail(404, "No active SOP")
        doc.active = False
        audit(s, u.name, "retired", tenant_id=doc.tenant_id or 1, doc=sid)
    return {"ok": True}


@router.post("/sops/{sid}/expiry")
def set_sop_expiry(sid: int, data: SopExpiryInput, u=Depends(manager)):
    with db(True) as s:
        doc = s.get(Sop, sid)
        if not doc:
            fail(404, "SOP not found")
        doc.expires_at = (
            None if data.expires_in_days is None else now() + data.expires_in_days * 86400
        )
        audit(s, u.name, "sop expiry updated", tenant_id=doc.tenant_id or 1, doc=sid, expires_at=doc.expires_at)
        return asdict(doc)


@router.get("/sops/intelligence")
def sop_intelligence(u=Depends(manager), tenant_id: int | None = None):
    tid = _resolve_tenant(u, tenant_id)
    with db() as s:
        return {
            "conflicts": detect_sop_conflicts(s, tid),
            "expired": detect_expired_sops(s, tid),
            "knowledge_gaps": detect_knowledge_gaps(s, tid),
        }


@router.post("/rag/query")
def rag_query(data: RagQueryInput, u=Depends(manager)):
    tid = _resolve_tenant(u, data.tenant_id)
    lang = detect_language(data.query)
    with db() as s:
        match = retrieve(s, data.query, lang, tenant_id=tid, mode=data.mode)
        return {
            "query": data.query,
            "detected_language": lang,
            "mode": data.mode,
            "match": match,
        }


@router.put("/settings")
def save(data: Settings, u=Depends(manager)):
    with db(True) as s:
        cfg = s.get(Config, 1)
        for k, v in data.model_dump().items():
            setattr(cfg, k, v)
        audit(s, u.name, "settings", **data.model_dump())
        return asdict(cfg)


@router.post("/connector/test")
def test(u=Depends(manager)):
    with db(True) as s:
        provider = s.get(Config, 1).connector
        result = mock(provider, {"id": "TEST", "reply": "Integration check"})
        audit(s, u.name, "mock test", tenant_id=u.tenant_id or 1, provider=provider)
        return result


@router.get("/audit")
def history(u=Depends(current), tenant_id: int | None = None):
    if u.role not in ("manager", "auditor"):
        fail(403, "Manager or Auditor access required")
    tid = _resolve_tenant(u, tenant_id)
    with db() as s:
        return {
            "valid": integrity(s),
            "events": [
                asdict(x)
                for x in s.scalars(
                    select(Audit)
                    .where(Audit.tenant_id == tid)
                    .order_by(Audit.id.desc())
                    .limit(100)
                )
            ],
        }


@router.post("/audit/export")
def audit_export(u=Depends(current)):
    if u.role not in ("manager", "auditor"):
        fail(403, "Manager or Auditor access required")
    with db(True) as s:
        valid = integrity(s)
        path = export_audit_checkpoint(s)
        audit(s, u.name, "audit checkpoint exported", path=path, valid=valid)
        return {"ok": valid, "valid": valid, "archive_path": path}


@router.get("/reports/{date}")
def download(date: dt.date, u=Depends(manager)):
    if date > day():
        fail(422, "Future date")
    path = config.STATE / (str(date) + ".csv")
    with db() as s:
        data = (
            path.read_bytes() if path.exists() else report(s, date).encode("utf-8-sig")
        )
    return Response(
        data,
        media_type="text/csv",
        headers={
            "Content-Disposition": f'attachment; filename="operations-{date}.csv"'
        },
    )


# --- Multi-Agent Command Center ---
@router.get("/agents/topology")
def agents_topology(u=Depends(manager), tenant_id: int | None = None):
    tid = _resolve_tenant(u, tenant_id)
    nodes = [
        {"id": "SupervisorAgent", "role": "Orchestration & Channel Routing", "layer": "Control"},
        {"id": "VoiceAgent", "role": "Real-time Multilingual Call Handling", "layer": "Channel"},
        {"id": "ChatAgent", "role": "Live Chat & Messaging Resolution", "layer": "Channel"},
        {"id": "EmailAgent", "role": "Email Thread Parsing & Drafting", "layer": "Channel"},
        {"id": "KnowledgeAgent", "role": "Hybrid BM25+FAISS+Rerank RAG & Order Lookup", "layer": "Intelligence"},
        {"id": "ComplianceAgent", "role": "Presidio Indian PII, Injection & Policy Gate", "layer": "Guardrails"},
        {"id": "CRMAgent", "role": "CRM Dispatch & Idempotent Receipts", "layer": "Execution"},
        {"id": "EscalationAgent", "role": "Critical Risk & Human Handoff", "layer": "Execution"},
        {"id": "QualityAgent", "role": "5-Dimension Automated QA Scoring", "layer": "Assurance"},
        {"id": "AnalyticsAgent", "role": "Telemetry, Audit Seal & ML Insights", "layer": "Observability"},
    ]
    edges = [
        ("SupervisorAgent", "VoiceAgent"),
        ("SupervisorAgent", "ChatAgent"),
        ("SupervisorAgent", "EmailAgent"),
        ("VoiceAgent", "KnowledgeAgent"),
        ("ChatAgent", "KnowledgeAgent"),
        ("EmailAgent", "KnowledgeAgent"),
        ("KnowledgeAgent", "ComplianceAgent"),
        ("ComplianceAgent", "CRMAgent"),
        ("ComplianceAgent", "EscalationAgent"),
        ("CRMAgent", "QualityAgent"),
        ("EscalationAgent", "QualityAgent"),
        ("QualityAgent", "AnalyticsAgent"),
    ]
    with db() as s:
        recent = [
            {
                "ticket_id": t.id,
                "channel": t.channel,
                "status": t.status,
                "intent": (t.decision or {}).get("intent"),
                "qa_score": t.qa_score,
                "trace": t.agent_trace or [],
            }
            for t in s.scalars(
                select(Ticket)
                .where(Ticket.tenant_id == tid)
                .order_by(Ticket.id.desc())
                .limit(12)
            )
        ]
    return {"nodes": nodes, "edges": edges, "recent_runs": recent}


# --- Real-Time AI Voice Studio ---
@router.get("/voice/orders")
def voice_orders(u=Depends(current), tenant_id: int | None = None):
    tid = _resolve_tenant(u, tenant_id)
    with db() as s:
        return [
            asdict(o)
            for o in s.scalars(select(Order).where(Order.tenant_id == tid).order_by(Order.id))
        ]


@router.get("/voice/sessions")
def voice_sessions(u=Depends(current), tenant_id: int | None = None):
    tid = _resolve_tenant(u, tenant_id)
    with db() as s:
        return [
            asdict(v)
            for v in s.scalars(
                select(VoiceSession)
                .where(VoiceSession.tenant_id == tid)
                .order_by(VoiceSession.id.desc())
                .limit(30)
            )
        ]


@router.post("/voice/sessions")
def voice_start(data: VoiceStartInput, u=Depends(current)):
    tid = _resolve_tenant(u, data.tenant_id)
    with db(True) as s:
        vs = start_session(s, tid, data.caller_ref, data.language, data.noise_reduction)
        return asdict(vs)


@router.post("/voice/sessions/{vid}/turn")
def voice_turn(vid: int, data: VoiceTurnInput, u=Depends(current)):
    with db(True) as s:
        vs = s.get(VoiceSession, vid)
        if not vs:
            fail(404, "Voice session not found")
        if vs.status != "active":
            fail(409, "Voice session already ended")
        return process_voice_turn(
            s, vs, data.utterance, barge_in=data.barge_in, noise_floor_db=data.noise_floor_db
        )


@router.post("/voice/sessions/{vid}/end")
def voice_end(vid: int, data: VoiceEndInput, u=Depends(current)):
    with db(True) as s:
        vs = s.get(VoiceSession, vid)
        if not vs:
            fail(404, "Voice session not found")
        if vs.status != "active":
            fail(409, "Voice session already ended")
        return complete_voice_session(s, vs, transfer=data.transfer, target_agent=data.target_agent)


@router.websocket("/ws/voice/{vid}")
async def voice_ws(websocket: WebSocket, vid: int, token: str = ""):
    if not token:
        await websocket.close(code=4401)
        return
    with db() as s:
        sess = s.get(Token, digest(token))
        if not sess or sess.expires <= now():
            await websocket.close(code=4401)
            return
        vs = s.get(VoiceSession, vid)
        if not vs or vs.status != "active":
            await websocket.close(code=4404)
            return

    await websocket.accept()
    await websocket.send_json({"type": "connected", "session_id": vid, "mode": "realtime-ws"})
    try:
        while True:
            raw = await websocket.receive_text()
            msg = json.loads(raw)
            msg_type = msg.get("type", "turn")
            if msg_type == "interrupt":
                with db(True) as s:
                    vs = s.get(VoiceSession, vid)
                    if vs:
                        vs.barge_in_count = (vs.barge_in_count or 0) + 1
                await websocket.send_json({"type": "interrupted", "session_id": vid})
            elif msg_type == "turn":
                utterance = str(msg.get("utterance", "")).strip()
                with db(True) as s:
                    vs = s.get(VoiceSession, vid)
                    if not vs or vs.status != "active":
                        await websocket.send_json({"type": "error", "detail": "Session closed"})
                        break
                    res = process_voice_turn(
                        s,
                        vs,
                        utterance,
                        barge_in=bool(msg.get("barge_in", False)),
                        noise_floor_db=msg.get("noise_floor_db"),
                    )
                await websocket.send_json({"type": "turn_result", **res})
            elif msg_type == "end":
                with db(True) as s:
                    vs = s.get(VoiceSession, vid)
                    res = complete_voice_session(s, vs, transfer=bool(msg.get("transfer", False)))
                await websocket.send_json({"type": "ended", **res})
                break
    except WebSocketDisconnect:
        pass


# --- AI Quality Assurance ---
@router.get("/qa/reviews")
def qa_reviews(u=Depends(supervisor_or_manager), tenant_id: int | None = None):
    tid = _resolve_tenant(u, tenant_id)
    with db() as s:
        rows = [
            asdict(r)
            for r in s.scalars(
                select(QaReview)
                .where(QaReview.tenant_id == tid)
                .order_by(QaReview.id.desc())
                .limit(100)
            )
        ]
        avg_overall = round(sum(r["overall_score"] for r in rows) / max(len(rows), 1), 1) if rows else 0
        pending = sum(1 for r in rows if r["supervisor_status"] == "Pending")
        return {"reviews": rows, "avg_overall": avg_overall, "pending_review": pending}


@router.post("/qa/reviews/{qid}/decide")
def qa_decide(qid: int, data: QaDecisionInput, u=Depends(supervisor_or_manager)):
    with db(True) as s:
        row = s.get(QaReview, qid)
        if not row:
            fail(404, "QA review missing")
        row.supervisor_status = data.supervisor_status
        row.supervisor_note = redact(data.supervisor_note)
        row.reviewed_by = u.name
        row.reviewed_at = now()
        row.needs_review = data.supervisor_status == "Flagged"
        audit(
            s,
            u.name,
            "qa review decided",
            tenant_id=row.tenant_id or 1,
            qa_id=qid,
            status=row.supervisor_status,
        )
        return asdict(row)


# --- AI Evaluation Lab (1,000 synthetic interactions) ---
@router.get("/eval/runs")
def eval_runs(u=Depends(manager), tenant_id: int | None = None):
    tid = _resolve_tenant(u, tenant_id)
    with db() as s:
        runs = [
            asdict(r)
            for r in s.scalars(
                select(EvalRun)
                .where(EvalRun.tenant_id == tid)
                .order_by(EvalRun.id.desc())
                .limit(20)
            )
        ]
        return {"targets": TARGETS, "runs": runs}


@router.post("/eval/run")
def eval_run_trigger(data: EvalRunInput, u=Depends(manager), tenant_id: int | None = None):
    tid = _resolve_tenant(u, tenant_id)
    with db(True) as s:
        run = run_benchmark(
            s,
            tenant_id=tid,
            name=data.name,
            model_profile=data.model_profile,
            prompt_version=data.prompt_version,
            rag_mode=data.rag_mode,
            threshold=data.threshold,
            sample_size=data.sample_size,
        )
        audit(
            s,
            u.name,
            "ai evaluation run",
            tenant_id=tid,
            run_id=run.id,
            sample_size=run.sample_size,
            passed=run.passed_targets,
        )
        return asdict(run)


# --- Integration Marketplace ---
@router.get("/integrations")
def get_integrations(u=Depends(manager), tenant_id: int | None = None):
    tid = _resolve_tenant(u, tenant_id)
    with db(True) as s:
        return {"connectors": list_connectors(s, tid)}


@router.put("/integrations/{provider}")
def update_integration(
    provider: str, data: ConnectorConfigInput, u=Depends(manager), tenant_id: int | None = None
):
    tid = _resolve_tenant(u, tenant_id)
    with db(True) as s:
        try:
            return configure_connector(
                s,
                tid,
                provider,
                data.mode,
                data.base_url,
                data.account_label,
                data.secret_token,
                data.enabled,
                u.name,
            )
        except ValueError as exc:
            fail(422, str(exc))


@router.post("/integrations/{provider}/test")
def test_integration(
    provider: str, data: ConnectorTestPayload, u=Depends(manager), tenant_id: int | None = None
):
    tid = _resolve_tenant(u, tenant_id)
    with db(True) as s:
        return dispatch_connector_sync(
            s,
            tid,
            provider,
            data.subject,
            data.body,
            ticket_id=data.ticket_id,
            actor=u.name,
        )


@router.get("/integrations/logs")
def integration_logs(u=Depends(manager), tenant_id: int | None = None):
    tid = _resolve_tenant(u, tenant_id)
    with db() as s:
        return [
            asdict(x)
            for x in s.scalars(
                select(CrmSyncLog)
                .where(CrmSyncLog.tenant_id == tid)
                .order_by(CrmSyncLog.id.desc())
                .limit(50)
            )
        ]


# --- AI Training Simulator ---
@router.get("/training/scenarios")
def training_scenarios(u=Depends(current)):
    return {"scenarios": SCENARIOS}


@router.get("/training/sessions")
def training_sessions(u=Depends(current), tenant_id: int | None = None):
    tid = _resolve_tenant(u, tenant_id)
    with db() as s:
        q = select(TrainingSession).where(TrainingSession.tenant_id == tid)
        if u.role == "executive":
            q = q.where(TrainingSession.trainee == u.name)
        return [asdict(x) for x in s.scalars(q.order_by(TrainingSession.id.desc()).limit(30))]


@router.post("/training/start")
def training_start(data: TrainingStartInput, u=Depends(current)):
    with db(True) as s:
        sess = start_training(s, u.tenant_id or 1, u.name, data.scenario_id)
        return asdict(sess)


@router.post("/training/sessions/{tsid}/reply")
def training_reply(tsid: int, data: TrainingReplyInput, u=Depends(current)):
    with db(True) as s:
        sess = s.get(TrainingSession, tsid)
        if not sess:
            fail(404, "Training session missing")
        if u.role == "executive" and sess.trainee != u.name:
            fail(403, "Not your session")
        return reply_training(s, sess, data.message)


@router.post("/training/sessions/{tsid}/review")
def training_review(tsid: int, data: TrainingReviewInput, u=Depends(supervisor_or_manager)):
    with db(True) as s:
        sess = s.get(TrainingSession, tsid)
        if not sess:
            fail(404, "Training session missing")
        sess.supervisor_approved = data.supervisor_approved
        sess.supervisor_note = redact(data.supervisor_note)
        audit(
            s,
            u.name,
            "training reviewed",
            tenant_id=sess.tenant_id or 1,
            session=tsid,
            approved=data.supervisor_approved,
        )
        return asdict(sess)


# --- Predictive Analytics & Workforce Management ---
@router.get("/analytics/predictive")
def predictive_analytics(u=Depends(manager), tenant_id: int | None = None):
    tid = _resolve_tenant(u, tenant_id)
    with db(True) as s:
        return compute_predictive_intelligence(s, tid)


@router.get("/workforce")
def workforce(u=Depends(supervisor_or_manager), tenant_id: int | None = None):
    tid = _resolve_tenant(u, tenant_id)
    with db(True) as s:
        pred = compute_predictive_intelligence(s, tid)
        users = list(s.scalars(select(User).where(User.tenant_id == tid)))
        tickets = list(s.scalars(select(Ticket).where(Ticket.tenant_id == tid)))
        roster = []
        for x in users:
            open_cnt = sum(1 for t in tickets if t.owner == x.name and not t.closed)
            roster.append(
                {
                    "name": x.name,
                    "role": x.role,
                    "shift": x.shift,
                    "seen": x.seen,
                    "skills": x.skills or [],
                    "languages": x.languages or ["en"],
                    "open_tickets": open_cnt,
                }
            )
        return {
            "roster": roster,
            "staffing_forecast": pred["forecast_24h"][:12],
            "summary": pred["summary"],
        }


# --- Business ROI Calculator ---
@router.post("/roi/calculate")
def roi_calculate(data: RoiInput, u=Depends(current)):
    return calculate_roi(**data.model_dump())


# --- Enterprise Security, MFA, OIDC & Observability ---
@router.post("/security/pii-test")
def pii_test(data: PiiTestInput, u=Depends(current)):
    return analyze_pii(data.text)


@router.post("/auth/mfa/setup")
def mfa_setup(u=Depends(current)):
    with db(True) as s:
        person = s.get(User, u.name)
        secret = generate_mfa_secret()
        person.mfa_secret = secret
        audit(s, u.name, "mfa secret generated", tenant_id=person.tenant_id or 1)
        return {
            "secret": secret,
            "otpauth_uri": mfa_uri(person.name, secret),
            "enabled": bool(person.mfa_enabled),
        }


@router.post("/auth/mfa/verify")
def mfa_verify(data: MfaVerifyInput, u=Depends(current)):
    with db(True) as s:
        person = s.get(User, u.name)
        if not verify_totp(person.mfa_secret, data.code):
            fail(422, "Invalid TOTP code")
        person.mfa_enabled = True
        audit(s, u.name, "mfa enabled", tenant_id=person.tenant_id or 1)
        return {"ok": True, "mfa_enabled": True}


@router.post("/auth/mfa/disable")
def mfa_disable(u=Depends(current)):
    with db(True) as s:
        person = s.get(User, u.name)
        person.mfa_enabled = False
        person.mfa_secret = ""
        audit(s, u.name, "mfa disabled", tenant_id=person.tenant_id or 1)
        return {"ok": True, "mfa_enabled": False}


@router.get("/auth/oidc/url")
def oidc_url():
    return build_oidc_auth_url(secrets.token_urlsafe(12), secrets.token_urlsafe(12))


@router.post("/auth/oidc/demo-login")
def oidc_demo_login(data: OidcDemoLoginInput):
    if not config.DEMO:
        fail(403, "Demo OIDC simulation disabled in production")
    with db(True) as s:
        user = s.get(User, data.username)
        if not user:
            fail(404, "User missing")
        assertion = sign_oidc_assertion(
            f"entra-oid-{user.name}", user.name, user.role, user.tenant_id or 1
        )
        claims = verify_oidc_assertion(assertion)
        token = secrets.token_urlsafe(36)
        s.add(
            Token(
                key=digest(token),
                expires=now() + 28800,
                name=user.name,
                tenant_id=user.tenant_id or 1,
                mfa_verified=True,
            )
        )
        user.oidc_sub = claims["sub"]
        user.seen = now()
        audit(s, user.name, "oidc entra login", tenant_id=user.tenant_id or 1, sub=claims["sub"])
        return {
            "token": token,
            "role": user.role,
            "name": user.name,
            "tenant_id": user.tenant_id or 1,
            "oidc_sub": claims["sub"],
        }


@router.get("/metrics/prometheus")
def prometheus_metrics():
    with db() as s:
        total = s.scalar(select(func.count(Ticket.id))) or 0
        auto = s.scalar(select(func.count(Ticket.id)).where(Ticket.automatic.is_(True), Ticket.closed.is_not(None))) or 0
        escalated = s.scalar(select(func.count(Ticket.id)).where(Ticket.status == "Escalated")) or 0
        voice_cnt = s.scalar(select(func.count(VoiceSession.id))) or 0
        qa_avg = s.scalar(select(func.avg(QaReview.overall_score))) or 0
    lines = [
        "# HELP opspilot_tickets_total Total processed interactions",
        "# TYPE opspilot_tickets_total counter",
        f"opspilot_tickets_total {total}",
        "# HELP opspilot_tickets_auto_resolved Total auto-resolved interactions",
        "# TYPE opspilot_tickets_auto_resolved counter",
        f"opspilot_tickets_auto_resolved {auto}",
        "# HELP opspilot_tickets_escalated Currently escalated tickets",
        "# TYPE opspilot_tickets_escalated gauge",
        f"opspilot_tickets_escalated {escalated}",
        "# HELP opspilot_voice_sessions_total Total real-time voice sessions",
        "# TYPE opspilot_voice_sessions_total counter",
        f"opspilot_voice_sessions_total {voice_cnt}",
        "# HELP opspilot_qa_average_score Mean QA quality score",
        "# TYPE opspilot_qa_average_score gauge",
        f"opspilot_qa_average_score {round(float(qa_avg), 2)}",
    ]
    return Response("\n".join(lines) + "\n", media_type="text/plain; version=0.0.4")
