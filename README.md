# Multi-Agent Orchestra

A hybrid AI agent platform that coordinates specialized AI components through LangGraph to help users complete complex tasks with structured planning, execution, verification, and persistent multi-turn conversations.

---

## Main Features

- **LangGraph Task Orchestration**: Asynchronous workflow pipeline (`planner` -> `executor` -> `verifier` -> `synthesizer`) dispatched via FastAPI `BackgroundTasks`.
- **Provider Abstraction**: Unified `ModelProvider` interface (`backend/app/providers/`) with Google Gemini active for Milestone 1.
- **Persistent Multi-Turn Conversations**: MongoDB-backed conversations and message timelines supporting follow-up prompts with prior conversation context.
- **Task Tracking & History**: Durable task status tracking (`queued`, `running`, `completed`, `failed`), execution events, and recent task/conversation views.
- **Authentication & Email Verification**: Firebase Authentication integration with email/password sign-up, verification email enforcement, and password reset flows.
- **Health & Readiness Probes**: Liveness (`/health`), MongoDB readiness (`/health/ready`), and zero-quota provider health (`/api/v1/provider/health`) endpoints.

---

## Technology Stack

- **Frontend**: React 18, TypeScript, Vite, Firebase Web SDK
- **Backend**: Python 3.11+, FastAPI, Uvicorn, Pydantic v2, `google-genai`
- **Orchestration**: LangGraph
- **Database**: MongoDB (`pymongo` `AsyncMongoClient`)

---

## Project Structure

```text
MAAS/
├── backend/
│   ├── app/
│   │   ├── api/            # FastAPI routes (health, auth, tasks, conversations, prompt)
│   │   ├── core/           # Configuration, security, and rate limiting
│   │   ├── db/             # MongoDB connection manager and repositories
│   │   ├── orchestration/  # LangGraph workflow state, nodes, and graph builder
│   │   ├── providers/      # ModelProvider abstraction and Gemini implementation
│   │   ├── schemas/        # Pydantic request/response schemas
│   │   ├── services/       # Email and supporting services
│   │   └── main.py         # FastAPI application entrypoint
│   ├── tests/              # Backend unit and integration tests
│   ├── uploads/            # Local upload storage (gitignored)
│   ├── .env.example        # Backend environment template
│   └── requirements.txt    # Python dependencies
├── frontend/
│   ├── src/
│   │   ├── components/     # Auth and workspace UI components
│   │   ├── context/        # React AuthContext
│   │   ├── services/       # API clients and Firebase initialization
│   │   ├── App.tsx         # Root application component
│   │   └── main.tsx        # React entrypoint
│   ├── .env.example        # Frontend environment template
│   ├── index.html
│   ├── package.json
│   └── vite.config.ts
├── docs/                   # PRD, Architecture, Tech Stack, Database, and Tasks docs
├── AGENTS.md               # AI coding assistant instructions
└── README.md
```

---

## Prerequisites

- **Python**: Version 3.11+
- **Node.js**: Version 18+ and `npm`
- **MongoDB**: Community Server running locally on port `27017` (or a MongoDB Atlas URI)
- **Google Gemini API Key**: Required for live model inference
- **Firebase Project**: Required for frontend authentication

---

## Installation & Environment Configuration

### 1. Backend Setup

```bash
cd backend

# Copy environment template and fill in your values
cp .env.example .env

# Create and activate a Python virtual environment
python -m venv venv
# Windows PowerShell:
.\venv\Scripts\Activate.ps1
# macOS / Linux:
# source venv/bin/activate

# Install dependencies
pip install -r requirements.txt
```

Edit `backend/.env` and configure:
- `MONGODB_URI` (e.g. `mongodb://127.0.0.1:27017`)
- `MONGODB_DATABASE` (e.g. `multi_agent_orchestra`)
- `GEMINI_API_KEY` (your Google Gemini API key)

### 2. Frontend Setup

```bash
cd frontend

# Copy environment template and fill in your Firebase Web App values
cp .env.example .env

# Install Node dependencies
npm install
```

Edit `frontend/.env` with your `VITE_FIREBASE_*` settings from the Firebase Console.

---

## Running the Application

### Start the Backend

```bash
cd backend
.\venv\Scripts\Activate.ps1   # or: source venv/bin/activate
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Useful backend URLs:
- Liveness Probe: `http://127.0.0.1:8000/health`
- MongoDB Readiness Probe: `http://127.0.0.1:8000/health/ready`
- Provider Health: `http://127.0.0.1:8000/api/v1/provider/health`
- Interactive OpenAPI Docs: `http://127.0.0.1:8000/docs`

### Start the Frontend

In a second terminal:

```bash
cd frontend
npm run dev
```

Open `http://localhost:5173` in your browser.

---

## Running Tests & Builds

### Backend Tests

```bash
cd backend
.\venv\Scripts\python.exe tests/test_conversation_flow.py
.\venv\Scripts\python.exe tests/test_tasks_api.py
.\venv\Scripts\python.exe tests/test_orchestration.py
.\venv\Scripts\python.exe tests/test_repositories.py
.\venv\Scripts\python.exe tests/test_gemini_provider.py
```

### Frontend Type-Check & Production Build

```bash
cd frontend
npm run build
```

---

## Documentation Index

- [Product Requirements Document (PRD)](docs/PRD.md)
- [System Architecture](docs/ARCHITECTURE.md)
- [Technology Stack](docs/TECH_STACK.md)
- [Database Design (MongoDB)](docs/DATABASE.md)
- [Development Tasks & Roadmap](docs/TASKS.md)
- [AI Assistant Instructions](AGENTS.md)
