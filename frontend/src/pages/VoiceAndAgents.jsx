import React, { useEffect, useRef, useState } from "react";
import {
  Activity,
  Bot,
  Mic,
  MicOff,
  PhoneCall,
  PhoneForwarded,
  PhoneOff,
  Radio,
  Send,
  ShieldCheck,
  Volume2,
  Waves,
  Zap,
} from "lucide-react";

export function CommandCenterPage({ api, toast, onNavigate, demo }) {
  const [topo, setTopo] = useState(null);
  const [text, setText] = useState("Amar parcel ekhono aseni, ki korbo? Order 45678");
  const [channel, setChannel] = useState("Chat");
  const [lastTicket, setLastTicket] = useState(null);
  const [busy, setBusy] = useState(false);

  async function load() {
    try {
      setTopo(await api("/agents/topology"));
    } catch {}
  }
  useEffect(() => {
    load();
  }, []);

  async function runOrchestration(e) {
    e.preventDefault();
    if (!text.trim()) return;
    setBusy(true);
    try {
      const t = await api("/tickets", "POST", { channel, text });
      setLastTicket(t);
      toast(`Multi-agent graph completed: ${t.status}`);
      await load();
    } catch {
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="space-y-4">
      <section className="card pad">
        <div className="line mb-3">
          <div>
            <h2>Multi-Agent Orchestration Graph (Local State Machine)</h2>
            <p>
              10 specialized agents coordinate routing, RAG retrieval, Indian PII compliance, CRM execution, QA scoring, and analytics.
            </p>
          </div>
          <button onClick={load}>
            <Activity /> Refresh traces
          </button>
        </div>
        <div className="grid-cards">
          {(topo?.nodes || []).map((n) => (
            <div key={n.id} className="agent-node">
              <div className="line">
                <b>
                  <Bot /> {n.id}
                </b>
                <span className="pill Approval">{n.layer}</span>
              </div>
              <p>{n.role}</p>
            </div>
          ))}
        </div>
      </section>

      <div className="panels equal">
        <form className="card" onSubmit={runOrchestration}>
          <h2>Live Multi-Agent Execution Test</h2>
          <p>{demo ? "Test the routing graph with a fictional event." : "Use signed webhook intake to create new cases."}</p>
          <label>
            Channel
            <select value={channel} onChange={(e) => setChannel(e.target.value)}>
              {["Chat", "Email", "Ticket", "WhatsApp", "Call"].map((c) => (
                <option key={c}>{c}</option>
              ))}
            </select>
          </label>
          <label>
            Customer Message
            <textarea
              rows={3}
              value={text}
              onChange={(e) => setText(e.target.value)}
            />
          </label>
          <div className="flex gap-2 flex-wrap mb-3">
            {[
              "How do I reset my password?",
              "Amar parcel ekhono aseni, ki korbo?",
              "Fraud alert! Unauthorized debit on my card.",
              "আমার অর্ডার #45678 এখনও আসেনি",
            ].map((sample) => (
              <button type="button" key={sample} onClick={() => setText(sample)}>
                {sample.slice(0, 32)}…
              </button>
            ))}
          </div>
          <button className="primary" disabled={busy || !demo}>
            <Zap /> {busy ? "Running Agents…" : "Run Multi-Agent Graph"}
          </button>
          {lastTicket && (
            <div className="answer mt-4">
              <div className="line mb-2">
                <b>
                  Ticket OP-{1000 + lastTicket.id} · {lastTicket.status}
                </b>
                <span className="pill Resolved">QA {lastTicket.qa_score ?? "-"}/100</span>
              </div>
              <p className="copy">{lastTicket.reply || "Escalated for human review."}</p>
              <div className="mt-2 space-y-1">
                {(lastTicket.agent_trace || []).map((hop, idx) => (
                  <div key={idx} className="row line">
                    <b>{hop.agent}</b>
                    <small>{hop.tool} · {hop.duration_ms ?? 0}ms</small>
                  </div>
                ))}
              </div>
            </div>
          )}
        </form>

        <section className="card">
          <div className="line mb-2">
            <h2>Recent Agent Execution Traces</h2>
            <button onClick={() => onNavigate(4)}>Open Queue</button>
          </div>
          <div className="space-y-2">
            {(topo?.recent_runs || []).slice(0, 8).map((r) => (
              <details key={r.ticket_id}>
                <summary>
                  <span>
                    OP-{1000 + r.ticket_id} · {r.channel} · {r.intent || "Triage"}
                  </span>
                  <span className={"pill " + r.status}>{r.status}</span>
                </summary>
                <div className="mt-2 space-y-1">
                  {(r.trace || []).map((h, idx) => (
                    <div key={idx} className="text-xs flex justify-between gap-2 py-1 border-b border-[var(--border)]">
                      <b>{h.agent}</b>
                      <span className="text-[var(--muted)]">{h.summary}</span>
                      <small>{h.duration_ms ?? 0}ms</small>
                    </div>
                  ))}
                </div>
              </details>
            ))}
          </div>
        </section>
      </div>
    </div>
  );
}

export function VoiceStudioPage({ api, auth, toast, tenantId, enabled }) {
  const [session, setSession] = useState(null);
  const [sessions, setSessions] = useState([]);
  const [orders, setOrders] = useState([]);
  const [language, setLanguage] = useState("bn");
  const [noiseReduction, setNoiseReduction] = useState(true);
  const [utterance, setUtterance] = useState("");
  const [micActive, setMicActive] = useState(false);
  const [audioLevel, setAudioLevel] = useState(0);
  const [wsConnected, setWsConnected] = useState(false);
  const [speaking, setSpeaking] = useState(false);
  const [busy, setBusy] = useState(false);

  const wsRef = useRef(null);
  const streamRef = useRef(null);
  const audioCtxRef = useRef(null);
  const rafRef = useRef(null);
  const recRef = useRef(null);

  async function loadMeta() {
    try {
      const [sList, oList] = await Promise.all([
        api("/voice/sessions"),
        api("/voice/orders"),
      ]);
      setSessions(sList);
      setOrders(oList);
    } catch {}
  }

  useEffect(() => {
    loadMeta();
    return () => {
      stopMic();
      if (wsRef.current) wsRef.current.close();
      if (window.speechSynthesis) window.speechSynthesis.cancel();
    };
  }, []);

  function speak(text, locale = "bn-IN") {
    if (!window.speechSynthesis || !text) return;
    window.speechSynthesis.cancel();
    const u = new SpeechSynthesisUtterance(text);
    u.lang = locale;
    u.rate = 0.98;
    u.onstart = () => setSpeaking(true);
    u.onend = () => setSpeaking(false);
    u.onerror = () => setSpeaking(false);
    window.speechSynthesis.speak(u);
  }

  async function startCall() {
    setBusy(true);
    try {
      const vs = await api("/voice/sessions", "POST", {
        language,
        noise_reduction: noiseReduction,
      });
      setSession(vs);
      const proto = window.location.protocol === "https:" ? "wss:" : "ws:";
      const wsUrl = `${proto}//${window.location.host}/api/ws/voice/${vs.id}?tenant_id=${tenantId}`;
      try {
        const ws = new WebSocket(wsUrl);
        ws.onopen = () => ws.send(JSON.stringify({token: auth.token}));
        ws.onclose = () => { if (wsRef.current === ws) setWsConnected(false); };
        ws.onmessage = (ev) => {
          if (wsRef.current !== ws) return;
          const msg = JSON.parse(ev.data);
          if (msg.type === "connected") setWsConnected(true);
          if (msg.type === "error") toast(msg.detail);
          if (msg.type === "interrupted") setSession(prev => prev && {...prev, barge_in_count: msg.barge_in_count});
          if (msg.type === "turn_result") {
            setSession((prev) =>
              prev
                ? {
                    ...prev,
                    language: msg.language,
                    verified_order: msg.verified_order,
                    barge_in_count: msg.barge_in_count,
                    transcript: msg.transcript,
                  }
                : prev
            );
            speak(msg.reply, msg.speech_locale);
          } else if (msg.type === "ended") {
            toast(`Call finalized · QA ${msg.qa_score}/100 · Notes saved`);
            setSession(null);
            loadMeta();
          }
        };
        wsRef.current = ws;
      } catch {
        setWsConnected(false);
      }
      toast(`Voice session #${vs.id} started (${language.toUpperCase()})`);
    } finally {
      setBusy(false);
    }
  }

  async function sendTurn(customText, bargeIn = false) {
    const msgText = (customText ?? utterance).trim();
    if (!session || !msgText) return;
    if (window.speechSynthesis && window.speechSynthesis.speaking) {
      window.speechSynthesis.cancel();
      bargeIn = true;
    }
    const noiseDb = Math.round(-60 + audioLevel * 0.4);
    if (wsConnected && wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
      wsRef.current.send(
        JSON.stringify({
          type: "turn",
          utterance: msgText,
          barge_in: bargeIn,
          noise_floor_db: noiseDb,
        })
      );
      if (customText === undefined) setUtterance("");
      return;
    }
    setBusy(true);
    try {
      const res = await api(`/voice/sessions/${session.id}/turn`, "POST", {
        utterance: msgText,
        barge_in: bargeIn,
        noise_floor_db: noiseDb,
      });
      setSession((prev) => ({
        ...prev,
        language: res.language,
        verified_order: res.verified_order,
        barge_in_count: res.barge_in_count,
        transcript: res.transcript,
      }));
      speak(res.reply, res.speech_locale);
      if (customText === undefined) setUtterance("");
    } finally {
      setBusy(false);
    }
  }

  function triggerInterrupt() {
    if (window.speechSynthesis) window.speechSynthesis.cancel();
    setSpeaking(false);
    if (wsConnected && wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
      wsRef.current.send(JSON.stringify({ type: "interrupt" }));
    }
    toast("Customer barge-in detected — AI speech interrupted");
  }

  async function endCall(transfer = false) {
    if (!session) return;
    stopMic();
    if (window.speechSynthesis) window.speechSynthesis.cancel();
    setBusy(true);
    try {
      const res = await api(`/voice/sessions/${session.id}/end`, "POST", { transfer });
      if (wsRef.current) wsRef.current.close();
      toast(
        res.status === "transferred"
          ? `Call transferred to Executive Hub (Ticket #${res.ticket_id})`
          : `Call completed · QA ${res.qa_score}/100 · ${res.simulated ? "Demo" : "Relay"}: ${res.delivery}`
      );
      setSession(null);
      loadMeta();
    } finally {
      setBusy(false);
    }
  }

  async function toggleMic() {
    if (micActive) {
      stopMic();
      return;
    }
    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        audio: {
          noiseSuppression: noiseReduction,
          echoCancellation: true,
          autoGainControl: true,
        },
      });
      streamRef.current = stream;
      const ctx = new AudioContext();
      audioCtxRef.current = ctx;
      const src = ctx.createMediaStreamSource(stream);
      const filter = ctx.createBiquadFilter();
      filter.type = "highpass";
      filter.frequency.value = 120;
      const analyser = ctx.createAnalyser();
      analyser.fftSize = 256;
      src.connect(filter);
      filter.connect(analyser);

      const data = new Uint8Array(analyser.frequencyBinCount);
      const pump = () => {
        analyser.getByteFrequencyData(data);
        const avg = data.reduce((a, b) => a + b, 0) / data.length;
        setAudioLevel(Math.min(100, Math.round(avg * 1.4)));
        rafRef.current = requestAnimationFrame(pump);
      };
      pump();

      const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
      if (SR) {
        const rec = new SR();
        rec.lang = language === "bn" ? "bn-IN" : language === "hi" ? "hi-IN" : "en-IN";
        rec.continuous = true;
        rec.interimResults = false;
        rec.onresult = (ev) => {
          const last = ev.results[ev.results.length - 1];
          if (last && last.isFinal) {
            const said = last[0].transcript;
            sendTurn(said, speaking);
          }
        };
        rec.onerror = () => { stopMic(); toast("Speech input unavailable. Use the text field."); };
        rec.onend = () => { if (recRef.current === rec) stopMic(); };
        rec.start();
        recRef.current = rec;
      } else { stopMic(); toast("Speech recognition unavailable. Use text input."); return; }
      setMicActive(true);
      toast("Microphone active with noise-reduction highpass filter");
    } catch {
      stopMic();
      toast("Microphone access unavailable; use text/quick-turn voice simulation below");
    }
  }

  function stopMic() {
    if (rafRef.current) cancelAnimationFrame(rafRef.current);
    if (recRef.current) {
      recRef.current.onresult = recRef.current.onend = recRef.current.onerror = null;
      try { recRef.current.stop(); } catch {}
      recRef.current = null;
    }
    if (audioCtxRef.current) {
      try { audioCtxRef.current.close(); } catch {}
      audioCtxRef.current = null;
    }
    if (streamRef.current) {
      streamRef.current.getTracks().forEach((t) => t.stop());
      streamRef.current = null;
    }
    setMicActive(false);
    setAudioLevel(0);
  }

  return (
    <div className="space-y-4">
      <div className="panels">
        <section className="card">
          <h2>AI Voice Controls</h2>
          <p>{enabled ? "Browser speech may use third-party services. Use synthetic speech or type a turn." : "Voice disabled by manager."}</p>
          <label>
            Initial Call Language
            <select value={language} onChange={(e) => setLanguage(e.target.value)} disabled={!!session}>
              <option value="bn">Bengali (বাংলা)</option>
              <option value="hi">Hindi (हिन्दी)</option>
              <option value="en">English (en-IN)</option>
            </select>
          </label>
          <label className="flex items-center gap-2 mt-2">
            <input
              type="checkbox"
              style={{ width: "auto", margin: 0 }}
              checked={noiseReduction}
              onChange={(e) => setNoiseReduction(e.target.checked)}
            />
            Browser microphone noise reduction
          </label>

          <div className="mt-4 flex flex-wrap gap-2">
            {!session ? (
              <button className="primary w-full" onClick={startCall} disabled={busy || !enabled}>
                <PhoneCall /> Start Incoming Call
              </button>
            ) : (
              <>
                <button onClick={toggleMic} className={micActive ? "primary" : ""}>
                  {micActive ? <Mic /> : <MicOff />} {micActive ? "Mic Live" : "Enable Mic"}
                </button>
                <button onClick={triggerInterrupt}>
                  <Waves /> Barge-In / Interrupt
                </button>
                <button onClick={() => endCall(true)} disabled={busy}>
                  <PhoneForwarded /> Transfer to Human
                </button>
                <button className="danger-btn" onClick={() => endCall(false)} disabled={busy}>
                  <PhoneOff /> Finish call
                </button>
              </>
            )}
          </div>

          {session && (
            <div className="message mt-4">
              <div className="line mb-2">
                <b>
                  <Radio /> Session #{session.id}
                </b>
                <span className="pill Resolved">
                  {wsConnected ? "WS Live" : "REST Live"} · {session.language?.toUpperCase()}
                </span>
              </div>
              <p>Audio Energy / VAD Meter ({audioLevel}%)</p>
              <div className="meter mt-1 mb-2">
                <div style={{ width: `${audioLevel}%` }} />
              </div>
              <small>
                Barge-ins: {session.barge_in_count || 0} · Verified Order:{" "}
                {session.verified_order || "Pending"}
              </small>
            </div>
          )}

          <div className="mt-4">
            <h3>Verified Database Orders (Live Lookup)</h3>
            <div className="mt-2 space-y-2">
              {orders.slice(0, 4).map((o) => (
                <div key={o.id} className="row line">
                  <div>
                    <b>#{o.order_code}</b> · {o.item}
                    <p>{o.status} · {o.carrier}</p>
                  </div>
                  <span className="pill Approval">{o.eta_text}</span>
                </div>
              ))}
            </div>
          </div>
        </section>

        <section className="card">
          <div className="line mb-3">
            <div>
              <h2>Live Call Transcription & Voice Response</h2>
              <p>Try the Bengali live demo: first report delivery delay, then provide order ID 45678.</p>
            </div>
            {speaking && (
              <span className="pill Resolved">
                <Volume2 /> AI Speaking…
              </span>
            )}
          </div>

          {session ? (
            <>
              <div className="flex flex-wrap gap-2 mb-3">
                <button onClick={() => sendTurn("আমার অর্ডারটা এখনও ডেলিভারি হয়নি।")}>
                  1. "আমার অর্ডারটা এখনও ডেলিভারি হয়নি।"
                </button>
                <button onClick={() => sendTurn("45678")}>2. "45678"</button>
                <button onClick={() => sendTurn("मेरा ऑर्डर 45679 कहाँ है?")}>
                  Hindi: "मेरा ऑर्डर 45679 कहाँ है?"
                </button>
                <button onClick={() => sendTurn("Transfer me to a human supervisor")}>
                  Request Human Transfer
                </button>
              </div>

              <div className="source" style={{ minHeight: 260, maxHeight: 360 }}>
                {(session.transcript || []).length === 0 ? (
                  <p>Call connected. Speak into microphone or click a customer turn above.</p>
                ) : (
                  (session.transcript || []).map((t, i) => (
                    <div key={i} className="mb-3 pb-2 border-b border-[var(--border)]">
                      <div className="line">
                        <b>{t.speaker}</b>
                        <small>{t.lang?.toUpperCase()} {t.barge_in ? "· BARGE-IN" : ""}</small>
                      </div>
                      <div className="copy">{t.text}</div>
                    </div>
                  ))
                )}
              </div>

              <form
                className="flex gap-2 mt-3"
                onSubmit={(e) => {
                  e.preventDefault();
                  sendTurn();
                }}
              >
                <input
                  className="flex-1"
                  placeholder="Type or dictate customer voice turn (BN / HI / EN)…"
                  value={utterance}
                  onChange={(e) => setUtterance(e.target.value)}
                />
                <button className="primary" disabled={busy || !utterance.trim()}>
                  <Send /> Send Turn
                </button>
              </form>
            </>
          ) : (
            <div className="message">
              <h3>Recent Voice Calls & Post-Call CRM Sync</h3>
              <div className="table-wrap mt-3">
                <table>
                  <thead>
                    <tr>
                      <th>Session</th>
                      <th>Caller</th>
                      <th>Lang</th>
                      <th>Verified Order</th>
                      <th>Status</th>
                      <th>Duration</th>
                    </tr>
                  </thead>
                  <tbody>
                    {sessions.map((s) => (
                      <tr key={s.id}>
                        <td>#{s.id}</td>
                        <td>{s.caller_ref}</td>
                        <td>{s.language?.toUpperCase()}</td>
                        <td>{s.verified_order || "-"}</td>
                        <td><span className={"pill " + (s.status === "completed" ? "Resolved" : "Escalated")}>{s.status}</span></td>
                        <td>{s.duration_sec}s</td>
                      </tr>
                    ))}
                    {!sessions.length && (
                      <tr>
                        <td colSpan={6}>No recorded calls yet. Click "Start Incoming Call" to run a live session.</td>
                      </tr>
                    )}
                  </tbody>
                </table>
              </div>
            </div>
          )}
        </section>
      </div>
    </div>
  );
}
