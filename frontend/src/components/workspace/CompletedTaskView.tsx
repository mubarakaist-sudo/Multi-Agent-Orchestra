import React, { useState, useEffect, useRef } from "react";
import {
  TaskRecord,
  MessageRecord,
  submitTask,
  fetchConversationMessages,
} from "../../services/tasksApi";
import { transcribeAudio } from "../../services/uploadsApi";

interface CompletedTaskViewProps {
  task: TaskRecord;
  onFollowUpDispatched: (task: TaskRecord) => void;
  onNewTask: () => void;
  onBackToWorkspace: () => void;
}

export const CompletedTaskView: React.FC<CompletedTaskViewProps> = ({
  task,
  onFollowUpDispatched,
  onNewTask,
  onBackToWorkspace,
}) => {
  const [copied, setCopied] = useState(false);
  const [showPrompt, setShowPrompt] = useState(true);
  const [messages, setMessages] = useState<MessageRecord[]>([]);
  const [followUpPrompt, setFollowUpPrompt] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [submitError, setSubmitError] = useState<string | null>(null);
  const [isListening, setIsListening] = useState(false);
  const [transcribing, setTranscribing] = useState(false);
  const mediaRecorderRef = useRef<MediaRecorder | null>(null);
  const audioChunksRef = useRef<Blob[]>([]);

  useEffect(() => {
    return () => {
      if (mediaRecorderRef.current && mediaRecorderRef.current.state !== "inactive") {
        mediaRecorderRef.current.stop();
      }
    };
  }, []);

  const handleToggleVoice = async () => {
    if (transcribing) return;

    if (isListening && mediaRecorderRef.current) {
      mediaRecorderRef.current.stop();
      setIsListening(false);
      return;
    }

    if (!navigator.mediaDevices?.getUserMedia || typeof MediaRecorder === "undefined") {
      setSubmitError("Microphone recording is not available in this browser.");
      return;
    }

    setSubmitError(null);
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      const mimeType = MediaRecorder.isTypeSupported("audio/webm")
        ? "audio/webm"
        : MediaRecorder.isTypeSupported("audio/mp4")
        ? "audio/mp4"
        : "";
      const recorder = mimeType ? new MediaRecorder(stream, { mimeType }) : new MediaRecorder(stream);
      audioChunksRef.current = [];

      recorder.ondataavailable = (e) => {
        if (e.data && e.data.size > 0) audioChunksRef.current.push(e.data);
      };

      recorder.onstop = async () => {
        stream.getTracks().forEach((t) => t.stop());
        const type = recorder.mimeType || "audio/webm";
        const ext = type.includes("mp4") ? "mp4" : type.includes("ogg") ? "ogg" : "webm";
        const blob = new Blob(audioChunksRef.current, { type });
        audioChunksRef.current = [];
        if (blob.size === 0) return;

        setTranscribing(true);
        try {
          const text = await transcribeAudio(blob, `voice.${ext}`);
          if (text) {
            setFollowUpPrompt((prev) => (prev.trim() ? `${prev.trim()} ${text}` : text));
          } else {
            setSubmitError("No speech detected. Please try speaking again.");
          }
        } catch (err: any) {
          setSubmitError(err?.message || "Failed to transcribe audio.");
        } finally {
          setTranscribing(false);
        }
      };

      mediaRecorderRef.current = recorder;
      recorder.start();
      setIsListening(true);
    } catch (err: any) {
      setSubmitError(
        err?.name === "NotAllowedError"
          ? "Microphone permission denied. Please allow microphone access."
          : "Could not access microphone."
      );
      setIsListening(false);
    }
  };

  useEffect(() => {
    if (!task.conversation_id) {
      setMessages([]);
      return;
    }
    let active = true;
    fetchConversationMessages(task.conversation_id)
      .then((msgs) => {
        if (active) setMessages(msgs);
      })
      .catch(() => {
        if (active) setMessages([]);
      });
    return () => {
      active = false;
    };
  }, [task.task_id, task.conversation_id]);

  const handleCopy = () => {
    if (task.result) {
      navigator.clipboard?.writeText(task.result)?.catch(() => {});
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    }
  };

  const handleSendFollowUp = async (e?: React.FormEvent) => {
    if (e) e.preventDefault();
    const trimmed = followUpPrompt.trim();
    if (!trimmed || submitting) return;

    setSubmitting(true);
    setSubmitError(null);
    try {
      const nextTask = await submitTask(trimmed, task.conversation_id);
      setFollowUpPrompt("");
      onFollowUpDispatched(nextTask);
    } catch (err: any) {
      setSubmitError(err?.message || "Failed to send follow-up prompt. Please try again.");
    } finally {
      setSubmitting(false);
    }
  };

  const handleKeyDown = (e: React.KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      handleSendFollowUp();
    }
  };

  // Earlier turns in the same conversation (everything before the latest user+assistant pair)
  const priorMessages = messages.length > 2 ? messages.slice(0, messages.length - 2) : [];

  return (
    <div className="flex flex-col w-full pb-space-2xl">
      {/* Sub-Header */}
      <div className="w-full bg-surface-container-lowest/60 backdrop-blur-md px-space-xl py-space-md border-b border-[#E1E5DF]/40">
        <div className="max-w-[860px] mx-auto flex flex-col md:flex-row md:items-center justify-between gap-space-md">
          <div className="flex flex-col gap-1 min-w-0">
            <div className="flex items-center gap-space-xs text-on-surface-variant text-[12px]">
              <button
                type="button"
                onClick={onBackToWorkspace}
                className="hover:text-on-surface transition-colors font-medium"
              >
                Tasks
              </button>
              <span className="material-symbols-outlined text-[12px] text-outline">
                chevron_right
              </span>
              <span className="text-on-surface-variant font-medium">Completed</span>
              <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full bg-secondary/10 text-secondary font-mono text-[11px] ml-space-xs">
                <span className="material-symbols-outlined text-[13px] filled">check_circle</span>
                <span>Completed</span>
              </span>
            </div>

            <h1 className="text-[20px] font-semibold text-on-surface tracking-tight truncate max-w-[600px]">
              {task.goal}
            </h1>

            <span className="text-[12px] text-on-surface-variant flex items-center gap-1">
              <span className="material-symbols-outlined text-[14px]">schedule</span>
              <span>
                Completed{" "}
                {task.completed_at
                  ? new Date(task.completed_at).toLocaleTimeString()
                  : "recently"}
              </span>
            </span>
          </div>

          <div className="flex items-center gap-space-xs shrink-0 self-start md:self-auto">
            <button
              type="button"
              onClick={handleCopy}
              className="flex items-center gap-1.5 px-space-sm py-1.5 rounded-lg bg-surface-container hover:bg-surface-container-high text-on-surface text-[12px] font-medium transition-all border border-[#E1E5DF]/50 shadow-sm"
            >
              <span className="material-symbols-outlined text-[16px] text-on-surface-variant">
                {copied ? "done" : "content_copy"}
              </span>
              <span>{copied ? "Copied!" : "Copy Result"}</span>
            </button>

            <button
              type="button"
              onClick={onNewTask}
              className="flex items-center gap-1.5 px-space-md py-1.5 rounded-lg bg-primary-container hover:bg-primary text-on-primary-container hover:text-on-primary text-[12px] font-semibold transition-all shadow-sm"
            >
              <span className="material-symbols-outlined text-[16px]">add</span>
              <span>New Task</span>
            </button>
          </div>
        </div>
      </div>

      {/* Main Content Area */}
      <div className="w-full px-space-md md:px-space-xl py-space-xl flex justify-center">
        <div className="w-full max-w-[860px] flex flex-col gap-space-xl">
          {/* Prior Conversation History (for multi-turn continuity) */}
          {priorMessages.length > 0 && (
            <div className="flex flex-col gap-space-sm">
              <div className="flex items-center gap-space-xs text-[12px] font-semibold uppercase tracking-wider text-on-surface-variant">
                <span className="material-symbols-outlined text-[15px]">forum</span>
                <span>Previous Messages ({priorMessages.length})</span>
              </div>
              <div className="flex flex-col gap-space-sm">
                {priorMessages.map((msg) => (
                  <div
                    key={msg.id}
                    className={`rounded-xl px-space-lg py-space-md border text-[14px] leading-relaxed whitespace-pre-wrap ${
                      msg.role === "user"
                        ? "bg-surface-container-low border-[#E1E5DF]/50 text-on-surface-variant"
                        : "bg-surface-container/60 border-[#E1E5DF]/60 text-on-surface"
                    }`}
                  >
                    <div className="text-[11px] font-semibold uppercase tracking-wider text-outline mb-1">
                      {msg.role === "user" ? "You" : "Orchestra"}
                    </div>
                    {msg.content}
                  </div>
                ))}
              </div>
            </div>
          )}

          {/* Initial Request Accordion */}
          <div className="bg-surface-container-low rounded-xl overflow-hidden border border-[#E1E5DF]/50 shadow-sm transition-all">
            <div
              onClick={() => setShowPrompt(!showPrompt)}
              className="flex items-center justify-between px-space-lg py-space-sm cursor-pointer select-none bg-surface-container/40 hover:bg-surface-container transition-colors"
            >
              <div className="flex items-center gap-space-xs min-w-0">
                <span className="w-6 h-6 rounded-md bg-surface-container-high flex items-center justify-center text-on-surface-variant">
                  <span className="material-symbols-outlined text-[15px]">prompt_suggestion</span>
                </span>
                <span className="text-[13px] text-on-surface font-semibold">
                  {priorMessages.length > 0 ? "Latest Prompt" : "Initial Task Request"}
                </span>
              </div>
              <span className="material-symbols-outlined text-[18px] text-on-surface-variant transition-transform duration-200">
                {showPrompt ? "keyboard_arrow_up" : "keyboard_arrow_down"}
              </span>
            </div>

            {showPrompt && (
              <div className="p-space-lg bg-surface-container-low text-on-surface-variant text-[14px] leading-relaxed border-t border-[#E1E5DF]/40">
                “{task.goal}”
              </div>
            )}
          </div>

          {/* Synthesized Report Card */}
          <article className="bg-surface-container rounded-xl p-space-lg md:p-space-2xl border border-[#E1E5DF] shadow-md flex flex-col gap-space-xl">
            {/* Report Header */}
            <div className="flex items-center justify-between pb-space-md bg-surface-container-high/30 -mx-space-lg -mt-space-lg md:-mx-space-2xl md:-mt-space-2xl px-space-lg md:px-space-2xl pt-space-lg rounded-t-xl border-b border-[#E1E5DF]/40">
              <div className="flex items-center gap-space-xs">
                <div className="w-6 h-6 rounded-md bg-secondary/15 flex items-center justify-center text-secondary">
                  <span className="material-symbols-outlined text-[16px] filled">task_alt</span>
                </div>
                <span className="text-[15px] text-on-surface font-semibold">
                  Synthesized Report
                </span>
              </div>
              <span className="text-[11px] px-2.5 py-1 rounded bg-surface-container text-on-surface-variant border border-[#E1E5DF]/60 font-medium">
                Verified by Orchestra
              </span>
            </div>

            {/* Formatted Output */}
            <div className="text-on-surface leading-relaxed text-[15px] space-y-4 whitespace-pre-wrap font-normal">
              {task.result || "No detailed output was recorded for this task."}
            </div>
          </article>

          {/* Continue Chat / Follow-up Prompt Box */}
          <form
            onSubmit={handleSendFollowUp}
            className="bg-surface-container rounded-xl p-space-md border border-[#E1E5DF] shadow-md flex flex-col gap-space-sm focus-within:border-primary/70 transition-colors"
          >
            {submitError && (
              <div className="px-space-md py-space-xs rounded-lg bg-error/10 border border-error/30 text-error text-[13px] flex items-center gap-2">
                <span className="material-symbols-outlined text-[16px]">error</span>
                <span>{submitError}</span>
              </div>
            )}

            <textarea
              value={followUpPrompt}
              onChange={(e) => setFollowUpPrompt(e.target.value)}
              onKeyDown={handleKeyDown}
              placeholder="Ask a follow-up or enter your next prompt to continue this chat..."
              rows={3}
              disabled={submitting}
              className="w-full bg-transparent text-on-surface placeholder:text-outline text-[14px] leading-relaxed resize-none focus:outline-none px-space-xs py-space-xs"
            />

            <div className="flex items-center justify-between pt-space-xs border-t border-[#E1E5DF]/40">
              <span className="text-[12px] text-on-surface-variant">
                Press <kbd className="px-1.5 py-0.5 rounded bg-surface-container-high text-[11px]">Enter</kbd> to send, <kbd className="px-1.5 py-0.5 rounded bg-surface-container-high text-[11px]">Shift + Enter</kbd> for new line
              </span>

              <div className="flex items-center gap-space-sm">
                <button
                  type="button"
                  id="followup-voice-dictate-btn"
                  disabled={submitting || transcribing}
                  onClick={handleToggleVoice}
                  title={
                    transcribing
                      ? "Transcribing audio..."
                      : isListening
                      ? "Stop recording"
                      : "Dictate follow-up with voice"
                  }
                  aria-label={isListening ? "Stop recording" : "Dictate follow-up with voice"}
                  className={`inline-flex items-center justify-center gap-1.5 px-2.5 py-2 rounded-lg border text-[12px] font-medium transition-all disabled:opacity-40 ${
                    isListening
                      ? "bg-error/10 border-error text-error animate-pulse"
                      : "bg-surface-container-lowest border-[#E1E5DF] text-on-surface-variant hover:text-on-surface hover:bg-surface-container-highest"
                  }`}
                >
                  <span className="material-symbols-outlined text-[18px]">
                    {transcribing ? "progress_activity" : isListening ? "stop_circle" : "mic"}
                  </span>
                  {transcribing ? (
                    <span>Transcribing...</span>
                  ) : isListening ? (
                    <span>Listening...</span>
                  ) : null}
                </button>

                <button
                  type="submit"
                  disabled={!followUpPrompt.trim() || submitting || transcribing}
                  className="flex items-center gap-1.5 px-space-md py-2 rounded-lg bg-primary-container hover:bg-primary disabled:opacity-40 disabled:cursor-not-allowed text-on-primary-container hover:text-on-primary text-[13px] font-semibold transition-all shadow-sm"
                >
                  <span>{submitting ? "Sending..." : "Send Follow-up"}</span>
                  <span className={`material-symbols-outlined text-[16px] ${submitting ? "auth-spin" : ""}`}>
                    {submitting ? "sync" : "arrow_upward"}
                  </span>
                </button>
              </div>
            </div>
          </form>
        </div>
      </div>
    </div>
  );
};
