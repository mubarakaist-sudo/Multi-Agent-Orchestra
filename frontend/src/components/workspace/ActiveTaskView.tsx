import React, { useEffect, useRef, useState } from "react";
import { fetchTask, TaskRecord } from "../../services/tasksApi";

interface ActiveTaskViewProps {
  taskId: string;
  onTaskCompleted: (task: TaskRecord) => void;
  onTaskFailed: (task: TaskRecord) => void;
  onBackToWorkspace: () => void;
}

export const ActiveTaskView: React.FC<ActiveTaskViewProps> = ({
  taskId,
  onTaskCompleted,
  onTaskFailed,
  onBackToWorkspace,
}) => {
  const [task, setTask] = useState<TaskRecord | null>(null);
  const [elapsedSeconds, setElapsedSeconds] = useState(0);
  const [pollError, setPollError] = useState<string | null>(null);

  const onTaskCompletedRef = useRef(onTaskCompleted);
  const onTaskFailedRef = useRef(onTaskFailed);
  useEffect(() => {
    onTaskCompletedRef.current = onTaskCompleted;
  }, [onTaskCompleted]);
  useEffect(() => {
    onTaskFailedRef.current = onTaskFailed;
  }, [onTaskFailed]);

  useEffect(() => {
    setElapsedSeconds(0);
    const timer = setInterval(() => {
      setElapsedSeconds((s) => s + 1);
    }, 1000);
    return () => clearInterval(timer);
  }, [taskId]);

  useEffect(() => {
    let isMounted = true;
    let terminalReached = false;
    let consecutiveFailures = 0;
    let interval: ReturnType<typeof setInterval> | null = null;

    setTask(null);
    setPollError(null);

    const poll = async () => {
      if (terminalReached) return;
      try {
        const data = await fetchTask(taskId);
        if (!isMounted || terminalReached) return;
        consecutiveFailures = 0;
        setPollError(null);
        setTask(data);

        if (data.status === "completed") {
          terminalReached = true;
          if (interval) clearInterval(interval);
          onTaskCompletedRef.current(data);
        } else if (data.status === "failed" || data.status === "cancelled") {
          terminalReached = true;
          if (interval) clearInterval(interval);
          onTaskFailedRef.current(data);
        }
      } catch (err) {
        if (!isMounted || terminalReached) return;
        consecutiveFailures += 1;
        console.error("Task poll error:", err);
        if (consecutiveFailures >= 3) {
          setPollError(
            err instanceof Error
              ? err.message
              : "Unable to reach task status endpoint. Retrying..."
          );
        }
      }
    };

    poll();
    interval = setInterval(poll, 1500);
    return () => {
      isMounted = false;
      terminalReached = true;
      if (interval) clearInterval(interval);
    };
  }, [taskId]);

  // Derive actual active step (1..5) from persisted backend execution events / status
  const stage = task?.current_stage;
  const isFailed =
    task?.status === "failed" || task?.status === "cancelled" || stage === "error_handler";
  const currentStage =
    task?.status === "completed" || stage === "persist"
      ? 6
      : stage === "verifier"
      ? 5
      : stage === "executor"
      ? 4
      : stage === "planner"
      ? 3
      : stage === "intake"
      ? 2
      : 1;

  const stages = [
    {
      step: 1,
      title: "1. Understanding your request",
      desc: "Analyzed task goals, context parameters, and desired outputs.",
    },
    {
      step: 2,
      title: "2. Planning the work",
      desc: "Formulated step-by-step strategy and structured execution instructions.",
    },
    {
      step: 3,
      title: "3. Working on your task",
      desc: "Generating comprehensive synthesis and formulating recommendations.",
    },
    {
      step: 4,
      title: "4. Reviewing the result",
      desc: "Verifying structural integrity, completeness, and consistency.",
    },
    {
      step: 5,
      title: "5. Ready",
      desc: "Finalizing synthesized report for review.",
    },
  ];

  return (
    <div className="flex flex-col w-full pb-space-2xl">
      {/* Ambient glow */}
      <div className="relative w-full overflow-hidden">
        <div className="absolute -top-32 left-1/2 -translate-x-1/2 w-[680px] h-64 bg-primary-container/10 blur-[100px] pointer-events-none rounded-full" />

        {/* Sub-Header / Action Bar */}
        <div className="w-full bg-surface-container-lowest/80 backdrop-blur-md px-space-lg py-space-sm border-b border-[#30323D]/40">
          <div className="max-w-[840px] mx-auto flex items-center justify-between gap-space-md">
            <div className="flex flex-col gap-1 min-w-0">
              <div className="flex items-center gap-space-xs text-on-surface-variant text-[12px]">
                <button
                  type="button"
                  onClick={onBackToWorkspace}
                  className="hover:text-on-surface transition-colors"
                >
                  Tasks
                </button>
                <span className="material-symbols-outlined text-[13px]">chevron_right</span>
                <span className="text-on-surface font-medium">Active Run</span>
                <span className="w-1 h-1 rounded-full bg-outline-variant mx-1" />
                <span>Running for {elapsedSeconds}s</span>
              </div>

              <div className="flex items-center gap-space-sm flex-wrap">
                <h1 className="text-[18px] font-semibold text-on-surface tracking-tight truncate max-w-[500px]">
                  {task?.goal || "Processing your request..."}
                </h1>
                {isFailed ? (
                  <div className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full bg-error/10 text-error font-mono text-[11px]">
                    <span className="inline-flex rounded-full h-2 w-2 bg-error" />
                    <span>Interrupted</span>
                  </div>
                ) : (
                  <div className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full bg-primary/10 text-primary font-mono text-[11px]">
                    <span className="relative flex h-2 w-2">
                      <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-primary opacity-75" />
                      <span className="relative inline-flex rounded-full h-2 w-2 bg-primary" />
                    </span>
                    <span>In Progress</span>
                  </div>
                )}
              </div>
            </div>

            <div className="flex items-center gap-space-xs shrink-0">
              <button
                type="button"
                onClick={onBackToWorkspace}
                className="flex items-center gap-1.5 px-space-sm py-1.5 rounded-lg bg-surface-container hover:bg-surface-container-high text-on-surface text-[12px] font-medium transition-all border border-[#30323D]/50"
              >
                <span className="material-symbols-outlined text-[16px] text-on-surface-variant">
                  arrow_back
                </span>
                <span>Workspace</span>
              </button>
            </div>
          </div>
        </div>

        {/* Main Workspace Stream */}
        <div className="max-w-[840px] w-full mx-auto px-space-md py-space-xl flex flex-col gap-space-lg">
          {pollError && (
            <div className="px-space-md py-space-sm rounded-xl bg-error/10 border border-error/30 text-error text-[13px] flex items-center gap-2">
              <span className="material-symbols-outlined text-[18px]">warning</span>
              <span>Status check warning: {pollError}</span>
            </div>
          )}

          {/* User Request Card */}
          <div className="flex flex-col gap-space-xs">
            <div className="flex items-center justify-between px-space-xs">
              <div className="flex items-center gap-space-xs">
                <div className="w-7 h-7 rounded-full bg-primary-container text-on-primary-container flex items-center justify-center font-semibold text-[11px]">
                  You
                </div>
                <span className="text-[13px] text-on-surface font-semibold">Your Request</span>
              </div>
            </div>

            <div className="bg-surface-container-low rounded-xl p-space-md shadow-sm border border-[#30323D]/40">
              <p className="text-[15px] text-on-surface leading-relaxed">{task?.goal}</p>
            </div>
          </div>

          {/* Orchestra System Response Block */}
          <div className="flex flex-col gap-space-sm">
            <div className="flex items-center justify-between px-space-xs">
              <div className="flex items-center gap-space-xs">
                <div className="w-7 h-7 rounded-lg bg-primary text-on-primary flex items-center justify-center shadow-sm">
                  <span className="material-symbols-outlined text-[17px]">neurology</span>
                </div>
                <span className="text-[13px] text-on-surface font-semibold">Orchestra</span>
                <span className="px-1.5 py-0.5 rounded bg-surface-container text-on-surface-variant text-[11px]">
                  Assistant
                </span>
              </div>
              <div className="flex items-center gap-2 text-on-surface-variant text-[11px]">
                {isFailed ? (
                  <>
                    <span className="w-2 h-2 rounded-full bg-error" />
                    <span className="text-error">Interrupted</span>
                  </>
                ) : (
                  <>
                    <span className="w-2 h-2 rounded-full bg-secondary animate-pulse" />
                    <span>Working actively</span>
                  </>
                )}
              </div>
            </div>

            <div className="bg-surface-container-low rounded-xl p-space-lg flex flex-col gap-space-md shadow-sm border border-[#30323D]/40">
              <p className="text-[14px] text-on-surface">
                {isFailed
                  ? task?.error_message || "Task execution was interrupted."
                  : "I'm coordinating the agents on your request. Here is the active progress:"}
              </p>

              {/* 5-Stage Humanized Progress Timeline */}
              <div className="flex flex-col gap-space-sm pt-space-xs">
                {stages.map((item, idx) => {
                  const isCompleted = !isFailed && currentStage > item.step;
                  const isActive = !isFailed && currentStage === item.step;
                  const isLast = idx === stages.length - 1;

                  return (
                    <div key={item.step} className="relative flex items-start gap-space-md">
                      {!isLast && (
                        <div className="absolute left-3.5 top-7 bottom-0 w-0.5 bg-surface-container-highest -mb-2" />
                      )}
                      <div
                        className={`relative z-10 w-7 h-7 rounded-full flex items-center justify-center shrink-0 ${
                          isCompleted
                            ? "bg-secondary-container/20 text-secondary"
                            : isActive
                            ? "bg-primary/20 text-primary ring-4 ring-primary/10"
                            : "bg-surface-container-highest text-outline"
                        }`}
                      >
                        <span
                          className={`material-symbols-outlined ${
                            isActive ? "text-[18px] animate-spin" : "text-[17px]"
                          }`}
                        >
                          {isCompleted
                            ? "check_circle"
                            : isActive
                            ? "autorenew"
                            : "radio_button_unchecked"}
                        </span>
                      </div>

                      <div className="flex flex-col gap-0.5 pt-0.5 w-full min-w-0">
                        <div className="flex items-center justify-between gap-space-xs">
                          <div className="flex items-center gap-space-xs">
                            <span
                              className={`text-[13px] font-medium ${
                                isCompleted || isActive ? "text-on-surface" : "text-on-surface-variant"
                              } ${isActive ? "font-semibold" : ""}`}
                            >
                              {item.title}
                            </span>
                            {isCompleted && (
                              <span className="text-[11px] text-secondary font-mono">Completed</span>
                            )}
                            {isActive && (
                              <span className="text-[10px] text-primary px-1.5 py-0.5 rounded bg-primary/10 font-mono">
                                Active now
                              </span>
                            )}
                          </div>
                          {isActive && (
                            <span className="text-[11px] text-on-surface-variant font-mono">
                              Step {item.step} of {stages.length}
                            </span>
                          )}
                        </div>
                        <p
                          className={`text-[12px] ${
                            isActive
                              ? "text-on-surface"
                              : isCompleted
                              ? "text-on-surface-variant"
                              : "text-outline"
                          }`}
                        >
                          {item.desc}
                        </p>
                      </div>
                    </div>
                  );
                })}
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};
