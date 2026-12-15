import React, { useEffect, useState } from "react";
import {
  Activity,
  Bot,
  Calculator,
  Clock3,
  Download,
  Inbox,
  KeyRound,
  Lock,
  PlugZap,
  RefreshCw,
  ShieldCheck,
  TrendingUp,
  Users,
} from "lucide-react";
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { stamp, remaining } from "./TicketsAndKnowledge";

const dateFmt = (t) =>
  new Date(t * 1000).toLocaleString("en-IN", { timeZone: "Asia/Kolkata" });

export function ExecutiveOverviewPage({ work, metrics: m, ts, onNavigate, openTicket }) {
  const review = work.review_count;
  const atRisk = work.at_risk;
  const autoRate = m ? Math.round((100 * m.auto) / (m.total || 1)) : 0;

  return (
    <div className="space-y-4">
      <section className="card overview-banner">
        <div>
          <small>{work.settings.demo ? "SYNTHETIC DEMO" : "LIVE OPERATIONS"} · {work.settings.connector}</small>
          <h2>{review ? review + (review === 1 ? " case needs review" : " cases need review") : "Review queue clear"}</h2>
          <p>{atRisk ? atRisk + " open with less than five minutes left or overdue." : "No open cases within five minutes of the SLA."}</p>
        </div>
        <div className="flex flex-wrap gap-2">
          <button onClick={() => onNavigate(2)}>Voice studio</button>
          <button className="primary" onClick={() => onNavigate(5)}>Review queue</button>
        </div>
      </section>

      {m && (
        <div className="stats">
          {[
            ["Total Interactions", m.total, Inbox, "blue"],
            ["Auto-Resolved", `${m.auto} (${autoRate}%)`, Bot, "teal"],
            ["Awaiting Human Review", review, ShieldCheck, "purple"],
            ["SLA At Risk (<=5m)", atRisk, Clock3, "orange"],
            ["Mean AI QA Score", `${m.avg_qa || 0}/100`, Activity, "teal"],
          ].map(([label, val, Icon, color]) => (
            <div key={label} className="card">
              <div>
                <p>{label}</p>
                <strong>{val}</strong>
              </div>
              <span className={"avatar " + color}><Icon /></span>
            </div>
          ))}
        </div>
      )}

      {m && (
        <div className="panels wide">
          <section className="card">
            <h2>Omnichannel Volume & Resolution (24h)</h2>
            <ResponsiveContainer width="100%" height={270}>
              <BarChart data={m.channels} margin={{ top: 20, left: -20 }}>
                <CartesianGrid vertical={false} stroke="var(--border)" />
                <XAxis dataKey="name" />
                <YAxis allowDecimals={false} />
                <Tooltip contentStyle={{ background: "var(--surface)" }} />
                <Legend />
                <Bar name="Received" dataKey="received" fill="#6e96ea" radius={[5, 5, 0, 0]} />
                <Bar name="Resolved" dataKey="resolved" fill="#12aa8f" radius={[5, 5, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </section>

          <section className="card">
            <div className="line">
              <h2>Next for review</h2>
              <button onClick={() => onNavigate(5)}>View all</button>
            </div>
            {work.tickets.filter(t=>["Escalated","Approval","Reconcile"].includes(t.status)).slice(0,4).map(t=>(
              <button key={t.id} className="review-link" onClick={()=>openTicket(t.id)}>
                <div className="truncate">
                  <strong>{t.decision?.intent || "Needs review"}</strong>
                  <p>#{1000 + t.id} · {t.channel} · {t.status}</p>
                </div>
                <span className={t.due-ts <= 300 ? "danger" : ""}>{remaining(t,ts)}</span>
              </button>
            ))}
            {!review && <p className="mt-4">All reviewed. New cases will appear here.</p>}
          </section>
        </div>
      )}
    </div>
  );
}

export function PredictiveAnalyticsPage({ api }) {
  const [data, setData] = useState(null);
  async function load() {
    try {
      setData(await api("/analytics/predictive"));
    } catch {}
  }
  useEffect(() => {
    load();
  }, []);

  if (!data) return <p>Training scikit-learn predictive models…</p>;
  const s = data.summary;
  if (!data.forecast_24h.length) return <p className="message">{data.models.volume_forecaster}</p>;

  return (
    <div className="space-y-4">
      <p className="message">{data.models.volume_forecaster} · {data.models.risk_source}. Staffing assumes 6 minutes per case, 70% routine, 85% automation on routine cases and 80% occupancy.</p>
      <div className="stats">
        <div className="card"><div><p>Next Hour Volume Forecast</p><strong>{s.next_hour_volume}</strong></div><span className="avatar blue"><TrendingUp /></span></div>
        <div className="card"><div><p>Peak Hours Ahead (24h)</p><strong>{s.peak_hours_count}</strong></div><span className="avatar orange"><Clock3 /></span></div>
        <div className="card"><div><p>CSAT At-Risk Tickets</p><strong>{s.csat_at_risk_cases}</strong></div><span className="avatar purple"><Activity /></span></div>
        <div className="card"><div><p>Next Hour Staffing</p><strong>{s.recommended_staff_now}</strong></div><span className="avatar teal"><Users /></span></div>
      </div>

      <section className="card pad">
        <div className="line mb-2">
          <div>
            <h2>24-Hour Volume & Staffing Forecast (GradientBoostingRegressor)</h2>
            <p>{data.models.volume_forecaster}</p>
          </div>
          <button onClick={load}><RefreshCw /> Recompute</button>
        </div>
        <ResponsiveContainer width="100%" height={270}>
          <AreaChart data={data.forecast_24h} margin={{ top: 18, left: -15 }}>
            <CartesianGrid vertical={false} stroke="var(--border)" />
            <XAxis dataKey="hour_label" />
            <YAxis />
            <Tooltip contentStyle={{ background: "var(--surface)" }} />
            <Legend />
            <Area type="monotone" dataKey="predicted_volume" name="Predicted Interactions" stroke="#097d6a" fill="#097d6a33" />
            <Area type="monotone" dataKey="required_agents" name="Required Agents" stroke="#5b7ce6" fill="#5b7ce622" />
          </AreaChart>
        </ResponsiveContainer>
      </section>

      <div className="panels equal">
        <section className="card">
          <h2>Ticket SLA Breach & Escalation Risk (GBDT Classifier)</h2>
          <div className="table-wrap mt-2">
            <table>
              <thead>
                <tr>
                  <th>Ticket</th>
                  <th>Intent</th>
                  <th>SLA Breach %</th>
                  <th>Escalation %</th>
                  <th>CSAT Risk %</th>
                </tr>
              </thead>
              <tbody>
                {data.ticket_risks.map((r) => (
                  <tr key={r.ticket_id}>
                    <td>OP-{1000 + r.ticket_id}</td>
                    <td>{r.intent}</td>
                    <td><span className={"pill " + (r.sla_breach_prob > 50 ? "Escalated" : "Approval")}>{r.sla_breach_prob}%</span></td>
                    <td>{r.escalation_prob}%</td>
                    <td>{r.csat_risk_prob}%</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>

        <section className="card">
          <h2>Repeat Complaint Detection (TF-IDF Cosine Clustering)</h2>
          {data.repeat_clusters.length === 0 ? (
            <p className="mt-3">No recurring complaint spikes detected yet.</p>
          ) : (
            data.repeat_clusters.map((c, idx) => (
              <div key={idx} className="row">
                <div className="line">
                  <b>{c.cluster_topic}</b>
                  <span className="pill Escalated">{c.occurrences} similar cases</span>
                </div>
                <p className="mt-1">{c.sample_text}</p>
                <small>Channels: {c.channels.join(", ")}</small>
              </div>
            ))
          )}
        </section>
      </div>
    </div>
  );
}

export function WorkforcePage({ api, ts }) {
  const [data, setData] = useState(null);
  useEffect(() => {
    api("/workforce").then(setData).catch(() => {});
  }, []);

  if (!data) return <p>Loading workforce schedule…</p>;
  return (
    <div className="space-y-4">
      <section className="card pad">
        <p>Staffing scenario · {data.forecast_source}</p>
        <h2>Team Roster, Shift Coverage & Language Matrix (EN / HI / BN)</h2>
        <div className="table-wrap mt-3">
          <table>
            <thead>
              <tr>
                <th>Agent</th>
                <th>Role</th>
                <th>Presence</th>
                <th>Shift</th>
                <th>Languages</th>
                <th>Skills</th>
                <th>Open Load</th>
              </tr>
            </thead>
            <tbody>
              {data.roster.map((u) => (
                <tr key={u.name}>
                  <td className="capitalize"><b>{u.name}</b></td>
                  <td>{u.role}</td>
                  <td><span className={"pill " + (ts - u.seen < 90 ? "Resolved" : "Neutral")}>{ts - u.seen < 90 ? "Online" : "Away"}</span></td>
                  <td>{u.shift ? "Active · " + stamp(u.shift) : "Off shift"}</td>
                  <td>{(u.languages || []).join(", ").toUpperCase()}</td>
                  <td>{(u.skills || []).join(", ")}</td>
                  <td>{u.open_tickets}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      <section className="card pad">
        <h2>12-Hour Staffing Requirement Forecast (Erlang-C + ML Volume)</h2>
        <ResponsiveContainer width="100%" height={240}>
          <BarChart data={data.staffing_forecast} margin={{ top: 18, left: -15 }}>
            <CartesianGrid vertical={false} stroke="var(--border)" />
            <XAxis dataKey="hour_label" />
            <YAxis allowDecimals={false} />
            <Tooltip contentStyle={{ background: "var(--surface)" }} />
            <Bar dataKey="required_agents" name="Recommended Human Specialists" fill="#097d6a" radius={[5, 5, 0, 0]} />
          </BarChart>
        </ResponsiveContainer>
      </section>
    </div>
  );
}

export function IntegrationMarketplacePage({ api, toast }) {
  const [connectors, setConnectors] = useState([]);
  const [logs, setLogs] = useState([]);
  const [selected, setSelected] = useState(null);
  const [form, setForm] = useState({ mode: "sandbox", base_url: "", account_label: "", secret_token: "", enabled: true });
  const [testResult, setTestResult] = useState(null);

  async function load() {
    const [cRes, lRes] = await Promise.all([api("/integrations"), api("/integrations/logs")]);
    setConnectors(cRes.connectors || []);
    setLogs(lRes || []);
    if (cRes.connectors?.length) {
      const first = cRes.connectors.find(x => x.id === selected?.id) || cRes.connectors[0];
      setSelected(first);
      setForm({ mode: first.mode, base_url: first.base_url, account_label: first.account_label, secret_token: "", enabled: first.enabled });
    }
  }
  useEffect(() => {
    load().catch(() => {});
  }, []);

  function pick(c) {
    setSelected(c);
    setForm({ mode: c.mode, base_url: c.base_url, account_label: c.account_label, secret_token: "", enabled: c.enabled });
    setTestResult(null);
  }

  async function saveCfg(e) {
    e.preventDefault();
    if (!selected) return;
    await api(`/integrations/${encodeURIComponent(selected.provider)}`, "PUT", form);
    toast(`${selected.provider} configuration saved`);
    await load();
  }

  async function runTest() {
    if (!selected) return;
    const res = await api(`/integrations/${encodeURIComponent(selected.provider)}/test`, "POST", {});
    setTestResult(res);
    toast(`${selected.provider} ${res.ok ? "sync succeeded" : "sync failed"}`);
    await load();
  }

  return (
    <div className="space-y-4">
      <div className="panels">
        <section className="card">
          <h2>8 Enterprise Integrations</h2>
          <p>Test saved settings. Demo mode supports local sandbox events only. Live tests require an approved host and may send data externally.</p>
          <div className="space-y-2 mt-3">
            {connectors.map((c) => (
              <button key={c.id} className={"doc " + (selected?.provider === c.provider ? "active" : "")} onClick={() => pick(c)}>
                <PlugZap />
                <div>
                  <b>{c.provider}</b>
                  <p>{c.category} · {c.mode}</p>
                </div>
                <small className={"pill " + (c.last_status.includes("Error") || c.last_status.includes("failed") ? "Escalated" : "Resolved")}>
                  {c.last_status}
                </small>
              </button>
            ))}
          </div>
        </section>

        <section className="card">
          {selected && (
            <>
              <h2>{selected.provider} Integration</h2>
              <p>{selected.description}</p>
              <form onSubmit={saveCfg} className="mt-3">
                <label>
                  Execution Mode
                  <select value={form.mode} onChange={(e) => setForm({ ...form, mode: e.target.value })}>
                    <option value="sandbox">Local Sandbox Store (Deterministic Envelope)</option>
                    <option value="live">Live HTTPS Sandbox / Production API</option>
                  </select>
                </label>
                <label>
                  API / Webhook Endpoint URL ({selected.auth_type})
                  <input
                    value={form.base_url}
                    onChange={(e) => setForm({ ...form, base_url: e.target.value })}
                    placeholder={selected.endpoint_hint}
                  />
                </label>
                <label>
                  Account / Subdomain / Agent Email
                  <input
                    value={form.account_label}
                    onChange={(e) => setForm({ ...form, account_label: e.target.value })}
                    placeholder="ops-sandbox@company.com"
                  />
                </label>
                <label>
                  API Token / Secret {selected.has_secret ? "(Encrypted token stored — leave blank to keep)" : ""}
                  <input
                    type="password"
                    value={form.secret_token}
                    onChange={(e) => setForm({ ...form, secret_token: e.target.value })}
                    placeholder="Paste API key or Bearer token…"
                  />
                </label>
                <div className="flex gap-2 mt-3">
                  <label><input type="checkbox" style={{width:"auto"}} checked={form.enabled} onChange={e=>setForm({...form,enabled:e.target.checked})}/> Enabled</label>
                  <button className="primary">Save Connector</button>
                  <button type="button" disabled={!selected.enabled} onClick={runTest}>Dispatch Test Event</button>
                </div>
              </form>
              {testResult && (
                <pre className="source mt-3">{JSON.stringify(testResult, null, 2)}</pre>
              )}
            </>
          )}
        </section>
      </div>

      <section className="card pad">
        <h2>Recent CRM & Alert Sync Logs</h2>
        <div className="table-wrap mt-2">
          <table>
            <thead>
              <tr><th>Provider</th><th>Ticket</th><th>Status</th><th>Time</th><th>Payload / Receipt</th></tr>
            </thead>
            <tbody>
              {logs.slice(0, 15).map((l) => (
                <tr key={l.id}>
                  <td><b>{l.provider}</b></td>
                  <td>{l.ticket_id ? `OP-${1000 + l.ticket_id}` : l.external_id}</td>
                  <td><span className={"pill " + (l.ok ? "Resolved" : "Escalated")}>HTTP {l.status_code}</span></td>
                  <td>{dateFmt(l.created)}</td>
                  <td><code>{l.response?.receipt || JSON.stringify(l.response).slice(0, 90)}</code></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
    </div>
  );
}

export function RoiCalculatorPage({ api }) {
  const [inputs, setInputs] = useState({
    usd_to_inr: 84,
    employees: 100,
    daily_interactions: 5000,
    aht_minutes: 6,
    working_days_per_month: 26,
    eligible_routine_pct: 70,
    routine_automation_pct: 85,
    hourly_agent_cost_usd: 6.5,
    api_cost_per_1k_interactions_usd: 1.8,
    monthly_server_cost_usd: 650,
    human_review_pct: 12,
    human_review_minutes: 1.5,
    monthly_maintenance_cost_usd: 900,
  });
  const [res, setRes] = useState(null);

  const [pending, setPending] = useState(true);
  useEffect(() => {
    let active = true;
    const timer = setTimeout(async () => {
      if (Object.values(inputs).some(v => v === "")) return;
      try {
        const next = await api("/roi/calculate", "POST", inputs);
        if (active) setRes(next);
      } catch {
        if (active) setRes(null);
      } finally {
        if (active) setPending(false);
      }
    }, 300);
    return () => { active = false; clearTimeout(timer); };
  }, [inputs]);

  function updateField(k, v) {
    setPending(true);
    setInputs(prev => ({ ...prev, [k]: v === "" ? v : Number(v) }));
  }

  function downloadReport() {
    if (!res) return;
    const blob = new Blob([JSON.stringify(res, null, 2)], { type: "application/json" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = "opspilot-roi-simulation.json";
    a.click();
    setTimeout(() => URL.revokeObjectURL(url), 5000);
  }

  return (
    <div className="space-y-4">
      {res && (
        <>
          <div className="notice">
            <b>{pending ? "Updating scenario. Previous estimates shown." : "Illustrative scenario"}</b> {res.disclaimer}
          </div>
          <div className="stats">
            <div className="card"><div><p>Automated / Day</p><strong>{res.volume.automated_daily_interactions.toLocaleString()}</strong></div><span className="avatar teal"><Bot /></span></div>
            <div className="card"><div><p>Gross Hours Saved / Mo</p><strong>{res.volume.gross_hours_saved_monthly.toLocaleString()} hrs</strong></div><span className="avatar blue"><Clock3 /></span></div>
            <div className="card"><div><p>Net Monthly Savings</p><strong>${res.financials.net_monthly_savings_usd.toLocaleString()}</strong><small>₹{res.financials.net_monthly_savings_inr.toLocaleString()} INR</small></div><span className="avatar teal"><Calculator /></span></div>
            <div className="card"><div><p>Estimated ROI</p><strong>{res.financials.roi_pct == null ? "N/A" : res.financials.roi_pct + "%"}</strong><small>Payback: {res.financials.payback_days ?? "-"} days</small></div><span className="avatar purple"><TrendingUp /></span></div>
          </div>
        </>
      )}

      <div className="panels">
        <section className="card">
          <div className="line mb-2">
            <h2>Operational & Cost Inputs</h2>
            <button disabled={!res || pending} onClick={downloadReport}><Download /> Export JSON</button>
          </div>
          <div className="grid-cards">
            {[
              ["employees", "Employees"],
              ["usd_to_inr", "INR per USD (assumption)"],
              ["human_review_pct", "Review share (%)"],
              ["human_review_minutes", "Minutes per review"],
              ["daily_interactions", "Daily Interactions"],
              ["aht_minutes", "AHT (Minutes)"],
              ["working_days_per_month", "Working Days / Month"],
              ["eligible_routine_pct", "Eligible Routine %"],
              ["routine_automation_pct", "Routine Automation %"],
              ["hourly_agent_cost_usd", "Agent Cost ($/hr)"],
              ["api_cost_per_1k_interactions_usd", "AI API ($ / 1k msgs)"],
              ["monthly_server_cost_usd", "Server Cost ($/mo)"],
              ["monthly_maintenance_cost_usd", "Maintenance ($/mo)"],
            ].map(([k, label]) => (
              <label key={k} className="mt-0">
                {label}
                <input
                  type="number"
                  step="any"
                  value={inputs[k]}
                  onChange={(e) => updateField(k, e.target.value)}
                />
              </label>
            ))}
          </div>
        </section>

        {res && (
          <section className="card">
            <h2>12-Month Cumulative Net Savings Projection</h2>
            <ResponsiveContainer width="100%" height={260}>
              <AreaChart data={res.projection} margin={{ top: 18, left: 0 }}>
                <CartesianGrid vertical={false} stroke="var(--border)" />
                <XAxis dataKey="month" />
                <YAxis />
                <Tooltip contentStyle={{ background: "var(--surface)" }} />
                <Legend />
                <Area type="monotone" dataKey="net_savings_usd" name="Monthly Net ($)" stroke="#097d6a" fill="#097d6a33" />
                <Area type="monotone" dataKey="total_cost_usd" name="AI + Infra OpEx ($)" stroke="#d97706" fill="#d9770622" />
              </AreaChart>
            </ResponsiveContainer>
            <div className="mt-3">
              {[
                ["Gross Labor Savings / Mo", `$${res.financials.gross_labor_savings_usd.toLocaleString()}`],
                ["AI API Cost / Mo", `$${res.financials.ai_api_cost_usd.toLocaleString()}`],
                ["Server + Maintenance / Mo", `$${(res.financials.server_cost_usd + res.financials.maintenance_cost_usd).toLocaleString()}`],
                ["Human Review Cost / Mo", `$${res.financials.human_review_cost_usd.toLocaleString()}`],
                ["Annual Net Savings", `$${res.financials.annual_net_savings_usd.toLocaleString()}`],
              ].map(([k, v]) => (
                <div key={k} className="row line"><p>{k}</p><b>{v}</b></div>
              ))}
            </div>
          </section>
        )}
      </div>
    </div>
  );
}

export function SecurityCompliancePage({ manage, api, work, toast, refresh, metrics, ts }) {
  const { auto, threshold, minutes, connector, rag_mode = "hybrid_rerank", voice_enabled = true, pii_strict = true } = work.settings;
  const [form, setForm] = useState({ auto, threshold, minutes, connector, rag_mode, voice_enabled, pii_strict });
  const [auditData, setAuditData] = useState(null);
  const [piiInput, setPiiInput] = useState("Customer PAN ABCDE1234F, Aadhaar 1234 5678 9012, UPI ananya@oksbi, Phone +91 98765 43210");
  const [piiResult, setPiiResult] = useState(null);
  const [mfaInfo, setMfaInfo] = useState(null);
  const [mfaCode, setMfaCode] = useState("");
  const [oidcInfo, setOidcInfo] = useState(null);
  const [promText, setPromText] = useState("");
  const [reportDate, setReportDate] = useState(new Date((ts + 19800) * 1000).toISOString().slice(0, 10));

  async function loadSecurity() {
    try {
      const [a, o] = await Promise.all([api("/audit"), api("/auth/oidc/url")]);
      setAuditData(a);
      setOidcInfo(o);
      setPromText(await api("/metrics/prometheus", "GET", null, "text"));
    } catch {}
  }
  useEffect(() => {
    loadSecurity();
  }, []);

  async function saveSettings(e) {
    e.preventDefault();
    await api("/settings", "PUT", form);
    await refresh();
    toast("Enterprise policy & automation settings saved");
    loadSecurity();
  }

  async function testPii() {
    setPiiResult(await api("/security/pii-test", "POST", { text: piiInput }));
  }

  async function setupMfa() {
    setMfaInfo(await api("/auth/mfa/setup", "POST"));
    toast("TOTP secret generated — enter 6-digit code from authenticator app");
  }

  async function verifyMfa() {
    await api("/auth/mfa/verify", "POST", { code: mfaCode });
    setMfaInfo(null); setMfaCode("");
    toast("MFA enabled on your account");
    refresh();
  }

  async function exportArchive() {
    const r = await api("/audit/export", "POST");
    toast(`Checkpoint saved: ${r.archive_path}`);
    loadSecurity();
  }

  async function downloadCsv() {
    const blob = await api("/reports/" + reportDate, "GET", null, true);
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `operations-${reportDate}.csv`;
    a.click();
    setTimeout(() => URL.revokeObjectURL(url), 5000);
  }

  return (
    <div className="space-y-4">
      <div className="panels equal">
        {manage && <form className="card" onSubmit={saveSettings}>
          <h2>Automation & EOD Reporting</h2>
          <p>Policy settings apply to all workspaces. Reports cover the selected workspace only.</p>
          <label><input style={{width:"auto"}} type="checkbox" checked={form.voice_enabled} onChange={e=>setForm({...form,voice_enabled:e.target.checked})}/> Enable Voice Studio</label>
          <label><input style={{width:"auto"}} type="checkbox" checked={form.pii_strict} onChange={e=>setForm({...form,pii_strict:e.target.checked})}/> Require review after masking identifiers</label>
          <label>
            Automation Mode
            <select value={String(form.auto)} onChange={(e) => setForm({ ...form, auto: e.target.value === "true" })}>
              <option value="true">Full Auto-Pilot Mode</option>
              <option value="false">Co-Pilot Approval Mode</option>
            </select>
          </label>
          <label>
            RAG Retrieval Engine
            <select value={form.rag_mode} onChange={(e) => setForm({ ...form, rag_mode: e.target.value })}>
              <option value="hybrid_rerank">BM25 + FAISS with feature reranking</option>
              <option value="lexical">Legacy Lexical Baseline</option>
            </select>
          </label>
          <label>
            Minimum Confidence Threshold ({form.threshold}%)
            <input type="range" min={50} max={100} value={form.threshold} onChange={(e) => setForm({ ...form, threshold: +e.target.value })} />
          </label>
          <label>
            Standard SLA Target (Minutes)
            <input type="number" min={1} max={1440} value={form.minutes} onChange={(e) => setForm({ ...form, minutes: +e.target.value })} />
          </label>
          <label>
            Primary CRM Relay
            <select value={form.connector} onChange={(e) => setForm({ ...form, connector: e.target.value })}>
              {["Zendesk", "Freshdesk", "Salesforce"].map((x) => <option key={x}>{x}</option>)}
            </select>
          </label>
          <div className="flex gap-2 mt-3 flex-wrap">
            <button className="primary">Save Configuration</button>
            <input type="date" value={reportDate} onChange={(e) => setReportDate(e.target.value)} style={{ width: "auto" }} />
            <button type="button" onClick={downloadCsv}><Download /> Download IST EOD CSV</button>
          </div>
        </form>}

        <section className="card">
          <h2>Microsoft Entra ID (OIDC) & RFC 6238 TOTP MFA</h2>
          <div className="row line">
            <p>OIDC Provider</p>
            <b>{oidcInfo?.protocol || "Microsoft Entra ID"}</b>
          </div>
          <div className="row line">
            <p>Entra Client Configured</p>
            <span className={"pill " + (oidcInfo?.configured ? "Resolved" : "Approval")}>
              {oidcInfo?.configured ? "Client ID configured only" : "Demo OIDC Simulation"}
            </span>
          </div>
          <div className="row line">
            <p>Account MFA Status</p>
            <span className={"pill " + (work.mfa_enabled ? "Resolved" : "Neutral")}>
              {work.mfa_enabled ? "MFA Active" : "Disabled"}
            </span>
          </div>
          <div className="flex gap-2 mt-3 flex-wrap">
            {work.mfa_enabled ? <>
              <input aria-label="Current authenticator code" placeholder="Current authenticator code" value={mfaCode} onChange={e=>setMfaCode(e.target.value)} />
              <button type="button" disabled={mfaCode.length !== 6} onClick={async () => {
                await api("/auth/mfa/disable","POST",{code:mfaCode});
                setMfaCode(""); await refresh(); toast("MFA disabled");
              }}>Disable MFA</button>
            </> : <button type="button" onClick={setupMfa}><KeyRound /> Generate TOTP MFA Secret</button>}
          </div>
          {mfaInfo && (
            <div className="message mt-3">
              <p><b>Base32 Secret:</b> <code>{mfaInfo.secret}</code></p>
              <small className="block mt-1 break-all">{mfaInfo.otpauth_uri}</small>
              <div className="flex gap-2 mt-2">
                <input value={mfaCode} onChange={(e) => setMfaCode(e.target.value)} placeholder="Enter 6-digit TOTP" />
                <button type="button" className="primary" onClick={verifyMfa}>Verify & Enable</button>
              </div>
            </div>
          )}
        </section>
      </div>

      <div className="panels equal">
        <section className="card">
          <h2>Indian PII + Presidio-Compatible Masking Lab</h2>
          <textarea rows={3} value={piiInput} onChange={(e) => setPiiInput(e.target.value)} />
          <button type="button" className="primary" onClick={testPii}><Lock /> Run PII Recognizer</button>
          {piiResult && (
            <div className="answer mt-3">
              <b>Masked Output ({piiResult.count} entities detected via {piiResult.engine})</b>
              <p className="copy mt-1">{piiResult.redacted}</p>
            </div>
          )}
        </section>

        <section className="card">
          <div className="line mb-2">
            <h2>Prometheus Telemetry Endpoint</h2>
            <code>GET /api/metrics/prometheus</code>
          </div>
          <pre className="source">{promText || "Loading Prometheus metrics…"}</pre>
        </section>
      </div>

      <section className="card pad">
        <div className="line mb-2">
          <div>
            <h2>Append-Only HMAC-Chained Audit Trail</h2>
            <p className={auditData?.valid ? "good" : "danger"}>
              {auditData?.valid ? "Cryptographic Chain Verified" : "Integrity Warning"} · Latest 100 Tenant Events
            </p>
          </div>
          <div className="flex gap-2">
            <button onClick={loadSecurity}>Verify Chain</button>
            <button className="primary" onClick={exportArchive}><Download /> Export Immutable JSONL Checkpoint</button>
          </div>
        </div>
        {(auditData?.events || []).slice(0, 20).map((x) => (
          <details key={x.id}>
            <summary>#{x.id} · {x.actor} · {x.action} · {dateFmt(x.ts)}</summary>
            <pre className="source">{JSON.stringify(x, null, 2)}</pre>
          </details>
        ))}
      </section>
    </div>
  );
}
