import React, { useEffect, useState, useRef } from "react";
import {
  fetchRecentTasks,
  fetchRecentConversations,
  TaskRecord,
  ConversationRecord,
} from "../../services/tasksApi";

interface GlobalSearchModalProps {
  isOpen: boolean;
  onClose: () => void;
  onSelectTask: (taskId: string) => void;
  onSelectConversation: (convId: string) => void;
}

export const GlobalSearchModal: React.FC<GlobalSearchModalProps> = ({
  isOpen,
  onClose,
  onSelectTask,
  onSelectConversation,
}) => {
  const [query, setQuery] = useState("");
  const [tasks, setTasks] = useState<TaskRecord[]>([]);
  const [conversations, setConversations] = useState<ConversationRecord[]>([]);
  const [loading, setLoading] = useState(false);
  const inputRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    if (isOpen) {
      setQuery("");
      setLoading(true);
      Promise.all([fetchRecentTasks(30), fetchRecentConversations(30)])
        .then(([t, c]) => {
          setTasks(t);
          setConversations(c);
        })
        .finally(() => setLoading(false));
      setTimeout(() => inputRef.current?.focus(), 50);
    }
  }, [isOpen]);

  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape" && isOpen) {
        onClose();
      }
    };
    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [isOpen, onClose]);

  if (!isOpen) return null;

  const q = query.trim().toLowerCase();
  const matchedTasks = tasks.filter((t) => !q || t.goal.toLowerCase().includes(q)).slice(0, 6);
  const matchedConvs = conversations
    .filter((c) => !q || c.title.toLowerCase().includes(q))
    .slice(0, 4);

  return (
    <div
      className="fixed inset-0 z-50 flex items-start justify-center pt-20 px-4 bg-black/60 backdrop-blur-sm"
      role="dialog"
      aria-modal="true"
      aria-label="Global Search"
      onClick={onClose}
    >
      <div
        className="w-full max-w-xl bg-surface-container border border-[#30323D] rounded-2xl shadow-2xl overflow-hidden flex flex-col"
        onClick={(e) => e.stopPropagation()}
      >
        {/* Search Input Header */}
        <div className="flex items-center gap-3 px-4 py-3 border-b border-[#30323D]/60">
          <span className="material-symbols-outlined text-[20px] text-primary">search</span>
          <input
            ref={inputRef}
            type="text"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Search tasks and conversations..."
            className="flex-1 bg-transparent text-on-surface placeholder:text-outline text-[14px] outline-none"
          />
          <button
            type="button"
            onClick={onClose}
            className="px-2 py-0.5 rounded bg-surface-container-lowest border border-[#30323D] text-[11px] font-mono text-on-surface-variant hover:text-on-surface"
          >
            ESC
          </button>
        </div>

        {/* Results */}
        <div className="max-h-[380px] overflow-y-auto p-3 flex flex-col gap-4">
          {loading ? (
            <div className="py-8 text-center text-[13px] text-on-surface-variant">
              Searching workspace...
            </div>
          ) : matchedTasks.length === 0 && matchedConvs.length === 0 ? (
            <div className="py-8 text-center text-[13px] text-on-surface-variant">
              {q ? `No results matching "${query}"` : "No recent tasks or conversations yet."}
            </div>
          ) : (
            <>
              {matchedTasks.length > 0 && (
                <div className="flex flex-col gap-1">
                  <span className="px-2 text-[11px] font-semibold uppercase tracking-wider text-outline">
                    Tasks
                  </span>
                  {matchedTasks.map((t) => (
                    <button
                      key={t.task_id}
                      type="button"
                      onClick={() => {
                        onSelectTask(t.task_id);
                        onClose();
                      }}
                      className="flex items-center justify-between px-3 py-2 rounded-lg hover:bg-surface-container-high text-left transition-colors group"
                    >
                      <div className="flex items-center gap-2.5 min-w-0">
                        <span className="material-symbols-outlined text-[18px] text-primary">
                          task_alt
                        </span>
                        <span className="text-[13px] text-on-surface truncate">{t.goal}</span>
                      </div>
                      <span className="text-[11px] font-mono text-on-surface-variant ml-2 shrink-0">
                        {t.status}
                      </span>
                    </button>
                  ))}
                </div>
              )}

              {matchedConvs.length > 0 && (
                <div className="flex flex-col gap-1">
                  <span className="px-2 text-[11px] font-semibold uppercase tracking-wider text-outline">
                    Conversations
                  </span>
                  {matchedConvs.map((c) => (
                    <button
                      key={c.id}
                      type="button"
                      onClick={() => {
                        onSelectConversation(c.id);
                        onClose();
                      }}
                      className="flex items-center justify-between px-3 py-2 rounded-lg hover:bg-surface-container-high text-left transition-colors"
                    >
                      <div className="flex items-center gap-2.5 min-w-0">
                        <span className="material-symbols-outlined text-[18px] text-secondary">
                          chat_bubble
                        </span>
                        <span className="text-[13px] text-on-surface truncate">{c.title}</span>
                      </div>
                      <span className="text-[11px] text-on-surface-variant ml-2 shrink-0">
                        Thread
                      </span>
                    </button>
                  ))}
                </div>
              )}
            </>
          )}
        </div>
      </div>
    </div>
  );
};
