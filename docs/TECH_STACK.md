# Technology Stack — Multi-Agent Orchestra
Status: Approved Technology Selections | Version 1.1

## 1. Selected Stack Overview

| Layer | Technology | Version / Tooling | Responsibility | Status |
| :--- | :--- | :--- | :--- | :--- |
| **Frontend UI** | React + TypeScript | React 18+, Vite | Interactive workspace, chat timeline, event viewer | **Selected (Milestone 1)** |
| **Styling** | Tailwind CSS / CSS Modules | Minimalist, clean | Responsive workspace styling | **Selected (Milestone 1)** |
| **Backend API** | Python + FastAPI | Python 3.11+, FastAPI, Uvicorn | Async REST endpoints, payload validation, background dispatch | **Selected (Milestone 1)** |
| **Schema Validation** | Pydantic | Pydantic v2 | Strict request/response and domain models | **Selected (Milestone 1)** |
| **Database** | MongoDB | Motor (Async Python Driver) | Conversations, tasks, messages, execution events, file metadata | **Selected (Milestone 1)** |
| **Event Streaming** | Server-Sent Events (SSE) | FastAPI `StreamingResponse` | Real-time push of genuine execution events to frontend | **Selected (Milestone 1)** |
| **Orchestration** | LangGraph | `langgraph` | Stateful agent graph: Intake → Plan → Execute → Verify → Persist | **Selected (Milestone 1)** |
| **Cloud Model Provider** | Google Gemini API | `google-genai` SDK | Primary LLM inference engine for planning, execution, and verification | **Selected (Milestone 1)** |
| **Local Model Provider** | Ollama | REST via `httpx` | Local model inference (Llama 3, Mistral) | **Deferred (Milestone 3)** |
| **PDF Extraction** | PyMuPDF | `pymupdf` (`fitz`) | Text extraction from uploaded PDF documents | **Deferred (Milestone 2)** |
| **Data Analysis** | Pandas | `pandas` | Safe, sandboxed CSV parsing and summarization | **Deferred (Milestone 2)** |
| **Vector Database** | Lightweight Vector Store | ChromaDB / LanceDB | Embeddings and semantic retrieval for multi-document RAG | **Deferred (Milestone 4)** |
| **Browser Automation**| Playwright | `playwright` | Controlled web research | **Deferred (Milestone 5)** |
| **Desktop Companion** | Python Local Service | Custom secure daemon | Authenticated local computer folder actions | **Deferred (Milestone 5)** |

---

## 2. Key Architecture Decisions

1. **LangGraph as the Sole Orchestrator**:
   LangGraph natively provides stateful acyclic and cyclical execution, checkpointing, and clean inspection of intermediate node events. CrewAI is completely excluded to prevent redundant overlapping dependencies.
2. **Unified `ModelProvider` Abstraction**:
   All agent nodes interact with an abstract base class (`ModelProvider`). Gemini is the initial implementation; Ollama will be implemented under the exact same contract in Milestone 3 without altering the orchestration graph.
3. **Server-Sent Events (SSE) over Polling / WebSockets**:
   SSE is HTTP-native, simpler to implement and maintain than full WebSockets for unidirectional server-to-client event streaming, and avoids the performance bottlenecks and query spam of short-interval HTTP polling.
4. **FastAPI BackgroundTasks for Milestone 1**:
   In-process background tasks allow asynchronous task handling without the infrastructure overhead of setting up Redis and Celery during initial development.
5. **Isolated File Uploads**:
   Uploaded files are stored in `backend/uploads/` on the server filesystem, referenced by unique IDs in MongoDB, and strictly isolated from the frontend web root.
6. **Windows-Safe Vector Database (Milestone 4)**:
   When vector storage is implemented, preference will be given to stores with pre-built binary wheels on Windows to avoid local C++ compiler dependencies.

---

## 3. Environment Configuration (`.env.example`)

```env
# Application Environment
APP_ENV=development
API_HOST=127.0.0.1
API_PORT=8000
FRONTEND_PORT=5173
CORS_ORIGINS=http://localhost:5173

# Persistence
MONGODB_URI=mongodb://localhost:27017
MONGODB_DATABASE=multi_agent_orchestra

# Model Providers
DEFAULT_MODEL_PROVIDER=gemini
GEMINI_API_KEY=your_gemini_api_key_here
GEMINI_MODEL=gemini-2.5-flash

# Storage & Upload Limits
UPLOAD_DIR=./uploads
MAX_UPLOAD_SIZE_MB=10

# Deferred: Ollama Local Configuration (Milestone 3)
# OLLAMA_BASE_URL=http://localhost:11434
# OLLAMA_MODEL=llama3
```

> [!CAUTION]
> Never commit actual API keys or credentials. Add `.env` to `.gitignore` and only commit template variables in `.env.example`.
