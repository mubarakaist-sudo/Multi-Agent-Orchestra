import React, { useState, useEffect } from "react";
import { useAuth } from "../../context/AuthContext";

const PREFS_KEY = "mao_user_prefs";

interface UserPrefs {
  displayName?: string;
  tone?: "detailed" | "concise" | "executive";
  notifications?: boolean;
}

export const SettingsView: React.FC = () => {
  const { user, logout } = useAuth();
  const [activeTab, setActiveTab] = useState<"general" | "appearance" | "account">("general");

  const defaultName = user?.email ? user.email.split("@")[0] : "User";
  const [displayName, setDisplayName] = useState(defaultName);
  const email = user?.email || "";
  const [tone, setTone] = useState<"detailed" | "concise" | "executive">("detailed");
  const [notifications, setNotifications] = useState(true);
  const [savedNotice, setSavedNotice] = useState(false);

  useEffect(() => {
    try {
      const raw = localStorage.getItem(PREFS_KEY);
      if (raw) {
        const parsed: UserPrefs = JSON.parse(raw);
        if (parsed.displayName) setDisplayName(parsed.displayName);
        if (parsed.tone) setTone(parsed.tone);
        if (typeof parsed.notifications === "boolean") setNotifications(parsed.notifications);
      }
    } catch {
      // Ignore storage parse error
    }
  }, []);

  const persistPrefs = (next: Partial<UserPrefs>) => {
    try {
      const current: UserPrefs = { displayName, tone, notifications, ...next };
      localStorage.setItem(PREFS_KEY, JSON.stringify(current));
    } catch {
      // Ignore storage error
    }
    setSavedNotice(true);
    setTimeout(() => setSavedNotice(false), 2500);
  };

  return (
    <div className="w-full max-w-5xl mx-auto px-space-md sm:px-space-xl py-space-xl flex flex-col gap-space-xl">
      {/* Header Block */}
      <div className="flex flex-col gap-1">
        <div className="flex items-center gap-space-xs text-on-surface-variant font-mono text-[11px]">
          <span>PREFERENCES</span>
          <span className="text-outline">/</span>
          <span className="text-primary font-medium">WORKSPACE</span>
        </div>
        <div className="flex items-baseline justify-between flex-wrap gap-space-sm">
          <h1 className="text-[28px] leading-[36px] font-semibold text-on-surface tracking-tight">
            Settings
          </h1>
          {savedNotice && (
            <div className="flex items-center gap-1.5 text-secondary font-mono text-[11px] bg-surface-container px-space-sm py-1 rounded-full border border-secondary/30">
              <span className="w-1.5 h-1.5 rounded-full bg-secondary" />
              <span>CHANGES SAVED</span>
            </div>
          )}
        </div>
        <p className="text-[14px] text-on-surface-variant max-w-2xl">
          Manage your account preferences and workspace experience.
        </p>
      </div>

      {/* Segmented Tab Navigation */}
      <div className="bg-surface-container-lowest p-1 rounded-xl flex items-center gap-1 w-fit border border-[#30323D]/50">
        <button
          type="button"
          onClick={() => setActiveTab("general")}
          className={`px-space-md py-1.5 rounded-lg text-[13px] font-medium transition-all flex items-center gap-1.5 ${
            activeTab === "general"
              ? "bg-surface-container-high text-on-surface shadow-sm font-semibold"
              : "text-on-surface-variant hover:text-on-surface hover:bg-surface-container"
          }`}
        >
          <span className="material-symbols-outlined text-[16px]">tune</span>
          <span>General</span>
        </button>

        <button
          type="button"
          onClick={() => setActiveTab("appearance")}
          className={`px-space-md py-1.5 rounded-lg text-[13px] font-medium transition-all flex items-center gap-1.5 ${
            activeTab === "appearance"
              ? "bg-surface-container-high text-on-surface shadow-sm font-semibold"
              : "text-on-surface-variant hover:text-on-surface hover:bg-surface-container"
          }`}
        >
          <span className="material-symbols-outlined text-[16px]">palette</span>
          <span>Appearance</span>
        </button>

        <button
          type="button"
          onClick={() => setActiveTab("account")}
          className={`px-space-md py-1.5 rounded-lg text-[13px] font-medium transition-all flex items-center gap-1.5 ${
            activeTab === "account"
              ? "bg-surface-container-high text-on-surface shadow-sm font-semibold"
              : "text-on-surface-variant hover:text-on-surface hover:bg-surface-container"
          }`}
        >
          <span className="material-symbols-outlined text-[16px]">person</span>
          <span>Account</span>
        </button>
      </div>

      {/* TAB 1: GENERAL */}
      {activeTab === "general" && (
        <section className="flex flex-col gap-space-lg">
          {/* Workspace Details Card */}
          <div className="bg-surface-container-low rounded-xl p-space-lg flex flex-col gap-space-md border border-[#30323D]/50 shadow-sm">
            <div>
              <h2 className="text-[16px] font-semibold text-on-surface">Workspace & Profile</h2>
              <p className="text-[13px] text-on-surface-variant mt-1">
                Your display name and notification contact address.
              </p>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-space-md pt-space-xs">
              <div className="flex flex-col gap-1.5">
                <label className="text-[12px] font-medium text-on-surface-variant">
                  Display Name
                </label>
                <input
                  type="text"
                  value={displayName}
                  onChange={(e) => setDisplayName(e.target.value)}
                  className="w-full bg-surface-container-lowest text-on-surface text-[14px] px-space-md py-2 rounded-lg outline-none border border-[#30323D]/50 focus:border-primary transition-colors"
                />
              </div>

              <div className="flex flex-col gap-1.5">
                <label className="text-[12px] font-medium text-on-surface-variant">
                  Email Address
                </label>
                <input
                  type="email"
                  value={email}
                  disabled
                  className="w-full bg-surface-container-lowest text-on-surface text-[14px] px-space-md py-2 rounded-lg outline-none border border-[#30323D]/30 opacity-70 cursor-not-allowed"
                />
              </div>
            </div>

            <div className="flex justify-end pt-space-xs">
              <button
                type="button"
                onClick={() => persistPrefs({ displayName })}
                className="px-space-md py-2 bg-primary-container text-on-primary-container hover:bg-primary hover:text-on-primary rounded-lg text-[13px] font-semibold transition-colors flex items-center justify-center gap-1.5 shadow-sm"
              >
                <span className="material-symbols-outlined text-[16px]">check</span>
                <span>Save Profile</span>
              </button>
            </div>
          </div>

          {/* Task Tone */}
          <div className="bg-surface-container-low rounded-xl p-space-lg flex flex-col gap-space-md border border-[#30323D]/50 shadow-sm">
            <div>
              <h2 className="text-[16px] font-semibold text-on-surface">Default Task Tone</h2>
              <p className="text-[13px] text-on-surface-variant mt-1">
                Configure how synthesis summaries and task completions format their output.
              </p>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-3 gap-space-sm pt-space-xs">
              {(
                [
                  {
                    id: "detailed",
                    title: "Detailed & Structured",
                    desc: "Comprehensive reports, structured tables, and step-by-step breakdowns.",
                  },
                  {
                    id: "concise",
                    title: "Concise & Direct",
                    desc: "Key metrics first, brief action items, and minimal verbose context.",
                  },
                  {
                    id: "executive",
                    title: "Executive Brief",
                    desc: "High-level outcome overviews, ROI signals, and strategic decision blocks.",
                  },
                ] as const
              ).map((option) => (
                <label
                  key={option.id}
                  onClick={() => {
                    setTone(option.id);
                    persistPrefs({ tone: option.id });
                  }}
                  className={`relative flex flex-col p-space-md rounded-xl transition-colors cursor-pointer border ${
                    tone === option.id
                      ? "bg-surface-container border-primary/50 shadow-sm"
                      : "bg-surface-container-lowest border-[#30323D]/40 hover:bg-surface-container"
                  }`}
                >
                  <div className="flex items-center justify-between">
                    <span className="text-[13px] font-semibold text-on-surface">{option.title}</span>
                    <span
                      className={`w-4 h-4 rounded-full flex items-center justify-center ${
                        tone === option.id ? "bg-primary-container" : "bg-surface-container"
                      }`}
                    >
                      {tone === option.id && (
                        <span className="w-1.5 h-1.5 rounded-full bg-surface-container-lowest" />
                      )}
                    </span>
                  </div>
                  <p className="text-[12px] text-on-surface-variant mt-2">{option.desc}</p>
                </label>
              ))}
            </div>
          </div>

          {/* Notifications Card */}
          <div className="bg-surface-container-low rounded-xl p-space-lg flex items-center justify-between gap-space-md border border-[#30323D]/50 shadow-sm">
            <div className="flex items-start gap-space-md">
              <div className="w-10 h-10 rounded-lg bg-surface-container flex items-center justify-center text-primary shrink-0 mt-0.5 border border-[#30323D]/40">
                <span className="material-symbols-outlined text-[20px]">notifications_active</span>
              </div>
              <div>
                <h2 className="text-[16px] font-semibold text-on-surface">Email Notifications</h2>
                <p className="text-[13px] text-on-surface-variant mt-0.5">
                  Send an email alert immediately when an assigned task or workflow finishes.
                </p>
              </div>
            </div>

            <button
              type="button"
              role="switch"
              aria-checked={notifications}
              aria-label="Toggle email notifications"
              onClick={() => {
                const next = !notifications;
                setNotifications(next);
                persistPrefs({ notifications: next });
              }}
              className={`w-11 h-6 rounded-full transition-colors relative p-0.5 ${
                notifications ? "bg-primary-container" : "bg-surface-container-highest"
              }`}
            >
              <div
                className={`w-5 h-5 rounded-full bg-white transition-transform ${
                  notifications ? "translate-x-5" : "translate-x-0"
                }`}
              />
            </button>
          </div>
        </section>
      )}

      {/* TAB 2: APPEARANCE */}
      {activeTab === "appearance" && (
        <section className="flex flex-col gap-space-lg">
          <div className="bg-surface-container-low rounded-xl p-space-lg flex flex-col gap-space-md border border-[#30323D]/50 shadow-sm">
            <div>
              <h2 className="text-[16px] font-semibold text-on-surface">Interface Theme</h2>
              <p className="text-[13px] text-on-surface-variant mt-1">
                Select your preferred visual profile for maximum focus and clarity.
              </p>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-space-md pt-space-xs">
              <div className="relative bg-surface-container-lowest rounded-xl p-space-md flex flex-col gap-space-sm border border-primary/40 shadow-sm">
                <div className="h-28 rounded-lg bg-surface flex flex-col justify-between p-space-sm overflow-hidden border border-[#30323D]/50">
                  <div className="flex items-center justify-between">
                    <span className="w-12 h-2 rounded bg-surface-container-high" />
                    <span className="w-3 h-3 rounded bg-primary" />
                  </div>
                  <div className="space-y-1.5">
                    <div className="w-full h-2 rounded bg-surface-container" />
                    <div className="w-3/4 h-2 rounded bg-surface-container" />
                  </div>
                </div>
                <div className="flex items-center justify-between pt-1">
                  <div className="flex flex-col">
                    <span className="text-[13px] font-semibold text-on-surface">Dark Theme</span>
                    <span className="text-[10px] text-secondary font-mono font-medium">ACTIVE</span>
                  </div>
                  <span className="w-5 h-5 rounded-full bg-primary-container flex items-center justify-center text-on-primary-container">
                    <span className="material-symbols-outlined text-[14px]">check</span>
                  </span>
                </div>
              </div>
            </div>
          </div>
        </section>
      )}

      {/* TAB 3: ACCOUNT */}
      {activeTab === "account" && (
        <section className="flex flex-col gap-space-lg">
          <div className="bg-surface-container-low rounded-xl p-space-lg flex flex-col gap-space-md border border-[#30323D]/50 shadow-sm">
            <div>
              <h2 className="text-[16px] font-semibold text-on-surface">Account Management</h2>
              <p className="text-[13px] text-on-surface-variant mt-1">
                Signed in as <strong className="text-on-surface">{user?.email}</strong>
              </p>
            </div>

            <div className="pt-space-md border-t border-[#30323D]/40 flex items-center justify-between">
              <div>
                <span className="text-[14px] font-semibold text-on-surface block">
                  Sign out of all sessions
                </span>
                <span className="text-[12px] text-on-surface-variant">
                  Terminates your active server-managed authentication session.
                </span>
              </div>
              <button
                type="button"
                onClick={logout}
                className="px-4 py-2 bg-error-container/30 text-error hover:bg-error hover:text-white rounded-lg text-[13px] font-semibold transition-all border border-error/30"
              >
                Sign out
              </button>
            </div>
          </div>
        </section>
      )}
    </div>
  );
};
