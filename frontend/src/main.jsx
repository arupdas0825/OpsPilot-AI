import React, { useEffect, useRef, useState } from "react";
import { createRoot } from "react-dom/client";
import {
  Activity,
  Award,
  BookOpen,
  Bot,
  Calculator,
  ChevronRight,
  Cpu,
  FlaskConical,
  GraduationCap,
  Headphones,
  Inbox,
  Layers3,
  ListChecks,
  LogOut,
  Menu,
  Moon,
  PhoneCall,
  PlugZap,
  Plus,
  Send,
  ShieldAlert,
  ShieldCheck,
  Sun,
  TrendingUp,
  Users,
  X,
} from "lucide-react";
import {
  ExecutiveOverviewPage,
  IntegrationMarketplacePage,
  PredictiveAnalyticsPage,
  RoiCalculatorPage,
  SecurityCompliancePage,
  WorkforcePage,
} from "./pages/AnalyticsOpsSecurity";
import {
  EvaluationLabPage,
  QualityAssurancePage,
  TrainingSimulatorPage,
} from "./pages/QaTrainingEval";
import {
  KnowledgeIntelligencePage,
  TicketWorkspacePage,
  channels,
  stamp,
} from "./pages/TicketsAndKnowledge";
import { CommandCenterPage, VoiceStudioPage } from "./pages/VoiceAndAgents";
import "./styles.css";

const PAGES = [
  { id: 0, title: "Executive Overview", group: "Operations", icon: Layers3, desc: "Queue performance and case review · Kolkata time (IST)" },
  { id: 1, title: "Live AI Command Center", group: "Operations", icon: Cpu, desc: "10-agent orchestration graph and live execution traces." },
  { id: 2, title: "AI Voice Calling Studio", group: "Channels", icon: PhoneCall, desc: "Real-time Bengali/Hindi/English voice agent with order lookup & barge-in." },
  { id: 3, title: "Omnichannel Inbox", group: "Channels", icon: Inbox, desc: "Chat, Email, WhatsApp, Call, and Ticket conversations." },
  { id: 4, title: "Autonomous Ticket Queue", group: "Channels", icon: ListChecks, desc: "Autopilot queue, RAG citations, approvals, and reconciliation." },
  { id: 5, title: "Human Escalation Hub", group: "Channels", icon: ShieldAlert, desc: "Critical fraud, frustrated customers, and policy exception triage." },
  { id: 6, title: "Knowledge Intelligence", group: "Intelligence", icon: BookOpen, desc: "Hybrid BM25+FAISS RAG, PDF/OCR, conflicts, expiry & gap detection." },
  { id: 7, title: "Quality Assurance", group: "Intelligence", icon: Award, desc: "5-dimension automated QA scoring and supervisor calibration." },
  { id: 8, title: "AI Training Simulator", group: "Intelligence", icon: GraduationCap, desc: "9 roleplay customer personas with live patience & coaching scorecard." },
  { id: 9, title: "Predictive Analytics", group: "Intelligence", icon: TrendingUp, desc: "Scikit-learn volume forecast, SLA breach & repeat complaint ML." },
  { id: 10, title: "Workforce Management", group: "Enterprise", icon: Users, desc: "Shift tracking, multilingual skill matrix, and staffing estimates." },
  { id: 11, title: "AI Evaluation Lab", group: "Enterprise", icon: FlaskConical, desc: "1,000-interaction benchmark, A/B model comparison & failure analysis." },
  { id: 12, title: "Integration Marketplace", group: "Enterprise", icon: PlugZap, desc: "Zendesk, Freshdesk, Salesforce, Gmail, Outlook, WhatsApp, Teams & Slack." },
  { id: 13, title: "Cost & ROI Analytics", group: "Enterprise", icon: Calculator, desc: "Operational savings, API/infra TCO, and 12-month ROI modeling." },
  { id: 14, title: "Security & Compliance Center", group: "Enterprise", icon: ShieldCheck, desc: "Multi-tenancy, Entra OIDC, TOTP MFA, Indian PII, audit & Prometheus." },
];

function Brand() {
  return (
    <div className="brand">
      <i><Layers3 size={21} /></i>
      OpsPilot<span>AI 2.0</span>
    </div>
  );
}

function Login({ api, sign, demo }) {
  const [name, setName] = useState("manager");
  const [pw, setPw] = useState("");
  const [mfaCode, setMfaCode] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit(e, quick) {
    e.preventDefault();
    setBusy(true);
    try {
      sign(
        await api("/login", "POST", {
          username: quick || name,
          password: quick ? quick + "-local-5c!" : pw,
          mfa_code: mfaCode,
        })
      );
    } catch {
    } finally {
      setBusy(false);
    }
  }

  async function demoSso(roleUser) {
    setBusy(true);
    try {
      sign(await api("/auth/oidc/demo-login", "POST", { username: roleUser }));
    } catch {
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="login">
      <form className="card" onSubmit={(e) => submit(e)}>
        <Brand />
        <h1 className="mt-5">Enterprise CX Sign In</h1>
        <p>Automate routine conversations. Empower human expertise.</p>
        <label>
          Username
          <input value={name} autoComplete="username" onChange={(e) => setName(e.target.value)} />
        </label>
        <label>
          Password
          <input type="password" value={pw} autoComplete="current-password" required onChange={(e) => setPw(e.target.value)} />
        </label>
        <label>
          MFA TOTP Code (if enabled)
          <input value={mfaCode} onChange={(e) => setMfaCode(e.target.value)} placeholder="Optional 6-digit code" />
        </label>
        <button className="primary w-full mt-2" disabled={busy}>
          Sign in <ChevronRight />
        </button>

        {demo && (
          <>
            <hr className="my-4 border-[var(--border)]" />
            <small>LOCAL DEMO · SYNTHETIC WORKSPACE</small>
            <div className="flex gap-2 mt-2 flex-wrap">
              <button type="button" disabled={busy} onClick={(e) => submit(e, "manager")}>
                Manager demo
              </button>
              <button type="button" disabled={busy} onClick={(e) => submit(e, "executive")}>
                Executive demo
              </button>
              <button type="button" disabled={busy} onClick={(e) => submit(e, "supervisor")}>
                Supervisor demo
              </button>
              <button type="button" disabled={busy} onClick={() => demoSso("manager")}>
                Entra ID SSO (Demo)
              </button>
            </div>
          </>
        )}
      </form>
    </div>
  );
}

function Intake({ close, send }) {
  const [external] = useState(() => crypto.randomUUID());
  const [channel, setChannel] = useState("Chat");
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);

  return (
    <div className="shade">
      <form
        className="card modal"
        onSubmit={async (e) => {
          e.preventDefault();
          setBusy(true);
          try {
            await send({ text, channel, external });
            close();
          } catch {
          } finally {
            setBusy(false);
          }
        }}
      >
        <div className="line">
          <h2>New Customer Interaction</h2>
          <button type="button" className="icon" onClick={close}><X /></button>
        </div>
        <label>
          Channel
          <select value={channel} onChange={(e) => setChannel(e.target.value)}>
            {Object.keys(channels).map((x) => <option key={x}>{x}</option>)}
          </select>
        </label>
        <label>
          Message or Call Transcript
          <textarea rows={5} required value={text} maxLength={16000} onChange={(e) => setText(e.target.value)} />
        </label>
        <div className="flex gap-2 flex-wrap">
          {[
            "How do I track my order?",
            "পাসওয়ার্ড ভুলে গেছি",
            "Amar parcel ekhono aseni, ki korbo? Order 45678",
            "पासवर्ड भूल गया",
            "Fraud alert! Unauthorized debit on my card.",
          ].map((x) => (
            <button type="button" key={x} onClick={() => setText(x)}>
              {x.slice(0, 34)}
            </button>
          ))}
        </div>
        <button className="primary w-full mt-4" disabled={busy || !text.trim()}>
          {busy ? "Running Multi-Agent Graph…" : "Process Interaction"} <Send />
        </button>
      </form>
    </div>
  );
}

function App() {
  const [auth, setAuth] = useState(null);
  const [demo, setDemo] = useState(false);
  const [tenants, setTenants] = useState([]);
  const [tenantId, setTenantId] = useState(1);
  const [work, setWork] = useState(null);
  const [metrics, setMetrics] = useState(null);
  const [viewExec, setViewExec] = useState(false);
  const [page, setPage] = useState(0);
  const [chosen, setChosen] = useState(null);
  const [modal, setModal] = useState(false);
  const [msg, setMsg] = useState("");
  const [ts, setTs] = useState((Date.now() / 1000) | 0);
  const [menu, setMenu] = useState(false);
  const [dark, setDark] = useState(localStorage.theme === "dark");
  const [online, setOnline] = useState(false);

  const timer = useRef();
  const latest = useRef(0);
  const offset = useRef(0);

  function toast(text) {
    setMsg(text);
    clearTimeout(timer.current);
    timer.current = setTimeout(() => setMsg(""), 3600);
  }

  const manage = auth?.role === "manager" && !viewExec;

  const [start, setStart] = useState(0);
  const reviewOnly = page === 5;
  const scope = JSON.stringify([auth?.token, tenantId, viewExec, start, reviewOnly]);
  const activeScope = useRef(scope);
  activeScope.current = scope;

  function clearWorkspace() {
    setStart(0);
    latest.current++;
    setWork(null);
    setChosen(null);
    setMetrics(null);
    setModal(false);
    setMsg("");
    setMenu(false);
  }

  function reset() {
    clearWorkspace();
    setTenants([]);
    setTenantId(1);
    setAuth(null);
    setPage(0);
    setViewExec(false);
  }

  async function api(path, method = "GET", body, blob = false) {
    try {
      if (body && ["/tickets", "/rag/query", "/voice/sessions"].includes(path)) {
        body = { ...body, tenant_id: tenantId };
      }
      const form = body instanceof FormData;
      const sep = path.includes("?") ? "&" : "?";
      const url = path.startsWith("/login") || path.startsWith("/health") || path.startsWith("/auth/oidc") || path.startsWith("/tenants") || path.startsWith("/roi")
        ? "/api" + path
        : `/api${path}${sep}tenant_id=${tenantId}`;
      const res = await fetch(url, {
        method,
        headers: {
          ...(auth ? { Authorization: "Bearer " + auth.token } : {}),
          ...(body && !form ? { "Content-Type": "application/json" } : {}),
        },
        body: method === "GET" ? undefined : form ? body : JSON.stringify(body),
      });
      if (!res.ok) {
        if (res.status === 401 && auth && scope === activeScope.current) reset();
        let detail = "Request failed";
        try {
          detail = (await res.json()).detail || detail;
        } catch {}
        throw Error(detail);
      }
      return blob === "text" ? await res.text() : blob ? await res.blob() : await res.json();
    } catch (e) {
      toast(e.message);
      throw e;
    }
  }

  async function refresh() {
    if (scope !== activeScope.current) return;
    const id = ++latest.current;
    try {
      const [w, m, tList] = await Promise.all([
        api("/workspace?executive=" + viewExec + "&offset=" + start + "&review_only=" + reviewOnly),
        manage ? api("/metrics") : null,
        api("/tenants"),
      ]);
      if (id !== latest.current || scope !== activeScope.current) return;
      offset.current = w.now - Math.floor(Date.now() / 1000);
      setTs(w.now);
      setOnline(true);
      if (start && start >= w.count) { setStart(0); return; }
      setWork(w);
      setMetrics(m);
      setTenants(tList || []);
    } catch {
      if (id === latest.current && scope === activeScope.current) setOnline(false);
    }
  }

  useEffect(() => {
    api("/health").then((x) => setDemo(x.demo)).catch(() => {});
    const i = setInterval(() => setTs(Math.floor(Date.now() / 1000) + offset.current), 1000);
    return () => clearInterval(i);
  }, []);

  useEffect(() => {
    if (!auth) return;
    setTenantId(auth.tenant_id || 1);
  }, [auth]);

  useEffect(() => {
    if (!auth) return;
    refresh();
    const i = setInterval(refresh, 6000);
    return () => clearInterval(i);
  }, [auth, viewExec, tenantId, start, reviewOnly]);

  useEffect(() => {
    document.documentElement.classList.toggle("dark", dark);
    localStorage.theme = dark ? "dark" : "light";
  }, [dark]);

  async function act(t, data) {
    const x = await api(`/tickets/${t.id}/action`, "POST", data);
    toast("Case " + x.status.toLowerCase());
    await refresh();
  }

  const notice = msg && <div role="status" className="toast">{msg}</div>;

  if (!auth) return (<><Login api={api} sign={setAuth} demo={demo} />{notice}</>);
  if (!work) return (<div className="p-10"><p>Loading workspace…</p><button onClick={refresh}>Retry</button> <button onClick={reset}>Back to login</button>{notice}</div>);

  const cfg = work.settings;
  const reviewCount = work.review_count;
  const allowedPages = PAGES.filter((p) => {
    if (manage) return true;
    if (auth.role === "supervisor") return [2, 3, 4, 5, 7, 8, 10, 13].includes(p.id);
    if (auth.role === "auditor") return [14].includes(p.id);
    return [2, 3, 4, 5, 8, 13].includes(p.id);
  });

  const activePageMeta = allowedPages.find((p) => p.id === page) || allowedPages.find((p) => p.id === 4) || allowedPages[0];
  const groups = ["Operations", "Channels", "Intelligence", "Enterprise"];

  function renderPage() {
    switch (activePageMeta.id) {
      case 0:
        return (
          <ExecutiveOverviewPage
            work={work}
            metrics={metrics}
            ts={ts}
            onNavigate={setPage}
            openTicket={(id) => { setChosen(id); setPage(5); }}
          />
        );
      case 1:
        return <CommandCenterPage demo={cfg.demo} api={api} toast={toast} onNavigate={setPage} />;
      case 2:
        return <VoiceStudioPage tenantId={tenantId} enabled={cfg.voice_enabled} api={api} auth={auth} toast={toast} />;
      case 3:
        return <TicketWorkspacePage readOnly={auth.role === "supervisor"} work={work} ts={ts} chosen={chosen} choose={setChosen} act={act} mode="inbox" />;
      case 4:
        return <TicketWorkspacePage readOnly={auth.role === "supervisor"} work={work} ts={ts} chosen={chosen} choose={setChosen} act={act} mode="queue" />;
      case 5:
        return <TicketWorkspacePage readOnly={auth.role === "supervisor"} work={work} ts={ts} chosen={chosen} choose={setChosen} act={act} mode="escalations" />;
      case 6:
        return <KnowledgeIntelligencePage api={api} toast={toast} />;
      case 7:
        return <QualityAssurancePage api={api} toast={toast} />;
      case 8:
        return <TrainingSimulatorPage canReview={manage || auth.role === "supervisor"} api={api} toast={toast} />;
      case 9:
        return <PredictiveAnalyticsPage api={api} />;
      case 10:
        return <WorkforcePage api={api} ts={ts} />;
      case 11:
        return <EvaluationLabPage api={api} toast={toast} />;
      case 12:
        return <IntegrationMarketplacePage api={api} toast={toast} />;
      case 13:
        return <RoiCalculatorPage api={api} />;
      default:
        return <SecurityCompliancePage manage={manage} api={api} work={work} toast={toast} refresh={refresh} metrics={metrics} ts={ts} />;
    }
  }

  return (
    <div className="shell">
      {menu && <div className="veil" onClick={() => setMenu(false)} />}
      <aside className={menu ? "visible" : ""}>
        <Brand />
        <div className="site">
          <b>{tenants.find((t) => t.id === tenantId)?.name || "Startek Kolkata · Sector V"}</b>
          <p>{cfg.demo ? "Synthetic demo workspace" : "Operations workspace"}</p>
        </div>
        {groups.map((grp) => {
          const items = allowedPages.filter((p) => p.group === grp);
          if (!items.length) return null;
          return (
            <div key={grp}>
              <div className="nav-group">{grp}</div>
              {items.map((p) => {
                const Icon = p.icon;
                return (
                  <button
                    key={p.id}
                    aria-current={activePageMeta.id === p.id ? "page" : undefined}
                    className={"nav " + (activePageMeta.id === p.id ? "here" : "")}
                    onClick={() => {
                      setStart(0);
                      setPage(p.id);
                      setMenu(false);
                    }}
                  >
                    <Icon />
                    <span className="truncate">{p.title}</span>
                    {[4, 5].includes(p.id) && <em>{reviewCount}</em>}
                  </button>
                );
              })}
            </div>
          );
        })}

        <div className="mt-auto">
          {auth.role !== "auditor" && <div className="shift">
            <b>
              <Headphones />
              {work.shift ? "On shift · " + stamp(work.shift) : "Off shift"}
            </b>
            <button onClick={() => api("/shift", "POST").then(refresh).catch(() => {})}>
              {work.shift ? "End" : "Start"} shift
            </button>
          </div>}
          <div className="line">
            <span className="flex items-center gap-2">
              <span className="avatar">{auth.name[0].toUpperCase()}</span>
              <div>
                <b className="capitalize">{auth.name}</b>
                <p>{auth.role}</p>
              </div>
            </span>
            <button className="icon" title="Sign out" onClick={() => api("/logout", "POST").finally(reset)}>
              <LogOut />
            </button>
          </div>
        </div>
      </aside>

      <main>
        <header>
          <button aria-label="Open navigation" className="icon burger" onClick={() => setMenu(true)}><Menu /></button>
          <span className={"live " + (!online ? "offline" : "")}>
            <i />
            {!online ? "OFFLINE" : cfg.auto ? "AUTOPILOT ACTIVE" : "CO-PILOT APPROVAL"}
          </span>
          {cfg.demo && <span className="mock"><FlaskConical /> Demo Mode</span>}
          {manage && metrics && (
            <span className="saved">
              <Activity />
              Auto resolution <b>{metrics.auto ? metrics.auto_aht + "s" : "—"}</b>
            </span>
          )}
          <div className="ml-auto flex items-center gap-2">
            {tenants.length > 1 && (
              <select aria-label="Tenant switcher" value={tenantId} onChange={(e) => { clearWorkspace(); setTenantId(+e.target.value); }}>
                {tenants.map((t) => <option key={t.id} value={t.id}>{t.name}</option>)}
              </select>
            )}
            <button title="Toggle theme" className="icon" onClick={() => setDark(!dark)}>
              {dark ? <Sun /> : <Moon />}
            </button>
            {auth.role === "manager" && (
              <select
                aria-label="Role view"
                value={viewExec ? "exec" : "manager"}
                onChange={(e) => {
                  const isExec = e.target.value === "exec";
                  clearWorkspace();
                  setViewExec(isExec);
                  setPage(isExec ? 4 : 0);
                }}
              >
                <option value="manager">Manager View (15 Pages)</option>
                <option value="exec">Executive View</option>
              </select>
            )}
          </div>
        </header>

        <div className="content">
          <div className="line title">
            <div>
              <h1>{activePageMeta.title}</h1>
              <p>{activePageMeta.desc}</p>
            </div>
            {manage && cfg.demo && (
              <button className="primary" onClick={() => setModal(true)}>
                <Plus /> New Interaction
              </button>
            )}
          </div>
          {[3,4,5].includes(activePageMeta.id) && work.count > work.limit && (
            <div className="line mb-3">
              <button disabled={!start} onClick={() => setStart(Math.max(0,start-work.limit))}>Previous</button>
              <span>{work.offset+1}–{Math.min(work.count,work.offset+work.limit)} of {work.count} · Filters apply to this page</span>
              <button disabled={start+work.limit >= work.count} onClick={() => setStart(start+work.limit)}>Next</button>
            </div>
          )}
          <React.Fragment key={activePageMeta.id}>{renderPage()}</React.Fragment>
        </div>
      </main>

      {modal && (
        <Intake
          close={() => setModal(false)}
          send={async (body) => {
            const t = await api("/tickets", "POST", body);
            if (scope !== activeScope.current) return;
            setStart(0);
            setPage(4);
            setChosen(t.id);
            toast("Interaction " + t.status.toLowerCase());
            await refresh();
          }}
        />
      )}
      {notice}
    </div>
  );
}

createRoot(document.getElementById("root")).render(<App />);
