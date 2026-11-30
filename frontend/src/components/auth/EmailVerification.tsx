import React from "react";
import "./auth.css";

interface EmailVerificationProps {
  email: string;
  onNavigateToLogin: () => void;
}

export const EmailVerification: React.FC<EmailVerificationProps> = ({
  email,
  onNavigateToLogin,
}) => {
  return (
    <div className="auth-wrapper">
      <div className="auth-glow-top"></div>
      <div className="auth-glow-bottom"></div>

      <div className="auth-card">
        <div className="auth-card-accent"></div>

        {/* Brand Header */}
        <div className="auth-brand">
          <div className="auth-icon-badge">
            <span className="material-symbols-outlined" style={{ fontSize: "24px" }}>
              mark_email_read
            </span>
          </div>
          <span className="auth-brand-kicker">Multi-Agent Orchestra</span>
          <h1 className="auth-title" style={{ fontSize: "24px" }}>
            Verify your email
          </h1>
        </div>

        {/* Verification Notice */}
        <div className="auth-banner success" style={{ marginBottom: "24px", alignItems: "flex-start" }}>
          <span className="material-symbols-outlined" style={{ fontSize: "20px", marginTop: "1px" }}>
            mail
          </span>
          <p style={{ margin: 0, lineHeight: 1.5 }}>
            We have sent you a verification email to <strong>{email}</strong>. Please verify it and log in.
          </p>
        </div>

        {/* Login Button */}
        <button
          type="button"
          className="auth-btn-primary"
          onClick={onNavigateToLogin}
        >
          <span>Login</span>
          <span className="material-symbols-outlined" style={{ fontSize: "18px" }}>
            arrow_forward
          </span>
        </button>
      </div>
    </div>
  );
};
