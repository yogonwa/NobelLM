# CLAUDE.md
# This file loads into every session. Keep it short, universal, and pointer-based.
# Target: under 80 lines of actual content. Comments (lines starting with #)
# are stripped by Claude Code and don't count toward context.
# Run /pm:new-initiative to generate the first brief before editing this file.

---

## What this project is

NobelLM is a web app that scrapes, structures, and semantically searches over 100 years of Nobel Literature lectures and speeches. Powered by embeddings and generative AI, it lets users ask open-ended questions and receive grounded responses with citations from real source material. Live at [nobellm.com](https://nobellm.com).

---

## Tech stack at a glance

- Language: Python (backend), TypeScript (frontend)
- Runtime: Python 3.11.x required (3.13 breaks); Node.js 18+
- Frontend: React 18 + Vite, Tailwind CSS, React Router
- Backend: FastAPI (run from project root with PYTHONPATH set)
- Vector DB: Qdrant Cloud (production) / FAISS (development)
- Embedding: Modal cloud service (production) / sentence-transformers (development)
- LLM: OpenAI GPT-3.5-turbo
- Testing: pytest (backend), Vitest + React Testing Library (frontend)
- Deploy: Fly.io (separate frontend/backend apps)

---

## How to verify your work

- Backend tests:    `pytest`
- Frontend tests:   `cd frontend && npm run test:run`
- Frontend types:   `cd frontend && npx tsc -b --noEmit`
- Frontend lint:    `cd frontend && npm run lint`
- All checks:       Run backend then frontend — no single combined command

---

## PM-OS system

This project uses PM-OS. The current initiative, task status, and session
state are in `.pm/state.md`. Read this before starting any work.

For the full PM artifact system — briefs, specs, ADRs, lessons —
see `.pm/CLAUDE.md` (loads when you access .pm/ files).

For PM commands, type `/pm:` in any session to see available commands.

---

## Non-negotiables

- Always read `.pm/state.md` at the start of a session before doing anything else.
- Run all checks before marking any task complete. Never skip on failing tests.
- If a task would exceed its defined scope in the brief, stop and surface the question.
- Never hardcode model names, dimensions, or index paths — always use `get_model_config()`.
- Never modify `.env` directly. Use `backend/env.production.template` as the source of truth.

---

## Key reference files

<!-- These load on demand when relevant. Claude reads them when it needs detail.
     Add or remove lines as your project grows. Keep descriptions one line.
-->

@.pm/state.md          — current initiative, session state, open blockers
@.pm/CLAUDE.md         — PM-OS document system guide (briefs, specs, ADRs)
@.claude/skills/       — execution skills (TDD, YAGNI, risk tiers)
