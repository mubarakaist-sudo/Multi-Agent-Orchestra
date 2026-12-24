/**
 * Task and Conversation API service using Vite proxy.
 */
import { getAuthHeaders } from "./authHeaders";

const BASE_URL = import.meta.env.VITE_BACKEND_URL || "";

async function parseJsonSafe<T = any>(
  response: Response
): Promise<{ data: T | null; rawText: string; isJson: boolean }> {
  const rawText = await response.text();
  if (!rawText) {
    return { data: null, rawText: "", isJson: false };
  }
  try {
    return { data: JSON.parse(rawText) as T, rawText, isJson: true };
  } catch {
    return { data: null, rawText, isJson: false };
  }
}

function extractErrorMessage(
  res: Response,
  parsed: any,
  rawText: string,
  fallback: string
): string {
  const msg = parsed?.detail || parsed?.error || parsed?.message;
  if (typeof msg === "string" && msg.trim()) {
    return msg;
  }
  if (rawText && !rawText.trim().startsWith("<")) {
    return `HTTP ${res.status}: ${rawText.slice(0, 200)}`;
  }
  return `HTTP ${res.status}: ${res.statusText || fallback}`;
}

export interface TaskRecord {
  task_id: string;
  conversation_id: string;
  status: "queued" | "running" | "completed" | "failed" | "cancelled";
  goal: string;
  created_at: string;
  updated_at: string;
  started_at?: string | null;
  completed_at?: string | null;
  result?: string | null;
  error_message?: string | null;
  provider?: string | null;
  model?: string | null;
  current_stage?: string | null;
  stage_summary?: string | null;
}

export interface ConversationRecord {
  id: string;
  title: string;
  created_at: string;
  updated_at: string;
  status: string;
  last_message_preview?: string;
  message_count?: number;
}

export interface MessageRecord {
  id: string;
  conversation_id: string;
  role: "user" | "assistant" | "system";
  content: string;
  created_at: string;
}

export async function submitTask(
  goal: string,
  conversationId?: string,
  fileIds?: string[]
): Promise<TaskRecord> {
  const headers = await getAuthHeaders({ "Content-Type": "application/json" });
  const res = await fetch(`${BASE_URL}/api/v1/tasks`, {
    method: "POST",
    headers,
    credentials: "include",
    body: JSON.stringify({
      goal: goal.trim(),
      conversation_id: conversationId || undefined,
      file_ids: fileIds && fileIds.length > 0 ? fileIds : undefined,
    }),
  });

  const { data, rawText, isJson } = await parseJsonSafe<TaskRecord>(res);
  if (!res.ok) {
    throw new Error(extractErrorMessage(res, data, rawText, "Failed to dispatch task."));
  }
  if (!isJson || !data) {
    throw new Error(`Unexpected non-JSON response (HTTP ${res.status})`);
  }
  return data;
}

export async function fetchTask(taskId: string): Promise<TaskRecord> {
  const headers = await getAuthHeaders();
  const res = await fetch(`${BASE_URL}/api/v1/tasks/${taskId}`, {
    headers,
    credentials: "include",
  });

  const { data, rawText, isJson } = await parseJsonSafe<TaskRecord>(res);
  if (!res.ok) {
    throw new Error(extractErrorMessage(res, data, rawText, `Failed to load task ${taskId}`));
  }
  if (!isJson || !data) {
    throw new Error(`Unexpected non-JSON response (HTTP ${res.status})`);
  }
  return data;
}

export async function fetchRecentTasks(limit: number = 20): Promise<TaskRecord[]> {
  try {
    const headers = await getAuthHeaders();
    const res = await fetch(`${BASE_URL}/api/v1/tasks?limit=${limit}`, {
      headers,
      credentials: "include",
    });
    if (!res.ok) return [];
    const { data, isJson } = await parseJsonSafe<TaskRecord[]>(res);
    return isJson && Array.isArray(data) ? data : [];
  } catch {
    return [];
  }
}

export async function fetchRecentConversations(limit: number = 20): Promise<ConversationRecord[]> {
  try {
    const headers = await getAuthHeaders();
    const res = await fetch(`${BASE_URL}/api/v1/conversations?limit=${limit}`, {
      headers,
      credentials: "include",
    });
    if (!res.ok) return [];
    const { data, isJson } = await parseJsonSafe<ConversationRecord[]>(res);
    return isJson && Array.isArray(data) ? data : [];
  } catch {
    return [];
  }
}

export async function fetchConversationMessages(conversationId: string): Promise<MessageRecord[]> {
  try {
    const headers = await getAuthHeaders();
    const res = await fetch(`${BASE_URL}/api/v1/conversations/${conversationId}/messages`, {
      headers,
      credentials: "include",
    });
    if (!res.ok) return [];
    const { data, isJson } = await parseJsonSafe<MessageRecord[]>(res);
    return isJson && Array.isArray(data) ? data : [];
  } catch {
    return [];
  }
}

export async function createConversation(title: string): Promise<ConversationRecord> {
  const headers = await getAuthHeaders({ "Content-Type": "application/json" });
  const res = await fetch(`${BASE_URL}/api/v1/conversations`, {
    method: "POST",
    headers,
    credentials: "include",
    body: JSON.stringify({ title: title.trim() }),
  });
  const { data, rawText, isJson } = await parseJsonSafe<ConversationRecord>(res);
  if (!res.ok) {
    throw new Error(extractErrorMessage(res, data, rawText, "Failed to create conversation."));
  }
  if (!isJson || !data) {
    throw new Error(`Unexpected non-JSON response (HTTP ${res.status})`);
  }
  return data;
}

export async function renameConversation(id: string, title: string): Promise<ConversationRecord> {
  const headers = await getAuthHeaders({ "Content-Type": "application/json" });
  const res = await fetch(`${BASE_URL}/api/v1/conversations/${id}`, {
    method: "PATCH",
    headers,
    credentials: "include",
    body: JSON.stringify({ title: title.trim() }),
  });
  const { data, rawText, isJson } = await parseJsonSafe<ConversationRecord>(res);
  if (!res.ok) {
    throw new Error(extractErrorMessage(res, data, rawText, "Failed to rename conversation."));
  }
  if (!isJson || !data) {
    throw new Error(`Unexpected non-JSON response (HTTP ${res.status})`);
  }
  return data;
}

export async function deleteConversation(id: string): Promise<void> {
  const headers = await getAuthHeaders();
  const res = await fetch(`${BASE_URL}/api/v1/conversations/${id}`, {
    method: "DELETE",
    headers,
    credentials: "include",
  });
  if (!res.ok) {
    const { data, rawText } = await parseJsonSafe(res);
    throw new Error(extractErrorMessage(res, data, rawText, "Failed to delete conversation."));
  }
}
