import React, { useState, useEffect, useRef } from "react";
import { submitTask, fetchRecentTasks, TaskRecord } from "../../services/tasksApi";
import {
  ACCEPTED_FILE_TYPES,
  UploadRecord,
  createNote,
  deleteUpload,
  transcribeAudio,
  uploadFile,
} from "../../services/uploadsApi";

interface WorkspaceHomeProps {
  onTaskDispatched: (task: TaskRecord) => void;
  onSelectTask: (taskId: string) => void;
  onViewAllTasks: () => void;
  activeConversationId?: string | null;
}

export const WorkspaceHome: React.FC<WorkspaceHomeProps> = ({
  onTaskDispatched,
  onSelectTask,
  onViewAllTasks,
  activeConversationId,
}) => {
  const [prompt, setPrompt] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [recentTasks, setRecentTasks] = useState<TaskRecord[]>([]);
  const [attachments, setAttachments] = useState<UploadRecord[]>([]);
  const [uploading, setUploading] = useState(false);
  const [attachMenuOpen, setAttachMenuOpen] = useState(false);
  const [noteModalOpen, setNoteModalOpen] = useState(false);
  const [noteTitle, setNoteTitle] = useState("");
  const [noteContent, setNoteContent] = useState("");
  const [isListening, setIsListening] = useState(false);
  const [transcribing, setTranscribing] = useState(false);
  const fileInputRef = useRef<HTMLInputElement | null>(null);
  const mediaRecorderRef = useRef<MediaRecorder | null>(null);
  const audioChunksRef = useRef<Blob[]>([]);

  useEffect(() => {
    fetchRecentTasks(5).then(setRecentTasks);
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
      setError("Microphone recording is not available in this browser.");
      return;
    }

    setError(null);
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
            setPrompt((prev) => (prev.trim() ? `${prev.trim()} ${text}` : text));
          } else {
            setError("No speech detected. Please try speaking again.");
          }
        } catch (err: any) {
          setError(err?.message || "Failed to transcribe audio.");
        } finally {
          setTranscribing(false);
        }
      };

      mediaRecorderRef.current = recorder;
      recorder.start();
      setIsListening(true);
    } catch (err: any) {
      setError(
        err?.name === "NotAllowedError"
          ? "Microphone permission denied. Please allow microphone access."
          : "Could not access microphone."
      );
      setIsListening(false);
    }
  };

  const handleFileChange = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const files = Array.from(e.target.files || []);
    e.target.value = "";
    if (!files.length) return;
    setAttachMenuOpen(false);
    setUploading(true);
    setError(null);
    try {
      const uploaded: UploadRecord[] = [];
      for (const file of files) {
        const rec = await uploadFile(file);
        uploaded.push(rec);
      }
      setAttachments((prev) => [...prev, ...uploaded]);
    } catch (err: any) {
      setError(err?.message || "Failed to upload file.");
    } finally {
      setUploading(false);
    }
  };

  const handleSaveNote = async () => {
    if (!noteContent.trim() || uploading) return;
    setUploading(true);
    setError(null);
    try {
      const rec = await createNote(noteTitle.trim() || "Quick note", noteContent.trim());
      setAttachments((prev) => [...prev, rec]);
      setNoteTitle("");
      setNoteContent("");
      setNoteModalOpen(false);
    } catch (err: any) {
      setError(err?.message || "Failed to save note.");
    } finally {
      setUploading(false);
    }
  };

  const handleRemoveAttachment = async (id: string) => {
    setAttachments((prev) => prev.filter((a) => a.id !== id));
    deleteUpload(id).catch(() => {});
  };

  const handleStartTask = async () => {
    if (!prompt.trim() || submitting || uploading) return;
    setSubmitting(true);
    setError(null);

    try {
      const fileIds = attachments.map((a) => a.id);
      const task = await submitTask(prompt.trim(), activeConversationId ?? undefined, fileIds);
      setAttachments([]);
      onTaskDispatched(task);
    } catch (err: any) {
      setError(err.message || "Failed to start task. Please try again.");
      setSubmitting(false);
    }
  };

  const handleKeyDown = (e: React.KeyboardEvent<HTMLTextAreaElement>) => {
    if ((e.metaKey || e.ctrlKey) && e.key === "Enter") {
      e.preventDefault();
      handleStartTask();
    }
  };

  const populateTask = (text: string) => {
    setPrompt(text);
  };

  return (
    <div className="flex flex-col w-full px-space-xl py-space-xl relative overflow-hidden">
      {/* Subtle Ambient Glow Orbs */}
      <div className="absolute -top-32 left-1/2 -translate-x-1/2 w-[720px] h-[340px] bg-primary/10 rounded-full blur-[120px] pointer-events-none" />
      <div className="absolute top-96 -right-24 w-[360px] h-[360px] bg-secondary/5 rounded-full blur-[100px] pointer-events-none" />

      {/* Central Canvas Wrapper */}
      <div className="relative z-10 w-full max-w-[820px] mx-auto flex flex-col items-center">
        {/* Hero / Intro Copy */}
        <div className="text-center flex flex-col items-center gap-space-xs mt-space-md mb-space-xl">
          <div className="inline-flex items-center gap-space-2xs px-space-sm py-1 rounded-full bg-surface-container-high text-on-surface-variant font-medium text-[12px] mb-space-xs shadow-sm border border-[#E1E5DF]/50">
            <span className="w-1.5 h-1.5 rounded-full bg-secondary animate-pulse" />
            <span>Ready to assist</span>
          </div>

          <h1 className="text-[32px] leading-[40px] font-semibold tracking-[-0.02em] text-on-surface">
            What can I help you accomplish?
          </h1>

          <p className="text-[16px] leading-[24px] font-normal text-on-surface-variant max-w-[560px]">
            Describe your task. I'll take care of the steps.
          </p>
        </div>

        {/* Main Task Composer Card */}
        <div className="w-full bg-surface-container rounded-xl p-space-md shadow-xl transition-all duration-200 border border-[#E1E5DF] group focus-within:bg-surface-container-high relative">
          <label className="sr-only" htmlFor="task-input">
            Task instructions
          </label>
          <textarea
            id="task-input"
            rows={4}
            value={prompt}
            onChange={(e) => setPrompt(e.target.value)}
            onKeyDown={handleKeyDown}
            disabled={submitting}
            placeholder="Tell me what you want to do..."
            className="w-full bg-transparent resize-none text-on-surface placeholder:text-outline font-normal text-[15px] outline-none leading-relaxed transition-colors selection:bg-primary-container selection:text-on-primary-container disabled:opacity-50"
          />

          {attachments.length > 0 && (
            <div className="flex flex-wrap gap-2 mt-2">
              {attachments.map((att) => (
                <div
                  key={att.id}
                  className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-lg bg-surface-container-highest border border-[#E1E5DF] text-[12px] text-on-surface"
                >
                  <span className="material-symbols-outlined text-[15px] text-primary">
                    {att.source_type === "note" ? "sticky_note_2" : "description"}
                  </span>
                  <span className="max-w-[180px] truncate font-medium">{att.filename}</span>
                  <button
                    type="button"
                    onClick={() => handleRemoveAttachment(att.id)}
                    className="text-outline hover:text-error transition-colors ml-0.5"
                    title="Remove attachment"
                  >
                    <span className="material-symbols-outlined text-[14px]">close</span>
                  </button>
                </div>
              ))}
            </div>
          )}

          {error && (
            <div className="text-[13px] text-error mt-2 flex items-center gap-1.5">
              <span className="material-symbols-outlined text-[16px]">error</span>
              <span>{error}</span>
            </div>
          )}

          {/* Composer Toolbar */}
          <div className="flex items-center justify-between pt-space-sm mt-space-xs border-t border-[#E1E5DF]/40">
            {/* Attachment Action */}
            <div className="relative">
              <input
                ref={fileInputRef}
                type="file"
                accept={ACCEPTED_FILE_TYPES}
                multiple
                className="hidden"
                onChange={handleFileChange}
              />
              <button
                type="button"
                disabled={uploading || submitting}
                onClick={() => setAttachMenuOpen((prev) => !prev)}
                className="inline-flex items-center gap-space-2xs px-space-sm py-1.5 rounded-lg text-on-surface-variant hover:text-on-surface hover:bg-surface-container-highest transition-colors text-[13px] font-medium disabled:opacity-50"
                title="Attach PDF, Word, Excel, CSV, text files, or notes"
              >
                <span className="material-symbols-outlined text-[18px]">
                  {uploading ? "progress_activity" : "attach_file"}
                </span>
                <span>{uploading ? "Uploading..." : "Attach files or notes"}</span>
              </button>

              {attachMenuOpen && (
                <div className="absolute left-0 bottom-full mb-2 w-56 rounded-xl bg-surface-container border border-[#E1E5DF] shadow-lg py-1.5 z-30">
                  <button
                    type="button"
                    onClick={() => fileInputRef.current?.click()}
                    className="w-full flex items-center gap-2 px-3 py-2 text-left text-[13px] text-on-surface hover:bg-surface-container-highest transition-colors"
                  >
                    <span className="material-symbols-outlined text-[18px] text-primary">upload_file</span>
                    <div>
                      <div className="font-medium">Upload file</div>
                      <div className="text-[11px] text-outline">PDF, DOCX, XLSX, CSV, TXT</div>
                    </div>
                  </button>
                  <button
                    type="button"
                    onClick={() => {
                      setAttachMenuOpen(false);
                      setNoteModalOpen(true);
                    }}
                    className="w-full flex items-center gap-2 px-3 py-2 text-left text-[13px] text-on-surface hover:bg-surface-container-highest transition-colors"
                  >
                    <span className="material-symbols-outlined text-[18px] text-primary">sticky_note_2</span>
                    <div>
                      <div className="font-medium">Add quick note</div>
                      <div className="text-[11px] text-outline">Paste text as context</div>
                    </div>
                  </button>
                </div>
              )}
            </div>

            {noteModalOpen && (
              <div className="fixed inset-0 bg-[#252B29]/30 backdrop-blur-[2px] flex items-center justify-center z-50 p-4">
                <div className="w-full max-w-md bg-surface-container border border-[#E1E5DF] rounded-xl shadow-xl p-5 flex flex-col gap-3">
                  <div className="flex items-center justify-between">
                    <h3 className="text-[16px] font-semibold text-on-surface">Add quick note</h3>
                    <button
                      type="button"
                      onClick={() => setNoteModalOpen(false)}
                      className="text-outline hover:text-on-surface"
                    >
                      <span className="material-symbols-outlined text-[20px]">close</span>
                    </button>
                  </div>
                  <input
                    type="text"
                    value={noteTitle}
                    onChange={(e) => setNoteTitle(e.target.value)}
                    placeholder="Note title (optional)"
                    className="w-full px-3 py-2 rounded-lg bg-surface-container-low border border-[#E1E5DF] text-[14px] text-on-surface outline-none focus:border-primary"
                  />
                  <textarea
                    rows={5}
                    value={noteContent}
                    onChange={(e) => setNoteContent(e.target.value)}
                    placeholder="Paste or type your note here..."
                    className="w-full px-3 py-2 rounded-lg bg-surface-container-low border border-[#E1E5DF] text-[14px] text-on-surface outline-none focus:border-primary resize-none"
                  />
                  <div className="flex items-center justify-end gap-2 pt-1">
                    <button
                      type="button"
                      onClick={() => setNoteModalOpen(false)}
                      className="px-3 py-1.5 rounded-lg text-[13px] text-on-surface-variant hover:bg-surface-container-high"
                    >
                      Cancel
                    </button>
                    <button
                      type="button"
                      disabled={!noteContent.trim() || uploading}
                      onClick={handleSaveNote}
                      className="px-4 py-1.5 rounded-lg bg-primary text-on-primary text-[13px] font-medium hover:opacity-90 disabled:opacity-40"
                    >
                      {uploading ? "Saving..." : "Save note"}
                    </button>
                  </div>
                </div>
              </div>
            )}

            {/* Submit & Voice Dictation */}
            <div className="flex items-center gap-space-sm">
              <button
                type="button"
                id="voice-dictate-btn"
                disabled={submitting || transcribing}
                onClick={handleToggleVoice}
                title={
                  transcribing
                    ? "Transcribing audio..."
                    : isListening
                    ? "Stop recording"
                    : "Dictate prompt with voice"
                }
                aria-label={isListening ? "Stop recording" : "Dictate prompt with voice"}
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
                type="button"
                id="start-task-btn"
                disabled={!prompt.trim() || submitting}
                onClick={handleStartTask}
                className="inline-flex items-center justify-center gap-space-xs px-space-md py-2 rounded-lg bg-primary-container hover:bg-primary text-on-primary-container hover:text-on-primary text-[14px] font-medium shadow-md transition-all active:scale-[0.98] disabled:opacity-40 disabled:cursor-not-allowed group/btn"
              >
                <span>{submitting ? "Dispatching..." : "Start Task"}</span>
                <span className="material-symbols-outlined text-[18px] transition-transform group-hover/btn:translate-x-0.5">
                  arrow_forward
                </span>
              </button>
            </div>
          </div>
        </div>

        {/* Suggested Tasks Section */}
        <div className="w-full mt-space-2xl">
          <div className="flex items-center justify-between mb-space-sm px-1">
            <h2 className="text-[16px] font-semibold text-on-surface tracking-tight flex items-center gap-space-2xs">
              <span className="material-symbols-outlined text-primary text-[18px]">auto_awesome</span>
              <span>Try asking for...</span>
            </h2>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-space-sm w-full">
            {/* Suggestion Card 1 */}
            <button
              type="button"
              onClick={() =>
                populateTask(
                  "Research distributed team collaboration best practices and compile actionable recommendations."
                )
              }
              className="flex items-start gap-space-sm p-space-md rounded-xl bg-surface-container hover:bg-surface-container-high border border-[#E1E5DF]/50 transition-all text-left shadow-sm hover:shadow-md group cursor-pointer"
            >
              <div className="w-10 h-10 rounded-lg bg-surface-container-highest text-primary flex items-center justify-center shrink-0 group-hover:bg-primary-container group-hover:text-on-primary-container transition-colors">
                <span className="material-symbols-outlined text-[20px]">explore</span>
              </div>
              <div className="flex flex-col min-w-0">
                <span className="text-[15px] font-medium text-on-surface group-hover:text-primary transition-colors">
                  Research a topic
                </span>
                <p className="text-[13px] text-on-surface-variant mt-1 leading-snug line-clamp-2">
                  Explore key concepts, summarize recent findings, and compile takeaways
                </p>
              </div>
            </button>

            {/* Suggestion Card 2 */}
            <button
              type="button"
              onClick={() =>
                populateTask(
                  "Summarize this document, extracting all critical decisions, clear action items, and an executive briefing."
                )
              }
              className="flex items-start gap-space-sm p-space-md rounded-xl bg-surface-container hover:bg-surface-container-high border border-[#E1E5DF]/50 transition-all text-left shadow-sm hover:shadow-md group cursor-pointer"
            >
              <div className="w-10 h-10 rounded-lg bg-surface-container-highest text-tertiary flex items-center justify-center shrink-0 group-hover:bg-tertiary-container group-hover:text-on-tertiary-container transition-colors">
                <span className="material-symbols-outlined text-[20px]">description</span>
              </div>
              <div className="flex flex-col min-w-0">
                <span className="text-[15px] font-medium text-on-surface group-hover:text-tertiary transition-colors">
                  Summarize a document
                </span>
                <p className="text-[13px] text-on-surface-variant mt-1 leading-snug line-clamp-2">
                  Extract key decisions, action items, and executive highlights
                </p>
              </div>
            </button>

            {/* Suggestion Card 3 */}
            <button
              type="button"
              onClick={() =>
                populateTask(
                  "Analyze the provided dataset, identify notable patterns, column summaries, and surface potential anomalies."
                )
              }
              className="flex items-start gap-space-sm p-space-md rounded-xl bg-surface-container hover:bg-surface-container-high border border-[#E1E5DF]/50 transition-all text-left shadow-sm hover:shadow-md group cursor-pointer"
            >
              <div className="w-10 h-10 rounded-lg bg-surface-container-highest text-secondary flex items-center justify-center shrink-0 group-hover:bg-secondary-container group-hover:text-on-secondary-container transition-colors">
                <span className="material-symbols-outlined text-[20px]">query_stats</span>
              </div>
              <div className="flex flex-col min-w-0">
                <span className="text-[15px] font-medium text-on-surface group-hover:text-secondary transition-colors">
                  Analyze data
                </span>
                <p className="text-[13px] text-on-surface-variant mt-1 leading-snug line-clamp-2">
                  Identify notable patterns, summarize columns, and find anomalies
                </p>
              </div>
            </button>

            {/* Suggestion Card 4 */}
            <button
              type="button"
              onClick={() =>
                populateTask(
                  "Create an 8-week learning plan for modern product management, tailored to an intermediate engineer."
                )
              }
              className="flex items-start gap-space-sm p-space-md rounded-xl bg-surface-container hover:bg-surface-container-high border border-[#E1E5DF]/50 transition-all text-left shadow-sm hover:shadow-md group cursor-pointer"
            >
              <div className="w-10 h-10 rounded-lg bg-surface-container-highest text-surface-tint flex items-center justify-center shrink-0 group-hover:bg-primary-container group-hover:text-on-primary-container transition-colors">
                <span className="material-symbols-outlined text-[20px]">school</span>
              </div>
              <div className="flex flex-col min-w-0">
                <span className="text-[15px] font-medium text-on-surface group-hover:text-primary transition-colors">
                  Create a learning plan
                </span>
                <p className="text-[13px] text-on-surface-variant mt-1 leading-snug line-clamp-2">
                  Build a step-by-step roadmap tailored to your experience level
                </p>
              </div>
            </button>
          </div>
        </div>

        {/* Recent Tasks Section */}
        {recentTasks.length > 0 && (
          <div className="w-full mt-space-2xl mb-space-2xl">
            <div className="flex items-center justify-between mb-space-sm px-1">
              <h2 className="text-[16px] font-semibold text-on-surface tracking-tight flex items-center gap-space-2xs">
                <span className="material-symbols-outlined text-outline text-[18px]">history</span>
                <span>Recent Tasks</span>
              </h2>
              <button
                type="button"
                onClick={onViewAllTasks}
                className="text-[13px] font-medium text-primary hover:text-on-surface transition-colors flex items-center gap-1 group/link"
              >
                <span>View all</span>
                <span className="material-symbols-outlined text-[16px] transition-transform group-hover/link:translate-x-0.5">
                  chevron_right
                </span>
              </button>
            </div>

            <div className="flex flex-col gap-1.5 bg-surface-container-low border border-[#E1E5DF]/50 rounded-xl p-space-2xs shadow-sm">
              {recentTasks.map((t) => (
                <div
                  key={t.task_id}
                  onClick={() => onSelectTask(t.task_id)}
                  className="flex items-center justify-between p-space-sm rounded-lg hover:bg-surface-container transition-colors group cursor-pointer"
                >
                  <div className="flex items-center gap-space-sm min-w-0">
                    <div className="w-8 h-8 rounded-lg bg-surface-container-high flex items-center justify-center text-on-surface-variant shrink-0 group-hover:text-primary transition-colors">
                      <span className="material-symbols-outlined text-[18px]">task_alt</span>
                    </div>
                    <div className="flex flex-col min-w-0">
                      <span className="text-[14px] text-on-surface font-medium truncate group-hover:text-primary transition-colors">
                        {t.goal}
                      </span>
                      <div className="flex items-center gap-space-xs mt-0.5">
                        <span className="text-[11px] text-outline">
                          {new Date(t.created_at).toLocaleDateString()}
                        </span>
                      </div>
                    </div>
                  </div>

                  <div className="flex items-center gap-space-sm shrink-0 ml-space-md">
                    {t.status === "completed" && (
                      <span className="inline-flex items-center gap-1.5 px-2 py-0.5 rounded-full bg-secondary/10 text-secondary text-[11px] font-medium">
                        <span className="w-1.5 h-1.5 rounded-full bg-secondary" />
                        <span>Completed</span>
                      </span>
                    )}
                    {t.status === "running" && (
                      <span className="inline-flex items-center gap-1.5 px-2 py-0.5 rounded-full bg-primary/10 text-primary text-[11px] font-medium">
                        <span className="w-1.5 h-1.5 rounded-full bg-primary animate-pulse" />
                        <span>In Progress</span>
                      </span>
                    )}
                    {t.status === "failed" && (
                      <span className="inline-flex items-center gap-1.5 px-2 py-0.5 rounded-full bg-error/10 text-error text-[11px] font-medium">
                        <span className="w-1.5 h-1.5 rounded-full bg-error" />
                        <span>Needs Attention</span>
                      </span>
                    )}
                    <span className="material-symbols-outlined text-[18px] text-outline group-hover:text-on-surface transition-colors">
                      arrow_forward
                    </span>
                  </div>
                </div>
              ))}
            </div>
          </div>
        )}
      </div>
    </div>
  );
};
