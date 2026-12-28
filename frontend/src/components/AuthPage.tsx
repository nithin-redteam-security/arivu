import React, { useState } from "react";
import { Brain, ShieldCheck } from "lucide-react";
import { api, setStoredToken } from "../api";
import type { User } from "../types";

interface Props {
  onAuth: (user: User) => void;
}

export const AuthPage: React.FC<Props> = ({ onAuth }) => {
  const [mode, setMode] = useState<"login" | "register">("login");
  const [email, setEmail] = useState("");
  const [fullName, setFullName] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    setLoading(true);
    try {
      const res =
        mode === "login"
          ? await api.login({ email, password })
          : await api.register({ email, full_name: fullName, password });
      setStoredToken(res.access_token);
      onAuth(res.user);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Authentication failed");
    } finally {
      setLoading(false);
    }
  };

  const quickLogin = async (demoEmail: string) => {
    setError("");
    setLoading(true);
    try {
      const res = await api.login({ email: demoEmail, password: "demo1234" });
      setStoredToken(res.access_token);
      onAuth(res.user);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Demo login failed");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="auth-shell">
      <div className="auth-card">
        <div className="brand-mark">
          <span className="brand-badge">
            <Brain size={20} />
          </span>
          Arivu
        </div>
        <p className="subtitle">
          Permission-aware shared AI memory for teams. Every answer is grounded and strictly
          filtered to what you are allowed to see.
        </p>

        {error && <div className="error-banner">{error}</div>}

        <form onSubmit={submit}>
          {mode === "register" && (
            <div className="field">
              <label>Full name</label>
              <input
                className="input"
                value={fullName}
                onChange={(e) => setFullName(e.target.value)}
                placeholder="Your name"
                required
              />
            </div>
          )}
          <div className="field">
            <label>Email</label>
            <input
              className="input"
              type="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="you@team.dev"
              required
            />
          </div>
          <div className="field">
            <label>Password</label>
            <input
              className="input"
              type="password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="At least 6 characters"
              required
              minLength={6}
            />
          </div>
          <button className="btn" style={{ width: "100%" }} disabled={loading}>
            {loading ? "Signing in..." : mode === "login" ? "Sign in" : "Create account"}
          </button>
        </form>

        <div style={{ marginTop: 14, textAlign: "center" }}>
          <button
            type="button"
            className="btn-secondary btn"
            style={{ width: "100%" }}
            onClick={() => setMode(mode === "login" ? "register" : "login")}
          >
            {mode === "login" ? "Need an account? Register" : "Already have an account? Sign in"}
          </button>
        </div>

        <div style={{ marginTop: 20, borderTop: "1px solid var(--border)", paddingTop: 16 }}>
          <div className="row muted" style={{ fontSize: "0.78rem" }}>
            <ShieldCheck size={14} /> Try demo accounts to verify ACL isolation:
          </div>
          <div className="demo-pills">
            <button
              type="button"
              className="btn btn-secondary"
              disabled={loading}
              onClick={() => quickLogin("priya@arivu.dev")}
            >
              Priya (Owner)
            </button>
            <button
              type="button"
              className="btn btn-secondary"
              disabled={loading}
              onClick={() => quickLogin("karthik@arivu.dev")}
            >
              Karthik (Member)
            </button>
          </div>
        </div>
      </div>
    </div>
  );
};
