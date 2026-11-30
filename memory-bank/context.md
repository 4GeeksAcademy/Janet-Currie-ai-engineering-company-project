# Context — HealthCore Digital (active)

## Goal

Milestone 9 Part 2: turn a completed Part 1 intake into three provisional proposal sections, evaluate them, and revise only the sections that fail. Part 3 approval, arbitration, and final documents stay out of scope. The contract is archived at [`archive/2026-11-30-milestone-9-part-2/milestone-9-part-2-context.md`](archive/2026-11-30-milestone-9-part-2/milestone-9-part-2-context.md). Part 1 remains archived at [`archive/2026-11-27-milestone-9-part-1/milestone-9-part-1-context.md`](archive/2026-11-27-milestone-9-part-1/milestone-9-part-1-context.md).

## Scope (this iteration)

- `POST /rfp/tickets/{ticket_id}/response-generation` starts from `intake_complete` only. The worker receives `ticket_id` and does not re-read the PDF.
- Drafts and evaluations stay on the existing department rows. Attempt history is a new `rfp_section_evaluation` child table created by `init_db()`. No Alembic and no new columns on `rfp_ticket` or `rfp_department_section`.
- Parallel revenue, clinical, and compliance generators, then parallel readability, relevance, and compliance evaluators. Three attempts maximum. Flesch Reading Ease floor is 40.
- The same `/backoffice/rfp` page starts generation, polls, and shows safe drafts. No Qdrant retrieval and no automatic chain from intake.

## Scope (standing)

- Keep shipped UIs runnable: `uis/website` (public), `uis/web` (staff JWT, including inventory).
- Phase 1 incident CLI: [`scripts/`](../scripts/).
- Phase 2 API: incidents, suppliers, staff JWT auth, inventory, telemetry, reporting, Celery queue.
- Sales forecast CLI: [`scripts/train_sales_forecast.py`](../scripts/train_sales_forecast.py) and [`scripts/eval_sales_forecast.py`](../scripts/eval_sales_forecast.py) (isolated `scripts/sales_forecast` uv env).
- Local stack: `docker compose up` starts website (3000), staff UI (3001), FastAPI (8000), Redis (6379), worker, Flower (5555).
- Treat [`docs/architecture_proposal.md`](../docs/architecture_proposal.md) as the blueprint before expanding beyond Phase 2.
- Do **not** invent production PHI flows or EHR integrations without explicit instruction.

## Constraints

- Company briefing: [`CONTEXT.md`](../CONTEXT.md) (do not edit without instruction).
- Milestone 1 static archives and Milestone 2 `src/types/**`, `src/utils/**` — import/reference only until instructed.
- APIs live only under `services/`.
- HIPAA (US) / UK GDPR apply to any patient-adjacent data handling.
- User/Profile stay in TinyDB only (`services/api/data/auth.json`).
- No commit/push/PR unless the user requests it.
- Treat implementation and validation as one task (see spec).
- Do not rewrite `memory-bank/archive/`. Leave `services/api/.coverage` untracked.
- Celery module is `app.celery_app`. Do not `load_dotenv` at Celery import time.
- Do not add sales-forecast training libraries (`scikit-learn`, `scipy`, `matplotlib`) to `services/api/pyproject.toml` or `scripts/requirements.txt`. The API project may include the Qdrant client, LangGraph, and the SQLite checkpoint package, mirrored in `services/api/requirements.txt`. Do not add those libraries to `scripts/requirements.txt`.

## Essential background

HealthCore: 12 outpatient clinics (US + UK), ~200 staff, ~$28M revenue.

Staff UI is `uis/web` (port 3001), not `uis/backoffice`. FastAPI lives at `services/api`. Browser API calls use `NEXT_PUBLIC_API_BASE_URL=http://localhost:8000`.

Completed iterations (do not load unless asked): `archive/2026-07-29-monorepo-ai-frontend/` through `archive/2026-11-30-milestone-9-part-2/`.

## Relevant files

| Path | Role |
|------|------|
| `CONTEXT.md` | Canonical company briefing |
| `docs/architecture_proposal.md` | Backend blueprint |
| `memory-bank/implementation-memory/index.md` | Durable implementation catalog |
| `archive/2026-11-13-agent-memory/agent-memory-context.md` | Archived agent-memory handoff |
| `archive/2026-11-18-agent-gaurdrails/agent-gaurdrails-context.md` | Archived harness handoff |
| `services/api/app/agent/` | Support agent, harness, privacy gate, and memory store. Do not add RFP nodes |
| `uis/web/src/components/KnowledgeAssistant.tsx` | Staff entry for the compliance agent |
| `archive/2026-11-30-milestone-9-part-2/milestone-9-part-2-context.md` | Archived Part 2 contract |
| `archive/2026-11-27-milestone-9-part-1/milestone-9-part-1-context.md` | Archived Part 1 contract |
| `data/pipelines/rfp_intake/` | Intake graph and Part 2 response graph |
| `services/api/app/rfp/` | Ticket persistence and upload orchestration |
| `uis/web/src/app/(protected)/backoffice/rfp/page.tsx` | Staff intake page |
