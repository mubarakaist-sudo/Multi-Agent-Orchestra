import React, { useState } from "react";
import { useAuth } from "../../context/AuthContext";
import "./auth.css";

interface ForgotPasswordProps {
  onNavigateToLogin: () => void;
}

export const ForgotPassword: React.FC<ForgotPasswordProps> = ({ onNavigateToLogin }) => {
  const { forgotPassword } = useAuth();

  const [email, setEmail] = useState("");
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [successMessage, setSuccessMessage] = useState<string | null>(null);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setErrorMessage(null);
    setSuccessMessage(null);

    if (!email.trim()) {
      setErrorMessage("Please enter your registered email address.");
      return;
    }

    setIsSubmitting(true);
    try {
      const res = await forgotPassword(email.trim());
      if (res.success) {
        setSuccessMessage(
          `A secure password reset link was dispatched to ${email.trim()} if an account exists for this address.`
        );
      } else {
        setErrorMessage(res.error || "Failed to process request. Please try again.");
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

        {/* Brand Icon */}
        <div className="auth-brand" style={{ marginBottom: "16px" }}>
          <div className="auth-icon-badge" style={{ borderRadius: "50%" }}>
            <span className="material-symbols-outlined" style={{ fontSize: "24px", fontVariationSettings: "'FILL' 1" }}>
              hub
            </span>
          </div>
          <h1 className="auth-title" style={{ fontSize: "24px", marginBottom: "8px" }}>
            Forgot your password?
          </h1>
          <p className="auth-subtitle" style={{ maxWidth: "340px" }}>
            Enter your registered email address. We'll send instructions to reset your password.
          </p>
        </div>

        {/* Error banner */}
        {errorMessage && (
          <div className="auth-banner error" style={{ marginBottom: "16px" }}>
            <span className="material-symbols-outlined" style={{ fontSize: "18px" }}>
              error
            </span>
            <span>{errorMessage}</span>
          </div>
        )}

        {/* Feedback Success Banner */}
        {successMessage && (
          <div className="auth-banner success" style={{ marginBottom: "16px" }}>
            <span className="material-symbols-outlined" style={{ fontSize: "18px" }}>
              check_circle
            </span>
            <div>
              <div style={{ fontWeight: 600, marginBottom: "2px" }}>Dispatch initiated</div>
              <div>{successMessage}</div>
            </div>
          </div>
        )}

        {/* Form */}
        <form className="auth-form" onSubmit={handleSubmit}>
          <div className="auth-field">
            <label className="auth-label" htmlFor="recovery-email">
              <span>Email address</span>
              <span className="auth-label-hint">Work identity</span>
            </label>
            <div className="auth-input-wrapper">
              <span className="material-symbols-outlined auth-input-icon-left">alternate_email</span>
              <input
                id="recovery-email"
                type="email"
                className="auth-input has-icon-left"
                placeholder="name@work.com"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                autoComplete="email"
                required
              />
            </div>
          </div>

          <button type="submit" className="auth-btn-primary" disabled={isSubmitting || !email.trim()}>
            <span>{isSubmitting ? "Dispatching..." : successMessage ? "Resend link" : "Send reset link"}</span>
            <span
              className={`material-symbols-outlined ${isSubmitting ? "auth-spin" : ""}`}
              style={{ fontSize: "18px" }}
            >
              {isSubmitting ? "progress_activity" : "outgoing_mail"}
            </span>
          </button>

          <div style={{ textAlign: "center", paddingTop: "8px" }}>
            <button
              type="button"
              className="auth-back-link"
              onClick={onNavigateToLogin}
              style={{ background: "none", border: "none", font: "inherit", cursor: "pointer" }}
            >
              <span className="material-symbols-outlined" style={{ fontSize: "16px" }}>
                arrow_back
              </span>
              <span>Back to login</span>
            </button>
          </div>
        </form>

        <div className="auth-divider" style={{ margin: "24px 0 16px 0" }}></div>

        {/* Security Callout */}
        <p style={{ margin: 0, fontSize: "12px", color: "#71717A", textAlign: "center", lineHeight: 1.5 }}>
          We'll send you a password reset link if an account exists for this email address. The link will remain active
          for 30 minutes.
        </p>
      </div>
    </div>
  );
};
