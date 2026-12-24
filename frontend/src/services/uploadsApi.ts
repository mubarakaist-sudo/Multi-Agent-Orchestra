/**
 * File & Note Upload API service backed by MongoDB Atlas.
 */
import { getAuthHeaders } from "./authHeaders";

const BASE_URL = import.meta.env.VITE_BACKEND_URL || "";

export interface UploadRecord {
  id: string;
  filename: string;
  content_type: string;
  source_type: "file" | "note";
  size_bytes: number;
  char_count: number;
  truncated: boolean;
  created_at: string;
}

export const ACCEPTED_FILE_TYPES = ".pdf,.docx,.xlsx,.xlsm,.csv,.txt,.md,.json";

export async function uploadFile(file: File): Promise<UploadRecord> {
  const headers = await getAuthHeaders();
  const formData = new FormData();
  formData.append("file", file);

  const res = await fetch(`${BASE_URL}/api/v1/uploads`, {
    method: "POST",
    headers,
    body: formData,
  });

  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: "Failed to upload file." }));
    throw new Error(err.detail || "Failed to upload file.");
  }

  return res.json();
}

export async function createNote(title: string, content: string): Promise<UploadRecord> {
  const headers = await getAuthHeaders({ "Content-Type": "application/json" });
  const res = await fetch(`${BASE_URL}/api/v1/uploads/note`, {
    method: "POST",
    headers,
    body: JSON.stringify({ title: title.trim() || "Quick note", content: content.trim() }),
  });

  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: "Failed to save note." }));
    throw new Error(err.detail || "Failed to save note.");
  }

  return res.json();
}

export async function deleteUpload(uploadId: string): Promise<void> {
  const headers = await getAuthHeaders();
  const res = await fetch(`${BASE_URL}/api/v1/uploads/${uploadId}`, {
    method: "DELETE",
    headers,
  });

  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: "Failed to delete attachment." }));
    throw new Error(err.detail || "Failed to delete attachment.");
  }
}
