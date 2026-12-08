# Progress — Active iteration

## Current state

The staff console no longer opens with assignment instructions. The sidebar is grouped into Incidents, Inventory, Reporting, Compliance, and Account, and the home page is a short list of those sections. Course eyebrows, milestone language, and named-owner introductions were removed. The operations page is titled Operations and still renders Milestone 2 results from `@healthcore/*` inside a `<pre>`. RFP progress uses readable labels such as Intake in progress and Needs review. `npm test -w uis/web -- --runInBand --watchAll=false --coverage=false src/components/__tests__/RfpIntake.test.tsx src/components/__tests__/KnowledgeAssistant.test.tsx src/components/incidents/IncidentManager.test.tsx` passed: 3 suites, 25 tests. `npm run typecheck` exited 0. Signed in at `http://localhost:3001/`: the home page lists the seven sections, Operations shows the title Operations and four result panels, and RFP intake keeps the 10 MB limit without the old disclaimers. The existing Next.js hydration warning on the staff shell is still present.

Meridian approval has not started: the live read-only preflight returned `approver_mapping` and the local database has zero approver assignments. Changed the staff page to explain missing approvers rather than show the generic duplicate-record message. No permission or ticket state was changed. The RFP client/page Jest suites passed (20 tests), and `npm run typecheck` passed. Next step: identify and configure three distinct active staff accounts for Revenue, Clinical, and Compliance before starting approval review.

Meridian drafting initially failed because the provider omitted `department_id`, `section_title`, and `draft_content`. The generator now specifies the top-level JSON contract and keeps existing validation. The local worker retried the same ticket and finished as `needs_human_review` / `succeeded`, with three saved drafts and seven evaluations. Revenue passed automated checks; Clinical and Compliance missed the readability floor after three attempts. Next step is Start approval review; no human decision was made. Focused drafting tests passed (5); the RFP pipeline plus task, API and response regression suites passed (78).

The clean Meridian PDF initially reached all five model calls, but the live department results failed schema validation: `key_aspects` was not always an array, and some `source_references` entries were not strings. Added code-only stage diagnostics and explicit JSON shape, string types, and list limits to the three prompts. After restarting the local worker and retrying the existing ticket, it reached `intake_complete` / `succeeded` and saved all three workstreams. The intake fix passed 69 RFP tests.

The incident manager is in the existing API and staff app. `uv run pytest tests/test_incident_manager.py tests/test_incidents_api.py` passed: 21 passed. The form Jest test passed. `npm run typecheck -w uis/web` exited 0. `npm run build:web` exited 0 and includes `/incidents`, `/incidents/new`, and `/incidents/legacy`. `python3 -m unittest tests.test_analyze` from `scripts/` passed 20 tests. A clean seed of the fixture inserts 94 rows, and a second run inserts 0. Status and category totals match the briefing. Branch totals follow the fixture and are recorded in `docs/incidents/incident-manager.md`. On 2026-12-08 the API image was rebuilt so `incident_rules` is installed in the image. Docker Compose is serving the staff UI on port 3001 and the API on port 8000. `GET /health` returned 200 with `{"status":"ok"}`, and `GET /login` on the staff app returned 200. The running API uses SQLite because its `DATABASE_URL` is empty. `docker compose exec -T backend python /app/scripts/seed_incidents.py` printed `read=100`, `invalid=6`, `inserted=94`, `duplicate_skipped=0`, and `failed=0`. A signed-in summary returned total 94 and 28 open. The signed-in Incidents page showed Total 94, and the Status filter set to Open showed 28 rows. Incident rows now stay hidden until Status, Origin, Branch, or Category is chosen. Each visible row has View incident, which shows the saved description plus category, status, origin, branch, and dates. `npm test -w uis/web -- --watchAll=false --coverage=false src/components/incidents/IncidentManager.test.tsx` passed: 2 tests. The compliance scope check now accepts ordinary wording for no-shows, cancellations, charges, and fees, including "no show" without a hyphen. Patient, breach, vendor, and instruction blocks are unchanged. `uv run pytest` on the new harness cases plus the existing casual and override cases passed: 12 passed in 19.03s, exit 0.

Working branch is `OWASP`. `incident-manager-context.md` is archived at `memory-bank/archive/2026-12-03-incident-manager/incident-manager-context.md`. `OWASP1-context.md` and `nist-context.md` are archived. The reports remain in `docs/security/owasp/` and `docs/security/nist/`. Docker Compose is serving the website on port 3000, the staff UI on port 3001, and the API on port 8000. The public site, staff app, and talent tracker use Next.js 16.5.0. Staff login was failing because the API image had no bcrypt library; `bcrypt` is now installed and the seeded admin login returns 200. A 2026-12-03 live chat completion returned HTTP 200. `RAG_MIN_SCORE` is `0.40`, measured on the reloaded policy index: Recall@3 is 9 of 9 and the off-topic question does not match. The API container was restarted and `GET /health` returned 200. It reads `RAG_MIN_SCORE=0.40` and the embedding model. A live knowledge query on 2026-12-02 returned a 357-character cancellation answer. The worker was left running. The Mac firewall is off, SSH is listening on every interface, port 8000 is plain HTTP, and the running containers are root. Redis and Qdrant now listen on localhost. Flower is still the old container and still publishes port 5555.

## Next step

The previous P0 items, the RFP worker budget and the knowledge helper harness, are closed. The next open items are the guard-log health check and the host firewall, SSH, and published-port findings.

## Completed (standing)

- Public site, staff UI, incident CLI, supplier directory, staff JWT auth, error handling, bullet-proof tests, inventory API, inventory backoffice UI, Docker Compose, Web Vitals, serialization, caching, telemetry, clinic-supply pipeline, nightly telemetry export, Redis/Celery message queue, sales-forecast feasibility (unsupported vs seasonal-naive), regression-model evaluation (overfitting; do not stage).

## Completed (this iteration)

- Added the in-process staff budget on `POST /agent/query`, `POST /knowledge/query`, and chat turns that start generation. Defaults are 10 accepted turns per 60 seconds. A second API process would not share it.
- Extended the guard log with actor, time, result, and an `allow` action. Approve and edit do not save when that audit row cannot be written.
- Recorded the pre-change input map, the inventory, the six-function report, the risk register, and the runbooks under `docs/security/nist/`.
- Archived `OWASP1-context.md` at `memory-bank/archive/2026-12-02-owasp-top-10/OWASP1-context.md` and `nist-context.md` at `memory-bank/archive/2026-12-02-nist-security-practices/nist-context.md`.
- Archived `incident-manager-context.md` at `memory-bank/archive/2026-12-03-incident-manager/incident-manager-context.md`.
- Added `POST /agent/chat/sessions` and `/agent/chat/ws`. The session id is the memory `conversation_id`. Each turn still uses a fresh `run_id` as the graph thread.
- The chat path streams `iter_model_deltas` and holds the tail until `release_answer` can accept it. `POST /agent/query` still uses the buffered call.
- The Compliance page shows a transcript, keeps the composer available during a reply, and restores the snapshot before live tokens.
- Design note: `docs/milestone-10/part-2/websocket-chat-design.md`.
- Added `rfp_arrival_event` and `GET /notifications/stream`. The worker records one arrival after `persist_completion`. The payload status stays `analyzing` while the ticket keeps its real status.
- The RFP page opens one authenticated fetch stream, shows “New RFP — needs processing”, and reconnects with backoff. Detail polling stays.
- Design note: `docs/milestone-10/part-1/sse-design.md`.
- Added Part 3 approval on the existing ticket. New tables are created by `init_db()`. Part 1 and Part 2 columns stay unchanged.
- Each department has its own checkpoint thread. Owners approve, reject, or request changes. A capacity action can revise the other named department and reopen an approval that the new conflict affects.
- The final Markdown document is stored once. The ticket becomes `done` in that same write. `/backoffice/rfp` shows the owner cards and the document action.
- Added proposal drafting on the existing RFP ticket. `POST /rfp/tickets/{ticket_id}/response-generation` claims `drafting` / `queued` and the worker receives only `ticket_id`.
- Added the response graph beside the intake package. It drafts Revenue, Clinical, and Compliance, evaluates readability, relevance, and compliance, and revises a failing section up to 3 times.
- Stored attempt history in `rfp_section_evaluation`. Latest safe drafts stay in the reserved section columns. A PHI candidate is replaced by the fixed withheld sentence.
- An all-pass run stays `under_evaluation` with `processing_state=succeeded`. Exhaustion stays `needs_human_review` and is a successful task. The existing RFP page starts, polls, and renders the safe drafts.
- Added opaque PDF intake at `POST /rfp/tickets`, ticket reads, and reprocess on the same ticket. Tables are created by the existing `init_db()`.
- Added `data/pipelines/rfp_intake/` and Celery task `app.tasks.rfp_intake`. The privacy gate runs before any model call. `intake_complete` is one transaction.
- Added `/backoffice/rfp` inside the existing staff shell, with the nav label `RFP intake`.
- A broker failure returns HTTP 503 with the same ticket. The page keeps that ticket visible and shows the fixed retry message.
- Pinned `markitdown==0.0.1a3` in the API requirements. Readability stays local because `textstat` shadowed the API tests.
- Archived the contract at `memory-bank/archive/2026-11-27-milestone-9-part-1/milestone-9-part-1-context.md`.
- Archived the Part 2 contract at `memory-bank/archive/2026-11-30-milestone-9-part-2/milestone-9-part-2-context.md`.
- Archived the Part 3 contract at `memory-bank/archive/2026-12-02-milestone-9-part-3/milestone-9-part-3-context.md`.
- Archived the Part 1 SSE contract at `memory-bank/archive/2026-12-02-milestone-10-part-1/milestone-10-part-1-context.md`.
- Archived the Part 2 WebSocket contract at `memory-bank/archive/2026-12-02-milestone-10-part-2/milestone-10-part-2-context.md`.

## Earlier iterations still in force

- Recorded the knowledge-helper scope and narrowed the API library ban.
- Copied the four English policy documents into `docs/company-knowledge-base/`.
- Added `setup` / `embed` in `data/process/rag.py` and `retrieve` / `generate_answer` / `query` in `data/pipelines/rag.py`.
- Added signed-in `POST /knowledge/query`, the staff page at `/knowledge`, Qdrant in Compose, and `docs/rag/rag-design.md`.
- The cutter produces 14 pieces: insurance 3, appointments 4, referrals 4, new patients 3. A live Qdrant load has not been run.
- Added the compiled support-agent map and signed-in `POST /agent/query`. `POST /knowledge/query` still calls `query()`.
- An empty agent search returns one fixed sentence and does not call the writing model. A Georgia Medicaid trace is saved at `data/eval/agent-trace-example.json`.
- The latest incident upload now keeps safe rows in the existing store. `patient_id` is dropped. The agent map chooses policy search, one incident read, or both.
- Added the read-only tool door. The staff token now carries issuer `https://healthcore-api`, audience `healthcore-company-tools`, and scopes `incidents:read inventory:read`. The agent incident step calls `get_incident_status` through that door.
- Archived the handoff at `memory-bank/archive/2026-11-12-mcp-oauth-tools/mcp-oauth-tools-context.md`.
- Added user-scoped confirm-before-save memory in `services/api/app/agent/`. Policy search and the incident lookup stay. No staff page and no Celery cleanup job.
- Archived the handoff at `memory-bank/archive/2026-11-13-agent-memory/agent-memory-context.md`.
- Added the compliance harness in `services/api/app/agent/harness.py`, with screening before the existing graph, untrusted-data filtering, and one output release check.
- Pointed the staff knowledge page at `POST /agent/query`. `POST /knowledge/query` still uses the coordinator prompt.
- Added `uv run python -m app.agent.guard_summary` for sanitized session counts.
- Archived the handoff at `memory-bank/archive/2026-11-18-agent-gaurdrails/agent-gaurdrails-context.md`.

## NIST validation

- From `services/api`: `uv run pytest tests/test_nist_controls.py -q --tb=line` passed: 11 passed in 23.02s, exit 0, finished 2026-12-02T23:41:21Z.
- From `services/api`: `uv run pytest tests/test_agent_chat.py tests/test_agent.py tests/test_agent_harness.py tests/test_agent_memory.py tests/test_memory_privacy.py tests/test_knowledge.py tests/test_owasp_injection.py -q --tb=line` passed: 78 passed, 1 existing Starlette deprecation warning, in 109.60s, exit 0, finished 2026-12-02T23:44:17Z.
- `npm run typecheck` completed with no errors for `uis/website` and `uis/web`.
- `npm test -w uis/web -- --watchAll=false --coverage=false src/lib/__tests__/apiClient.test.ts src/components/__tests__/KnowledgeAssistant.test.tsx` passed: 2 suites, 17 tests, in 21.28s, exit 0, finished 2026-12-02T23:43:18Z.
- `LLM_API_KEY`, `LLM_BASE_URL`, and `GENERATION_MODEL_ID` were not set. No live model call was run.
- Rechecked 2026-12-02T23:56Z. Those three settings are still absent from the shell and the env files, so no live model call was sent. The Mac firewall is off. Port 22 answers OpenSSH 9.9 on all interfaces. Port 8000 is HTTP. The running backend, worker, Flower, Qdrant, and Redis containers are root. Localhost reached Flower, Qdrant, and Redis on the old `0.0.0.0` publications. Details are in `docs/security/nist/evidence/README.md`.
- After closing the RFP budget gap and the knowledge harness gap: `uv run pytest tests/test_nist_controls.py tests/test_knowledge.py tests/test_rfp_task.py tests/test_rfp_response.py -q --tb=line` passed: 28 passed in 19.21s, exit 0.
- `uv run pytest tests/test_agent_chat.py tests/test_agent.py tests/test_agent_harness.py tests/test_owasp_injection.py -q --tb=line` passed: 47 passed, 1 existing Starlette deprecation warning, in 58.50s, exit 0.

## Validation results

- From `services/api`: `uv run pytest tests/test_stream_release.py tests/test_agent_chat.py tests/test_agent.py tests/test_agent_harness.py tests/test_agent_memory.py tests/test_memory_privacy.py tests/test_knowledge.py tests/test_serialization_audit.py -q --tb=line` passed: 85 passed, 1 existing Starlette deprecation warning, in 97.06s.
- `uv run pytest tests/test_agent_chat.py::test_provider_failure_uses_a_safe_terminal_event -q --tb=short` passed: 1 passed in 1.72s.
- `npm test -w uis/web -- --watchAll=false --coverage=false src/lib/__tests__/chatClient.test.ts src/components/__tests__/KnowledgeAssistant.test.tsx` passed: 12 passed.
- `npm run typecheck -w uis/web` completed with no errors.
- `LLM_API_KEY`, `LLM_BASE_URL`, and `GENERATION_MODEL_ID` are unset. A live provider stream, a manual redirect, and a signed-in browser session were not run.
- From `services/api`: `uv run pytest tests/test_rfp_notifications.py tests/test_rfp_api.py tests/test_rfp_persistence.py tests/test_serialization_audit.py -q --tb=line` passed: 22 passed, 1 existing Starlette deprecation warning, in 65.02s.
- `npm test -w uis/web -- --watchAll=false --testTimeout=20000 src/lib/__tests__/rfpEvents.test.ts src/components/__tests__/RfpArrivals.test.tsx src/lib/__tests__/rfp.test.ts --coverage=false` passed: 11 passed.
- `npm test -w uis/web -- --watchAll=false --testTimeout=20000 src/components/__tests__/RfpIntake.test.tsx --coverage=false` passed: 13 passed.
- `npm run typecheck -w uis/website` and `npm run typecheck -w uis/web` completed with no errors. The web check was re-run after a test-only type fix.
- The two-browser dashboard check and a live PDF upload were not run.
- From `services/api`: `uv run pytest ../../tests/pipelines/rfp_intake -q --tb=line` passed: 54 passed in 5.21s.
- From `services/api`: `uv run pytest tests/test_rfp_approval.py tests/test_serialization_audit.py -q --tb=line` passed: 14 passed in 59.03s. An earlier run of the approval tests plus `tests/test_rfp_response.py` and `tests/test_rfp_persistence.py` passed: 21 passed in 71.83s, before the capacity-reopen change. The final-document test passed again after that change.
- `npm test -w uis/web -- --watchAll=false src/lib/__tests__/rfp.test.ts src/components/__tests__/RfpIntake.test.tsx` passed: 17 passed.
- `npm run typecheck` completed with no errors for `uis/website` and `uis/web`.
- `LLM_API_KEY`, `LLM_BASE_URL`, and `GENERATION_MODEL_ID` are unset. Live Meridian, Thames, and MedFlow were not run.
- Browser: the staff app was started on port 3001. Unsigned `/backoffice/rfp` first showed the existing connection error while the API was down, then redirected to `/login` after the API health check returned 200. Redis is not installed here, so a signed-in start, decision, and final document were not exercised in the browser. Jest covers those controls.
- From `services/api`: `uv run pytest ../../tests/pipelines/rfp_intake tests/test_rfp_api.py tests/test_rfp_persistence.py tests/test_rfp_task.py tests/test_rfp_response.py tests/test_serialization_audit.py -q --tb=line` passed: 55 passed.
- From `services/api`: `uv run pytest -q --tb=line` passed: 281 passed, 1 skipped, 1 existing deprecation warning, in 244.41s. This suite does not collect `tests/pipelines/rfp_intake`.
- `npm test -w uis/web -- --watchAll=false src/lib/__tests__/rfp.test.ts src/components/__tests__/RfpIntake.test.tsx`: 11 passed. One earlier run of the same command timed out on the existing upload test while the API suite was running; the rerun passed.
- `npm run typecheck` completed with no errors for `uis/website` and `uis/web`.
- `LLM_API_KEY`, `LLM_BASE_URL`, and `GENERATION_MODEL_ID` are unset, so live Meridian, Thames, and MedFlow drafts were not run. The page was not exercised in the browser for generation.
- From `services/api`: `uv run pytest ../../tests/pipelines/rfp_intake -q` passed (20 tests) before the full suite.
- From `services/api`: `uv run pytest tests/test_rfp_api.py tests/test_rfp_persistence.py tests/test_rfp_task.py tests/test_serialization_audit.py -q` passed (17 tests).
- From `services/api`: `uv run pytest -q --tb=line` passed: 275 passed, 1 skipped, 1 existing deprecation warning, in 135.03s. This suite does not collect `tests/pipelines/rfp_intake`.
- `npm test -w uis/web -- --watchAll=false src/lib/__tests__/rfp.test.ts src/components/__tests__/RfpIntake.test.tsx`: 8 passed. `npm run typecheck -w uis/web` completed with no errors.
- `docker compose config --quiet` completed with no errors. Images were not rebuilt.
- Host API on temporary SQLite, with Redis unset: anonymous `GET /rfp/tickets` returned 401. A signed-in synthetic PDF returned 503 `analyzing` / `failed`, detail reason `processing_failed`, fixed message, no stored path or original filename. One opaque `data/raw/<ticket_id>.pdf` was written and then removed.
- Browser: unsigned `/backoffice/rfp` redirected to `/login`. Password entry and token injection were blocked, so the signed-in page upload was not exercised in the browser. Jest covers multipart upload, no double submit, polling, three owners, and fixed messages.
- PHI marker checks are in `tests/pipelines/rfp_intake/test_privacy.py` and `test_graph.py`. Those tests passed in the pipeline run. A live PDF containing the markers was not uploaded.

## Prior validation still relevant

- `uv --directory services/api run pytest tests/test_agent_harness.py tests/test_agent.py tests/test_agent_memory.py tests/test_memory_privacy.py tests/test_knowledge.py`: 62 passed, 1 existing deprecation warning.
- `uv --directory services/api run pytest ../../tests/pipelines/test_agent_graph.py ../../tests/pipelines/test_agent_tools.py`: 12 passed.
- `uv --directory services/api run pytest`: 263 passed, 1 skipped, 1 existing deprecation warning.
- `npm test -w uis/web -- --watchAll=false src/components/__tests__/KnowledgeAssistant.test.tsx`: 6 passed. `npm run typecheck -w uis/web` completed with no errors.
- Staff page in the browser: a signed-in "Hello" rendered the compliance redirect as the answer. The next request to `POST /agent/query` included the returned `conversation_id`. An in-domain referral question reached that route and the page showed the existing sanitized error after HTTP 503, because local search and the writing model are not configured.
- `uv --directory services/api run python -m app.agent.guard_summary` printed the local session below. It contains codes only.

```json
{
  "counts_by_category": {"content": 2, "security": 2, "structural": 0},
  "counts_by_guard": {
    "external": {"content": 0, "security": 0, "structural": 0},
    "intake": {"content": 0, "security": 2, "structural": 0},
    "output": {"content": 0, "security": 0, "structural": 0},
    "scope": {"content": 2, "security": 0, "structural": 0}
  },
  "session_boundary": "AGENT_GUARD_SESSION plus AGENT_GUARD_LOG",
  "session_id": "local",
  "total": 4
}
```

- Live model answers, Qdrant indexing, Recall@3, and MCP Playground were not run. The local env still has no 4Geeks model ids or key. The configured inventory database was unreachable, so the browser check used a temporary SQLite file.

## Blockers

No 4Geeks model ids or API key are in the local env files. Live model answers, including a live memory proposal from the model, stay unverified until those settings are filled in. The tests use a fake model.

## Next steps

1. When the model settings are present, sign in, ask a compliance question on `/knowledge`, redirect it mid-reply, and record that the chunks arrived before the provider finished.
2. When the model settings and Redis are available, run a signed-in Meridian approval in the browser and record the live Meridian, Thames, and MedFlow results separately from the deterministic tests.
3. Knowledge-helper live scoring stays separate.
4. Do not push until asked.

## Run commands (durable)

```bash
uv sync --directory scripts/sales_forecast --group dev
uv --directory scripts/sales_forecast run pytest
uv --directory scripts/sales_forecast run python ../train_sales_forecast.py
uv --directory scripts/sales_forecast run python ../eval_sales_forecast.py
cd services/api && uv run pytest
uv --directory mcps/healthcore-company-tools run pytest
services/api/.venv/bin/python -m pytest tests/pipelines/test_rag.py
uv --directory services/api run pytest ../../tests/pipelines/test_agent_graph.py ../../tests/pipelines/test_agent_tools.py
uv --directory services/api run python ../../data/process/rag.py
uv --directory services/api run python ../../data/eval/recall_at_3.py
python3 data/pipelines/pipeline.py
./services/api/.venv/bin/python scripts/nightly_export.py
docker compose up --build
```

## OWASP audit validation

- Before the Compose and issuer edits, `uv run pytest tests/test_owasp_exposure.py tests/test_owasp_token.py tests/test_owasp_injection.py -q --tb=short` from `services/api` failed 4 and passed 2. Published ports included `6333:6333`, `6379:6379`, and `5555:5555`. A wrong-issuer token was accepted.
- After the edits, the same files plus `tests/test_tokens.py`, `tests/test_reset_password.py`, and `tests/test_users.py` passed: 31 passed in 100.85s, exit 0.
- `uv run pytest tests/test_agent_chat.py tests/test_rfp_notifications.py tests/test_serialization_audit.py -q --tb=line` passed: 27 passed, 1 existing Starlette deprecation warning, in 143.63s, exit 0.
- Staff header Jest: 2 passed. `npm run typecheck` exit 0 for the website and the staff app. Dev servers on ports 3001 and 3000 returned the four security headers, then those servers were stopped.
- `npm audit --offline` (npm 11.13.0) exit 0, 733 dependencies, zero advisories. The online audit did not return.
- `uvx pip-audit -r services/api/requirements.txt` exit 1. See `docs/security/owasp/evidence/dependency-audit.md`.
- Not run: Docker build, live Compose ping, MCP pytest, production builds, browser header capture, host firewall.

Last updated: 2026-12-02. NIST report and evidence are in `docs/security/nist/`. The OWASP report remains in `docs/security/owasp/`.
