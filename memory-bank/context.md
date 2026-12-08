# Context — HealthCore Digital (active)

## Goal

Use the local Meridian RFP ticket to verify that intake and proposal drafting complete with the live model. Keep the existing staff workflow, privacy checks, and human approval boundary. Diagnosis and prompt changes live under `data/pipelines/rfp_intake/`.

The staff incident manager stays in [`docs/incidents/incident-manager.md`](../docs/incidents/incident-manager.md). Its brief is archived at [`archive/2026-12-03-incident-manager/incident-manager-context.md`](archive/2026-12-03-incident-manager/incident-manager-context.md). Historical CSV rows are seeded into SQLModel. The analyzer upload stays a legacy page and does not write manager rows.

The OWASP brief is archived at [`archive/2026-12-02-owasp-top-10/OWASP1-context.md`](archive/2026-12-02-owasp-top-10/OWASP1-context.md). The NIST brief is archived at [`archive/2026-12-02-nist-security-practices/nist-context.md`](archive/2026-12-02-nist-security-practices/nist-context.md). The reports stay in [`docs/security/owasp/`](../docs/security/owasp/) and [`docs/security/nist/`](../docs/security/nist/). SOAP signing, patient notification, and cross-clinic referral stay out of scope.

## Scope (this iteration)

- Reuse the Compliance graph, prompts, tools, and confirm-before-save memory. `POST /agent/query` and `POST /knowledge/query` stay.
- `session_id` is `uuid4().hex` and is passed to memory as `conversation_id`. Each generation keeps a fresh `run_id` as the LangGraph `thread_id`.
- Stream model deltas through a cancellable HTTP client. Hold back the tail until `release_answer` can accept it. Do not emit a span the finished gate would replace.
- One API process, one producer per session, a SQLite transcript of screened user text and released assistant text.

## Verified integration seams

- Staff page: `uis/web/src/components/KnowledgeAssistant.tsx` calls `askAgent`, which posts `/agent/query` and waits for the full answer.
- `run_agent` uses `graph.invoke` and `thread_id=run_id`. `generate_answer` uses one buffered `httpx.post`.
- `release_answer` inspects the finished answer. Fixed replies pass. Unsafe text and unknown citations are replaced as a whole.
- `DurableSafeSaver` does not store a transcript. `conversation_id` must already be 32 hex characters.
- Part 1: `GET /notifications/stream` is unchanged.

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

Completed iterations (do not load unless asked): `archive/2026-07-29-monorepo-ai-frontend/` through `archive/2026-12-02-owasp-top-10/`, `archive/2026-12-02-nist-security-practices/`, and `archive/2026-12-03-incident-manager/`.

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
| `archive/2026-12-02-milestone-10-part-1/milestone-10-part-1-context.md` | Archived Part 1 SSE contract |
| `archive/2026-12-02-milestone-10-part-2/milestone-10-part-2-context.md` | Archived Part 2 WebSocket contract |
| `archive/2026-12-02-owasp-top-10/OWASP1-context.md` | Archived OWASP Top 10:2021 brief |
| `archive/2026-12-02-nist-security-practices/nist-context.md` | Archived NIST six-function brief |
| `archive/2026-12-03-incident-manager/incident-manager-context.md` | Archived incident-manager brief |
| `docs/security/nist/` | Input map, inventory, report, runbooks, and evidence |
| `docs/security/owasp/` | Audit report, baseline, inventory, hardening, and evidence |
| `services/api/app/agent/chat/` | Session transcript, release holdback, and socket coordinator |
| `docs/milestone-10/part-2/websocket-chat-design.md` | WebSocket design answers |
| `services/api/app/notifications/` | Arrival journal, DTO, and stream |
| `docs/milestone-10/part-1/sse-design.md` | SSE design answers |
