# System Architecture — Multi-Agent Orchestra
Status: Approved Architectural Specification | Version 1.1

## 1. Architectural Overview
Multi-Agent Orchestra separates concerns into distinct, loosely coupled layers:
1. **Frontend Presentation Layer**: Interactive workspace built in React + TypeScript + Vite.
2. **Backend API & Service Layer**: Asynchronous FastAPI service handling validation, lifecycle management, and event streaming.
3. **Background Execution**: In-process asynchronous task runner using FastAPI `BackgroundTasks` for the initial MVP.
4. **Orchestration Layer**: State machine coordination managed solely by LangGraph.
5. **Model Provider Abstraction**: Common interface isolating LLM providers (Gemini active in MVP, Ollama deferred to Milestone 3).
6. **Data & Storage Layer**: MongoDB for relational metadata/history; local controlled filesystem for uploaded files.

```mermaid
flowchart TD
    Client["Frontend (React + Vite)"] -- "1. POST /api/v1/tasks" --> API["FastAPI Backend"]
    API -- "2. Create Task & Return 202 Accepted" --> Client
    API -- "3. Dispatch Task" --> Runner["FastAPI BackgroundTasks"]
    Client -- "4. Connect EventSource GET /tasks/{id}/stream" --> SSE["SSE Stream Endpoint"]
    Runner --> LG["LangGraph Engine"]
    LG --> MP["ModelProvider (Gemini)"]
    LG -- "5. Emit Execution Events" --> DB[("MongoDB")]
    DB -. "6. Stream Events" .-> SSE
    SSE -. "7. Live Events" .-> Client
```

---

## 2. Core Components

### 2.1 Frontend (React + TypeScript + Vite)
- **Role**: Provides the interactive user workspace (chat composer, conversation history, task detail view, and live execution timeline).
- **Network Communication**:
  - Standard REST calls over HTTP (`POST /api/v1/conversations`, `POST /api/v1/tasks`, `POST /api/v1/uploads`).
  - Server-Sent Events (SSE) via `EventSource` (`GET /api/v1/tasks/{id}/stream`) for real-time execution events.
  - Fallback REST endpoint (`GET /api/v1/tasks/{id}/events`) for fetching historical logs when re-opening a past task or reconnecting after network loss.
- **Security Rule**: The frontend never stores, transmits, or has access to model provider credentials or API keys.

### 2.2 Backend & API (Python + FastAPI)
- **Role**: Validates requests, authenticates inputs, enforces rate/size limits, persists domain models, and initiates agent workflows.
- **Endpoints**:
  - `POST /api/v1/conversations`: Create conversation.
  - `GET /api/v1/conversations`: List conversations.
  - `GET /api/v1/conversations/{id}`: Get conversation details and message history.
  - `POST /api/v1/tasks`: Submit a goal, create a task record in MongoDB, enqueue background execution, and return `202 Accepted` with `task_id`.
  - `GET /api/v1/tasks/{id}`: Inspect task status and result.
  - `GET /api/v1/tasks/{id}/events`: Retrieve all persisted execution events.
  - `GET /api/v1/tasks/{id}/stream`: Stream real-time execution events using SSE.
  - `POST /api/v1/uploads`: Upload files with size/MIME validation.

### 2.3 Background Execution Strategy
- **Initial MVP Approach**: FastAPI `BackgroundTasks`.
  - Tasks are enqueued immediately upon receiving `POST /api/v1/tasks`.
  - The API responds immediately to the frontend with `{ "task_id": "...", "status": "queued" }`, preventing HTTP timeout issues.
- **Architectural Trade-off & Limitations**:
  > [!WARNING]
  > In-process `BackgroundTasks` run within the FastAPI application memory space. If the server process crashes or restarts, any in-flight background task will terminate and be marked as `failed` or left incomplete.
- **Future Production Roadmap**: The orchestrator dispatch interface is isolated so that switching from in-process `BackgroundTasks` to a distributed queue (e.g., Redis + ARQ or Celery) requires zero changes to the LangGraph workflow or frontend contracts.

### 2.4 Orchestration Layer (LangGraph)
- **Role**: Executes the stateful agent workflow as a deterministic directed graph.
- **Workflow Steps**:
  1. `intake_node`: Inspects goal and parameters, initializes state.
  2. `planning_node`: Categorizes task type and sets execution strategy.
  3. `execution_node`: Invokes the active `ModelProvider` with task prompt.
  4. `verification_node`: Evaluates model output for completion, structural validity, and absence of errors.
  5. `persist_node`: Writes the assistant response to `messages`, updates the `tasks` record to `completed`, and records final event.
- **Event Emitting**: Every node transition emits a typed `ExecutionEvent` directly to MongoDB and pushes it to the active SSE channel.

### 2.5 Model Provider Layer
- **Role**: Provides a clean contract separating the application from underlying LLM SDKs.
- **Interface**:
  ```python
  class ModelProvider(ABC):
      @abstractmethod
      async def generate(self, messages: list[dict], options: dict) -> ModelResponse:
          """Generate a completion from the model."""
          pass

      @abstractmethod
      async def health_check(self) -> ProviderStatus:
          """Verify provider connectivity and credentials."""
          pass
  ```
- **Implementations**:
  - **Gemini Provider** (Active in Milestone 1): Uses `google-genai` SDK.
  - **Ollama Provider** (Deferred to Milestone 3): Uses standard HTTP REST / local Ollama API.

### 2.6 Persistence Layer (MongoDB)
- Manages 5 core collections: `conversations`, `messages`, `tasks`, `execution_events`, `uploaded_files`.
- Task records hold an explicit `file_ids` array referencing `uploaded_files`.
- Execution events are sequentially indexed (`task_id`, `sequence`) for reliable ordering and replay.

### 2.7 File Storage & Handling
- **Storage Location**: Uploads are saved to `backend/uploads/` (configured via environment variable).
- **Security Isolation**: The upload directory is located strictly outside the frontend `public/` directory and is never served as raw static files without backend authorization.
- **Validation**: Enforces a strict 10MB file-size limit and whitelisted MIME types (`application/pdf`, `text/csv`).
- **Processing**: Milestone 1 stores upload metadata and files. Parsing (PyMuPDF for PDF, Pandas for CSV) begins in Milestone 2.

---

## 3. Real-Time Event Streaming (SSE)

### 3.1 Streaming Mechanism
- The client establishes an SSE connection: `GET /api/v1/tasks/{id}/stream`.
- The backend yields SSE messages formatted as:
  ```text
  event: execution_event
  data: {"task_id": "...", "sequence": 1, "component": "planner", "event_type": "node_start", "status": "running", "summary": "Analyzing user goal...", "created_at": "..."}
  ```
- When the task completes or fails, a terminal event (`event_type: "task_complete"` or `"task_failed"`) is emitted, and the connection closes gracefully.

### 3.2 Reconnection & Resilience
- If the SSE connection drops (network glitch, page refresh), the frontend can:
  1. Fetch all past events via `GET /api/v1/tasks/{id}/events`.
  2. If the task is still `running`, reconnect to `GET /api/v1/tasks/{id}/stream` to receive future events.
- No synthetic or fake progress bars are permitted; only genuine backend events are displayed.

---

## 4. Future Milestone Architecture (Preserved Vision)

### 4.1 Local Desktop Companion (Milestone 5)
- Runs as an independent local service on the user's host machine.
- Communicates with the backend using authenticated, encrypted mutual tokens.
- Operates strictly within user-designated folder boundaries with explicit confirmation prompts for file modifications or execution.

### 4.2 Browser Automation (Milestone 5)
- Sandboxed Playwright runner triggered only for allowlisted research tasks.

### 4.3 Voice Interaction (Milestone 5)
- Client-side audio capture forwarded to an authorized speech-to-text service with transcript confirmation before task dispatch.
