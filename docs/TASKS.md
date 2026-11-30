# Development Tasks and Milestones — Multi-Agent Orchestra
Status: Approved Vertical-Slice Development Plan | Version 1.1

> [!IMPORTANT]
> Mark an item complete `[x]` only after automated tests and manual end-to-end verification pass.

---

## Milestone 1 — Core MVP: Orchestrated Goal Execution (Current Target)

### Slice 1.1: Project Skeleton & Environment Foundation
- [x] Create repository directory layout (`frontend/`, `backend/`, `docs/`).
- [x] Add `.gitignore` and `.env.example` with required configurations.
- [x] Set up Python virtual environment, FastAPI application structure, and Uvicorn runner.
- [x] Set up MongoDB connection client with async `PyMongo` (`AsyncMongoClient`) and test ping.
- [x] Scaffold React + TypeScript + Vite application.
- [x] Verify frontend-to-backend connectivity via `/health` and `/health/ready` endpoints.

### Slice 1.2: Provider Abstraction & Google Gemini Integration
- [x] Define abstract base class `ModelProvider` in `backend/app/providers/base.py` (`generate`, `health_check`, `test_connection`).
- [x] Implement `GeminiProvider` using the official `google-genai` SDK in `backend/app/providers/gemini.py`.
- [x] Implement a provider factory to instantiate the configured provider (`DEFAULT_MODEL_PROVIDER=gemini`).
- [x] Add unit test verifying Gemini provider handles credentials safely, parses inputs, and handles error responses.

### Slice 1.3: Background Task Runner & LangGraph Orchestration
- [x] Define Pydantic domain schemas in `backend/app/schemas/` (`Conversation`, `Task`, `ExecutionEvent`, `Message`, `PlannerOutput`).
- [x] Implement MongoDB repositories for inserting and querying conversations, tasks, messages, and events.
- [x] Build the core LangGraph state machine in `backend/app/orchestration/`:
  - `intake_node`: Validates goal input and sets task state.
  - `planner_node`: Classifies task intent and structures prompt.
  - `execution_node`: Calls `ModelProvider.generate`.
  - `verification_node`: Evaluates model output for quality and invariants.
  - `persist_node`: Saves assistant message and marks task `completed`.
- [x] Integrate FastAPI `BackgroundTasks` in `POST /api/v1/tasks` to dispatch the LangGraph workflow asynchronously without blocking HTTP requests.
- [x] Implement startup reconciliation routine to mark orphaned `running` tasks as `failed` on server restart.

### Slice 1.4: Real-time Event Streaming (SSE) & React UI Workspace
- [ ] Implement SSE endpoint `GET /api/v1/tasks/{id}/stream` yielding formatted `execution_event` payloads.
- [ ] Implement fallback endpoint `GET /api/v1/tasks/{id}/events` for replaying historical events.
- [ ] Build React workspace interface:
  - Sidebar with conversation list and "New Task" button.
  - Central chat timeline rendering user goals and assistant responses.
  - Composer input with loading/disabled states during active task execution.
  - Execution Inspector drawer showing live, genuine execution events streamed via `EventSource`.
- [ ] Implement auto-reconnect and state recovery in the frontend SSE hook.

### Slice 1.5: End-to-End Testing & MVP Acceptance
- [ ] Run full end-to-end task flow: User submits goal → Background task fires → LangGraph executes → Live events appear on UI → Verification passes → Result displays on timeline.
- [ ] Verify MongoDB collections contain accurate, consistent data (`conversations`, `messages`, `tasks`, `execution_events`).
- [ ] Test failure cases: Invalid API key, simulated model error, prompt rejection.
- [ ] Verify no secrets are exposed in browser network panel or committed to Git.
- [ ] Confirm all Milestone 1 Acceptance Criteria are satisfied.

---

## Milestone 2 — File Handling & Data Workflows (Next Up)
- [ ] Implement secure upload endpoint `POST /api/v1/uploads` saving to `backend/uploads/` with 10MB limit and MIME validation.
- [ ] Persist file metadata in `uploaded_files` and link `file_ids` in `tasks`.
- [ ] Integrate PyMuPDF (`fitz`) for local PDF text extraction.
- [ ] Integrate Pandas for safe CSV parsing, data validation, and automated summarization.
- [ ] Add specialized LangGraph workflow branches for document Q&A and tabular analysis.

---

## Milestone 3 — Local Model Integration & Reliability
- [ ] Implement `OllamaProvider` behind the existing `ModelProvider` contract.
- [ ] Add runtime provider switching between Gemini and Ollama.
- [ ] Add bounded retry mechanisms and fallback strategies in LangGraph nodes.
- [ ] Test local offline workflow execution using Ollama.

---

## Milestone 4 — Advanced Retrieval (Vector RAG)
- [ ] Evaluate and select Windows-compatible embedded vector database (e.g., ChromaDB / LanceDB).
- [ ] Build document chunking and vector embedding generation pipeline.
- [ ] Integrate semantic retrieval node into LangGraph for grounded, multi-document synthesis.

---

## Milestone 5 — Future Capabilities & Hardening
- [ ] Design and implement secure local desktop companion daemon with authenticated token pairing.
- [ ] Add user-confirmation prompt for any file mutation or sensitive local action.
- [ ] Implement allowlisted Playwright browser automation agent.
- [ ] Add speech-to-text voice input and transcript review dialog.
- [ ] Production hardening: Transition `BackgroundTasks` to distributed worker (Redis + ARQ/Celery), configure HTTPS, and add user authentication.
