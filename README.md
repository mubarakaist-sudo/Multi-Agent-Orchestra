# Multi-Agent Orchestra

A hybrid AI agent platform that coordinates specialized AI components through LangGraph to help users complete complex tasks with transparency and verification.

---

## Current Status
- **Milestone 1, Slice 1.1: Project Skeleton & Health-Check** — Completed and verified.
- **Current Milestone**: Milestone 1 (Core MVP).
- **Next Up**: Slice 1.2: Provider Abstraction & Google Gemini Integration.

---

## Documentation Index
- [Product Requirements Document (PRD)](docs/PRD.md)
- [System Architecture](docs/ARCHITECTURE.md)
- [Technology Stack](docs/TECH_STACK.md)
- [Database Design (MongoDB)](docs/DATABASE.md)
- [Development Tasks & Roadmap](docs/TASKS.md)
- [AI Assistant Instructions](AGENTS.md)

---

## Quickstart Guide for Beginners

### 1. Prerequisites
- **Python**: Version 3.11+
- **Node.js**: Version 18+ and `npm`
- **MongoDB**: Community Server running locally on port 27017 or a MongoDB Atlas URI

---

### 2. Backend Setup & Run

Open a terminal in the project root:

```bash
# 1. Navigate to the backend directory
cd backend

# 2. Copy the environment configuration template
cp .env.example .env

# 3. Create a Python virtual environment
python -m venv venv

# 4. Activate the virtual environment
# On Windows PowerShell:
.\venv\Scripts\Activate.ps1
# On macOS / Linux:
# source venv/bin/activate

# 5. Install dependencies
pip install -r requirements.txt

# 6. Start the FastAPI development server
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Verify the backend in your browser or with curl:
- Liveness Probe: `http://127.0.0.1:8000/health`
- MongoDB Readiness Probe: `http://127.0.0.1:8000/health/ready`
- Interactive OpenAPI Docs: `http://127.0.0.1:8000/docs`

---

### 3. Frontend Setup & Run

Open a second terminal in the project root:

```bash
# 1. Navigate to the frontend directory
cd frontend

# 2. Install Node dependencies
npm install

# 3. Start the Vite development server
npm run dev
```

Open your browser at `http://localhost:5173`. The application will immediately probe `/health` and `/health/ready` and display the live responses from your backend and MongoDB.

---

### 4. Running the Frontend Production Build

```bash
cd frontend
npm run build
```

This verifies that all TypeScript types compile without errors and bundles static production assets into `frontend/dist/`.
