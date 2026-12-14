import React, { useState } from "react";
import { submitTask, TaskRecord } from "../../services/tasksApi";

interface FailedTaskViewProps {
  task: TaskRecord;
  onRetryDispatched: (task: TaskRecord) => void;
  onNewTask: () => void;
  onBackToWorkspace: () => void;
}

export const FailedTaskView: React.FC<FailedTaskViewProps> = ({
  task,
  onRetryDispatched,
  onNewTask,
  onBackToWorkspace,
}) => {
  const [retrying, setRetrying] = useState(false);
  const [retryError, setRetryError] = useState<string | null>(null);
  const [copied, setCopied] = useState(false);

  const handleCopyPrompt = () => {
    navigator.clipboard?.writeText(task.goal)?.catch(() => {});
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  const handleRetry = async () => {
    if (retrying) return;
    setRetrying(true);
    setRetryError(null);
    try {
      const newTask = await submitTask(task.goal, task.conversation_id);
      onRetryDispatched(newTask);
    } catch (err: any) {
      setRetryError(err?.message || "Failed to retry task. Please try again.");
      setRetrying(false);
    }
  };

  return (
    <div className="w-full max-w-5xl mx-auto px-space-md py-space-xl space-y-space-lg">
      {/* Top Breadcrumb & Status Tag */}
      <div className="flex flex-wrap items-center justify-between gap-space-sm">
        <nav className="flex items-center gap-space-xs text-on-surface-variant text-[13px]">
          <button
            type="button"
            onClick={onBackToWorkspace}
            className="hover:text-on-surface transition-colors flex items-center gap-1 font-medium"
          >
            <span className="material-symbols-outlined text-[16px]">check_circle</span>
            <span>Tasks</span>
          </button>
          <span className="text-outline-variant">/</span>
          <span className="text-on-surface font-semibold">Failed Run</span>
          <span className="text-outline-variant">/</span>
          <span className="font-mono text-[11px] text-on-surface-variant bg-surface-container-high px-2 py-0.5 rounded border border-[#30323D]">
            {task.task_id.slice(-8).toUpperCase()}
          </span>
        </nav>

        <div className="flex items-center gap-space-xs bg-error-container/30 px-space-sm py-1 rounded-full border border-error/20">
          <span className="w-1.5 h-1.5 rounded-full bg-error animate-pulse" />
          <span className="font-mono text-[11px] uppercase tracking-wider text-error font-medium">
            Halted
          </span>
        </div>
      </div>

      {/* Header Section */}
      <div className="space-y-1">
        <div className="flex items-center gap-space-xs text-primary text-[11px] font-semibold uppercase tracking-wider">
          <span className="material-symbols-outlined text-[14px]">error_circle_rounded</span>
          <span>Run Interrupted</span>
        </div>
        <h1 className="text-[28px] leading-[36px] font-semibold text-on-surface tracking-tight">
          We couldn't complete this task
        </h1>
        <p className="text-[14px] text-on-surface-variant max-w-2xl">
          Something went wrong while working on your request. Don't worry—your prompt and context are preserved.
        </p>
      </div>

      {/* Context Card: Original User Prompt */}
      <div className="bg-surface-container-low rounded-xl p-space-md relative overflow-hidden border border-[#30323D]/50 shadow-sm">
        <div className="flex items-start justify-between gap-space-md">
          <div className="space-y-1">
            <div className="flex items-center gap-space-xs text-on-surface-variant text-[11px] font-semibold uppercase tracking-wider">
              <span className="material-symbols-outlined text-[16px] text-primary">chat_paste_go</span>
              <span>Original Request</span>
            </div>
            <p className="text-[15px] text-on-surface font-medium leading-relaxed max-w-3xl">
              {task.goal}
            </p>
          </div>
          <button
            type="button"
            onClick={handleCopyPrompt}
            className="shrink-0 flex items-center gap-1.5 px-space-sm py-1.5 rounded-lg bg-surface-container-high hover:bg-surface-container-highest text-on-surface-variant hover:text-on-surface text-[12px] font-medium transition-all border border-[#30323D]/60 shadow-sm"
          >
            <span className="material-symbols-outlined text-[16px]">
              {copied ? "check" : "content_copy"}
            </span>
            <span>{copied ? "Copied" : "Copy prompt"}</span>
          </button>
        </div>
      </div>

      {/* Main Error Banner & Actions */}
      <div className="bg-surface-container rounded-xl p-space-lg space-y-space-lg border border-[#30323D] shadow-md">
        <div className="flex flex-col sm:flex-row items-start gap-space-md bg-surface-container-high p-space-md rounded-lg border border-[#30323D]/60">
          <div className="w-10 h-10 rounded-lg bg-error-container/40 flex items-center justify-center text-error shrink-0">
            <span className="material-symbols-outlined text-[24px]">flag</span>
          </div>
          <div className="space-y-1 flex-1">
            <h2 className="text-[16px] text-on-surface font-semibold">
              Task halted during execution
            </h2>
            <p className="text-[14px] text-on-surface-variant max-w-2xl leading-relaxed">
              {task.error_message ||
                "An unexpected condition occurred while generating the output. Your workspace and context remain safe. You can retry with a single click."}
            </p>
          </div>
        </div>

        {/* Retry Error Banner */}
        {retryError && (
          <div className="px-space-md py-space-xs rounded-lg bg-error/10 border border-error/30 text-error text-[13px] flex items-center gap-2">
            <span className="material-symbols-outlined text-[16px]">error</span>
            <span>{retryError}</span>
          </div>
        )}

        {/* Action Buttons */}
        <div className="flex items-center gap-space-sm pt-space-xs">
          <button
            type="button"
            disabled={retrying}
            onClick={handleRetry}
            className="flex items-center gap-2 px-space-lg py-2.5 bg-primary-container hover:bg-primary text-on-primary-container hover:text-on-primary text-[14px] font-semibold rounded-lg shadow-md transition-all active:scale-[0.98] disabled:opacity-50"
          >
            <span className="material-symbols-outlined text-[18px]">replay</span>
            <span>{retrying ? "Retrying Task..." : "Retry Task"}</span>
          </button>

          <button
            type="button"
            onClick={onNewTask}
            className="flex items-center gap-2 px-space-lg py-2.5 bg-surface-container-high hover:bg-surface-container-highest text-on-surface text-[14px] font-medium rounded-lg border border-[#30323D] transition-colors"
          >
            <span className="material-symbols-outlined text-[18px]">add</span>
            <span>New Task</span>
          </button>
        </div>
      </div>
    </div>
  );
};
