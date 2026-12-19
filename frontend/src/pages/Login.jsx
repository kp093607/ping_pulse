import { useState } from "react";
import AuthVisual from "../components/AuthVisual";
import { PulseLogoIcon } from "../components/icons";
import { useAuth } from "../context/AuthContext";

export default function Login({ navigate }) {
  const { login } = useAuth();
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError("");
    setSubmitting(true);
    try {
      await login(username, password);
      navigate("/dashboard");
    } catch (err) {
      setError(err.message || "Sign in failed.");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="auth-split">
      <AuthVisual />
      <div className="auth-form-panel">
        <div className="auth-card page-enter">
          <div className="d-flex d-lg-none align-items-center gap-2 mb-4 pp-brand">
            <span className="pp-brand-mark">
              <PulseLogoIcon size={17} />
            </span>
            <span>PingPulse</span>
          </div>

          <h1 className="page-title">Sign in</h1>
          <p className="page-subtitle mb-4">Monitor your APIs and track uptime in real time.</p>

          {error && (
            <div
              className="mb-3 px-3 py-2 rounded"
              style={{
                background: "var(--danger-soft)",
                border: "1px solid var(--danger-border)",
                color: "var(--danger)",
                fontSize: "0.85rem",
              }}
              role="alert"
            >
              {error}
            </div>
          )}

          <form onSubmit={handleSubmit}>
            <div className="mb-3">
              <label className="form-label-pp" htmlFor="login-username">
                Username or email
              </label>
              <input
                id="login-username"
                type="text"
                className="form-control"
                autoComplete="username"
                placeholder="demo"
                value={username}
                onChange={(e) => setUsername(e.target.value)}
                required
                autoFocus
              />
            </div>

            <div className="mb-4">
              <label className="form-label-pp" htmlFor="login-password">
                Password
              </label>
              <input
                id="login-password"
                type="password"
                className="form-control"
                autoComplete="current-password"
                placeholder="••••••••"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                required
              />
            </div>

            <button
              type="submit"
              className="btn-pp btn-pp-primary w-100 py-2"
              disabled={submitting}
            >
              {submitting ? "Signing in..." : "Sign in"}
            </button>
          </form>

          <div
            className="mt-4 pt-3 d-flex align-items-center justify-content-between"
            style={{ borderTop: "1px solid var(--border)", fontSize: "0.85rem" }}
          >
            <span className="text-muted-pp">No account yet?</span>
            <a
              href="#/register"
              style={{ color: "var(--accent)", fontWeight: 500 }}
              onClick={(e) => {
                e.preventDefault();
                navigate("/register");
              }}
            >
              Create account
            </a>
          </div>
          <div className="text-subtle-pp mt-3 font-mono-num" style={{ fontSize: "0.75rem" }}>
            Demo account: demo / demo12345
          </div>
        </div>
      </div>
    </div>
  );
}
