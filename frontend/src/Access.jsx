import React, { useState } from "react";
import {
  ChartNoAxesCombined,
  Headphones,
  Eye,
  EyeOff,
  RefreshCw,
  ShieldCheck,
  Users,
} from "lucide-react";
import { Brand, Modal } from "./Landing";
export default function Access({ api, sign, status, retry, close, initial }) {
  const [panel, setPanel] = useState(initial);
  const [name, setName] = useState("");
  const [password, setPassword] = useState("");
  const [show, setShow] = useState(false);
  const [code, setCode] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const demo = panel === "demo" && status === "demo";
  async function login(role, sso = false) {
    if (busy) return;
    setBusy(true);
    setError("");
    try {
      const session = await api(
        sso ? "/auth/oidc/demo-login" : "/login",
        "POST",
        sso
          ? { username: role }
          : {
              username: role || name.trim(),
              password: role ? role + "-local-5c!" : password,
              mfa_code: code,
            },
      );
      if (!session.token) throw Error("The server did not return a session.");
      sign(session);
    } catch (e) {
      if (role && /MFA|credentials/i.test(e.message)) {
        setName(role);
        setPanel("login");
      }
      setError(e.message);
    } finally {
      setBusy(false);
    }
  }
  return (
    <Modal
      label="Workspace access"
      close={() => {
        if (!busy) close();
      }}
    >
      <Brand />
      <h2>{demo ? "Choose a demo role" : "Sign in to your workspace"}</h2>
      {status === "offline" ? (
        <div className="op-failure">
          <p>
            Cannot reach the operations server. Start the backend and try again.
          </p>
          <button onClick={retry}>
            <RefreshCw /> Retry connection
          </button>
        </div>
      ) : status === "checking" ? (
        <p role="status">Connecting to the workspace…</p>
      ) : demo ? (
        <>
          <p>Use fictional data. Changes are shared in this local demo.</p>
          {[
            [ChartNoAxesCombined, "Manager", "All tools, reports and settings"],
            [Headphones, "Executive", "Review assigned tickets and calls"],
            [Users, "Supervisor", "Review quality and coach the team"],
            [ShieldCheck, "Auditor", "Inspect activity and audit records"],
          ].map(([Icon, role, desc]) => (
            <button
              key={role}
              className="op-role"
              disabled={busy}
              onClick={() => login(role.toLowerCase())}
            >
              <Icon />
              <span>
                <b>{role} demo</b>
                <small>{desc}</small>
              </span>
            </button>
          ))}
          <button
            disabled={busy}
            className="op-text"
            onClick={() => login("manager", true)}
          >
            Simulate Entra sign-in
          </button>
        </>
      ) : (
        <form
          onSubmit={(e) => {
            e.preventDefault();
            login();
          }}
        >
          <label>
            Username
            <input
              required
              value={name}
              onChange={(e) => setName(e.target.value)}
              autoComplete="username"
            />
          </label>
          <label>
            Password
            <span className="op-password">
              <input
                required
                type={show ? "text" : "password"}
                autoComplete="current-password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
              />
              <button
                type="button"
                aria-label={show ? "Hide password" : "Show password"}
                onClick={() => setShow(!show)}
              >
                {show ? <EyeOff /> : <Eye />}
              </button>
            </span>
          </label>
          <label>
            Authenticator code (if enabled)
            <input
              inputMode="numeric"
              pattern="[0-9]{6}"
              maxLength={6}
              autoComplete="one-time-code"
              value={code}
              onChange={(e) => setCode(e.target.value)}
              placeholder="6-digit code"
            />
          </label>
          <button className="primary w-full" disabled={busy}>
            {busy ? "Signing in…" : "Sign in"}
          </button>
        </form>
      )}
      {error && (
        <p role="alert" className="op-error">
          {error}
        </p>
      )}
      {status === "demo" && (
        <button
          className="op-text"
          disabled={busy}
          onClick={() => {
            setPanel(demo ? "login" : "demo");
            setError("");
            setCode("");
          }}
        >
          {demo ? "Use username and password" : "Choose a demo role"}
        </button>
      )}
    </Modal>
  );
}
