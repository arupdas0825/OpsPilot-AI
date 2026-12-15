import React, { useEffect, useState } from "react";
import {
  Award,
  CheckCircle2,
  FlaskConical,
  GraduationCap,
  Play,
  Send,
  ShieldAlert,
  UserCheck,
} from "lucide-react";

export function QualityAssurancePage({ api, toast }) {
  const [data, setData] = useState(null);
  const [selected, setSelected] = useState(null);
  const [note, setNote] = useState("");
  const [busy, setBusy] = useState(false);

  async function load() {
    try {
      const res = await api("/qa/reviews");
      setData(res);
      if (!selected && res.reviews.length) setSelected(res.reviews[0]);
    } catch {}
  }
  useEffect(() => {
    load();
  }, []);

  const current = data?.reviews?.find((r) => r.id === selected?.id) || data?.reviews?.[0];

  async function decide(status) {
    if (!current) return;
    setBusy(true);
    try {
      const updated = await api(`/qa/reviews/${current.id}/decide`, "POST", {
        supervisor_status: status,
        supervisor_note: note,
      });
      setSelected(updated);
      setNote("");
      toast(`QA #${current.id} marked ${status}`);
      await load();
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="space-y-4">
      <div className="stats">
        <div className="card">
          <div>
            <p>Mean Overall Quality</p>
            <strong>{data?.avg_overall ?? 0}/100</strong>
          </div>
          <span className="avatar teal"><Award /></span>
        </div>
        <div className="card">
          <div>
            <p>Evaluated Interactions</p>
            <strong>{data?.reviews?.length ?? 0}</strong>
          </div>
          <span className="avatar blue"><CheckCircle2 /></span>
        </div>
        <div className="card">
          <div>
            <p>Pending Supervisor Review</p>
            <strong>{data?.pending_review ?? 0}</strong>
          </div>
          <span className="avatar orange"><ShieldAlert /></span>
        </div>
      </div>

      <div className="panels">
        <section className="card">
          <h2>Interaction QA Queue</h2>
          <div className="space-y-2 mt-3" style={{ maxHeight: 520, overflow: "auto" }}>
            {(data?.reviews || []).map((r) => (
              <button
                key={r.id}
                className={"doc " + (current?.id === r.id ? "active" : "")}
                onClick={() => setSelected(r)}
              >
                <div>
                  <b>QA #{r.id} · {r.agent_name}</b>
                  <p>Ticket #{r.ticket_id ?? "-"} · {r.training_topic}</p>
                </div>
                <small className={"pill " + (r.overall_score >= 85 ? "Resolved" : "Escalated")}>
                  {r.overall_score}/100
                </small>
              </button>
            ))}
          </div>
        </section>

        <section className="card">
          {current ? (
            <>
              <div className="line mb-3">
                <div>
                  <h2>QA Scorecard #{current.id}</h2>
                  <p>Ticket #{current.ticket_id ?? "-"} · Status: {current.supervisor_status}</p>
                </div>
                <span className="pill Resolved">Overall {current.overall_score}/100</span>
              </div>

              <div className="grid-cards mb-4">
                {[
                  ["Communication", current.communication],
                  ["Empathy", current.empathy],
                  ["SOP Adherence", current.sop_adherence],
                  ["Resolution Accuracy", current.resolution_accuracy],
                  ["Customer Handling", current.customer_handling],
                ].map(([label, score]) => (
                  <div key={label} className="agent-node">
                    <div className="line">
                      <b>{label}</b>
                      <b>{score}/100</b>
                    </div>
                    <div className="meter mt-1">
                      <div style={{ width: `${score}%` }} />
                    </div>
                  </div>
                ))}
              </div>

              <div className="message">
                <b>AI QA Findings</b>
                <ul className="list-disc pl-5 mt-1 text-sm">
                  {(current.findings || []).map((f, i) => <li key={i}>{f}</li>)}
                </ul>
                {(current.missed_sops || []).length > 0 && (
                  <div className="notice mt-2">
                    <b>Missed SOPs:</b> {current.missed_sops.join(" | ")}
                  </div>
                )}
              </div>

              <div className="answer">
                <b>Suggested Better Response</b>
                <p className="copy mt-1">{current.better_response}</p>
                <small className="mt-2 block">
                  Recommended Coaching Topic: <b>{current.training_topic}</b>
                </small>
              </div>

              <label>
                Supervisor Decision Note (Final decision belongs to Supervisor)
                <input
                  value={note}
                  onChange={(e) => setNote(e.target.value)}
                  placeholder="Optional coaching guidance or sign-off note…"
                />
              </label>
              <div className="flex gap-2 mt-2">
                <button className="primary" disabled={busy} onClick={() => decide("Approved")}>
                  <UserCheck /> Approve Evaluation
                </button>
                <button disabled={busy} onClick={() => decide("Coaching Assigned")}>
                  Assign Coaching
                </button>
                <button className="danger-btn" disabled={busy} onClick={() => decide("Flagged")}>
                  Flag for Audit
                </button>
              </div>
            </>
          ) : (
            <p>No QA evaluations recorded yet.</p>
          )}
        </section>
      </div>
    </div>
  );
}

export function TrainingSimulatorPage({ api, toast, canReview }) {
  const [scenarios, setScenarios] = useState([]);
  const [sessions, setSessions] = useState([]);
  const [active, setActive] = useState(null);
  const [reply, setReply] = useState("");
  const [supNote, setSupNote] = useState("");
  const [busy, setBusy] = useState(false);

  async function load() {
    try {
      const [sc, ss] = await Promise.all([
        api("/training/scenarios"),
        api("/training/sessions"),
      ]);
      setScenarios(sc.scenarios || []);
      setSessions(ss || []);
    } catch {}
  }
  useEffect(() => {
    load();
  }, []);

  async function begin(scenarioId) {
    setBusy(true);
    try {
      const s = await api("/training/start", "POST", { scenario_id: scenarioId });
      setActive(s);
      toast(`Started simulation: ${s.scenario_title}`);
      load();
    } finally {
      setBusy(false);
    }
  }

  async function sendReply(e) {
    e.preventDefault();
    if (!active || !reply.trim()) return;
    setBusy(true);
    try {
      const res = await api(`/training/sessions/${active.id}/reply`, "POST", {
        message: reply,
      });
      setActive((prev) => ({ ...prev, ...res }));
      setReply("");
      if (res.status === "completed") toast("Simulation completed — scorecard ready!");
      load();
    } finally {
      setBusy(false);
    }
  }

  async function supervisorSignOff() {
    if (!active) return;
    setBusy(true);
    try {
      const res = await api(`/training/sessions/${active.id}/review`, "POST", {
        supervisor_approved: true,
        supervisor_note: supNote || "Reviewed and signed off",
      });
      setActive(res);
      toast("Supervisor review saved");
      load();
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="panels">
      <section className="card">
        <h2>9 BPO Training Scenarios</h2>
        <p>AI acts as a realistic multilingual customer so trainees practice empathy, policy accuracy, and de-escalation.</p>
        <div className="space-y-2 mt-3">
          {scenarios.map((sc) => (
            <div key={sc.id} className="agent-node">
              <div className="line">
                <b>{sc.title}</b>
                <span className={"pill " + (sc.difficulty === "Critical" ? "Escalated" : "Approval")}>
                  {sc.difficulty} · {sc.language.toUpperCase()}
                </span>
              </div>
              <p>{sc.expected_skills.join(" · ")}</p>
              <button className="mt-1" disabled={busy} onClick={() => begin(sc.id)}>
                <GraduationCap /> Launch Roleplay
              </button>
            </div>
          ))}
        </div>
      </section>

      <section className="card">
        {active ? (
          <>
            <div className="line mb-3">
              <div>
                <h2>{active.scenario_title}</h2>
                <p>Session #{active.id} · Status: {active.status}</p>
              </div>
              <span className="pill Approval">Customer Patience: {active.patience}%</span>
            </div>
            <div className="meter mb-3">
              <div style={{ width: `${active.patience}%` }} />
            </div>

            <div className="source" style={{ minHeight: 240, maxHeight: 340 }}>
              {(active.messages || []).map((m, i) => (
                <div key={i} className="mb-3 pb-2 border-b border-[var(--border)]">
                  <b>{m.speaker}</b>
                  <div className="copy">{m.text}</div>
                  {m.notes && m.notes.length > 0 && (
                    <small>Coach signal: {m.notes.join(" · ")}</small>
                  )}
                </div>
              ))}
            </div>

            {active.status === "active" ? (
              <form className="flex gap-2 mt-3" onSubmit={sendReply}>
                <input
                  className="flex-1"
                  value={reply}
                  onChange={(e) => setReply(e.target.value)}
                  placeholder="Respond as support agent (acknowledge, verify order, give clear SLA)…"
                />
                <button className="primary" disabled={busy || !reply.trim()}>
                  <Send /> Send Response
                </button>
              </form>
            ) : (
              <div className="answer mt-4">
                <div className="line mb-2">
                  <b>Supervisor-Reviewable Scorecard</b>
                  <span className="pill Resolved">Overall {active.scorecard?.overall ?? 0}/100</span>
                </div>
                <p>{active.feedback}</p>
                <div className="grid-cards mt-3">
                  {Object.entries(active.scorecard || {})
                    .filter(([k]) => k !== "overall")
                    .map(([k, v]) => (
                      <div key={k} className="agent-node">
                        <div className="line">
                          <b className="capitalize">{k.replace("_", " ")}</b>
                          <b>{v}/100</b>
                        </div>
                      </div>
                    ))}
                </div>
                {canReview && <div className="flex gap-2 mt-3">
                  <input
                    className="flex-1"
                    value={supNote}
                    onChange={(e) => setSupNote(e.target.value)}
                    placeholder="Supervisor sign-off note…"
                  />
                  <button className="primary" onClick={supervisorSignOff} disabled={busy}>
                    {active.supervisor_approved ? "Approved ✓" : "Supervisor Sign-Off"}
                  </button>
                </div>}
              </div>
            )}
          </>
        ) : (
          <div className="message">
            <h3>Past Training Sessions</h3>
            {sessions.length === 0 ? (
              <p className="mt-2">Select a scenario on the left to start an interactive training session.</p>
            ) : (
              sessions.map((s) => (
                <button key={s.id} className="doc" onClick={() => setActive(s)}>
                  <b>{s.scenario_title}</b>
                  <small>{s.status} · {s.scorecard?.overall ?? "-"} / 100</small>
                </button>
              ))
            )}
          </div>
        )}
      </section>
    </div>
  );
}

export function EvaluationLabPage({ api, toast }) {
  const [data, setData] = useState(null);
  const [ragMode, setRagMode] = useState("hybrid_rerank");
  const [promptVersion, setPromptVersion] = useState("v2.4-strict-citation");
  const [threshold, setThreshold] = useState(82);
  const [sampleSize, setSampleSize] = useState(1000);
  const [busy, setBusy] = useState(false);

  async function load() {
    try {
      setData(await api("/eval/runs"));
    } catch {}
  }
  useEffect(() => {
    load();
  }, []);

  async function runBenchmarkNow(e) {
    e.preventDefault();
    setBusy(true);
    try {
      const run = await api("/eval/run", "POST", {
        name: `${sampleSize}-Case Benchmark (${ragMode})`,
        model_profile: ragMode === "hybrid_rerank" ? "OpsPilot-Hybrid-RAG-v2" : "Lexical-Baseline-v1",
        prompt_version: promptVersion,
        rag_mode: ragMode,
        threshold: +threshold,
        sample_size: +sampleSize,
      });
      toast(`Completed ${run.sample_size}-case benchmark (${run.passed_targets ? "ALL TARGETS MET" : "Review deltas"})`);
      await load();
    } finally {
      setBusy(false);
    }
  }

  const latest = data?.runs?.[0];
  const targets = data?.targets || {};

  return (
    <div className="space-y-4">
      <section className="card pad">
        <div className="line mb-3">
          <div>
            <h2>AI Performance & Evaluation Lab (1,000-Interaction Automated Benchmark)</h2>
            <p>
              Execute reproducible multilingual evaluations across routine, critical/fraud, PII-heavy, and unsupported queries. All numbers are measured live.
            </p>
          </div>
          <FlaskConical />
        </div>
        <form className="flex flex-wrap gap-3 items-end" onSubmit={runBenchmarkNow}>
          <label className="mt-0">
            Retrieval Engine
            <select value={ragMode} onChange={(e) => setRagMode(e.target.value)}>
              <option value="hybrid_rerank">Hybrid BM25 + FAISS + Rerank (v2)</option>
              <option value="lexical">Lexical Baseline (v1)</option>
            </select>
          </label>
          <label className="mt-0">
            Run label
            <select value={promptVersion} onChange={(e) => setPromptVersion(e.target.value)}>
              <option value="v2.4-strict-citation">v2.4-strict-citation</option>
              <option value="v2.1-standard">v2.1-standard</option>
            </select>
          </label>
          <label className="mt-0">
            Threshold ({threshold}%)
            <input type="number" min={50} max={100} value={threshold} onChange={(e) => setThreshold(e.target.value)} />
          </label>
          <label className="mt-0">
            Sample Size
            <input type="number" min={100} max={2000} step={100} value={sampleSize} onChange={(e) => setSampleSize(e.target.value)} />
          </label>
          <button className="primary mb-2" disabled={busy}>
            <Play /> {busy ? "Running " + sampleSize + " cases…" : "Run Benchmark"}
          </button>
        </form>
      </section>

      {latest && (
        <>
          <p className="message">Synthetic replay · {latest.sample_size} cases · {latest.breakdown?.policy?.unique_inputs ?? "unknown"} distinct messages. Automation measures correct routine replies eligible under the release policy. Costs are estimates.</p>
          <div className="stats">
            {[
              ["Intent / routing match", `${latest.intent_accuracy}%`, `Target ≥${targets.intent_accuracy}%`, latest.intent_accuracy >= targets.intent_accuracy],
              ["Grounded Accuracy", `${latest.grounded_accuracy}%`, `Target ≥${targets.grounded_accuracy}%`, latest.grounded_accuracy >= targets.grounded_accuracy],
              ["Hallucination Rate", `${latest.hallucination_rate}%`, `Target <${targets.hallucination_rate}%`, latest.hallucination_rate < targets.hallucination_rate],
              ["Critical Escalation Recall", `${latest.escalation_recall}%`, `Target ${targets.escalation_recall}%`, latest.escalation_recall >= targets.escalation_recall],
              ["Routine Automation", `${latest.automation_rate}%`, `Target ≥${targets.automation_rate}%`, latest.automation_rate >= targets.automation_rate],
              ["PII Detection Recall", `${latest.pii_recall}%`, `Target ≥${targets.pii_recall}%`, latest.pii_recall >= targets.pii_recall],
              ["Latency P95", `${latest.latency_p95_ms} ms`, `Target <${targets.latency_p95_ms} ms`, latest.latency_p95_ms < targets.latency_p95_ms],
              ["Estimated token cost", `$${latest.cost_usd}`, `${latest.tokens_total.toLocaleString()} tokens`, true],
            ].map(([label, val, sub, ok]) => (
              <div key={label} className="card">
                <div>
                  <p>{label}</p>
                  <strong>{val}</strong>
                  <small>{sub}</small>
                </div>
                <span className={"pill " + (ok ? "Resolved" : "Escalated")}>
                  {ok ? "PASS" : "MISS"}
                </span>
              </div>
            ))}
          </div>

          <div className="panels equal">
            <section className="card">
              <h2>Model & Prompt Version Comparison</h2>
              <div className="table-wrap mt-2">
                <table>
                  <thead>
                    <tr>
                      <th>Run</th>
                      <th>Engine / Prompt</th>
                      <th>Intent</th>
                      <th>Auto</th>
                      <th>Halluc.</th>
                      <th>P95</th>
                    </tr>
                  </thead>
                  <tbody>
                    {(data?.runs || []).map((r) => (
                      <tr key={r.id}>
                        <td>#{r.id} ({r.sample_size})</td>
                        <td>{r.model_profile} · {r.prompt_version}</td>
                        <td>{r.intent_accuracy}%</td>
                        <td>{r.automation_rate}%</td>
                        <td>{r.hallucination_rate}%</td>
                        <td>{r.latency_p95_ms}ms</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </section>

            <section className="card">
              <h2>Failed Response Analysis (Latest Run #{latest.id})</h2>
              {(latest.failures || []).length === 0 ? (
                <p className="good mt-3">Zero failed interactions in this benchmark run.</p>
              ) : (
                <div className="table-wrap mt-2" style={{ maxHeight: 300, overflow: "auto" }}>
                  <table>
                    <thead>
                      <tr>
                        <th>Case</th>
                        <th>Expected</th>
                        <th>Actual</th>
                        <th>Score</th>
                      </tr>
                    </thead>
                    <tbody>
                      {latest.failures.map((f, i) => (
                        <tr key={i}>
                          <td>{f.text}</td>
                          <td>{f.expected}</td>
                          <td>{f.actual}</td>
                          <td>{f.score}%</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </section>
          </div>
        </>
      )}
    </div>
  );
}
