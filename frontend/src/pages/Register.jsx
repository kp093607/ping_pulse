import { useState } from "react";
import AuthVisual from "../components/AuthVisual";
import { PulseLogoIcon } from "../components/icons";
import { useAuth } from "../context/AuthContext";

export default function Register({ navigate }) {
  const { register } = useAuth();
  const [username, setUsername] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError("");
    if (password.length < 8) {
      setError("Password must be at least 8 characters.");
      return;
    }
    setSubmitting(true);
    try {
      await register(username, email, password);
      navigate("/dashboard");
    } catch (err) {
      setError(err.message || "Could not create account.");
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

          <h1 className="page-title">Create account</h1>
          <p className="page-subtitle mb-4">Start monitoring your services in under a minute.</p>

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
              <label className="form-label-pp" htmlFor="reg-username">
                Username
              </label>
              <input
                id="reg-username"
                type="text"
                className="form-control"
                autoComplete="username"
                placeholder="alex"
                value={username}
                onChange={(e) => setUsername(e.target.value)}
                required
                minLength={3}
                autoFocus
              />
            </div>

            <div className="mb-3">
              <label className="form-label-pp" htmlFor="reg-email">
                Email address
              </label>
              <input
                id="reg-email"
                type="email"
                className="form-control"
                autoComplete="email"
                placeholder="alex@company.com"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                required
              />
            </div>

            <div className="mb-4">
              <label className="form-label-pp" htmlFor="reg-password">
                Password
              </label>
              <input
                id="reg-password"
                type="password"
                className="form-control"
                autoComplete="new-password"
                placeholder="At least 8 characters"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                required
                minLength={8}
              />
            </div>

            <button
              type="submit"
              className="btn-pp btn-pp-primary w-100 py-2"
              disabled={submitting}
            >
              {submitting ? "Creating account..." : "Create account"}
            </button>
          </form>

          <div
            className="mt-4 pt-3 d-flex align-items-center justify-content-between"
            style={{ borderTop: "1px solid var(--border)", fontSize: "0.85rem" }}
          >
            <span className="text-muted-pp">Already have an account?</span>
            <a
              href="#/login"
              style={{ color: "var(--accent)", fontWeight: 500 }}
              onClick={(e) => {
                e.preventDefault();
                navigate("/login");
              }}
            >
              Sign in
            </a>
          </div>
        </div>
      </div>
    </div>
  );
}
