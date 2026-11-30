import React, { useState } from "react";
import { useAuth } from "../../context/AuthContext";
import { ConversationRecord } from "../../services/tasksApi";

export type NavTab = "workspace" | "tasks" | "conversations" | "settings";

interface SidebarProps {
  currentTab: NavTab;
  onSelectTab: (tab: NavTab) => void;
  onNewTask: () => void;
  conversations: ConversationRecord[];
  activeConversationId: string | null;
  onSelectConversation: (conversationId: string) => void;
  onRenameConversation: (id: string, title: string) => void;
  onDeleteConversation: (id: string) => void;
  loadingConversations?: boolean;
  isOpenMobile?: boolean;
  onCloseMobile?: () => void;
}

function groupConversationsByDate(convs: ConversationRecord[]) {
  const now = new Date();
  const startOfToday = new Date(now.getFullYear(), now.getMonth(), now.getDate()).getTime();
  const oneDayMs = 86400000;

  const groups: { label: string; items: ConversationRecord[] }[] = [
    { label: "Today", items: [] },
    { label: "Yesterday", items: [] },
    { label: "Previous 7 Days", items: [] },
    { label: "Older", items: [] },
  ];

  for (const c of convs) {
    const ts = new Date(c.updated_at).getTime();
    if (ts >= startOfToday) groups[0].items.push(c);
    else if (ts >= startOfToday - oneDayMs) groups[1].items.push(c);
    else if (ts >= startOfToday - 7 * oneDayMs) groups[2].items.push(c);
    else groups[3].items.push(c);
  }

  return groups.filter((g) => g.items.length > 0);
}

export const Sidebar: React.FC<SidebarProps> = ({
  currentTab,
  onSelectTab,
  onNewTask,
  conversations,
  activeConversationId,
  onSelectConversation,
  onRenameConversation,
  onDeleteConversation,
  loadingConversations = false,
  isOpenMobile = false,
  onCloseMobile,
}) => {
  const { user, logout } = useAuth();
  const [showUserMenu, setShowUserMenu] = useState(false);
  const [showWorkspaceMenu, setShowWorkspaceMenu] = useState(false);
  const [editingId, setEditingId] = useState<string | null>(null);
  const [editTitle, setEditTitle] = useState("");
  const [confirmDeleteId, setConfirmDeleteId] = useState<string | null>(null);

  const userInitial = user?.email ? user.email.charAt(0).toUpperCase() : "U";
  const userName = user?.email ? user.email.split("@")[0] : "User";

  const handleNavClick = (tab: NavTab) => {
    onSelectTab(tab);
    onCloseMobile?.();
  };

  const groups = groupConversationsByDate(conversations);

  return (
    <>
      {isOpenMobile && (
        <div
          className="fixed inset-0 bg-black/60 z-40 md:hidden"
          onClick={onCloseMobile}
          aria-hidden="true"
        />
      )}

      <aside
        className={`fixed left-0 top-0 h-full w-[250px] bg-surface-container-low flex flex-col justify-between p-space-md z-50 border-r border-[#30323D]/40 transition-transform duration-200 ${
          isOpenMobile ? "translate-x-0" : "-translate-x-full md:translate-x-0"
        }`}
      >
        {/* Top Section */}
        <div className="flex flex-col gap-space-md min-h-0 flex-1">
          {/* Logo & App Title */}
          <div className="flex items-center justify-between px-space-xs shrink-0">
            <div className="flex items-center gap-space-xs">
              <div className="w-8 h-8 rounded-lg bg-primary-container flex items-center justify-center text-on-primary-container shadow-sm">
                <span className="material-symbols-outlined text-[20px]">neurology</span>
              </div>
              <div className="flex flex-col">
                <span className="font-section-title text-[17px] font-semibold text-on-surface tracking-tight">
                  Orchestra
                </span>
                <span className="text-[10px] text-on-surface-variant font-medium tracking-wider uppercase">
                  Multi-Agent OS
                </span>
              </div>
            </div>
            {onCloseMobile && (
              <button
                type="button"
                onClick={onCloseMobile}
                className="md:hidden p-1 text-on-surface-variant hover:text-on-surface"
                aria-label="Close navigation menu"
              >
                <span className="material-symbols-outlined text-[20px]">close</span>
              </button>
            )}
          </div>

          {/* Workspace Selector */}
          <div className="relative shrink-0">
            <button
              type="button"
              onClick={() => setShowWorkspaceMenu(!showWorkspaceMenu)}
              aria-expanded={showWorkspaceMenu}
              className="w-full flex items-center justify-between px-space-sm py-space-xs rounded-lg bg-surface-container hover:bg-surface-container-high transition-colors text-left group border border-[#30323D]/50"
            >
              <div className="flex items-center gap-space-xs min-w-0">
                <div className="w-2 h-2 rounded-full bg-secondary shrink-0" />
                <span className="font-body-sm text-body-sm text-on-surface truncate font-medium">
                  My Workspace
                </span>
              </div>
              <span className="material-symbols-outlined text-[16px] text-on-surface-variant group-hover:text-on-surface transition-colors shrink-0">
                expand_more
              </span>
            </button>

            {showWorkspaceMenu && (
              <div className="absolute left-0 right-0 mt-1.5 bg-surface-container-high border border-[#30323D] rounded-xl p-1.5 shadow-xl z-50 flex flex-col gap-1">
                <div className="px-2.5 py-1 text-[10px] font-semibold uppercase tracking-wider text-outline">
                  Active Workspace
                </div>
                <button
                  type="button"
                  onClick={() => setShowWorkspaceMenu(false)}
                  className="flex items-center justify-between px-2.5 py-2 rounded-lg bg-surface-container text-[13px] text-on-surface font-medium"
                >
                  <div className="flex items-center gap-2">
                    <span className="w-2 h-2 rounded-full bg-secondary" />
                    <span>Personal Workspace</span>
                  </div>
                  <span className="material-symbols-outlined text-[16px] text-primary">check</span>
                </button>
              </div>
            )}
          </div>

          {/* New Task Action Button */}
          <button
            type="button"
            onClick={() => {
              onNewTask();
              onCloseMobile?.();
            }}
            className="w-full flex items-center justify-center gap-space-xs py-space-xs px-space-md rounded-lg bg-primary-container hover:bg-primary text-on-primary-container hover:text-on-primary font-label-default text-label-default transition-all shadow-sm font-semibold active:scale-[0.98] shrink-0"
          >
            <span className="material-symbols-outlined text-[18px]">add</span>
            <span>New Task</span>
          </button>

          {/* Primary Navigation */}
          <nav className="flex flex-col gap-1 shrink-0" aria-label="Main Navigation">
            <button
              type="button"
              onClick={() => handleNavClick("workspace")}
              className={`w-full flex items-center gap-space-xs px-space-sm py-2 rounded-lg text-left transition-colors font-medium text-[14px] ${
                currentTab === "workspace"
                  ? "bg-surface-container-high text-on-surface font-semibold"
                  : "text-on-surface-variant hover:bg-surface-container hover:text-on-surface"
              }`}
            >
              <span className="material-symbols-outlined text-[20px]">grid_view</span>
              <span>Workspace</span>
            </button>

            <button
              type="button"
              onClick={() => handleNavClick("tasks")}
              className={`w-full flex items-center gap-space-xs px-space-sm py-2 rounded-lg text-left transition-colors font-medium text-[14px] ${
                currentTab === "tasks"
                  ? "bg-surface-container-high text-on-surface font-semibold"
                  : "text-on-surface-variant hover:bg-surface-container hover:text-on-surface"
              }`}
            >
              <span className="material-symbols-outlined text-[20px]">check_box</span>
              <span>Tasks</span>
            </button>

            <button
              type="button"
              onClick={() => handleNavClick("conversations")}
              className={`w-full flex items-center gap-space-xs px-space-sm py-2 rounded-lg text-left transition-colors font-medium text-[14px] ${
                currentTab === "conversations"
                  ? "bg-surface-container-high text-on-surface font-semibold"
                  : "text-on-surface-variant hover:bg-surface-container hover:text-on-surface"
              }`}
            >
              <span className="material-symbols-outlined text-[20px]">chat_bubble</span>
              <span>Conversations</span>
            </button>

            <button
              type="button"
              onClick={() => handleNavClick("settings")}
              className={`w-full flex items-center gap-space-xs px-space-sm py-2 rounded-lg text-left transition-colors font-medium text-[14px] ${
                currentTab === "settings"
                  ? "bg-surface-container-high text-on-surface font-semibold"
                  : "text-on-surface-variant hover:bg-surface-container hover:text-on-surface"
              }`}
            >
              <span className="material-symbols-outlined text-[20px]">settings</span>
              <span>Settings</span>
            </button>
          </nav>

          {/* Persistent Conversation History */}
          <div className="flex flex-col min-h-0 flex-1 pt-2 border-t border-[#30323D]/40">
            <div className="px-2 pb-1.5 flex items-center justify-between">
              <span className="text-[11px] font-semibold uppercase tracking-wider text-outline">
                Recent Chats
              </span>
            </div>

            <div className="flex-1 overflow-y-auto pr-1 flex flex-col gap-3">
              {loadingConversations ? (
                <div className="px-2 py-2 text-[12px] text-on-surface-variant">
                  Loading history...
                </div>
              ) : groups.length === 0 ? (
                <div className="px-2 py-2 text-[12px] text-outline">
                  No previous conversations yet.
                </div>
              ) : (
                groups.map((group) => (
                  <div key={group.label} className="flex flex-col gap-0.5">
                    <span className="px-2 py-0.5 text-[10px] font-medium text-outline uppercase tracking-wider">
                      {group.label}
                    </span>
                    {group.items.map((c) => {
                      const isActive =
                        currentTab === "conversations" && activeConversationId === c.id;

                      if (editingId === c.id) {
                        return (
                          <div key={c.id} className="px-1.5 py-1 flex items-center gap-1">
                            <input
                              type="text"
                              value={editTitle}
                              onChange={(e) => setEditTitle(e.target.value)}
                              onKeyDown={(e) => {
                                if (e.key === "Enter" && editTitle.trim()) {
                                  onRenameConversation(c.id, editTitle.trim());
                                  setEditingId(null);
                                } else if (e.key === "Escape") {
                                  setEditingId(null);
                                }
                              }}
                              autoFocus
                              className="flex-1 min-w-0 bg-surface-container-lowest text-on-surface text-[12px] px-2 py-1 rounded border border-primary outline-none"
                            />
                            <button
                              type="button"
                              onClick={() => {
                                if (editTitle.trim()) {
                                  onRenameConversation(c.id, editTitle.trim());
                                }
                                setEditingId(null);
                              }}
                              className="text-secondary p-0.5"
                              title="Save"
                            >
                              <span className="material-symbols-outlined text-[15px]">check</span>
                            </button>
                          </div>
                        );
                      }

                      if (confirmDeleteId === c.id) {
                        return (
                          <div
                            key={c.id}
                            className="px-2 py-1.5 rounded-lg bg-error-container/20 border border-error/30 flex items-center justify-between gap-1"
                          >
                            <span className="text-[11px] text-error truncate">Delete chat?</span>
                            <div className="flex items-center gap-1 shrink-0">
                              <button
                                type="button"
                                onClick={() => {
                                  onDeleteConversation(c.id);
                                  setConfirmDeleteId(null);
                                }}
                                className="px-1.5 py-0.5 rounded bg-error text-on-error text-[10px] font-semibold"
                              >
                                Yes
                              </button>
                              <button
                                type="button"
                                onClick={() => setConfirmDeleteId(null)}
                                className="px-1.5 py-0.5 rounded bg-surface-container text-[10px] text-on-surface-variant"
                              >
                                No
                              </button>
                            </div>
                          </div>
                        );
                      }

                      return (
                        <div
                          key={c.id}
                          className={`group flex items-center justify-between px-2 py-1.5 rounded-lg cursor-pointer transition-colors ${
                            isActive
                              ? "bg-surface-container-high text-on-surface font-medium"
                              : "text-on-surface-variant hover:bg-surface-container hover:text-on-surface"
                          }`}
                          onClick={() => {
                            onSelectConversation(c.id);
                            onCloseMobile?.();
                          }}
                        >
                          <span className="text-[12px] truncate pr-1">{c.title}</span>
                          <div
                            className="hidden group-hover:flex items-center gap-0.5 shrink-0"
                            onClick={(e) => e.stopPropagation()}
                          >
                            <button
                              type="button"
                              onClick={() => {
                                setEditingId(c.id);
                                setEditTitle(c.title);
                              }}
                              className="p-0.5 rounded hover:text-primary"
                              title="Rename conversation"
                            >
                              <span className="material-symbols-outlined text-[14px]">edit</span>
                            </button>
                            <button
                              type="button"
                              onClick={() => setConfirmDeleteId(c.id)}
                              className="p-0.5 rounded hover:text-error"
                              title="Delete conversation"
                            >
                              <span className="material-symbols-outlined text-[14px]">delete</span>
                            </button>
                          </div>
                        </div>
                      );
                    })}
                  </div>
                ))
              )}
            </div>
          </div>
        </div>

        {/* User Profile & Logout Area */}
        <div className="pt-space-md border-t border-[#30323D]/50 relative shrink-0">
          <button
            type="button"
            onClick={() => setShowUserMenu(!showUserMenu)}
            aria-expanded={showUserMenu}
            className="w-full flex items-center justify-between p-space-xs rounded-lg hover:bg-surface-container transition-colors group cursor-pointer text-left"
          >
            <div className="flex items-center gap-space-xs min-w-0">
              <div className="w-8 h-8 rounded-full bg-primary-container flex items-center justify-center shrink-0 text-on-primary-container font-semibold text-[13px]">
                {userInitial}
              </div>
              <div className="flex flex-col min-w-0">
                <span className="font-label-default text-label-default text-on-surface truncate font-medium">
                  {userName}
                </span>
                <span className="font-label-muted text-[11px] text-on-surface-variant truncate">
                  {user?.email}
                </span>
              </div>
            </div>
            <span className="material-symbols-outlined text-[16px] text-on-surface-variant group-hover:text-on-surface transition-colors shrink-0">
              unfold_more
            </span>
          </button>

          {showUserMenu && (
            <div className="absolute bottom-16 left-0 right-0 bg-surface-container-high border border-[#30323D] rounded-xl p-1.5 shadow-2xl flex flex-col gap-1 z-50">
              <button
                type="button"
                onClick={() => {
                  setShowUserMenu(false);
                  handleNavClick("settings");
                }}
                className="flex items-center gap-2 px-3 py-2 rounded-lg text-[13px] text-on-surface hover:bg-surface-container-highest transition-colors w-full text-left"
              >
                <span className="material-symbols-outlined text-[16px]">manage_accounts</span>
                <span>Account Settings</span>
              </button>
              <div className="h-[1px] bg-[#30323D] my-0.5" />
              <button
                type="button"
                onClick={() => {
                  setShowUserMenu(false);
                  logout();
                }}
                className="flex items-center gap-2 px-3 py-2 rounded-lg text-[13px] text-error hover:bg-error-container/30 transition-colors w-full text-left"
              >
                <span className="material-symbols-outlined text-[16px]">logout</span>
                <span>Sign out</span>
              </button>
            </div>
          )}
        </div>
      </aside>
    </>
  );
};
