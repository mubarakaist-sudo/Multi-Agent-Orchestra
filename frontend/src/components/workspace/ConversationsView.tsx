import React, { useState, useEffect, useRef } from "react";
import {
  fetchConversationMessages,
  fetchTask,
  submitTask,
  createConversation,
  ConversationRecord,
  MessageRecord,
} from "../../services/tasksApi";

interface ConversationsViewProps {
  conversations: ConversationRecord[];
  selectedId: string | null;
  onSelectId: (id: string | null) => void;
  onConversationsChanged: () => void;
}

export const ConversationsView: React.FC<ConversationsViewProps> = ({
  conversations,
  selectedId,
  onSelectId,
  onConversationsChanged,
}) => {
  const [messages, setMessages] = useState<MessageRecord[]>([]);
  const [loadingMessages, setLoadingMessages] = useState(false);
  const [search, setSearch] = useState("");
  const [replyText, setReplyText] = useState("");
  const [sending, setSending] = useState(false);
  const [activeTaskStatus, setActiveTaskStatus] = useState<string | null>(null);
  const [sendError, setSendError] = useState<string | null>(null);
  const messagesEndRef = useRef<HTMLDivElement>(null);
  const isMountedRef = useRef(true);

  useEffect(() => {
    isMountedRef.current = true;
    return () => {
      isMountedRef.current = false;
    };
  }, []);

  useEffect(() => {
    if (!selectedId && conversations.length > 0) {
      onSelectId(conversations[0].id);
    }
  }, [conversations, selectedId, onSelectId]);

  useEffect(() => {
    if (!selectedId) {
      setMessages([]);
      return;
    }
    setLoadingMessages(true);
    setSendError(null);
    fetchConversationMessages(selectedId)
      .then(setMessages)
      .finally(() => setLoadingMessages(false));
  }, [selectedId]);

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, activeTaskStatus]);

  const selectedConv = conversations.find((c) => c.id === selectedId);

  const filteredConversations = conversations.filter((c) =>
    c.title.toLowerCase().includes(search.toLowerCase())
  );

  const handleNewConversation = async () => {
    try {
      const conv = await createConversation("New Conversation");
      onConversationsChanged();
      onSelectId(conv.id);
    } catch (err: any) {
      setSendError(err.message || "Failed to create conversation.");
    }
  };

  const handleSendFollowUp = async () => {
    if (!replyText.trim() || !selectedConv || sending) return;
    const prompt = replyText.trim();
    setSending(true);
    setSendError(null);
    setReplyText("");
    setActiveTaskStatus("Understanding your request & planning...");

    // Optimistic user message
    const tempId = `temp-${Date.now()}`;
    setMessages((prev) => [
      ...prev,
      {
        id: tempId,
        conversation_id: selectedConv.id,
        role: "user",
        content: prompt,
        created_at: new Date().toISOString(),
      },
    ]);

    try {
      const task = await submitTask(prompt, selectedConv.id);
      if (!isMountedRef.current) return;

      let done = false;
      if (task.status === "completed") {
        done = true;
      } else if (task.status === "failed" || task.status === "cancelled") {
        setSendError(task.error_message || "Failed to generate response.");
        done = true;
      } else {
        setActiveTaskStatus("Working on your follow-up...");
        // Poll in-thread until completed or failed
        for (let i = 0; i < 40; i++) {
          await new Promise((r) => setTimeout(r, 1500));
          if (!isMountedRef.current) return;
          const statusData = await fetchTask(task.task_id);
          if (!isMountedRef.current) return;
          if (statusData.status === "completed") {
            done = true;
            break;
          } else if (statusData.status === "failed" || statusData.status === "cancelled") {
            setSendError(statusData.error_message || "Failed to generate response.");
            done = true;
            break;
          }
        }
      }

      if (!done && isMountedRef.current) {
        setSendError("Response is still processing. Refresh in a moment to view.");
      }

      const updatedMsgs = await fetchConversationMessages(selectedConv.id);
      if (!isMountedRef.current) return;
      setMessages(updatedMsgs);
      onConversationsChanged();
    } catch (err: any) {
      if (!isMountedRef.current) return;
      setMessages((prev) => prev.filter((m) => m.id !== tempId));
      setSendError(err.message || "Failed to send follow-up.");
    } finally {
      if (isMountedRef.current) {
        setSending(false);
        setActiveTaskStatus(null);
      }
    }
  };

  return (
    <div className="flex flex-col w-full px-4 md:px-space-xl py-space-lg gap-space-lg max-w-7xl mx-auto">
      {/* Header Block */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-space-md">
        <div className="flex flex-col gap-1">
          <div className="flex items-center gap-space-xs text-primary font-mono text-[11px] uppercase tracking-wider">
            <span className="w-1.5 h-1.5 rounded-full bg-primary" />
            <span>Context Archives</span>
          </div>
          <h1 className="text-[28px] leading-[36px] font-semibold text-on-surface tracking-tight">
            Conversations
          </h1>
          <p className="text-[14px] text-on-surface-variant">
            Reopen any previous conversation and continue with full context.
          </p>
        </div>

        {/* Search & New Conversation */}
        <div className="flex items-center gap-space-sm">
          <div className="relative flex items-center w-full md:min-w-[240px]">
            <span className="material-symbols-outlined absolute left-3 text-[18px] text-outline pointer-events-none">
              search
            </span>
            <input
              type="text"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search conversations..."
              className="w-full h-9 pl-9 pr-4 bg-surface-container-lowest text-on-surface placeholder:text-outline text-[13px] rounded-lg border border-[#30323D]/50 focus:outline-none focus:ring-1 focus:ring-primary shadow-sm"
            />
          </div>
          <button
            type="button"
            onClick={handleNewConversation}
            className="h-9 px-3 bg-primary-container hover:bg-primary text-on-primary-container hover:text-on-primary rounded-lg text-[13px] font-semibold flex items-center gap-1 shrink-0 transition-colors"
          >
            <span className="material-symbols-outlined text-[18px]">add</span>
            <span className="hidden sm:inline">New Chat</span>
          </button>
        </div>
      </div>

      {/* Main Grid Layout */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-space-lg items-start">
        {/* Left List Column */}
        <div className="lg:col-span-5 flex flex-col gap-space-sm">
          {filteredConversations.length === 0 ? (
            <div className="p-8 text-center bg-surface-container-low border border-[#30323D]/40 rounded-xl text-on-surface-variant text-[14px]">
              No conversations found. Submit a task in the Workspace or click New Chat.
            </div>
          ) : (
            filteredConversations.map((conv) => (
              <article
                key={conv.id}
                onClick={() => onSelectId(conv.id)}
                className={`group relative p-space-md rounded-xl transition-colors cursor-pointer border shadow-sm ${
                  selectedId === conv.id
                    ? "bg-surface-container border-primary/40 shadow-md"
                    : "bg-surface-container-low border-[#30323D]/50 hover:bg-surface-container"
                }`}
              >
                <div className="flex items-start justify-between gap-space-sm mb-1">
                  <div className="flex items-center gap-space-xs min-w-0">
                    <div className="w-7 h-7 rounded-lg bg-surface-container-highest flex items-center justify-center text-primary shrink-0">
                      <span className="material-symbols-outlined text-[16px]">chat_bubble</span>
                    </div>
                    <h3 className="text-[14px] font-semibold text-on-surface truncate">
                      {conv.title}
                    </h3>
                  </div>
                  <span className="font-mono text-[11px] text-on-surface-variant shrink-0">
                    {new Date(conv.updated_at).toLocaleDateString()}
                  </span>
                </div>
                {conv.last_message_preview && (
                  <p className="text-[12px] text-on-surface-variant line-clamp-2 pl-9 mb-2">
                    {conv.last_message_preview}
                  </p>
                )}
                <div className="flex items-center justify-between gap-space-sm pl-9 pt-1">
                  <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full bg-surface-container-highest text-on-surface-variant text-[11px]">
                    <span className="w-1.5 h-1.5 rounded-full bg-secondary" />
                    {conv.message_count ?? 0} messages
                  </span>
                  <span className="text-[12px] text-primary flex items-center gap-1 group-hover:translate-x-0.5 transition-transform">
                    <span>Open</span>
                    <span className="material-symbols-outlined text-[14px]">arrow_forward</span>
                  </span>
                </div>
              </article>
            ))
          )}
        </div>

        {/* Right Active Conversation Thread */}
        <aside className="lg:col-span-7 flex flex-col gap-space-md lg:sticky lg:top-20">
          <div className="p-space-lg rounded-xl bg-surface-container-low border border-[#30323D]/50 shadow-sm flex flex-col gap-space-md">
            <div className="flex items-start justify-between gap-space-sm">
              <div className="flex flex-col gap-1 min-w-0">
                <span className="text-[11px] uppercase text-primary font-semibold tracking-wider">
                  Active Conversation
                </span>
                <h2 className="text-[17px] font-semibold text-on-surface truncate">
                  {selectedConv ? selectedConv.title : "No conversation selected"}
                </h2>
              </div>
              <span className="text-secondary flex items-center gap-1 font-mono text-[11px] bg-surface-container-lowest px-2.5 py-1 rounded-full border border-[#30323D]/40 shrink-0">
                <span className="w-1.5 h-1.5 rounded-full bg-secondary" />
                Synced
              </span>
            </div>

            {/* Chronological Messages */}
            <div className="flex flex-col gap-space-sm max-h-[440px] overflow-y-auto pr-1">
              {loadingMessages ? (
                <div className="py-8 text-center text-[13px] text-on-surface-variant">
                  Loading conversation history...
                </div>
              ) : messages.length === 0 ? (
                <div className="py-8 text-center text-[13px] text-on-surface-variant">
                  {selectedConv
                    ? "Send a message below to start this conversation."
                    : "Select a conversation from the left or sidebar to view its history."}
                </div>
              ) : (
                messages.map((m) => (
                  <div
                    key={m.id}
                    className={`flex flex-col gap-1 p-space-md rounded-xl border ${
                      m.role === "user"
                        ? "bg-surface-container border-[#30323D]/40 ml-4"
                        : "bg-surface-container-highest border-[#30323D]/60 mr-4"
                    }`}
                  >
                    <div className="flex items-center justify-between">
                      <span
                        className={`text-[12px] font-semibold ${
                          m.role === "user" ? "text-on-surface" : "text-primary"
                        }`}
                      >
                        {m.role === "user" ? "You" : "Orchestra Assistant"}
                      </span>
                      <span className="font-mono text-[10px] text-on-surface-variant">
                        {new Date(m.created_at).toLocaleTimeString([], {
                          hour: "2-digit",
                          minute: "2-digit",
                        })}
                      </span>
                    </div>
                    <div className="text-[13.5px] text-on-surface leading-relaxed whitespace-pre-wrap">
                      {m.content}
                    </div>
                  </div>
                ))
              )}

              {activeTaskStatus && (
                <div className="flex items-center gap-2 p-space-sm rounded-xl bg-primary/10 border border-primary/20 text-primary text-[13px] mr-4">
                  <span className="material-symbols-outlined text-[18px] animate-spin">
                    autorenew
                  </span>
                  <span>{activeTaskStatus}</span>
                </div>
              )}
              <div ref={messagesEndRef} />
            </div>

            {sendError && (
              <div className="text-[12px] text-error bg-error-container/20 px-3 py-2 rounded-lg border border-error/30">
                {sendError}
              </div>
            )}

            {/* Follow-up Input */}
            <div className="flex items-center gap-2 pt-2 border-t border-[#30323D]/40">
              <input
                type="text"
                value={replyText}
                onChange={(e) => setReplyText(e.target.value)}
                onKeyDown={(e) => {
                  if (e.key === "Enter") handleSendFollowUp();
                }}
                disabled={!selectedConv || sending}
                placeholder="Ask a follow-up question in this conversation..."
                className="flex-1 bg-surface-container-lowest text-on-surface text-[13px] px-3 py-2.5 rounded-lg border border-[#30323D]/50 outline-none focus:border-primary transition-colors disabled:opacity-50"
              />
              <button
                type="button"
                disabled={!selectedConv || !replyText.trim() || sending}
                onClick={handleSendFollowUp}
                className="px-4 py-2.5 bg-primary-container text-on-primary-container hover:bg-primary hover:text-on-primary rounded-lg text-[13px] font-semibold transition-colors shrink-0 disabled:opacity-40"
              >
                {sending ? "Sending..." : "Send"}
              </button>
            </div>
          </div>
        </aside>
      </div>
    </div>
  );
};
