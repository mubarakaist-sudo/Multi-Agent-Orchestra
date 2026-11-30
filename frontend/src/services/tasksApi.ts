/**
 * Task and Conversation API service using Vite proxy.
 */

const BASE_URL = import.meta.env.VITE_BACKEND_URL || "";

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

export async function submitTask(goal: string, conversationId?: string): Promise<TaskRecord> {
  const res = await fetch(`${BASE_URL}/api/v1/tasks`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    credentials: "include",
    body: JSON.stringify({
      goal: goal.trim(),
      conversation_id: conversationId || undefined,
    }),
  });

  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: "Failed to dispatch task." }));
    throw new Error(err.detail || "Failed to dispatch task.");
  }

  return res.json();
}

export async function fetchTask(taskId: string): Promise<TaskRecord> {
  const res = await fetch(`${BASE_URL}/api/v1/tasks/${taskId}`, {
    credentials: "include",
  });

  if (!res.ok) {
    throw new Error(`Failed to load task ${taskId}`);
  }

  return res.json();
}

export async function fetchRecentTasks(limit: number = 20): Promise<TaskRecord[]> {
  try {
    const res = await fetch(`${BASE_URL}/api/v1/tasks?limit=${limit}`, {
      credentials: "include",
    });
    if (!res.ok) return [];
    return await res.json();
  } catch {
    return [];
  }
}

export async function fetchRecentConversations(limit: number = 20): Promise<ConversationRecord[]> {
  try {
    const res = await fetch(`${BASE_URL}/api/v1/conversations?limit=${limit}`, {
      credentials: "include",
    });
    if (!res.ok) return [];
    return await res.json();
  } catch {
    return [];
  }
}

export async function fetchConversationMessages(conversationId: string): Promise<MessageRecord[]> {
  try {
    const res = await fetch(`${BASE_URL}/api/v1/conversations/${conversationId}/messages`, {
      credentials: "include",
    });
    if (!res.ok) return [];
    return await res.json();
  } catch {
    return [];
  }
}

export async function createConversation(title: string): Promise<ConversationRecord> {
  const res = await fetch(`${BASE_URL}/api/v1/conversations`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    credentials: "include",
    body: JSON.stringify({ title: title.trim() }),
  });
  if (!res.ok) {
    throw new Error("Failed to create conversation.");
  }
  return res.json();
}

export async function renameConversation(id: string, title: string): Promise<ConversationRecord> {
  const res = await fetch(`${BASE_URL}/api/v1/conversations/${id}`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    credentials: "include",
    body: JSON.stringify({ title: title.trim() }),
  });
  if (!res.ok) {
    throw new Error("Failed to rename conversation.");
  }
  return res.json();
}

export async function deleteConversation(id: string): Promise<void> {
  const res = await fetch(`${BASE_URL}/api/v1/conversations/${id}`, {
    method: "DELETE",
    credentials: "include",
  });
  if (!res.ok) {
    throw new Error("Failed to delete conversation.");
  }
}
