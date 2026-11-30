import React, { useState } from "react";
import { useAuth } from "../../context/AuthContext";
import "./auth.css";

interface LoginProps {
  onNavigateToSignUp: () => void;
  onNavigateToForgotPassword: () => void;
  onNavigateToVerification: (email: string) => void;
  onLoginSuccess: () => void;
}

export const Login: React.FC<LoginProps> = ({
  onNavigateToSignUp,
  onNavigateToForgotPassword,
  onNavigateToVerification,
  onLoginSuccess,
}) => {
  const { login } = useAuth();

  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [rememberMe, setRememberMe] = useState(true);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setErrorMessage(null);

    if (!email.trim() || !password) {
      setErrorMessage("Please enter both email and password.");
      return;
    }

    setIsSubmitting(true);
    try {
      const res = await login({
        email: email.trim(),
        password,
      });

      if (res.success) {
        onLoginSuccess();
      } else if (res.statusCode === 403) {
        onNavigateToVerification(email.trim());
      } else {
        setErrorMessage(res.error || "Invalid email or password.");
      }
    } catch (err: any) {
      setErrorMessage(err.message || "An unexpected error occurred.");
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <div className="auth-wrapper">
      <div className="auth-glow-top"></div>
      <div className="auth-glow-bottom"></div>

      <div className="auth-card">
        <div className="auth-card-accent"></div>

        {/* Brand Header */}
        <div className="auth-brand">
          <div className="auth-icon-badge">
            <svg width="24" height="24" viewBox="0 0 32 32" fill="none" xmlns="http://www.w3.org/2000/svg">
              <circle cx="16" cy="16" r="4" fill="currentColor" />
              <circle cx="8" cy="10" r="2.5" fill="currentColor" opacity="0.8" />
              <circle cx="24" cy="10" r="2.5" fill="currentColor" opacity="0.8" />
              <circle cx="9" cy="22" r="2.5" fill="currentColor" opacity="0.8" />
              <circle cx="23" cy="22" r="2.5" fill="currentColor" opacity="0.8" />
              <path
                d="M16 12V8M13.5 14L9.5 11.5M18.5 14L22.5 11.5M13.5 18L10.5 20.5M18.5 18L21.5 20.5"
                stroke="currentColor"
                strokeWidth="1.5"
                strokeLinecap="round"
                opacity="0.6"
              />
            </svg>
          </div>
          <div style={{ display: "inline-flex", alignItems: "center", gap: "6px", marginBottom: "6px" }}>
            <span style={{ width: "6px", height: "6px", borderRadius: "50%", backgroundColor: "#27B47E" }}></span>
            <span className="auth-brand-kicker">Multi-Agent Orchestra</span>
          </div>
          <h1 className="auth-title" style={{ fontSize: "24px" }}>
            Welcome back
          </h1>
          <p className="auth-subtitle">Log in to continue where you left off.</p>
        </div>

        {/* Error Alert */}
        {errorMessage && (
          <div className="auth-banner error" style={{ marginBottom: "16px" }}>
            <span className="material-symbols-outlined" style={{ fontSize: "18px" }}>
              error
            </span>
            <div style={{ flex: 1 }}>
              <div>{errorMessage}</div>
            </div>
          </div>
        )}

        {/* Form */}
        <form className="auth-form" onSubmit={handleSubmit}>
          {/* Email field */}
          <div className="auth-field">
            <label className="auth-label" htmlFor="login-email">
              <span>Email address</span>
              <span className="auth-label-hint">Work email</span>
            </label>
            <div className="auth-input-wrapper">
              <input
                id="login-email"
                type="email"
                className="auth-input"
                placeholder="Enter your email address"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                autoComplete="email"
                required
              />
            </div>
          </div>

          {/* Password field */}
          <div className="auth-field">
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
              <label className="auth-label" htmlFor="login-password">
                Password
              </label>
              <button
                type="button"
                className="auth-link"
                onClick={onNavigateToForgotPassword}
                style={{
                  background: "none",
                  border: "none",
                  fontSize: "12px",
                  padding: 0,
                  cursor: "pointer",
                }}
              >
                Forgot password?
              </button>
            </div>
            <div className="auth-input-wrapper">
              <input
                id="login-password"
                type={showPassword ? "text" : "password"}
                className="auth-input has-icon-right"
                placeholder="Enter your password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                autoComplete="current-password"
                required
              />
              <button
                type="button"
                className="auth-input-toggle"
                onClick={() => setShowPassword(!showPassword)}
                aria-label="Toggle password visibility"
              >
                <span className="material-symbols-outlined" style={{ fontSize: "18px" }}>
                  {showPassword ? "visibility_off" : "visibility"}
                </span>
              </button>
            </div>
          </div>

          {/* Remember me & Security indicator */}
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", paddingTop: "4px" }}>
            <label style={{ display: "flex", alignItems: "center", gap: "8px", cursor: "pointer", fontSize: "13px", color: "#A1A1AA" }}>
              <input
                type="checkbox"
                checked={rememberMe}
                onChange={(e) => setRememberMe(e.target.checked)}
                style={{ accentColor: "#7969EF", cursor: "pointer" }}
              />
              <span>Remember me</span>
            </label>

            <span
              style={{
                display: "inline-flex",
                alignItems: "center",
                gap: "4px",
                padding: "2px 8px",
                borderRadius: "4px",
                backgroundColor: "#252834",
                fontSize: "11px",
                color: "#71717A",
              }}
            >
              <span className="material-symbols-outlined" style={{ fontSize: "13px", color: "#A1A1AA" }}>
                shield
              </span>
              <span>Secure Session</span>
            </span>
          </div>

          {/* Submit button */}
          <button type="submit" className="auth-btn-primary" disabled={isSubmitting || !email.trim() || !password}>
            <span>{isSubmitting ? "Authenticating..." : "Log in"}</span>
            <span
              className={`material-symbols-outlined ${isSubmitting ? "auth-spin" : ""}`}
              style={{ fontSize: "18px" }}
            >
              {isSubmitting ? "sync" : "arrow_forward"}
            </span>
          </button>
        </form>

        <div className="auth-divider"></div>

        {/* Footer Redirect */}
        <div className="auth-footer">
          Don't have an account?
          <button
            type="button"
            className="auth-link"
            onClick={onNavigateToSignUp}
            style={{
              background: "none",
              border: "none",
              font: "inherit",
              padding: 0,
              display: "inline-flex",
              alignItems: "center",
              gap: "2px",
            }}
          >
            <span>Create one</span>
            <span className="material-symbols-outlined" style={{ fontSize: "14px" }}>
              chevron_right
            </span>
          </button>
        </div>
      </div>
    </div>
  );
};
