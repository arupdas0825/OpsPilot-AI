import React, { useEffect, useState } from "react";
import {
  AlertTriangle,
  BookOpen,
  Bot,
  Check,
  ChevronRight,
  Clock3,
  CornerDownRight,
  Mail,
  MessageCircle,
  MessageSquare,
  Phone,
  Plus,
  Search,
  Send,
  ShieldCheck,
  Sparkles,
  Ticket as TicketIcon,
  Timer,
  Upload,
} from "lucide-react";

export const channels = {
  Email: Mail,
  Chat: MessageCircle,
  Call: Phone,
  Ticket: TicketIcon,
  WhatsApp: MessageSquare,
};
export const languages = { en: "English", bn: "বাংলা", hi: "हिन्दी" };
export const stamp = (t) =>
  new Date(t * 1000).toLocaleTimeString("en-IN", {
    timeZone: "Asia/Kolkata",
    hour: "2-digit",
    minute: "2-digit",
  });
const pad = (x) => String(x).padStart(2, "0");

export function remaining(t, ts) {
  let s = t.due - (t.closed || ts);
  let x = Math.abs(s);
  if (t.closed) return s < 0 ? "SLA missed" : "SLA met";
  return (
    (s < 0 ? "Over " : "") +
    (x >= 3600 ? pad(Math.floor(x / 3600)) + ":" : "") +
    pad(Math.floor(x / 60) % 60) +
    ":" +
    pad(x % 60)
  );
}

function TicketDetail({ readOnly, t, ts, act, demo }) {
  const d = t.decision || {};
  const c = d.citation;
  const open = !readOnly && ["Escalated", "Approval"].includes(t.status);
  const reconcile = !readOnly && t.status === "Reconcile";
  const [edit, setEdit] = useState(false);
  const [reply, setReply] = useState(t.reply || "");
  const [reason, setReason] = useState("");
  const [busy, setBusy] = useState(false);

  async function handle(action) {
    setBusy(true);
    try {
      await act(t, { action, version: t.version, reply, reason });
    } catch {
    } finally {
      setBusy(false);
    }
  }

  return (
    <article className="detail">
      <div className="line">
        <div className="flex items-center gap-2">
          <small>OP-{1000 + t.id}</small>
          <span className={"pill " + t.status}>{t.status}</span>
          {t.qa_score != null && <span className="pill Resolved">QA {t.qa_score}/100</span>}
        </div>
        <span className={"clock " + (!t.closed && t.due - ts < 300 ? "danger" : "")}>
          <Clock3 />
          {remaining(t, ts)}
        </span>
      </div>
      <h2 className="mt-3">{d.intent || "Needs triage"}</h2>
      <p>
        {t.channel} · {languages[d.language] || d.language} · {stamp(t.created)} IST ·{" "}
        {d.priority || "Normal"} priority
      </p>

      <section className="message">
        <div className="line mb-2">
          <b>{t.channel === "Call" ? "Call transcript" : "Customer message"}</b>
          <span className={"pill " + (d.sentiment || "Neutral")}>
            {d.sentiment || "Neutral"} {d.score > 0 ? "+1" : d.score ?? 0}
          </span>
        </div>
        <div className="copy">{t.text}</div>
      </section>

      <div className="eyebrow">
        <Bot /> Decision & Guardrail Checks
      </div>
      <div className="checks">
        <span>
          <ShieldCheck /> PII filtered ({d.pii_entities ?? 0} masked)
        </span>
        <span>
          <BookOpen /> {c ? `${c.score}% similarity` : "No SOP match"}
        </span>
        <span>
          <Timer /> {d.threshold ?? 82}% threshold
        </span>
      </div>

      {(d.flags || []).length > 0 && (
        <p className="notice">
          {d.flags.join(" · ")} · Assigned to {t.owner}
        </p>
      )}

      {c && (
        <details>
          <summary>
            <BookOpen /> SOP #{c.doc} · {c.title} (Page {c.page ?? 1})
            <ChevronRight />
          </summary>
          <p className="copy">{c.answer}</p>
          {c.snippet && <small>Source snippet: “{c.snippet}”</small>}
        </details>
      )}

      <section className="answer">
        <div className="line mb-2">
          <b>
            <Send />{" "}
            {t.channel === "Call"
              ? "Disposition note"
              : t.closed
              ? demo
                ? "Simulated reply"
                : "Delivered reply"
              : "Proposed reply"}
          </b>
          {t.receipt && (
            <span className="good">
              <Check /> Confirmed ({t.receipt})
            </span>
          )}
        </div>
        {edit ? (
          <textarea rows={5} value={reply} onChange={(e) => setReply(e.target.value)} />
        ) : (
          <div className="copy">
            {t.reply || "No verified answer available. Review the case before writing a response."}
          </div>
        )}
      </section>

      <details open={t.channel === "Call"}>
        <summary>
          <CornerDownRight /> CRM notes, actions & multi-agent trace
          <ChevronRight />
        </summary>
        <p>{d.disposition} · {d.method}</p>
        <p className="copy">{(d.summary || []).join(" ")}</p>
        <b>Follow-up</b>
        <p>{(d.actions || []).join(" · ") || "No explicit action found."}</p>
        {(t.agent_trace || []).length > 0 && (
          <div className="mt-2 space-y-1">
            <b>Multi-Agent Execution Path</b>
            {(t.agent_trace || []).map((hop, idx) => (
              <div key={idx} className="text-xs flex justify-between gap-2 py-1 border-b border-[var(--border)]">
                <b>{hop.agent}</b>
                <span>{hop.summary}</span>
                <small>{hop.duration_ms ?? 0}ms</small>
              </div>
            ))}
          </div>
        )}
      </details>

      {(edit || reconcile) && (
        <label>
          {reconcile ? "Provider receipt or evidence" : "Override reason"}
          <input value={reason} onChange={(e) => setReason(e.target.value)} />
        </label>
      )}

      {reconcile && (
        <div className="flex gap-2 mt-4">
          <button disabled={busy || !reason} onClick={() => handle("confirmed")}>
            Confirm delivered
          </button>
          <button disabled={busy || !reason} onClick={() => handle("unsent")}>
            Verified unsent
          </button>
        </div>
      )}

      {open && (
        <div className="flex gap-2 mt-4">
          <button onClick={() => setEdit(!edit)}>{edit ? "Cancel" : "Override"}</button>
          <button
            className="primary"
            disabled={busy || (edit ? !reply.trim() || !reason.trim() : !t.reply)}
            onClick={() => handle(edit ? "override" : "approve")}
          >
            <Check />
            {t.channel === "Call"
              ? "Approve & log"
              : edit
              ? "Send override"
              : "Approve & send"}
          </button>
        </div>
      )}
    </article>
  );
}

export function TicketWorkspacePage({
  work,
  ts,
  chosen,
  choose,
  act,
  readOnly,
  mode = "queue", // "inbox" | "queue" | "escalations"
}) {
  const [q, setQ] = useState("");
  const [filter, setFilter] = useState("All");
  const [channelFilter, setChannelFilter] = useState("All");

  const rows = work.tickets.filter((t) => {
    if (mode === "escalations" && !["Escalated", "Approval", "Reconcile"].includes(t.status)) {
      return false;
    }
    if (channelFilter !== "All" && t.channel !== channelFilter) return false;
    if (filter === "Review" && !["Approval", "Escalated", "Reconcile"].includes(t.status)) return false;
    if (!["All", "Review"].includes(filter) && t.status !== filter) return false;
    return [t.text, t.decision?.intent, 1000 + t.id, t.channel]
      .join(" ")
      .toLowerCase()
      .includes(q.toLowerCase());
  });

  const current = rows.find((x) => x.id === chosen) || rows[0];

  return (
    <div className="split card">
      <div className="list">
        <div className="tools">
          <div className="search">
            <Search />
            <input
              aria-label="Search queue"
              placeholder="Search tickets, intent, channel…"
              value={q}
              onChange={(e) => setQ(e.target.value)}
            />
          </div>
          {mode === "inbox" ? (
            <div className="tabs">
              {["All", "Chat", "Email", "WhatsApp", "Call", "Ticket"].map((c) => (
                <button
                  key={c}
                  className={channelFilter === c ? "selected" : ""}
                  onClick={() => setChannelFilter(c)}
                >
                  {c}
                </button>
              ))}
            </div>
          ) : (
            <div className="tabs">
              {(mode === "escalations"
                ? ["Escalated", "Approval", "Reconcile", "All"]
                : ["All", "Review", "Resolved"]
              ).map((x) => (
                <button
                  key={x}
                  className={filter === x ? "selected" : ""}
                  onClick={() => setFilter(x)}
                >
                  {x}
                </button>
              ))}
            </div>
          )}
        </div>
        <div className="rows">
          {rows.map((t) => {
            const Icon = channels[t.channel] || MessageCircle;
            return (
              <button
                key={t.id}
                className={"ticket " + (current && t.id === current.id ? "active" : "")}
                onClick={() => choose(t.id)}
              >
                <span className={"avatar " + t.channel}>
                  <Icon />
                </span>
                <div className="min-w-0 flex-1">
                  <div className="line">
                    <b className="truncate">{t.decision?.intent || "Needs triage"}</b>
                    <time>{stamp(t.created)}</time>
                  </div>
                  <div className="truncate preview">{t.text}</div>
                  <div className="line">
                    <span className={"pill " + t.status}>{t.status}</span>
                    <small className={!t.closed && t.due - ts < 300 ? "danger" : ""}>
                      {t.closed ? "OP-" + (1000 + t.id) : remaining(t, ts)}
                    </small>
                  </div>
                </div>
              </button>
            );
          })}
          {!rows.length && <p className="p-6">No matching interactions.</p>}
        </div>
      </div>
      {current ? (
        <TicketDetail
          key={current.id + "-" + current.version}
          t={current}
          act={act}
          ts={ts}
          readOnly={readOnly}
          demo={work.settings.demo}
        />
      ) : (
        <p className="m-auto">Select a ticket to view its details.</p>
      )}
    </div>
  );
}

const blankRule = () => ({ language: "en", questions: "", answer: "", intent: "" });

export function KnowledgeIntelligencePage({ api, toast }) {
  const [docs, setDocs] = useState([]);
  const [intel, setIntel] = useState(null);
  const [id, setId] = useState(null);
  const [rules, setRules] = useState([blankRule()]);
  const [busy, setBusy] = useState(false);

  const [ragQuery, setRagQuery] = useState("Amar parcel ekhono aseni, ki korbo?");
  const [ragMode, setRagMode] = useState("hybrid_rerank");
  const [ragResult, setRagResult] = useState(null);

  async function load() {
    const [sList, iData] = await Promise.all([api("/sops"), api("/sops/intelligence")]);
    setDocs(sList);
    setIntel(iData);
  }
  useEffect(() => {
    load().catch(() => {});
  }, []);

  const doc = docs.find((x) => x.id === id) || docs[0];

  async function run(fn) {
    setBusy(true);
    try {
      await fn();
      await load();
      setRules([blankRule()]);
    } catch {
    } finally {
      setBusy(false);
    }
  }

  async function testRag(e) {
    e.preventDefault();
    try {
      setRagResult(await api("/rag/query", "POST", { query: ragQuery, mode: ragMode }));
    } catch {}
  }

  function field(i, key, val) {
    setRules(rules.map((r, j) => (j === i ? { ...r, [key]: val } : r)));
  }

  return (
    <div className="space-y-4">
      <section className="card pad">
        <div className="line mb-3">
          <div>
            <h2>Cross-Lingual Hybrid RAG Sandbox (BM25 + FAISS Vector + Feature Reranking)</h2>
            <p>
              Test Banglish, Hinglish, Bengali, Hindi, or English queries against English & multilingual SOPs with page-level citations.
            </p>
          </div>
          <Sparkles />
        </div>
        <form className="flex flex-wrap gap-2 items-center" onSubmit={testRag}>
          <input
            className="flex-1"
            value={ragQuery}
            onChange={(e) => setRagQuery(e.target.value)}
            placeholder="Try: Amar parcel ekhono aseni, ki korbo?"
          />
          <select value={ragMode} onChange={(e) => setRagMode(e.target.value)}>
            <option value="hybrid_rerank">Hybrid BM25 + Vector + Rerank</option>
            <option value="lexical">Legacy Lexical Baseline</option>
          </select>
          <button className="primary">Run Semantic Retrieval</button>
        </form>
        {ragResult && (
          <div className="answer mt-3">
            <div className="line mb-2">
              <b>
                Detected Language: {ragResult.detected_language.toUpperCase()} · Mode: {ragResult.mode}
              </b>
              {ragResult.match ? (
                <span className="pill Resolved">
                  Calibrated Score: {ragResult.match.score}% (Vec {ragResult.match.vector_score}% · BM25 {ragResult.match.bm25_score}%)
                </span>
              ) : (
                <span className="pill Escalated">No SOP match above threshold</span>
              )}
            </div>
            {ragResult.match && (
              <>
                <p>
                  <b>Intent:</b> {ragResult.match.intent} · <b>Citation:</b> SOP #{ragResult.match.doc} ({ragResult.match.title}, Page {ragResult.match.page}) ·{" "}
                  {ragResult.match.cross_lingual ? "Cross-Lingual Match" : "Same-Language Match"}
                </p>
                <div className="copy mt-2">{ragResult.match.answer}</div>
              </>
            )}
          </div>
        )}
      </section>

      <div className="panels tri">
        <section className="card pad">
          <h3>Conflicting Policy Detection ({intel?.conflicts?.length ?? 0})</h3>
          {(intel?.conflicts || []).length === 0 ? (
            <p className="mt-2">No contradictory SOP rules detected across active revisions.</p>
          ) : (
            intel.conflicts.map((c, idx) => (
              <div key={idx} className="notice mt-2">
                <b>{c.intent_a} vs {c.intent_b} ({c.language.toUpperCase()})</b>
                <p>SOP #{c.doc_a.id} vs #{c.doc_b.id} · Overlap {c.question_overlap}%</p>
              </div>
            ))
          )}
        </section>

        <section className="card pad">
          <h3>Expired Policy Detection ({intel?.expired?.length ?? 0})</h3>
          {(intel?.expired || []).length === 0 ? (
            <p className="mt-2">All active SOP revisions are currently valid.</p>
          ) : (
            intel.expired.map((e) => (
              <div key={e.id} className="notice mt-2">
                <b>SOP #{e.id} · {e.title}</b>
                <p>Expired policy automatically excluded from auto-send.</p>
              </div>
            ))
          )}
        </section>

        <section className="card pad">
          <h3>Knowledge Gap Detection ({intel?.knowledge_gaps?.length ?? 0})</h3>
          {(intel?.knowledge_gaps || []).slice(0, 4).map((g, i) => (
            <div key={i} className="row line">
              <div>
                <b>{g.suggested_intent}</b>
                <p>{g.sample_queries[0]}</p>
              </div>
              <span className="pill Escalated">{g.count}x</span>
            </div>
          ))}
        </section>
      </div>

      <div className="panels">
        <section className="card">
          <h2>SOP Policy Library & Version Control</h2>
          <label className="upload">
            <Upload /> {busy ? "Extracting PDF / OCR…" : "Upload SOP PDF"}
            <input
              type="file"
              accept="application/pdf"
              disabled={busy}
              hidden
              onChange={(e) => {
                const file = e.target.files[0];
                if (!file) return;
                const form = new FormData();
                form.append("file", file);
                e.target.value = "";
                run(async () => {
                  const d = await api("/sops", "POST", form);
                  setId(d.id);
                  toast(`Uploaded revision v${d.version_num} (${d.page_count} page(s))`);
                });
              }}
            />
          </label>
          {docs.map((d) => (
            <button
              key={d.id}
              className={"doc " + (doc && doc.id === d.id ? "active" : "")}
              onClick={() => {
                setId(d.id);
                setRules([blankRule()]);
              }}
            >
              <BookOpen />
              <span>
                {d.title} (v{d.version_num || 1})
              </span>
              <small>{d.active ? "Active" : d.rules.length ? "Retired" : "Draft"}</small>
            </button>
          ))}
        </section>

        <section className="card">
          {doc ? (
            <>
              <div className="line">
                <div>
                  <h2>{doc.title}</h2>
                  <p>
                    SOP #{doc.id} · Version {doc.version_num || 1} · {doc.page_count || 1} page(s) · OCR:{" "}
                    {doc.ocr_used ? "Applied" : "Native Text"}
                  </p>
                </div>
                <div className="flex gap-2">
                  <button
                    onClick={() =>
                      run(() => api(`/sops/${doc.id}/expiry`, "POST", { expires_in_days: -1 }))
                    }
                  >
                    <AlertTriangle /> Mark Expired
                  </button>
                  {doc.active && (
                    <button
                      onClick={() => {
                        if (confirm("Retire this SOP for future interactions?"))
                          run(() => api(`/sops/${doc.id}/retire`, "POST"));
                      }}
                    >
                      Retire SOP
                    </button>
                  )}
                </div>
              </div>

              <details open={!doc.rules.length}>
                <summary>Page-level Extracted Source</summary>
                <div className="source copy">{doc.source}</div>
              </details>

              {doc.rules.map((r, i) => (
                <details key={i}>
                  <summary>
                    {r.language.toUpperCase()} · {r.intent}
                  </summary>
                  <p>{r.questions.join(" / ")}</p>
                  <div className="copy">{r.answer}</div>
                </details>
              ))}

              {!doc.rules.length && (
                <form
                  onSubmit={(e) => {
                    e.preventDefault();
                    run(async () => {
                      await api(`/sops/${doc.id}/publish`, "POST", {
                        rules: rules.map((r) => ({
                          ...r,
                          questions: r.questions.split("\n").filter((x) => x.trim()),
                        })),
                      });
                      toast("SOP published");
                    });
                  }}
                >
                  {rules.map((r, i) => (
                    <section className="message" key={i}>
                      <label>
                        Intent
                        <input
                          required
                          value={r.intent}
                          onChange={(e) => field(i, "intent", e.target.value)}
                        />
                      </label>
                      <label>
                        Language
                        <select
                          value={r.language}
                          onChange={(e) => field(i, "language", e.target.value)}
                        >
                          <option value="en">English</option>
                          <option value="hi">Hindi</option>
                          <option value="bn">Bengali</option>
                        </select>
                      </label>
                      <label>
                        Approved questions (one per line)
                        <textarea
                          required
                          value={r.questions}
                          onChange={(e) => field(i, "questions", e.target.value)}
                        />
                      </label>
                      <label>
                        Exact answer copied from extracted PDF
                        <textarea
                          required
                          value={r.answer}
                          onChange={(e) => field(i, "answer", e.target.value)}
                        />
                      </label>
                    </section>
                  ))}
                  <div className="flex gap-2">
                    <button type="button" onClick={() => setRules([...rules, blankRule()])}>
                      <Plus /> Add rule
                    </button>
                    <button className="primary" disabled={busy}>
                      Publish SOP
                    </button>
                  </div>
                </form>
              )}
            </>
          ) : (
            <p>Upload a PDF to configure approved replies.</p>
          )}
        </section>
      </div>
    </div>
  );
}
