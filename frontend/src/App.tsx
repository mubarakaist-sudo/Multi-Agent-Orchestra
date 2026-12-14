import React, { useState, useEffect, useCallback } from "react";
import { AuthProvider, useAuth } from "./context/AuthContext";
import { Login } from "./components/auth/Login";
import { SignUp } from "./components/auth/SignUp";
import { EmailVerification } from "./components/auth/EmailVerification";
import { ForgotPassword } from "./components/auth/ForgotPassword";
import { ResetPassword } from "./components/auth/ResetPassword";
import { Sidebar, NavTab } from "./components/workspace/Sidebar";
import { TopHeader } from "./components/workspace/TopHeader";
import { WorkspaceHome } from "./components/workspace/WorkspaceHome";
import { ActiveTaskView } from "./components/workspace/ActiveTaskView";
import { CompletedTaskView } from "./components/workspace/CompletedTaskView";
import { FailedTaskView } from "./components/workspace/FailedTaskView";
import { TasksListView } from "./components/workspace/TasksListView";
import { ConversationsView } from "./components/workspace/ConversationsView";
import { SettingsView } from "./components/workspace/SettingsView";
import { GlobalSearchModal } from "./components/workspace/GlobalSearchModal";
import {
  fetchTask,
  fetchRecentConversations,
  renameConversation,
  deleteConversation,
  TaskRecord,
  ConversationRecord,
} from "./services/tasksApi";
import "./App.css";

type AuthView = "login" | "signup" | "email_verification" | "forgot_password" | "reset_password";
type TaskScreen = "home" | "active" | "completed" | "failed";

const TAB_STORAGE_KEY = "mao_active_tab";
const CONV_STORAGE_KEY = "mao_active_conv_id";

function getInitialAuthView(): AuthView {
  const path = window.location.pathname.toLowerCase();
  const params = new URLSearchParams(window.location.search);
  if (
    path.includes("reset-password") ||
    (params.get("mode") === "resetPassword" && (params.has("oobCode") || params.has("token")))
  ) {
    return "reset_password";
  }
  return "login";
}

const WorkspaceApp: React.FC = () => {
  const [activeTab, setActiveTab] = useState<NavTab>(() => {
    const saved = sessionStorage.getItem(TAB_STORAGE_KEY) as NavTab | null;
    return saved && ["workspace", "tasks", "conversations", "settings"].includes(saved)
      ? saved
      : "workspace";
  });
  const [taskScreen, setTaskScreen] = useState<TaskScreen>("home");
  const [activeTaskId, setActiveTaskId] = useState<string | null>(null);
  const [selectedTask, setSelectedTask] = useState<TaskRecord | null>(null);
  const [searchOpen, setSearchOpen] = useState(false);
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);

  // Persistent Conversations State
  const [conversations, setConversations] = useState<ConversationRecord[]>([]);
  const [loadingConversations, setLoadingConversations] = useState(true);
  const [activeConversationId, setActiveConversationId] = useState<string | null>(() =>
    sessionStorage.getItem(CONV_STORAGE_KEY)
  );

  const loadConversations = useCallback(async () => {
    try {
      const list = await fetchRecentConversations(50);
      setConversations(list);
    } finally {
      setLoadingConversations(false);
    }
  }, []);

  useEffect(() => {
    loadConversations();
  }, [loadConversations]);

  useEffect(() => {
    sessionStorage.setItem(TAB_STORAGE_KEY, activeTab);
  }, [activeTab]);

  useEffect(() => {
    if (activeConversationId) {
      sessionStorage.setItem(CONV_STORAGE_KEY, activeConversationId);
    } else {
      sessionStorage.removeItem(CONV_STORAGE_KEY);
    }
  }, [activeConversationId]);

  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        setSearchOpen((prev) => !prev);
      }
    };
    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, []);

  const handleNewTask = () => {
    setActiveTab("workspace");
    setTaskScreen("home");
    setActiveTaskId(null);
    setSelectedTask(null);
    setActiveConversationId(null); // clear any existing conversation context
  };

  const handleTaskDispatched = (task: TaskRecord) => {
    setActiveTaskId(task.task_id);
    if (task.conversation_id) {
      setActiveConversationId(task.conversation_id);
    }
    setActiveTab("workspace");
    if (task.status === "completed") {
      setSelectedTask(task);
      setTaskScreen("completed");
      loadConversations();
    } else if (task.status === "failed" || task.status === "cancelled") {
      setSelectedTask(task);
      setTaskScreen("failed");
      loadConversations();
    } else {
      setTaskScreen("active");
      loadConversations();
    }
  };

  const handleTaskCompleted = useCallback(
    (task: TaskRecord) => {
      setSelectedTask(task);
      setTaskScreen("completed");
      if (task.conversation_id) {
        setActiveConversationId(task.conversation_id);
      }
      loadConversations();
    },
    [loadConversations]
  );

  const handleTaskFailed = useCallback(
    (task: TaskRecord) => {
      setSelectedTask(task);
      setTaskScreen("failed");
      if (task.conversation_id) {
        setActiveConversationId(task.conversation_id);
      }
      loadConversations();
    },
    [loadConversations]
  );

  const handleSelectTask = async (taskId: string) => {
    try {
      const task = await fetchTask(taskId);
      setSelectedTask(task);
      setActiveTaskId(taskId);
      setActiveConversationId(task.conversation_id);
      if (task.status === "completed") {
        setTaskScreen("completed");
      } else if (task.status === "failed") {
        setTaskScreen("failed");
      } else {
        setTaskScreen("active");
      }
      setActiveTab("workspace");
    } catch (err) {
      console.error("Failed to select task:", err);
    }
  };

  const handleSelectConversation = (convId: string) => {
    setActiveConversationId(convId);
    setActiveTab("conversations");
  };

  const handleRenameConversation = async (id: string, title: string) => {
    try {
      await renameConversation(id, title);
      loadConversations();
    } catch (err) {
      console.error("Rename failed:", err);
    }
  };

  const handleDeleteConversation = async (id: string) => {
    try {
      await deleteConversation(id);
      if (activeConversationId === id) {
        setActiveConversationId(null);
      }
      loadConversations();
    } catch (err) {
      console.error("Delete failed:", err);
    }
  };

  let breadcrumbTitle = "Overview";
  if (activeTab === "workspace") {
    if (taskScreen === "active") breadcrumbTitle = "Active Run";
    else if (taskScreen === "completed") breadcrumbTitle = "Completed Result";
    else if (taskScreen === "failed") breadcrumbTitle = "Task Interrupted";
  } else if (activeTab === "tasks") {
    breadcrumbTitle = "Tasks";
  } else if (activeTab === "conversations") {
    breadcrumbTitle = "Conversations";
  } else if (activeTab === "settings") {
    breadcrumbTitle = "Settings";
  }

  return (
    <div className="min-h-screen bg-background text-on-surface flex">
      <Sidebar
        currentTab={activeTab}
        onSelectTab={(tab) => {
          setActiveTab(tab);
          if (tab === "workspace" && taskScreen !== "home") {
            setTaskScreen("home");
          }
        }}
        onNewTask={handleNewTask}
        conversations={conversations}
        activeConversationId={activeConversationId}
        onSelectConversation={handleSelectConversation}
        onRenameConversation={handleRenameConversation}
        onDeleteConversation={handleDeleteConversation}
        loadingConversations={loadingConversations}
        isOpenMobile={mobileMenuOpen}
        onCloseMobile={() => setMobileMenuOpen(false)}
      />

      <div className="md:pl-[250px] min-h-screen flex flex-col flex-1 bg-background w-full">
        <TopHeader
          breadcrumbTitle={breadcrumbTitle}
          onOpenSearch={() => setSearchOpen(true)}
          onOpenMobileMenu={() => setMobileMenuOpen(true)}
        />

        <main className="w-full pt-14 bg-background flex-1 flex flex-col">
          {activeTab === "workspace" && (
            <>
              {taskScreen === "home" && (
                <WorkspaceHome
                  onTaskDispatched={handleTaskDispatched}
                  onSelectTask={handleSelectTask}
                  onViewAllTasks={() => setActiveTab("tasks")}
                  activeConversationId={activeConversationId}
                />
              )}
              {taskScreen === "active" && activeTaskId && (
                <ActiveTaskView
                  taskId={activeTaskId}
                  onTaskCompleted={handleTaskCompleted}
                  onTaskFailed={handleTaskFailed}
                  onBackToWorkspace={handleNewTask}
                />
              )}
              {taskScreen === "completed" && selectedTask && (
                <CompletedTaskView
                  task={selectedTask}
                  onFollowUpDispatched={handleTaskDispatched}
                  onNewTask={handleNewTask}
                  onBackToWorkspace={handleNewTask}
                />
              )}
              {taskScreen === "failed" && selectedTask && (
                <FailedTaskView
                  task={selectedTask}
                  onRetryDispatched={handleTaskDispatched}
                  onNewTask={handleNewTask}
                  onBackToWorkspace={handleNewTask}
                />
              )}
            </>
          )}

          {activeTab === "tasks" && (
            <TasksListView onSelectTask={handleSelectTask} onNewTask={handleNewTask} />
          )}

          {activeTab === "conversations" && (
            <ConversationsView
              conversations={conversations}
              selectedId={activeConversationId}
              onSelectId={setActiveConversationId}
              onConversationsChanged={loadConversations}
            />
          )}

          {activeTab === "settings" && <SettingsView />}
        </main>
      </div>

      <GlobalSearchModal
        isOpen={searchOpen}
        onClose={() => setSearchOpen(false)}
        onSelectTask={handleSelectTask}
        onSelectConversation={handleSelectConversation}
      />
    </div>
  );
};

const AppContent: React.FC = () => {
  const { user, isLoading } = useAuth();
  const [currentView, setCurrentView] = useState<AuthView>(getInitialAuthView);
  const [verificationEmail, setVerificationEmail] = useState<string>("");

  if (isLoading) {
    return (
      <div
        style={{
          minHeight: "100vh",
          backgroundColor: "#101116",
          display: "flex",
          flexDirection: "column",
          alignItems: "center",
          justifyContent: "center",
          color: "#F4F4F5",
          fontFamily: "'Inter', sans-serif",
          gap: "12px",
        }}
      >
        <span
          className="material-symbols-outlined auth-spin"
          style={{ fontSize: "36px", color: "#7969EF" }}
        >
          progress_activity
        </span>
        <div style={{ fontSize: "14px", color: "#A1A1AA" }}>
          Connecting to Multi-Agent Orchestra...
        </div>
      </div>
    );
  }

  if (currentView === "reset_password") {
    return (
      <ResetPassword
        onNavigateToLogin={() => {
          window.history.replaceState({}, "", "/");
          setCurrentView("login");
        }}
      />
    );
  }

  if (user) {
    return <WorkspaceApp />;
  }

  switch (currentView) {
    case "signup":
      return (
        <SignUp
          onNavigateToLogin={() => setCurrentView("login")}
          onNavigateToVerification={(email) => {
            setVerificationEmail(email);
            setCurrentView("email_verification");
          }}
        />
      );

    case "email_verification":
      return (
        <EmailVerification
          email={verificationEmail}
          onNavigateToLogin={() => setCurrentView("login")}
        />
      );

    case "forgot_password":
      return <ForgotPassword onNavigateToLogin={() => setCurrentView("login")} />;

    case "login":
    default:
      return (
        <Login
          onNavigateToSignUp={() => setCurrentView("signup")}
          onNavigateToForgotPassword={() => setCurrentView("forgot_password")}
          onNavigateToVerification={(email) => {
            setVerificationEmail(email);
            setCurrentView("email_verification");
          }}
          onLoginSuccess={() => {}}
        />
      );
  }
};

export const App: React.FC = () => {
  return (
    <AuthProvider>
      <AppContent />
    </AuthProvider>
  );
};

export default App;
