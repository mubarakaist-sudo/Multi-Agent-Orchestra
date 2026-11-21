# AGENTS.md — AI Coding Assistant Instructions

## Project Context
Multi-Agent Orchestra is a hybrid AI agent platform coordinating specialized components through LangGraph. Before making substantial changes, review [PRD.md](file:///c:/Users/mubar/OneDrive/Desktop/MAAS/docs/PRD.md), [ARCHITECTURE.md](file:///c:/Users/mubar/OneDrive/Desktop/MAAS/docs/ARCHITECTURE.md), [TECH_STACK.md](file:///c:/Users/mubar/OneDrive/Desktop/MAAS/docs/TECH_STACK.md), [DATABASE.md](file:///c:/Users/mubar/OneDrive/Desktop/MAAS/docs/DATABASE.md), and [TASKS.md](file:///c:/Users/mubar/OneDrive/Desktop/MAAS/docs/TASKS.md).

## Core Rules
1. **Implement Only the Currently Approved Milestone**: Do not jump ahead into deferred milestones (e.g., Ollama, vector RAG, voice, desktop companion).
2. **Follow Vertical-Slice Implementation**: Build testable end-to-end functionality rather than disconnected mock layers.
3. **No CrewAI**: LangGraph is the sole orchestration engine. Do not introduce CrewAI.
4. **Provider Abstraction**: Agents must always call the shared `ModelProvider` abstraction (`backend/app/providers/`), never vendor SDKs directly. Google Gemini is the active provider for Milestone 1.
5. **Real Events via SSE**: Emit genuine `ExecutionEvent` records over Server-Sent Events (`/api/v1/tasks/{id}/stream`). Never generate artificial progress bars or mock execution delays.
6. **Background Tasks**: Use FastAPI `BackgroundTasks` for local MVP asynchronous execution. Keep the interface decoupled so a durable queue (e.g., Redis/ARQ) can be dropped in later.
7. **Security & Secrets**:
   - Never commit or log API keys, passwords, or tokens.
   - Files are stored in `backend/uploads/` and must never be placed in frontend public directories.
   - Model outputs, user uploads, and web content must be treated as untrusted.
   - Never execute arbitrary shell commands from model output.
8. **Explicit Persistence**:
   - Keep MongoDB models typed with Pydantic.
   - Tasks must reference uploads using `file_ids: list[str]`.
9. **Explain Changes for Beginners**: The project owner is learning full-stack engineering. Explain unfamiliar concepts, commands, and architectural trade-offs in plain, accessible language.

## Workflow for Each Task
1. Review relevant documentation and inspect existing code.
2. State the smallest, reviewable implementation plan.
3. Implement only the requested scope.
4. Run relevant tests, builds, and lint checks.
5. Report changed files, commands executed, and verified results.
6. Stop and wait for user approval before moving to the next slice or milestone.
