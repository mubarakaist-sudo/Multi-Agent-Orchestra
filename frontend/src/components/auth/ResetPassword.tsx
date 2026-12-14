import React, { useEffect, useState } from "react";
import { useAuth } from "../../context/AuthContext";
import "./auth.css";

interface ResetPasswordProps {
  onNavigateToLogin: () => void;
}

export const ResetPassword: React.FC<ResetPasswordProps> = ({ onNavigateToLogin }) => {
  const { resetPassword } = useAuth();

  const [token, setToken] = useState<string>("");
  const [newPassword, setNewPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [showConfirmPassword, setShowConfirmPassword] = useState(false);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [successMessage, setSuccessMessage] = useState<string | null>(null);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  useEffect(() => {
    const params = new URLSearchParams(window.location.search);
    const urlToken = params.get("oobCode") || params.get("token");
    if (urlToken) {
      setToken(urlToken);
    } else {
      setErrorMessage("No password reset token was provided in the link. Please request a new link.");
    }
  }, []);

  const isPasswordLongEnough = newPassword.length > 8;
  const passwordsMatch = newPassword.length > 0 && newPassword === confirmPassword;

  const getPasswordStrength = (pwd: string) => {
    let score = 0;
    if (pwd.length > 8) score++;
    if (/[A-Z]/.test(pwd)) score++;
    if (/[0-9]/.test(pwd)) score++;
    if (/[^A-Za-z0-9]/.test(pwd)) score++;
    return score;
  };
  const strength = getPasswordStrength(newPassword);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setErrorMessage(null);
    setSuccessMessage(null);

    if (!token) {
      setErrorMessage("Missing password reset token. Please request a new reset link.");
      return;
    }

    if (!isPasswordLongEnough) {
      setErrorMessage("New password must contain more than 8 characters (minimum 9 characters).");
      return;
    }

    if (!passwordsMatch) {
      setErrorMessage("Passwords do not match.");
      return;
    }

    setIsSubmitting(true);
    try {
      const res = await resetPassword({
        token,
        new_password: newPassword,
        confirm_password: confirmPassword,
      });

      if (res.success) {
        setSuccessMessage("Your password has been successfully reset. All previous sessions have been invalidated.");
      } else {
        setErrorMessage(
          res.error || "Failed to reset password. The link may have expired or was already used."
        );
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
        <div className="auth-brand" style={{ marginBottom: "16px" }}>
          <div className="auth-icon-badge" style={{ borderRadius: "50%" }}>
            <span className="material-symbols-outlined" style={{ fontSize: "24px", fontVariationSettings: "'FILL' 1" }}>
              lock_reset
            </span>
          </div>
          <h1 className="auth-title" style={{ fontSize: "24px", marginBottom: "8px" }}>
            Reset your password
          </h1>
          <p className="auth-subtitle" style={{ maxWidth: "340px" }}>
            Choose a strong new password with at least 9 characters.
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

        {/* Success banner */}
        {successMessage && (
          <div className="auth-banner success" style={{ marginBottom: "20px" }}>
            <span className="material-symbols-outlined" style={{ fontSize: "18px" }}>
              check_circle
            </span>
            <div>
              <div style={{ fontWeight: 600, marginBottom: "2px" }}>Password Updated</div>
              <div>{successMessage}</div>
            </div>
          </div>
        )}

        {successMessage ? (
          <button type="button" className="auth-btn-primary" onClick={onNavigateToLogin}>
            <span>Log in with new password</span>
            <span className="material-symbols-outlined" style={{ fontSize: "18px" }}>
              arrow_forward
            </span>
          </button>
        ) : (
          <form className="auth-form" onSubmit={handleSubmit}>
            {/* New Password */}
            <div className="auth-field">
              <label className="auth-label" htmlFor="new-password">
                <span>New password</span>
              </label>
              <div className="auth-input-wrapper">
                <input
                  id="new-password"
                  type={showPassword ? "text" : "password"}
                  className="auth-input has-icon-right"
                  placeholder="Enter new password"
                  value={newPassword}
                  onChange={(e) => setNewPassword(e.target.value)}
                  autoComplete="new-password"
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

              {/* Strength Bars */}
              <div className="auth-strength-meter">
                <div
                  className={`auth-strength-bar ${
                    strength >= 1 ? (strength <= 1 ? "active-weak" : strength <= 3 ? "active-medium" : "active-strong") : ""
                  }`}
                />
                <div
                  className={`auth-strength-bar ${
                    strength >= 2 ? (strength <= 3 ? "active-medium" : "active-strong") : ""
                  }`}
                />
                <div
                  className={`auth-strength-bar ${
                    strength >= 3 ? (strength <= 3 ? "active-medium" : "active-strong") : ""
                  }`}
                />
                <div
                  className={`auth-strength-bar ${
                    strength >= 4 ? "active-strong" : ""
                  }`}
                />
              </div>
              <p className={`auth-micro-hint ${newPassword.length > 0 && !isPasswordLongEnough ? "error" : ""}`}>
                <span className="material-symbols-outlined" style={{ fontSize: "14px" }}>
                  {isPasswordLongEnough ? "check_circle" : "info"}
                </span>
                <span>Minimum 9 characters required.</span>
              </p>
            </div>

            {/* Confirm Password */}
            <div className="auth-field">
              <label className="auth-label" htmlFor="reset-confirm-password">
                <span>Confirm new password</span>
              </label>
              <div className="auth-input-wrapper">
                <input
                  id="reset-confirm-password"
                  type={showConfirmPassword ? "text" : "password"}
                  className="auth-input has-icon-right"
                  placeholder="Confirm new password"
                  value={confirmPassword}
                  onChange={(e) => setConfirmPassword(e.target.value)}
                  autoComplete="new-password"
                  required
                />
                <button
                  type="button"
                  className="auth-input-toggle"
                  onClick={() => setShowConfirmPassword(!showConfirmPassword)}
                  aria-label="Toggle confirm password visibility"
                >
                  <span className="material-symbols-outlined" style={{ fontSize: "18px" }}>
                    {showConfirmPassword ? "visibility_off" : "visibility"}
                  </span>
                </button>
              </div>
              {confirmPassword.length > 0 && !passwordsMatch && (
                <p className="auth-micro-hint error">
                  <span className="material-symbols-outlined" style={{ fontSize: "14px" }}>
                    error
                  </span>
                  <span>Passwords do not match yet.</span>
                </p>
              )}
            </div>

            <button
              type="submit"
              className="auth-btn-primary"
              disabled={isSubmitting || !token || !isPasswordLongEnough || !passwordsMatch}
            >
              <span>{isSubmitting ? "Updating password..." : "Reset password"}</span>
              <span
                className={`material-symbols-outlined ${isSubmitting ? "auth-spin" : ""}`}
                style={{ fontSize: "18px" }}
              >
                {isSubmitting ? "sync" : "check"}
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
        )}
      </div>
    </div>
  );
};
