# Database Design — MongoDB
Status: Approved Database Specification | Version 1.1

## 1. Overview
Multi-Agent Orchestra uses MongoDB as its primary persistence engine via the asynchronous `Motor` driver. 

Key principles:
- **Separation of Binary Storage**: Raw files are never stored inside MongoDB documents; they are saved to a controlled local storage path (`backend/uploads/`) and referenced via the `uploaded_files` collection.
- **Relational Integrity**: Tasks reference files through explicit `file_ids` arrays.
- **Auditability**: Granular execution events are persisted sequentially, allowing complete task replay and verification auditing.
- **Zero Secrets**: API keys, credentials, and sensitive connection strings must never be stored in database collections.

---

## 2. Collections & Schemas

### 2.1 `conversations`
Represents an ongoing interaction thread grouping tasks and messages.
```json
{
  "_id": "ObjectId",
  "title": "string (auto-generated from first goal or user-defined)",
  "created_at": "datetime (UTC)",
  "updated_at": "datetime (UTC)",
  "status": "string ('active' | 'archived')"
}
```

### 2.2 `messages`
Represents human and agent chat messages presented on the conversation timeline.
```json
{
  "_id": "ObjectId",
  "conversation_id": "ObjectId (ref: conversations)",
  "role": "string ('user' | 'assistant' | 'system')",
  "content": "string",
  "provider": "string | null (e.g. 'gemini')",
  "model": "string | null (e.g. 'gemini-2.5-flash')",
  "created_at": "datetime (UTC)"
}
```

### 2.3 `tasks`
Tracks the lifecycle, parameters, and outcome of an orchestrated agent goal.
```json
{
  "_id": "ObjectId",
  "conversation_id": "ObjectId (ref: conversations)",
  "goal": "string (raw user input)",
  "status": "string ('queued' | 'running' | 'completed' | 'failed' | 'cancelled')",
  "workflow_name": "string (e.g. 'standard_orchestration')",
  "provider": "string (e.g. 'gemini')",
  "model": "string (e.g. 'gemini-2.5-flash')",
  "file_ids": ["ObjectId (ref: uploaded_files)"],
  "created_at": "datetime (UTC)",
  "started_at": "datetime (UTC) | null",
  "completed_at": "datetime (UTC) | null",
  "result_message_id": "ObjectId (ref: messages) | null",
  "error_message": "string | null"
}
```

### 2.4 `execution_events`
Stores fine-grained step-by-step progress events emitted by LangGraph nodes. Streamed live to frontend via SSE.
```json
{
  "_id": "ObjectId",
  "task_id": "ObjectId (ref: tasks)",
  "sequence": "integer (1-based ascending order per task)",
  "component": "string (e.g. 'intake', 'planner', 'executor', 'verifier')",
  "event_type": "string ('node_start' | 'node_complete' | 'verification' | 'task_complete' | 'error')",
  "status": "string ('running' | 'success' | 'failed')",
  "summary": "string (human-readable event description)",
  "created_at": "datetime (UTC)",
  "duration_ms": "integer | null"
}
```

### 2.5 `uploaded_files`
Stores metadata and filesystem locations of user-uploaded files.
```json
{
  "_id": "ObjectId",
  "conversation_id": "ObjectId (ref: conversations)",
  "original_filename": "string (sanitized)",
  "content_type": "string ('application/pdf' | 'text/csv')",
  "size_bytes": "integer (max 10485760)",
  "storage_path": "string (relative path within backend/uploads/)",
  "processing_status": "string ('pending' | 'processed' | 'failed')",
  "created_at": "datetime (UTC)"
}
```

### 2.6 `users` (Deferred — Milestone 5 / Production)
```json
{
  "_id": "ObjectId",
  "email": "string",
  "display_name": "string",
  "password_hash": "string",
  "status": "string ('active' | 'suspended')",
  "created_at": "datetime (UTC)"
}
```

---

## 3. Database Indexes

To ensure fast lookups and efficient SSE replay, the following indexes are required:

| Collection | Index Specification | Purpose |
| :--- | :--- | :--- |
| `conversations` | `{ updated_at: -1 }` | Fast sorting of user conversation history |
| `messages` | `{ conversation_id: 1, created_at: 1 }` | Chronological message retrieval per conversation |
| `tasks` | `{ conversation_id: 1, created_at: -1 }` | Fetching latest tasks in a conversation |
| `tasks` | `{ status: 1 }` | Querying active or queued tasks |
| `execution_events` | `{ task_id: 1, sequence: 1 }` (Unique compound) | Ordered event playback and SSE event deduplication |
| `uploaded_files` | `{ conversation_id: 1, created_at: -1 }` | Listing files belonging to a conversation |

---

## 4. Integrity and Lifecycle Rules

1. **Cascade Logic**: Deleting a conversation archives associated tasks, messages, and execution events.
2. **File Cleanup**: If an upload record is removed, the corresponding physical file in `backend/uploads/` is deleted.
3. **Immutability of Events**: `execution_events` records are append-only. Once written, they are never updated.
4. **Non-Durable Background Task State Handling**: If the backend restarts while a task is `running`, a startup reconciliation routine will mark orphaned `running` tasks as `failed` with error message `"Task interrupted due to server restart"`.
