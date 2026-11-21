# Product Requirements Document — Multi-Agent Orchestra
Status: Approved Roadmap & MVP Specification | Version 1.1

## 1. Product overview
Multi-Agent Orchestra is a hybrid AI agent platform that coordinates specialized AI components through a central orchestration layer to help users complete complex tasks. Users submit a goal; the system selects a workflow, coordinates components, monitors execution in real-time, validates outputs, and presents reliable results.

The long-term vision includes multimodal inputs (text, PDF, CSV, and voice) and controlled local computer interaction via an authenticated desktop companion.

## 2. Problem statement
Multi-step AI tasks require planning, analysis, verification, and output generation. A single uncoordinated model call frequently hallucinates, fails silently, or lacks transparency. Multi-Agent Orchestra solves this by providing:
- Explicit orchestration and task state tracking.
- Live, transparent execution visibility.
- Structured verification checks before returning results.
- Incremental, secure handling of external tools and local files.

## 3. Solution architecture summary
- **Frontend**: Clean React + TypeScript + Vite workspace for goal input, conversation history, and real-time execution event monitoring via Server-Sent Events (SSE).
- **Backend**: Python + FastAPI exposing REST endpoints for task creation and an SSE endpoint for streaming live execution events.
- **Background Execution**: In-process background task execution (`FastAPI BackgroundTasks`) for the local MVP, designed to transition to a durable distributed queue in production.
- **Orchestration**: LangGraph as the sole workflow engine (Intake → Plan → Execute → Verify → Persist).
- **Model Providers**: Shared `ModelProvider` abstraction with Google Gemini API as the primary active provider, architected to allow Ollama integration in subsequent milestones.
- **Persistence**: MongoDB storing conversations, messages, tasks, execution events, and upload metadata.

## 4. Goals & Non-goals

### Goals
- Submit text goals through an intuitive web workspace.
- Run an asynchronous, non-blocking agent pipeline coordinated by LangGraph.
- Stream real backend execution events to the frontend via SSE.
- Verify model outputs against basic consistency invariants before completing tasks.
- Persist all conversations, tasks, and event timelines in MongoDB.
- Keep model integrations decoupled behind a clean provider interface.

### Initial MVP Non-goals
- Full vector database RAG indexing (deferred to Milestone 4).
- Production voice transcription / speech-to-text (deferred to Milestone 5).
- Unrestricted computer control, shell execution, or browser automation (deferred to Milestone 5).
- Multiple orchestration frameworks (CrewAI is explicitly excluded; LangGraph is the sole engine).
- Multi-tenant authentication, user billing, or public agent marketplace.

## 5. Functional requirements

### FR-01 Workspace & History
- Interactive chat and task workspace.
- Left sidebar with conversation history and a "New Task" action.
- Central message timeline displaying user goals and assistant responses.
- Collapsible execution inspection panel showing real-time event logs for the active task.

### FR-02 Goal submission & Lifecycle
- Accept user text goals via a composer input.
- Validate request payload and generate durable `conversation_id` and `task_id`.
- Transition task states cleanly: `queued` → `running` → `completed` | `failed`.
- Safely handle and surface task cancellation and error codes.

### FR-03 Model Provider Layer
- Unified `ModelProvider` abstraction defining `generate(messages, options)` and `health_check()`.
- Active implementation: Google Gemini API (`google-genai`).
- Keep credentials server-side; client never touches API keys.
- Cleanly report provider errors (rate limits, context overflow, auth errors) without crashing.

### FR-04 Orchestration (LangGraph)
- Execute workflows through a single deterministic LangGraph state machine:
  1. **Intake/Validation**: Parse goal, validate constraints.
  2. **Planner**: Classify task intent and structure execution plan.
  3. **Execution**: Invoke appropriate provider prompt / component.
  4. **Verification**: Inspect generated output for quality, non-empty invariants, and safety.
  5. **Completion**: Persist result message and update task status.

### FR-05 Real-time Execution Monitoring (SSE)
- Stream real execution events from backend to frontend using Server-Sent Events (`GET /api/v1/tasks/{id}/stream`).
- Events include component name, event type (e.g. `node_start`, `node_complete`, `verification`), status, and summary.
- The UI must render genuine execution events; mock or simulated progress tickers are prohibited.
- Provide a fallback REST endpoint (`GET /api/v1/tasks/{id}/events`) to fetch historical events upon client reconnection.

### FR-06 File Handling (Planned Foundation)
- Controlled file upload endpoint (`POST /api/v1/uploads`).
- Uploaded files saved to a dedicated local directory (`backend/uploads/`), strictly isolated from frontend public assets.
- Enforce strict size limits (e.g. max 10MB) and allowed MIME types (PDF, CSV).
- Task schema references uploaded files via `file_ids`.
- Full PDF parsing and CSV analysis are introduced in Milestone 2.

### FR-07 Local Desktop Companion & Browser Automation (Future)
- Out of scope for initial MVP.
- Documented for Milestone 5 as an isolated, authenticated local service with explicit folder boundaries and user confirmation.

### FR-08 Voice Interaction (Future)
- Out of scope for initial MVP.
- Documented for Milestone 5 as an optional speech-to-text input layer.

## 6. Phased Milestone Roadmap

### Milestone 1 — Core MVP: Orchestrated Goal Execution
- Vertical end-to-end slice:
  - React + TypeScript workspace with task input and timeline.
  - FastAPI backend with MongoDB persistence.
  - Gemini model provider implementation.
  - LangGraph workflow (Intake → Plan → Execute → Verify).
  - Background execution via FastAPI `BackgroundTasks`.
  - Real-time execution events streamed via SSE.
  - Verification check and persistence of completed results.

### Milestone 2 — Document & Data Workflows
- Secure file upload handling (`backend/uploads/`).
- PDF text extraction via PyMuPDF for document Q&A.
- CSV parsing and structured summarization with Pandas.
- Specialized analysis prompts within LangGraph.

### Milestone 3 — Local Model Integration & Reliability
- Concrete Ollama provider implementation behind `ModelProvider`.
- Runtime model/provider switching (Gemini vs. Ollama).
- Bounded retries and fallback recovery in LangGraph.

### Milestone 4 — Advanced Retrieval (Vector RAG)
- Vector database selection (lightweight/embedded store compatible with Windows development).
- Document chunking, embedding generation, and semantic retrieval for multi-document Q&A.

### Milestone 5 — Future Capabilities
- Local desktop companion with strict permissions.
- Allowlisted Playwright browser automation.
- Voice transcription and review modal.

## 7. Acceptance criteria for Milestone 1 (Initial MVP)
1. **Frontend**: Vite app starts without errors; user can enter a goal and observe real-time progress.
2. **Backend**: FastAPI runs cleanly, connects to MongoDB, and serves endpoints.
3. **Execution**: Task is processed asynchronously via LangGraph and Google Gemini.
4. **Transparency**: Real execution events stream to the UI via SSE without UI blocking.
5. **Verification**: LangGraph verification step executes and logs its result before task completion.
6. **Persistence**: Conversation, messages, task, and execution events are verified in MongoDB.
7. **Security**: No secrets or API keys are exposed to the client or committed to Git.
