# Context — HealthCore Digital (active)

## Goal

Milestone 10 Part 1: push one `rfp_ticket_created` notice to the existing RFP dashboard over authenticated Server-Sent Events. Contract: [`milestone-10-part-1-context.md`](../milestone-10-part-1-context.md). Milestone 9 stays in place. Part 3 is archived at [`archive/2026-12-02-milestone-9-part-3/milestone-9-part-3-context.md`](archive/2026-12-02-milestone-9-part-3/milestone-9-part-3-context.md).

## Scope (this iteration)

- Emit after `persist_completion` returns. The event payload status is the literal `analyzing`. The ticket row keeps its real status.
- `GET /notifications/stream` uses the existing staff JWT. A small journal in the RFP database fans the arrival out to each signed-in viewer.
- The existing `/backoffice/rfp` page shows a “New RFP — needs processing” notice and reconnects after a drop. Detail polling stays.

## Verified integration seams

- Provisional row: `create_ticket` sets `analyzing` and leaves `rfp_id` empty.
- Acceptance: `complete_intake` assigns `rfp_id`, safe metadata, and `intake_complete` in one commit. There is no committed accepted row that is still `analyzing`.
- Writer: `run_rfp_intake` calls `persist_completion` only when intake outcome is `intake_complete`. Discard, PHI block, and failure do not.
- Dashboard: `uis/web/src/components/rfp/RfpIntake.tsx` on `/backoffice/rfp`. The list request uses the default 20-row page. Opening a ticket calls `setActiveId`.
- Authorization: `get_current_user`. List and detail are not filtered by owner. Any active staff user can read every ticket.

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

Completed iterations (do not load unless asked): `archive/2026-07-29-monorepo-ai-frontend/` through `archive/2026-12-02-milestone-9-part-3/`.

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
| `uis/web/src/app/(protected)/backoffice/rfp/page.tsx` | Staff RFP page, including Part 3 approval |
| `archive/2026-12-02-milestone-9-part-3/milestone-9-part-3-context.md` | Archived Part 3 contract |
| `milestone-10-part-1-context.md` | Part 1 SSE arrival contract |
| `services/api/app/notifications/` | Arrival journal, DTO, and stream |
| `docs/milestone-10/part-1/sse-design.md` | SSE design answers |
