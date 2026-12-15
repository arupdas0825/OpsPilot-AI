import React, { useEffect, useRef, useState } from "react";
import { createRoot } from "react-dom/client";
import {
  Activity,
  Award,
  BookOpen,
  Bot,
  Calculator,
  Search,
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
import Access from "./Access";
import Landing, { Brand, Modal } from "./Landing";

const PAGES = [
  {
    id: 0,
    title: "Overview",
    alias: "dashboard",
    group: "Operations",
    icon: Layers3,
    desc: "Queue performance and case review · Kolkata time (IST)",
  },
  {
    id: 1,
    title: "Agent activity",
    alias: "command center orchestration",
    group: "Operations",
    icon: Cpu,
    desc: "10-agent orchestration graph and live execution traces.",
  },
  {
    id: 2,
    title: "Voice studio",
    alias: "call microphone",
    group: "Support",
    icon: PhoneCall,
    desc: "Real-time Bengali/Hindi/English voice agent with order lookup & barge-in.",
  },
  {
    id: 3,
    title: "Inbox",
    alias: "omnichannel email",
    group: "Support",
    icon: Inbox,
    desc: "Chat, Email, WhatsApp, Call, and Ticket conversations.",
  },
  {
    id: 4,
    title: "Ticket queue",
    alias: "pending ticket search",
    group: "Support",
    icon: ListChecks,
    desc: "Autopilot queue, RAG citations, approvals, and reconciliation.",
  },
  {
    id: 5,
    title: "Review queue",
    alias: "escalations approval",
    group: "Support",
    icon: ShieldAlert,
    desc: "Critical fraud, frustrated customers, and policy exception triage.",
  },
  {
    id: 6,
    title: "SOP library",
    alias: "knowledge policies gaps documents",
    group: "Support",
    icon: BookOpen,
    desc: "Hybrid BM25+FAISS RAG, PDF/OCR, conflicts, expiry & gap detection.",
  },
  {
    id: 7,
    title: "Quality reviews",
    alias: "QA supervisor",
    group: "Team & insights",
    icon: Award,
    desc: "5-dimension automated QA scoring and supervisor calibration.",
  },
  {
    id: 8,
    title: "Training",
    alias: "coach practice simulator",
    group: "Team & insights",
    icon: GraduationCap,
    desc: "9 roleplay customer personas with live patience & coaching scorecard.",
  },
  {
    id: 9,
    title: "Forecasts",
    alias: "predictive analytics",
    group: "Team & insights",
    icon: TrendingUp,
    desc: "Scikit-learn volume forecast, SLA breach & repeat complaint ML.",
  },
  {
    id: 10,
    title: "Team & shifts",
    alias: "workforce attendance",
    group: "Team & insights",
    icon: Users,
    desc: "Shift tracking, multilingual skill matrix, and staffing estimates.",
  },
  {
    id: 11,
    title: "Evaluation lab",
    alias: "benchmark testing",
    group: "Team & insights",
    icon: FlaskConical,
    desc: "1,000-interaction benchmark, A/B model comparison & failure analysis.",
  },
  {
    id: 12,
    title: "Integrations",
    alias: "connectors CRM marketplace",
    group: "Administration",
    icon: PlugZap,
    desc: "Zendesk, Freshdesk, Salesforce, Gmail, Outlook, WhatsApp, Teams & Slack.",
  },
  {
    id: 13,
    title: "ROI calculator",
    alias: "savings cost",
    group: "Administration",
    icon: Calculator,
    desc: "Operational savings, API/infra TCO, and 12-month ROI modeling.",
  },
  {
    id: 14,
    title: "Security & settings",
    alias: "reports download csv audit passwords MFA compliance automation",
    group: "Administration",
    icon: ShieldCheck,
    desc: "Multi-tenancy, Entra OIDC, TOTP MFA, Indian PII, audit & Prometheus.",
  },
];

function PageFinder({ pages, close, navigate }) {
  const [query, setQuery] = useState("");
  const [selected, setSelected] = useState(0);
  const items = pages.filter((p) =>
    [p.title, p.desc, p.group, p.alias]
      .join(" ")
      .toLowerCase()
      .includes(query.trim().toLowerCase()),
  );
  return (
    <Modal label="Find a tool" close={close}>
      <h2>Find a tool</h2>
      <input
        className="w-full"
        autoFocus
        aria-label="Search tools"
        placeholder="Search tickets, reports, SOPs…"
        value={query}
        onChange={(e) => {
          setQuery(e.target.value);
          setSelected(0);
        }}
        onKeyDown={(e) => {
          if (!items.length) return;
          if (e.key === "Enter") navigate(items[selected].id);
          if (["ArrowUp", "ArrowDown"].includes(e.key)) {
            e.preventDefault();
            const next =
              (selected + (e.key === "ArrowDown" ? 1 : -1) + items.length) %
              items.length;
            setSelected(next);
            document
              .getElementById("tool-" + items[next].id)
              ?.scrollIntoView({ block: "nearest" });
          }
        }}
      />
      <div className="op-results">
        {items.map(({ title, id, icon: Icon, group }, i) => (
          <button
            key={id}
            id={"tool-" + id}
            className={"op-role " + (selected === i ? "active" : "")}
            onClick={() => navigate(id)}
          >
            <Icon />
            <span>
              {title}
              <small>{group}</small>
            </span>
          </button>
        ))}
        {!items.length && (
          <p className="mt-3">No tools found. Try a shorter search.</p>
        )}
      </div>
    </Modal>
  );
}

function Intake({ close, send }) {
  const [external] = useState(() =>
    Array.from(crypto.getRandomValues(new Uint8Array(16)), (b) =>
      b.toString(16).padStart(2, "0"),
    ).join(""),
  );
  const [channel, setChannel] = useState("Chat");
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);

  return (
    <Modal
      label="New customer interaction"
      close={() => {
        if (!busy) close();
      }}
    >
      <form
        className="op-intake"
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
        </div>
        <label>
          Channel
          <select value={channel} onChange={(e) => setChannel(e.target.value)}>
            {Object.keys(channels).map((x) => (
              <option key={x}>{x}</option>
            ))}
          </select>
        </label>
        <label>
          Message or Call Transcript
          <textarea
            rows={5}
            minLength={2}
            required
            value={text}
            maxLength={16000}
            onChange={(e) => setText(e.target.value)}
          />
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
        <button
          className="primary w-full mt-4"
          disabled={busy || text.trim().length < 2}
        >
          {busy ? "Running Multi-Agent Graph…" : "Process Interaction"} <Send />
        </button>
      </form>
    </Modal>
  );
}

function App() {
  const [auth, setAuth] = useState(null);
  const [status, setStatus] = useState("checking");
  const [finder, setFinder] = useState(false);
  const [compact, setCompact] = useState(
    () => matchMedia("(max-width:1100px)").matches,
  );
  const [loadFailed, setLoadFailed] = useState(false);
  const menuButton = useRef(null);

  async function checkServer() {
    setStatus("checking");
    try {
      const r = await fetch("/api/health", {
        signal: AbortSignal.timeout(6000),
        cache: "no-store",
      });
      const result = await r.json();
      if (!r.ok || !result.ok || typeof result.demo !== "boolean")
        throw Error();
      setStatus(result.demo ? "demo" : "live");
    } catch {
      setStatus("offline");
    }
  }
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
  const scope = JSON.stringify([
    auth?.token,
    tenantId,
    viewExec,
    start,
    reviewOnly,
  ]);
  const activeScope = useRef(scope);
  activeScope.current = scope;

  function clearWorkspace() {
    setStart(0);
    latest.current++;
    setWork(null);
    setFinder(false);
    setLoadFailed(false);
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
    checkServer();
    setPage(0);
    setViewExec(false);
  }

  async function api(path, method = "GET", body, blob = false) {
    try {
      if (
        body &&
        ["/tickets", "/rag/query", "/voice/sessions"].includes(path)
      ) {
        body = { ...body, tenant_id: tenantId };
      }
      const form = body instanceof FormData;
      const sep = path.includes("?") ? "&" : "?";
      const url =
        path.startsWith("/login") ||
        path.startsWith("/health") ||
        path.startsWith("/auth/oidc") ||
        path.startsWith("/tenants") ||
        path.startsWith("/roi")
          ? "/api" + path
          : `/api${path}${sep}tenant_id=${tenantId}`;
      const res = await fetch(url, {
        signal: AbortSignal.timeout(method === "GET" ? 30000 : 120000),
        method,
        headers: {
          ...(auth ? { Authorization: "Bearer " + auth.token } : {}),
          ...(body && !form ? { "Content-Type": "application/json" } : {}),
        },
        body: method === "GET" ? undefined : form ? body : JSON.stringify(body),
      });
      if (!res.ok) {
        if (res.status === 401 && auth && scope === activeScope.current)
          reset();
        let detail = "Request failed";
        try {
          detail = (await res.json()).detail || detail;
        } catch {}
        throw Error(detail);
      }
      return blob === "text"
        ? await res.text()
        : blob
          ? await res.blob()
          : await res.json();
    } catch (e) {
      const message =
        e.name === "TimeoutError"
          ? "Request timed out. Refresh to confirm the result."
          : e.message;
      if (auth && activeScope.current === scope) toast(message);
      throw new Error(message);
    }
  }

  async function refresh() {
    if (scope !== activeScope.current) return;
    const id = ++latest.current;
    try {
      const [w, m, tList] = await Promise.all([
        api(
          "/workspace?executive=" +
            viewExec +
            "&offset=" +
            start +
            "&review_only=" +
            reviewOnly,
        ),
        manage ? api("/metrics") : null,
        api("/tenants"),
      ]);
      if (id !== latest.current || scope !== activeScope.current) return;
      offset.current = w.now - Math.floor(Date.now() / 1000);
      setTs(w.now);
      setOnline(true);
      setLoadFailed(false);
      if (start && start >= w.count) {
        setStart(0);
        return;
      }
      setWork(w);
      setMetrics(m);
      setTenants(tList || []);
    } catch {
      if (id === latest.current && scope === activeScope.current) {
        setOnline(false);
        setLoadFailed(true);
      }
    }
  }

  useEffect(() => {
    checkServer();
    const i = setInterval(
      () => setTs(Math.floor(Date.now() / 1000) + offset.current),
      1000,
    );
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

  function navigate(id) {
    setStart(0);
    setPage(id);
    setMenu(false);
    setFinder(false);
  }
  useEffect(() => {
    const media = matchMedia("(max-width:1100px)");
    const resize = () => {
      setCompact(media.matches);
      setMenu(false);
    };
    media.addEventListener("change", resize);
    return () => media.removeEventListener("change", resize);
  }, []);
  useEffect(() => {
    const keys = (e) => {
      if (e.key === "Escape" && menu) {
        setMenu(false);
        requestAnimationFrame(() => menuButton.current?.focus());
      }
      if (
        work &&
        (e.ctrlKey || e.metaKey) &&
        e.key.toLowerCase() === "k" &&
        !modal
      ) {
        e.preventDefault();
        setMenu(false);
        setFinder(true);
      }
    };
    window.addEventListener("keydown", keys);
    return () => window.removeEventListener("keydown", keys);
  }, [work, menu, modal]);
  useEffect(() => {
    if (menu) document.querySelector("aside .close-nav")?.focus();
  }, [menu]);
  useEffect(() => {
    if (auth) window.scrollTo({ top: 0, behavior: "instant" });
  }, [auth, page]);

  async function act(t, data) {
    const x = await api(`/tickets/${t.id}/action`, "POST", data);
    toast("Case " + x.status.toLowerCase());
    await refresh();
  }

  const notice = msg && (
    <div role="status" className="toast">
      {msg}
    </div>
  );

  if (!auth)
    return (
      <>
        <Landing
          Access={Access}
          api={api}
          sign={setAuth}
          status={status}
          retry={checkServer}
          dark={dark}
          toggle={() => setDark(!dark)}
        />
        {notice}
      </>
    );
  if (!work)
    return (
      <div className="op-loading">
        <Brand />
        {loadFailed ? (
          <>
            <p role="alert">
              Workspace unavailable. Check the server connection.
            </p>
            <button onClick={refresh}>Retry</button>{" "}
            <button onClick={reset}>Back to login</button>
          </>
        ) : (
          <p role="status">Loading your workspace…</p>
        )}
        {notice}
      </div>
    );

  const cfg = work.settings;
  const reviewCount = work.review_count;
  const allowedPages = PAGES.filter((p) => {
    if (manage) return true;
    if (auth.role === "supervisor")
      return [2, 3, 4, 5, 7, 8, 10, 13].includes(p.id);
    if (auth.role === "auditor") return [14].includes(p.id);
    return [2, 3, 4, 5, 8, 13].includes(p.id);
  });

  const activePageMeta =
    allowedPages.find((p) => p.id === page) ||
    allowedPages.find((p) => p.id === 4) ||
    allowedPages[0];
  const groups = ["Operations", "Support", "Team & insights", "Administration"];

  function renderPage() {
    switch (activePageMeta.id) {
      case 0:
        return (
          <ExecutiveOverviewPage
            work={work}
            metrics={metrics}
            ts={ts}
            onNavigate={setPage}
            openTicket={(id) => {
              setChosen(id);
              setPage(5);
            }}
          />
        );
      case 1:
        return (
          <CommandCenterPage
            demo={cfg.demo}
            api={api}
            toast={toast}
            onNavigate={setPage}
          />
        );
      case 2:
        return (
          <VoiceStudioPage
            tenantId={tenantId}
            enabled={cfg.voice_enabled}
            api={api}
            auth={auth}
            toast={toast}
          />
        );
      case 3:
        return (
          <TicketWorkspacePage
            readOnly={auth.role === "supervisor"}
            work={work}
            ts={ts}
            chosen={chosen}
            choose={setChosen}
            act={act}
            mode="inbox"
          />
        );
      case 4:
        return (
          <TicketWorkspacePage
            readOnly={auth.role === "supervisor"}
            work={work}
            ts={ts}
            chosen={chosen}
            choose={setChosen}
            act={act}
            mode="queue"
          />
        );
      case 5:
        return (
          <TicketWorkspacePage
            readOnly={auth.role === "supervisor"}
            work={work}
            ts={ts}
            chosen={chosen}
            choose={setChosen}
            act={act}
            mode="escalations"
          />
        );
      case 6:
        return <KnowledgeIntelligencePage api={api} toast={toast} />;
      case 7:
        return <QualityAssurancePage api={api} toast={toast} />;
      case 8:
        return (
          <TrainingSimulatorPage
            canReview={manage || auth.role === "supervisor"}
            api={api}
            toast={toast}
          />
        );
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
        return (
          <SecurityCompliancePage
            manage={manage}
            api={api}
            work={work}
            toast={toast}
            refresh={refresh}
            metrics={metrics}
            ts={ts}
          />
        );
    }
  }

  return (
    <div className="shell">
      {menu && <div className="veil" onClick={() => setMenu(false)} />}
      <aside
        aria-label="Workspace navigation"
        inert={compact && !menu}
        className={menu ? "visible" : ""}
      >
        <div className="line">
          <Brand />
          {compact && (
            <button
              aria-label="Close navigation"
              className="icon close-nav"
              onClick={() => setMenu(false)}
            >
              <X />
            </button>
          )}
        </div>
        <button
          className="op-find"
          onClick={() => {
            setMenu(false);
            setFinder(true);
          }}
        >
          <Search /> Find a tool <kbd>Ctrl K</kbd>
        </button>
        <div className="site">
          <b>
            {tenants.find((t) => t.id === tenantId)?.name ||
              "Startek Kolkata · Sector V"}
          </b>
          <p>
            {cfg.demo ? "Synthetic demo workspace" : "Operations workspace"}
          </p>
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
                    aria-current={
                      activePageMeta.id === p.id ? "page" : undefined
                    }
                    className={
                      "nav " + (activePageMeta.id === p.id ? "here" : "")
                    }
                    onClick={() => {
                      navigate(p.id);
                    }}
                  >
                    <Icon />
                    <span className="truncate">{p.title}</span>
                    {p.id === 5 && reviewCount > 0 && <em>{reviewCount}</em>}
                  </button>
                );
              })}
            </div>
          );
        })}

        <div className="mt-auto">
          {auth.role !== "auditor" && (
            <div className="shift">
              <b>
                <Headphones />
                {work.shift ? "On shift · " + stamp(work.shift) : "Off shift"}
              </b>
              <button
                onClick={() =>
                  api("/shift", "POST")
                    .then(refresh)
                    .catch(() => {})
                }
              >
                {work.shift ? "End" : "Start"} shift
              </button>
            </div>
          )}
          <div className="line">
            <span className="flex items-center gap-2">
              <span className="avatar">{auth.name[0].toUpperCase()}</span>
              <div>
                <b className="capitalize">{auth.name}</b>
                <p>{auth.role}</p>
              </div>
            </span>
            <button
              className="icon"
              title="Sign out"
              onClick={() => api("/logout", "POST").finally(reset)}
            >
              <LogOut />
            </button>
          </div>
        </div>
      </aside>

      <main inert={compact && menu}>
        <header>
          <button
            ref={menuButton}
            aria-label="Open navigation"
            className="icon burger"
            onClick={() => setMenu(true)}
          >
            <Menu />
          </button>
          <span className={"live " + (!online ? "offline" : "")}>
            <i />
            {!online
              ? "OFFLINE"
              : cfg.auto
                ? "AUTOPILOT ACTIVE"
                : "CO-PILOT APPROVAL"}
          </span>
          {cfg.demo && (
            <span className="mock">
              <FlaskConical /> Demo Mode
            </span>
          )}
          {manage && metrics && (
            <span className="saved">
              <Activity />
              Auto resolution{" "}
              <b>{metrics.auto ? metrics.auto_aht + "s" : "—"}</b>
            </span>
          )}
          <div className="ml-auto flex items-center gap-2">
            {tenants.length > 1 && (
              <select
                aria-label="Tenant switcher"
                value={tenantId}
                onChange={(e) => {
                  clearWorkspace();
                  setTenantId(+e.target.value);
                }}
              >
                {tenants.map((t) => (
                  <option key={t.id} value={t.id}>
                    {t.name}
                  </option>
                ))}
              </select>
            )}
            <button
              title="Toggle theme"
              className="icon"
              onClick={() => setDark(!dark)}
            >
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
                <option value="manager">Manager view</option>
                <option value="exec">Executive view</option>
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
          {[3, 4, 5].includes(activePageMeta.id) && work.count > work.limit && (
            <div className="line mb-3">
              <button
                disabled={!start}
                onClick={() => setStart(Math.max(0, start - work.limit))}
              >
                Previous
              </button>
              <span>
                {work.offset + 1}–
                {Math.min(work.count, work.offset + work.limit)} of {work.count}{" "}
                · Filters apply to this page
              </span>
              <button
                disabled={start + work.limit >= work.count}
                onClick={() => setStart(start + work.limit)}
              >
                Next
              </button>
            </div>
          )}
          <React.Fragment key={activePageMeta.id}>
            {renderPage()}
          </React.Fragment>
        </div>
      </main>

      {finder && (
        <PageFinder
          pages={allowedPages}
          navigate={navigate}
          close={() => setFinder(false)}
        />
      )}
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
