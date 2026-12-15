import React, { useEffect, useRef, useState } from "react";
import {
  BookOpen,
  Check,
  CircleAlert,
  CircleCheck,
  FlaskConical,
  Github,
  Headphones,
  Inbox,
  LockKeyhole,
  Moon,
  Play,
  Sparkles,
  Sun,
  X,
  ChartNoAxesCombined,
  MessagesSquare,
  FileText,
  Maximize2,
} from "lucide-react";
import rules from "../../data/sample_sops.json";
import "./landing.css";

const repo = "https://github.com/arupdas0825/OpsPilot-AI";
const examples = [
  ["English", "How do I track my order?", "en"],
  ["বাংলা", "পাসওয়ার্ড ভুলে গেছি", "bn"],
  ["हिन्दी", "आपका कार्यालय कब खुलता है", "hi"],
  ["Escalation", "Where is my order? My card was stolen.", "en"],
];
const tours = [
  [
    Inbox,
    "Ticket review",
    "Start with the cases closest to their deadline.",
    "Check the customer’s message alongside the suggested answer, policy citation and remaining time. Approve the draft or record an override.",
    "queue",
  ],
  [
    Headphones,
    "Voice studio",
    "Check the transcript before closing a call.",
    "Use typed turns or browser speech. Look up a fictional order, interrupt playback or request a handoff. The executive receives a summary and the conversation.",
    "voice",
  ],
  [
    BookOpen,
    "Knowledge",
    "See which policy supports the answer.",
    "Review text extracted from a PDF, publish approved answers and test how the search handles English, Bengali and Hindi questions.",
    "knowledge",
  ],
  [
    ChartNoAxesCombined,
    "Operations",
    "See what needs attention across the team.",
    "Compare incoming volume with resolved tickets and open the next case for review. Managers can also export daily reports in Kolkata time.",
    "overview",
  ],
];

export function Brand() {
  return (
    <div className="op-logo">
      <img alt="" src="/favicon.svg" width="36" height="36" />
      OpsPilot <span>AI</span>
    </div>
  );
}

export function Modal({ label, close, children, wide = false }) {
  const ref = useRef(null);
  useEffect(() => {
    const node = ref.current;
    node.showModal();
    node.querySelector(".op-results")?.previousElementSibling?.focus();
    return () => node.close();
  }, []);
  return (
    <dialog
      className={"op-dialog" + (wide ? " wide" : "")}
      ref={ref}
      aria-label={label}
      onCancel={(e) => {
        e.preventDefault();
        close();
      }}
      onClick={(e) => {
        if (e.target === ref.current) close();
      }}
    >
      <div className="op-dialog-body">
        <button
          className="icon op-close"
          type="button"
          aria-label="Close dialog"
          onClick={close}
        >
          <X />
        </button>
        {children}
      </div>
    </dialog>
  );
}

function normalize(text) {
  return text
    .normalize("NFC")
    .toLowerCase()
    .replace(/[^\p{L}\p{M}\p{N}]+/gu, " ")
    .trim();
}

function PolicyDemo() {
  const [index, select] = useState(0);
  const [draft, setDraft] = useState("");
  const [question, setQuestion] = useState(examples[0][1]);
  const matches = rules.filter((rule) =>
    rule.questions.some((q) => normalize(q) === normalize(question)),
  );
  const match = matches.length === 1 ? matches[0] : null;
  const lang = examples[index]?.[2];
  return (
    <div className="op-lab" id="demo">
      <div className="op-lab-heading">
        <MessagesSquare /> Ticket simulator <span>Sample policies</span>
      </div>
      <div className="op-lab-body">
        <div className="op-examples" role="group" aria-label="Example tickets">
          {examples.map(([name, message, code], i) => (
            <button
              key={name}
              lang={code}
              aria-pressed={index === i}
              onClick={() => {
                select(i);
                setQuestion(message);
                setDraft("");
              }}
            >
              {name}
            </button>
          ))}
        </div>
        <div aria-live="polite" aria-atomic="true" className="op-conversation">
          <div className="op-customer" lang={lang} dir="auto">
            {question}
          </div>
          <div className="op-agent">
            <i>
              <Sparkles />
            </i>
            <b>OpsPilot AI</b>
          </div>
          <p lang={match?.language}>
            {match
              ? match.answer
              : "I’ll pass this to a support executive for review. There’s no approved answer for the full request."}
          </p>
          <div className={"op-route" + (match ? "" : " op-review")}>
            {match ? (
              <>
                <CircleCheck /> Approved reply <span>{match.intent}</span>
              </>
            ) : (
              <>
                <CircleAlert /> Human review <span>Reply held</span>
              </>
            )}
          </div>
        </div>
        <form
          onSubmit={(e) => {
            e.preventDefault();
            if (draft.trim()) {
              setQuestion(draft.trim());
              select(-1);
              setDraft("");
            }
          }}
        >
          <input
            aria-label="Try a sample question"
            autoComplete="off"
            value={draft}
            onChange={(e) => setDraft(e.target.value)}
            maxLength={300}
            placeholder="Type a fictional question…"
          />
          <button disabled={!draft.trim()} className="primary">
            Check
          </button>
        </form>
        <small>Exact FAQ matches only. Nothing is stored or sent.</small>
      </div>
    </div>
  );
}

function ProductTour() {
  const [tab, setTab] = useState(0);
  const [zoom, setZoom] = useState(false);
  const [, name, title, body, asset] = tours[tab];
  const shot = (
    <img
      src={"/tour/" + asset + ".webp"}
      alt={name + " workspace with fictional data"}
      width="1440"
      height="920"
    />
  );
  return (
    <section id="tour" className="op-wrap op-tour">
      <div className="op-kicker">Product tour</div>
      <h2>Inside the workspace</h2>
      <div className="op-tour-grid">
        <div>
          <div
            className="op-tour-buttons"
            role="group"
            aria-label="Choose a workflow"
          >
            {tours.map(([Icon, label], i) => (
              <button
                key={label}
                aria-pressed={i === tab}
                onClick={() => setTab(i)}
              >
                <Icon />
                {label}
              </button>
            ))}
          </div>
          <div aria-live="polite">
            <h3>{title}</h3>
            <p>{body}</p>
          </div>
          <button className="op-enlarge" onClick={() => setZoom(true)}>
            <Maximize2 /> View full screen
          </button>
        </div>
        <button
          className="op-shot"
          aria-label={"Enlarge " + name}
          onClick={() => setZoom(true)}
        >
          {shot}
        </button>
      </div>
      {zoom && (
        <Modal wide label={name} close={() => setZoom(false)}>
          <h2>{name}</h2>
          {shot}
        </Modal>
      )}
    </section>
  );
}

export default function Landing({
  Access,
  api,
  sign,
  status = "tour",
  retry,
  dark,
  toggle,
}) {
  const [access, open] = useState(null);
  const standalone = status === "tour";
  return (
    <div className="op-landing">
      <nav className="op-wrap op-top" aria-label="Main navigation">
        <Brand />
        <a href="#demo">Try a ticket</a>
        <a href="#tour">Product tour</a>
        <a className="op-code" href={repo}>
          <Github /> GitHub
        </a>
        <button
          className="icon"
          aria-label="Toggle color theme"
          onClick={toggle}
        >
          {dark ? <Sun /> : <Moon />}
        </button>
        {!standalone && (
          <button onClick={() => open("login")}>
            <LockKeyhole /> Sign in
          </button>
        )}
      </nav>
      <main>
        <div className="op-hero">
          <div className="op-wrap op-grid">
            <div className="op-lead">
              <div className="op-kicker">
                <Headphones /> Customer operations
              </div>
              <h1>
                Routine questions.
                <br />
                <span>Human judgment.</span>
              </h1>
              <p>
                Give your team a faster way to answer everyday tickets. OpsPilot
                checks the full request against approved policies and flags
                exceptions for a person to review.
              </p>
              <div className="op-actions">
                {status === "demo" ? (
                  <button className="primary" onClick={() => open("demo")}>
                    <FlaskConical /> Open demo workspace
                  </button>
                ) : status === "live" ? (
                  <button className="primary" onClick={() => open("login")}>
                    Open workspace
                  </button>
                ) : (
                  <a className="op-cta" href="#demo">
                    <Sparkles /> Try the simulator
                  </a>
                )}
                <a href="#tour">
                  <Play /> Product tour
                </a>
              </div>
              {status === "offline" ? (
                <div role="status" className="op-offline">
                  Workspace offline. The simulator still works.{" "}
                  <button onClick={retry}>Retry</button>
                </div>
              ) : (
                <div className="op-footnote">
                  <Check /> English <Check /> বাংলা <Check /> हिन्दी
                </div>
              )}
            </div>
            <PolicyDemo />
          </div>
        </div>
        <ProductTour />
      </main>
      <footer className="op-wrap">
        <Brand />
        <p>Independent project by Arup Das · Fictional demo data</p>
        <a href={repo + "#run-locally"}>
          <FileText /> Setup guide
        </a>
      </footer>
      {Access && access && (
        <Access
          initial={access}
          status={status}
          api={api}
          sign={sign}
          retry={retry}
          close={() => open(null)}
        />
      )}
    </div>
  );
}
