import React, { useState, useEffect } from "react";
import { fetchRecentTasks, TaskRecord } from "../../services/tasksApi";

interface TasksListViewProps {
  onSelectTask: (taskId: string) => void;
  onNewTask: () => void;
}

type FilterType = "all" | "in_progress" | "completed" | "needs_attention";

export const TasksListView: React.FC<TasksListViewProps> = ({ onSelectTask, onNewTask }) => {
  const [tasks, setTasks] = useState<TaskRecord[]>([]);
  const [search, setSearch] = useState("");
  const [filter, setFilter] = useState<FilterType>("all");
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    fetchRecentTasks(50).then((data) => {
      setTasks(data);
      setLoading(false);
    });
  }, []);

  const filteredTasks = tasks.filter((t) => {
    if (search.trim() && !t.goal.toLowerCase().includes(search.toLowerCase())) {
      return false;
    }
    if (filter === "in_progress") return t.status === "running" || t.status === "queued";
    if (filter === "completed") return t.status === "completed";
    if (filter === "needs_attention") return t.status === "failed";
    return true;
  });

  const runningCount = tasks.filter((t) => t.status === "running" || t.status === "queued").length;
  const completedCount = tasks.filter((t) => t.status === "completed").length;

  return (
    <div className="p-space-xl max-w-7xl mx-auto w-full flex flex-col gap-space-xl">
      {/* Header Block */}
      <div className="flex flex-col md:flex-row md:items-end justify-between gap-space-md">
        <div className="flex flex-col gap-1">
          <div className="flex items-center gap-space-xs text-[11px] font-semibold text-on-surface-variant uppercase tracking-wider">
            <span className="w-1.5 h-1.5 rounded-full bg-primary" />
            <span>Workspace</span>
            <span className="text-outline">/</span>
            <span>Tasks</span>
          </div>
          <h1 className="text-[28px] leading-[36px] font-semibold text-on-surface tracking-tight">
            Tasks
          </h1>
          <p className="text-[14px] text-on-surface-variant">Find and continue your previous work.</p>
        </div>

        {/* Quick Summary Badges */}
        <div className="flex items-center gap-space-xs text-[12px] font-mono text-on-surface-variant bg-surface-container-low border border-[#30323D]/50 px-space-md py-space-xs rounded-xl shadow-sm">
          <span className="flex items-center gap-1.5">
            <span className="w-2 h-2 rounded-full bg-secondary" /> {completedCount} Completed
          </span>
          <span className="text-outline">/</span>
          <span className="flex items-center gap-1.5">
            <span className="w-2 h-2 rounded-full bg-primary-container animate-pulse" />{" "}
            {runningCount} Running
          </span>
        </div>
      </div>

      {/* Controls Bar: Search & Filter Tabs */}
      <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-space-md bg-surface-container-low border border-[#30323D]/50 p-space-sm rounded-xl shadow-sm">
        {/* Search Input */}
        <div className="relative flex-1 max-w-md">
          <span className="material-symbols-outlined absolute left-space-sm top-1/2 -translate-y-1/2 text-on-surface-variant text-[18px]">
            search
          </span>
          <input
            type="text"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search tasks..."
            className="w-full bg-surface-container-lowest text-on-surface placeholder:text-outline text-[13px] pl-9 pr-12 py-2 rounded-lg outline-none border border-[#30323D]/40 focus:bg-surface-container-high transition-colors"
          />
        </div>

        {/* Filter Tabs */}
        <div className="flex flex-wrap items-center gap-space-xs">
          <div className="flex items-center bg-surface-container-lowest p-1 rounded-lg border border-[#30323D]/40">
            <button
              type="button"
              onClick={() => setFilter("all")}
              className={`px-space-sm py-1.5 rounded-md text-[12px] font-medium transition-colors ${
                filter === "all"
                  ? "bg-surface-container-high text-on-surface font-semibold"
                  : "text-on-surface-variant hover:text-on-surface"
              }`}
            >
              All
            </button>
            <button
              type="button"
              onClick={() => setFilter("in_progress")}
              className={`px-space-sm py-1.5 rounded-md text-[12px] font-medium transition-colors flex items-center gap-1.5 ${
                filter === "in_progress"
                  ? "bg-surface-container-high text-on-surface font-semibold"
                  : "text-on-surface-variant hover:text-on-surface"
              }`}
            >
              <span className="w-1.5 h-1.5 rounded-full bg-primary-container" />
              In Progress
            </button>
            <button
              type="button"
              onClick={() => setFilter("completed")}
              className={`px-space-sm py-1.5 rounded-md text-[12px] font-medium transition-colors flex items-center gap-1.5 ${
                filter === "completed"
                  ? "bg-surface-container-high text-on-surface font-semibold"
                  : "text-on-surface-variant hover:text-on-surface"
              }`}
            >
              <span className="w-1.5 h-1.5 rounded-full bg-secondary" />
              Completed
            </button>
            <button
              type="button"
              onClick={() => setFilter("needs_attention")}
              className={`px-space-sm py-1.5 rounded-md text-[12px] font-medium transition-colors flex items-center gap-1.5 ${
                filter === "needs_attention"
                  ? "bg-surface-container-high text-on-surface font-semibold"
                  : "text-on-surface-variant hover:text-on-surface"
              }`}
            >
              <span className="w-1.5 h-1.5 rounded-full bg-error" />
              Needs Attention
            </button>
          </div>

          <button
            type="button"
            onClick={onNewTask}
            className="flex items-center gap-1 px-space-md py-1.5 bg-primary-container hover:bg-primary text-on-primary-container hover:text-on-primary text-[12px] font-semibold rounded-lg transition-colors shadow-sm"
          >
            <span className="material-symbols-outlined text-[16px]">add</span>
            <span>New Task</span>
          </button>
        </div>
      </div>

      {/* Task List Table */}
      <div className="flex flex-col gap-1.5">
        <div className="grid grid-cols-12 px-space-md py-space-xs text-on-surface-variant text-[11px] font-semibold uppercase tracking-wider">
          <div className="col-span-7 md:col-span-6">Task Title</div>
          <div className="col-span-3 md:col-span-2">Status</div>
          <div className="hidden md:block md:col-span-2">Created</div>
          <div className="col-span-2 md:col-span-2 text-right">Action</div>
        </div>

        {loading ? (
          <div className="p-8 text-center text-on-surface-variant text-[14px]">Loading tasks...</div>
        ) : filteredTasks.length === 0 ? (
          <div className="bg-surface-container-low border border-[#30323D]/40 rounded-xl p-12 text-center flex flex-col items-center gap-3">
            <span className="material-symbols-outlined text-[36px] text-outline">inbox</span>
            <span className="text-[15px] font-medium text-on-surface">No tasks found</span>
            <p className="text-[13px] text-on-surface-variant max-w-sm">
              {search
                ? "No tasks match your search filter."
                : "You haven't submitted any tasks yet. Start a new task from the workspace."}
            </p>
            <button
              type="button"
              onClick={onNewTask}
              className="mt-2 px-4 py-2 bg-primary-container text-on-primary-container text-[13px] font-semibold rounded-lg hover:bg-primary transition-colors"
            >
              Create First Task
            </button>
          </div>
        ) : (
          filteredTasks.map((t) => (
            <div
              key={t.task_id}
              onClick={() => onSelectTask(t.task_id)}
              className="group bg-surface-container-low hover:bg-surface-container p-space-md rounded-xl transition-all duration-150 flex flex-col md:grid md:grid-cols-12 gap-space-xs md:gap-0 items-start md:items-center border border-[#30323D]/40 shadow-sm cursor-pointer"
            >
              <div className="col-span-7 md:col-span-6 flex items-center gap-space-sm min-w-0 pr-space-md">
                <div className="w-8 h-8 rounded-lg bg-surface-container-highest flex items-center justify-center text-primary shrink-0 group-hover:bg-primary-container group-hover:text-on-primary-container transition-colors">
                  <span className="material-symbols-outlined text-[18px]">
                    {t.status === "completed"
                      ? "task_alt"
                      : t.status === "failed"
                      ? "warning"
                      : "autorenew"}
                  </span>
                </div>
                <div className="flex flex-col min-w-0">
                  <span className="text-[14px] text-on-surface font-medium truncate group-hover:text-primary transition-colors">
                    {t.goal}
                  </span>
                  <span className="text-[11px] text-on-surface-variant font-mono">
                    ID: {t.task_id.slice(-6).toUpperCase()}
                  </span>
                </div>
              </div>

              <div className="col-span-3 md:col-span-2 flex items-center">
                {t.status === "completed" && (
                  <span className="inline-flex items-center gap-1.5 px-2 py-0.5 rounded-full bg-secondary/10 text-secondary font-mono text-[11px]">
                    <span className="w-1.5 h-1.5 rounded-full bg-secondary" />
                    COMPLETED
                  </span>
                )}
                {(t.status === "running" || t.status === "queued") && (
                  <span className="inline-flex items-center gap-1.5 px-2 py-0.5 rounded-full bg-primary/10 text-primary font-mono text-[11px]">
                    <span className="w-1.5 h-1.5 rounded-full bg-primary animate-pulse" />
                    IN PROGRESS
                  </span>
                )}
                {t.status === "failed" && (
                  <span className="inline-flex items-center gap-1.5 px-2 py-0.5 rounded-full bg-error/10 text-error font-mono text-[11px]">
                    <span className="w-1.5 h-1.5 rounded-full bg-error" />
                    NEEDS ATTENTION
                  </span>
                )}
              </div>

              <div className="hidden md:flex md:col-span-2 items-center font-mono text-[11px] text-on-surface-variant">
                {new Date(t.created_at).toLocaleDateString()}
              </div>

              <div className="col-span-2 md:col-span-2 flex items-center justify-end w-full md:w-auto">
                <button
                  type="button"
                  className="w-full md:w-auto flex items-center justify-center gap-1 px-space-md py-1.5 bg-surface-container-high hover:bg-primary-container hover:text-on-primary-container text-on-surface text-[12px] font-medium rounded-lg transition-colors border border-[#30323D]/50 shadow-sm"
                >
                  <span>{t.status === "completed" ? "View result" : "View run"}</span>
                  <span className="material-symbols-outlined text-[14px]">arrow_forward</span>
                </button>
              </div>
            </div>
          ))
        )}
      </div>
    </div>
  );
};
