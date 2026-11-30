import React, { useState } from "react";
import { useAuth } from "../../context/AuthContext";
import "./auth.css";

interface SignUpProps {
  onNavigateToLogin: () => void;
  onNavigateToVerification: (email: string) => void;
}

export const SignUp: React.FC<SignUpProps> = ({
  onNavigateToLogin,
  onNavigateToVerification,
}) => {
  const { register } = useAuth();

  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [showConfirmPassword, setShowConfirmPassword] = useState(false);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  // Email format validation
  const isEmailValid = /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email.trim());

  // Password length validation: strictly > 8 characters (min 9)
  const isPasswordLongEnough = password.length > 8;

  // Password matching validation
  const passwordsMatch = password.length > 0 && password === confirmPassword;

  // Password strength evaluation (score 0-4)
  const getPasswordStrength = (pwd: string) => {
    let score = 0;
    if (pwd.length > 8) score++;
    if (/[A-Z]/.test(pwd)) score++;
    if (/[0-9]/.test(pwd)) score++;
    if (/[^A-Za-z0-9]/.test(pwd)) score++;
    return score;
  };
  const strength = getPasswordStrength(password);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setErrorMessage(null);

    if (!email.trim() || !isEmailValid) {
      setErrorMessage("Please enter a valid email address.");
      return;
    }

    if (!isPasswordLongEnough) {
      setErrorMessage("Password must contain more than 8 characters (minimum 9 characters).");
      return;
    }

    if (password !== confirmPassword) {
      setErrorMessage("Password and confirm password do not match.");
      return;
    }

    setIsSubmitting(true);
    try {
      const res = await register({
        email: email.trim(),
        password,
        confirm_password: confirmPassword,
      });

      if (res.success) {
        onNavigateToVerification(res.data?.email || email.trim());
      } else {
        setErrorMessage(res.error || "Failed to create account. Please try again.");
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
            <span className="material-symbols-outlined" style={{ fontVariationSettings: "'FILL' 1" }}>
              hub
            </span>
          </div>
          <span className="auth-brand-kicker">Multi-Agent System</span>
          <h2 className="auth-brand-title">Orchestra</h2>
        </div>

        {/* Heading & Subtitle */}
        <div className="auth-header">
          <h1 className="auth-title">Create your account</h1>
          <p className="auth-subtitle">
            Get started with Orchestra and turn your ideas into completed tasks.
          </p>
        </div>

        {/* Server error banner */}
        {errorMessage && (
          <div className="auth-banner error" style={{ marginBottom: "16px" }}>
            <span className="material-symbols-outlined" style={{ fontSize: "18px" }}>
              error
            </span>
            <span>{errorMessage}</span>
          </div>
        )}

        {/* Form */}
        <form className="auth-form" onSubmit={handleSubmit}>
          {/* Email field */}
          <div className="auth-field">
            <label className="auth-label" htmlFor="signup-email">
              <span>Email address</span>
              {isEmailValid && (
                <span className="auth-label-hint" style={{ color: "#27B47E" }}>
                  Valid format
                </span>
              )}
            </label>
            <div className="auth-input-wrapper">
              <input
                id="signup-email"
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
            <label className="auth-label" htmlFor="signup-password">
              <span>Password</span>
            </label>
            <div className="auth-input-wrapper">
              <input
                id="signup-password"
                type={showPassword ? "text" : "password"}
                className="auth-input has-icon-right"
                placeholder="Create a password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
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

            {/* Dynamic Strength Meter */}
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
            <p className={`auth-micro-hint ${password.length > 0 && !isPasswordLongEnough ? "error" : ""}`}>
              <span className="material-symbols-outlined" style={{ fontSize: "14px" }}>
                {isPasswordLongEnough ? "check_circle" : "info"}
              </span>
              <span>Must contain more than 8 characters (minimum 9 characters).</span>
            </p>
          </div>

          {/* Confirm Password field */}
          <div className="auth-field">
            <label className="auth-label" htmlFor="signup-confirm-password">
              <span>Confirm password</span>
            </label>
            <div className="auth-input-wrapper">
              <input
                id="signup-confirm-password"
                type={showConfirmPassword ? "text" : "password"}
                className="auth-input has-icon-right"
                placeholder="Confirm your password"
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

          {/* Submit button */}
          <button
            type="submit"
            className="auth-btn-primary"
            disabled={isSubmitting || !isEmailValid || !isPasswordLongEnough || !passwordsMatch}
          >
            <span>{isSubmitting ? "Creating account..." : "Create account"}</span>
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
          Already have an account?
          <button
            type="button"
            className="auth-link"
            onClick={onNavigateToLogin}
            style={{ background: "none", border: "none", font: "inherit", padding: 0 }}
          >
            Log in
          </button>
        </div>
      </div>
    </div>
  );
};
