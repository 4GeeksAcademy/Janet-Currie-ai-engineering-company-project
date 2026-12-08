# Decisions — Active iteration

Standing decisions that still constrain work. Completed-iteration snapshots: [`archive/2026-07-29-monorepo-ai-frontend/`](archive/2026-07-29-monorepo-ai-frontend/), [`archive/2026-08-28-supplier-directory/`](archive/2026-08-28-supplier-directory/), [`archive/2026-08-28-staff-auth/`](archive/2026-08-28-staff-auth/), [`archive/2026-08-31-error-handling/`](archive/2026-08-31-error-handling/), [`archive/2026-09-04-bullet-proof/`](archive/2026-09-04-bullet-proof/), [`archive/2026-09-18-inventory-api/`](archive/2026-09-18-inventory-api/), [`archive/2026-09-18-inventory-backoffice-ui/`](archive/2026-09-18-inventory-backoffice-ui/), [`archive/2026-09-23-docker-compose/`](archive/2026-09-23-docker-compose/), [`archive/2026-09-23-web-vitals/`](archive/2026-09-23-web-vitals/), [`archive/2026-09-24-serialization/`](archive/2026-09-24-serialization/), [`archive/2026-09-30-caching-optimisation/`](archive/2026-09-30-caching-optimisation/), [`archive/2026-10-14-telemetry/`](archive/2026-10-14-telemetry/), [`archive/2026-10-21-data-pipeline/`](archive/2026-10-21-data-pipeline/), [`archive/2026-11-04-background-processes/`](archive/2026-11-04-background-processes/), [`archive/2026-11-04-message-queue/`](archive/2026-11-04-message-queue/), [`archive/2026-11-05-sales-forecast-model/`](archive/2026-11-05-sales-forecast-model/), [`archive/2026-11-07-regression-model-eval/`](archive/2026-11-07-regression-model-eval/), [`archive/2026-11-12-mcp-oauth-tools/`](archive/2026-11-12-mcp-oauth-tools/), [`archive/2026-11-13-agent-memory/`](archive/2026-11-13-agent-memory/), [`archive/2026-11-18-agent-gaurdrails/`](archive/2026-11-18-agent-gaurdrails/), [`archive/2026-11-27-milestone-9-part-1/`](archive/2026-11-27-milestone-9-part-1/), [`archive/2026-11-30-milestone-9-part-2/`](archive/2026-11-30-milestone-9-part-2/), [`archive/2026-12-02-milestone-9-part-3/`](archive/2026-12-02-milestone-9-part-3/), [`archive/2026-12-02-milestone-10-part-1/`](archive/2026-12-02-milestone-10-part-1/), [`archive/2026-12-02-milestone-10-part-2/`](archive/2026-12-02-milestone-10-part-2/), [`archive/2026-12-02-owasp-top-10/`](archive/2026-12-02-owasp-top-10/), [`archive/2026-12-02-nist-security-practices/`](archive/2026-12-02-nist-security-practices/), [`archive/2026-12-03-incident-manager/`](archive/2026-12-03-incident-manager/). Architecture rationale: [`docs/architecture_proposal.md`](../docs/architecture_proposal.md). Course/phase guides live in their archives (do not load unless asked).

## Adopted

| Decision | Rationale |
|----------|-----------|
| Put the expected JSON shape and list limits in each intake department prompt; keep strict validation and log only safe stage/reason codes | The live provider returned non-list key aspects and non-string source references for Meridian. Keeping the schema avoids silently dropping or coercing malformed content. |
| Show the required draft JSON shape and ask for the intake aspect wording in proposal prompts | The live provider omitted all three required top-level fields, and the unchanged relevance evaluator matches aspect text literally. Malformed drafts still fail; logs omit the raw validation input. |
| Compliance scope accepts ordinary wording for no-shows, cancellations, charges, and fees | Staff do not need the exact hyphenated token before a policy search; patient, breach, vendor, and instruction blocks stay first |
| Manager incidents use SQLModel tables `managed_incident`, `managed_incident_import`, and `managed_incident_status_event` | Reuses the existing database and `init_db()` without a second store |
| CSV validation lives in `packages/shared/incident_rules`; `scripts/src` reexports it | Analyzer, seed, and API share one first-match validator |
| This fixture's branch counts are kept as mapped, not forced to the briefing totals | Status and category match; dropping valid rows to match the briefing would hide the source difference |
| The assistant incident tool stays on legacy `HC-######` lookup | Manager ids and rolled-up branches are a different contract |
| Project memory bank uses global layout (`context`, `spec`, `progress`, `decisions`, `archive/YYYY-MM-DD-name/` with plan + tech-updates) | Aligns with global working rules; keeps active files concise |
| Finished course contracts and phase guides live in `archive/`, not repo root or the four active files | AUTH, error-handling, bullet-proof, inventory API, inventory UI, Docker Compose, Web Vitals, serialization, caching, telemetry, data-pipeline, background-processes, message-queue, sales-forecast, MCP OAuth tools, and agent-memory guides moved there after completion |
| AUTH-088 uses pytest + pytest-cov via `uv` in `services/api`; coverage is measured on `app.auth` | Course requires `uv run pytest --cov`; existing unittest files still run under pytest |
| AUTH-088 skips Jest for auth crypto; FE-019 adds Jest in `uis/web` for `apiClient` helpers | `authApi.ts` is fetch-only; token storage, `messageForStatus`, `toUserMessage`, and `parseError` are the testable utilities |
| API-042 extends existing incident/supplier unittest files rather than rewriting them as pytest functions | Smallest change; pytest already collects unittest.TestCase |
| FE-019 Jest lives only in `uis/web` via `next/jest` | Path aliases; public-site `enquiryValidation` would need a second Jest root |
| User-facing API errors go through `toUserMessage` / status maps, never raw `detail` or `Error.message` | Course forbids stack traces, status codes, and parse errors in the UI |
| FastAPI unhandled exceptions return a fixed 500 JSON body; logs stay server-side | Prevents traceback/secret leaks to clients |
| Website enquiry form stays client-only (no new enquiry API) | Wiring persistence would be a new feature |
| Implementation and validation are one task (proportional tests, realistic edge cases, report unverified risks) | Cursor `.cursor/rules/global-working-rules.mdc` and `AGENTS.md`; docs-only work needs no runtime tests |
| Domain-driven **modular monolith** on **FastAPI** under `services/healthcore-api` | Fits six-person tech team; extraction seams later |
| Backend becomes owner of Milestone 2 analytics (port to Python; TS `src/` legacy after parity) | PHI-adjacent ops analytics; avoid dual formulas |
| Data residency by **separate US/UK deployments + DBs**, shared codebase | HIPAA / UK GDPR |
| Separate Next.js frontends call API via HTTPS JSON + bearer scopes | Two UIs; Next Route Handlers stay thin proxies |
| Company briefing lives at root `CONTEXT.md`; Milestone docs under `docs/` | Programme README structure |
| Incident analyzer CLI lives under `scripts/` | Course submission monorepo layout |
| Phase 2 HTTP surface is `services/api` with UI in `uis/web` | Course paths |
| Supplier directory uses TinyDB at `services/api/data/suppliers.json` + Pydantic v2 | Milestone 09; seed via `uv run seed` |
| Supplier UI lives in `uis/web` (not `uis/backoffice`) | Internal app is `uis/web` |
| Auth lives in existing `services/api`; users/profiles only in TinyDB `data/auth.json` | Course forbids User/Profile in Postgres/Supabase |
| Login is `POST /auth/login` (`username` = email); JWT `sub` is TinyDB user id; token in `localStorage` | Course AUTH-01/02 |
| Roles are `admin` \| `manager` \| `user`; `POST /users` always `user` | Course AUTH-01 enum |
| Password reset uses signed JWT + TinyDB `password_resets`; email via **Resend** | Single-use `jti`; AUTH-03 |
| `uis/web` AuthGuard is client-side (`GET /auth/me`) | Middleware cannot read `localStorage` |
| `cryptography` pinned to `>=42,<45` | 45+ failed to compile on this Mac without OpenSSL/pkg-config |
| Inventory lives in SQLModel on `DATABASE_URL`; users stay TinyDB; `user_uuid` is `str(TinyDB id)` | HCR-0188; no UUID user key in this repo |
| Inventory pytest uses temp SQLite; Postgres `SELECT FOR UPDATE` on outbound | Isolation without secrets; SQLite does not row-lock |
| Inventory UI reuses `NEXT_PUBLIC_API_BASE_URL` (no `NEXT_PUBLIC_INVENTORY_API_URL`) | Same origin as incidents/suppliers/auth; default `http://localhost:8000` |
| Browser URLs include `/backoffice/inventory/...` with no Next `basePath` | Assignment URLs; app already lives at site root on port 3001 |
| Outbound HTTP `400` whose `detail` starts with `Insufficient stock for supply` is shown inline | Designed staff message / evaluator check 7; other errors still use `toUserMessage` |
| `apiFetch` rethrows caller-aborted signals and maps timeout abort to `ApiTimeoutError` | Consumption form must ignore stale `getSupply` without treating it as a timeout |
| Stock bands 0 / 1–24 / 25+ are presentation-only | Official stock is API `current_stock`; seed gloves (105) stay healthy |
| Inventory UI lives in `uis/web`, not `uis/backoffice` | Internal app is already the Next.js backoffice |
| Compose application DNS names stay `ui` and `backend` | infra-40; DEV-55 extra services do not rename them |
| Compose `build.context` is repo root even though Dockerfiles live under `uis/` and `services/` | Root npm lockfile and `scripts/` (`parents[3]` from `app/main.py`) are outside those folders |
| Browser `NEXT_PUBLIC_API_BASE_URL=http://localhost:8000` | All `uis/web` API calls are client-side `fetch`; Docker DNS `http://backend:8000` would break the host browser |
| CORS origins from `CORS_ORIGINS` (comma-separated), defaulting to the two localhost:3001 values | Brief requires config; no wildcard-with-credentials |
| `requirements.txt` is exported/kept in sync with `pyproject.toml` (includes `sqlmodel`, `psycopg[binary]`) without `-e .` | Docker `uv pip install --system -r requirements.txt` cannot install the local package path |
| Named volumes for `node_modules` and `/app/services/api/.venv` | Host bind mounts must not hide image deps or overwrite the Mac host `.venv` |
| Uvicorn `--reload-dir app` plus `WATCHFILES_FORCE_POLLING=true` | Watching the whole `services/api` tree reloaded on `.venv` writes; native WatchFiles on Docker Desktop macOS can stall the worker |
| Container seed is `python -m app.auth.seed` (system site-packages), not `uv run seed-auth` | `uv run` inside the bind mount created a Linux `.venv` on the host |
| Web Vitals audits use host `next build` + `next start`, not Compose `next dev` | Comparable lab scores; brief forbids mixing `dev` baseline with production after |
| Staff Lighthouse target is `uis/web` `/operations`, not leftover `uis/backoffice` | Internal app is already the Next.js backoffice on port 3001 |
| Optional Lighthouse skills are not installed unless the user authorizes them | Brief makes install optional; user rule forbids creating/installing skills without permission |
| Website below-fold sections are Server Components; `hc_lang` cookie + `router.refresh()` for ES | Shrinks the hydrated tree (W1) without duplicating EN/ES markup; `next/dynamic` of those sections delayed LCP and was dropped |
| Appointment modal is client-only after open | Not in LCP; avoids shipping the form on first load |
| Staff role label uses `text-slate-600` | Lighthouse color-contrast on `#94a3b8` / white failed 2.56:1 |
| Serialization audit stays in `services/api` with existing Pydantic v2 modules | Brief forbids a new backend; schemas already live in `auth/models.py`, `inventory/schemas.py`, `suppliers/models.py` |
| Public `POST /users` must not echo email; `GET /auth/me` may | Evaluator rule 9 vs profile consumer `fetchMe` |
| Do not slim supplier list fields that `SupplierDirectory` renders | notes, compliance, currency, `updated_at` are shown in the table |
| Public register returns `UserRegisteredResponse` (`id`, `role`, `is_active`) | Drop email on unauthenticated `POST /users`; `registerRequest` ignores the body |
| Incident analyze uses `IncidentAnalysisResponse`; export is documented `text/csv` | Untyped `dict` leaked in OpenAPI as `object` / fake JSON |
| FastAPI 0.141 route audit walks `_IncludedRouter.original_router` | `app.routes` no longer flattens included `APIRoute`s |
| Caching uses in-process TTL, not Redis | Cache decision stands; DEV-55 Redis is broker/result only (`db 0`), never the inventory cache |
| Compose services are `ui` + `backend` on named network `healthcore_dev` | infra-40 contract; `backend` is the DNS name other containers use. DEV-55 **adds** `redis`, `worker`, `flower` without replacing these |
| Do not cache `/health`, writes, auth/me, profiles, or incident CSV | Personalized, mutating, or upload/export payloads are unsafe or not reusable |
| Do not recount website `AppointmentModal` as a new lazy-load | Already `next/dynamic`; homepage below-fold dynamic imports delayed LCP |
| Cache `GET /inventory/products` and `GET /inventory/orders` (plus product-by-id) | Profiled: products miss ~106 ms from 1+2N stock queries; orders join/serialize |
| Reject `GET /suppliers` at current TinyDB volume | ~10 ms; filter-key invalidation cost exceeds benefit |
| TTL 30 s plus write invalidation | Staff freshness after movements; TTL covers missed invalidation / out-of-band SQL |
| Cache keys omit user/token/email | Catalogue payloads do not vary by staff identity |
| Lazy-load `OperationsAnalytics` and `IncidentAnalyzer` | Route-only heavy islands; production page JS 1.43–1.44 kB vs static `/suppliers` 4.46 kB |
| `useMemo` on `deriveMovementRows` in MovementHistory | Pure sort/label of expanded movement lists; not the existing supplier filter |
| Telemetry `event_type` values come from HealthCore plan/schemas, not README placeholders | Capture assignment forbids generic names |
| Single public `track()`; ingest URL from `NEXT_PUBLIC_TELEMETRY_ENDPOINT` | Tech-lead: no scattered fetch; stub URL swappable later |
| Stub `POST /telemetry/events` is unauthenticated | `sendBeacon` cannot attach JWT; payloads are allowlisted and non-PII |
| Inbound `unit_cost` (`> 0`); `event_cost = unit_cost × quantity` | Capture had no cost; inventory has no price; do not add a new event type |
| Reporting `clinic_id` is `"1"`…`"12"` | Existing inventory clinics; do not invent `austin-north` slugs |
| Reporting HTTP lives in `services/api` (`app/reporting` + `/reporting`) | One FastAPI app; ETL stays in `data/pipelines/` |
| Manual pipeline POST is a Celery producer (`202` + `task_id`) | DEV-55; ETL runs in the worker via `execute_monthly_clinic_supply_performance`; HTTP 409 from in-process lock dropped |
| Celery app is `app.celery_app` under `services/api` | Image WORKDIR and mounts do not include a top-level `services.celery_app` |
| DEV-55 DLQ is SQLModel `dead_letter_tasks` on `DATABASE_URL` | No Alembic; same engine as inventory; tests use temp SQLite |
| Celery `max_retries=3` means four executions | Assignment wording vs Celery retries; attempt_number = retries + 1 |
| `GET /tasks/{task_id}` is JWT like reporting; unknown IDs are `pending` | No per-user task registry; reporting is already any-staff |
| Currency from `country` only; never convert USD/GBP | HealthCore v1; FX is v2 |
| Prefect `>=3` via `uv` in `services/api` | Existing backend toolchain; Docker uses `requirements.txt` |
| API/CLI run ETL through `execute_monthly_clinic_supply_performance` (task `.fn()`) | Avoids starting an ephemeral Prefect server on each HTTP POST or pytest |
| Reporting warehouse is PostgREST `reporting` schema, not inventory SQLite | Same host as `telemetry_events`; tests use injectable fakes |
| Sprint 3 subflows wrap existing `@task`s; HTTP/CLI stay on `execute_…` | Avoids Prefect ephemeral-server hang in pytest and FastAPI |
| Isolated pipeline tests live at repo-root `tests/pipelines/` | Assignment path; no DB/API; run via `uv --directory services/api run pytest ../../tests/pipelines/test_pipeline.py` |
| Clinic-supply dashboard is `uis/web` `/backoffice/reporting/...` | No `uis/backoffice` app; same pattern as inventory |
| USD and GBP rendered in separate dashboard sections | Never show a cross-currency total |
| DEV-53 `job_runs` lives in PostgREST `reporting`, not inventory SQLModel | Same host as `telemetry_events` / `pipeline_runs`; tests use injectable fakes |
| DEV-53 trigger is a version-controlled host crontab example, not a Compose worker | infra-40 stays two services; do not install cron until authorized |
| Nightly job invokes `data/pipelines/pipeline.py` with no date flag | Handoff forbids inventing CLI semantics; CSV day ≠ pipeline month window |
| Nightly lock is a partial unique index on `status = 'processing'` | Assignment lock is the processing row; no advisory/Redis/in-process mutex |
| Documented cron is `0 2 * * *` in UTC | Proposed low-traffic default; documentation only until install is authorized |
| Sales forecast uses rolling one-month-ahead (Game A) | Briefing asks for coming months and lag features; not a frozen 24-month origin |
| Sales-forecast go/no-go is a report card, not a dollar cutoff | Briefing has no numeric threshold; lose-to-baseline MAE means no |
| Ranking Gini on continuous `revenue_usd`; K2 is D’Agostino–Pearson on residuals | User-supplied metric definitions; K2 is not R² |
| PSI is on `visits_count` train vs test | File has only `consolidated` rows; do not invent US/UK mix |
| Final estimator is `RandomForestRegressor` with seed 42 | Small n, Finance explainability, no extra XGBoost dependency |
| Isolated `uv` project under `scripts/sales_forecast/` | Do not pollute API pyproject or stdlib incident-analyzer requirements |
| Same-month `visits_count` and `avg_revenue_per_visit_usd` are not features | Near-identity leakage with the revenue target |
| Regression evaluation uses MAE as the primary metric | `CONTEXT.md` does not rank over-prediction against under-prediction; the forest was already selected with MAE |
| Fit diagnosis uses five expanding validation years, 2019–2023 | Matches the existing year-fold helper and keeps each check inside one calendar year |
| Overfitting when the 2022–2023 gap ratio is at least 0.50 | The gap has to remain large after more history; in-sample forest error is not enough by itself |
| Evaluation reads frozen settings from `metrics.json` and does not search | 100 / depth 5 / `min_samples_leaf` 2 / seed 42; a mismatch stops the run |
| 2024–2025 stay out of the fit verdict | The holdout remains isolated; the 2022–2023 side score is only a limitation |
| Learning curve is two MAE lines under `data/eval/sales_forecast/` | No shaded band on a single chronological series; fold spread stays in the table |
| Sample standard deviation divides by n − 1 | Five fold scores are a sample; the report names that choice |

| Knowledge helper reuses `services/api` and `uis/web` | The live API is already `services/api`. Do not create `services/healthcore-api` or a second frontend |
| Knowledge helper may add the Qdrant client to the API | The older library ban blocks sales-forecast training packages only. Model HTTP stays on existing `httpx` |
| Qdrant runs in the existing Compose file | One local service with its own volume. Redis, the worker, and Flower stay as they are |
| Re-index deletes and reloads `healthcore_knowledge` | Four small files. The wipe runs only when `setup()` is started on purpose |
| A match score equal to the minimum is kept | Higher Qdrant cosine score means closer. The cutoff is inclusive |
| Question length limit is 1000 characters | Fits one short question. Empty and too-long questions are rejected |
| Exactly 24 hours is not given a fee rule | The appointment source says “more than 24 hours” is free and “less than 24 hours” is charged. It does not say what happens at exactly 24 hours, so the helper must not invent that case |
| Embedding and generation model ids stay in the environment | No student model id was in the brief or the local env. The code refuses to guess. Live vector size, minimum score, and Recall@3 stay unmeasured until those settings exist |
| Agent map wraps `retrieve()` and `generate_answer()` | `query()` would search again. The old `/knowledge/query` door still uses `query()` |
| Empty agent search skips the writing model | The old door still asks the model for “I don’t know.” The new door returns one fixed sentence |
| Agent checkpoints and traces use local SQLite | No new database server. Tests use an in-memory saver. Questions are not stored in the trace |
| LangGraph may be added to the API dependency files | Sales-forecast training libraries stay out of the API and `scripts/requirements.txt` |
| Locked LangGraph is 1.2.20 with langgraph-checkpoint 4.3.1 | `uv add langgraph` resolved that pair. That package documents `InMemorySaver` and does not include a SQLite saver |
| API checkpoints use `with SqliteSaver.from_conn_string(path) as checkpointer` | `langgraph-checkpoint-sqlite` 3.1.3 is the saver built for checkpoint 4.3.1. The compiled map is created inside that `with`. Tests call `InMemorySaver()` |
| Incident rows stay in the existing in-memory store | The upload already holds the latest summary there. `patient_id` is dropped before the row is saved |
| The agent reads incidents in-process | The agent and the incident upload live in the same API. No second web call or service key |
| Incident lookup waits at most 3 seconds | A stuck read stops and the answer says the status could not be confirmed |
| Source choice is a fixed id-and-word check | An `HC-######` id selects the incident path. A clinic-rule word plus that id selects both. The writing model is not asked to choose |
| Stock lookup stays out of the incident-lookup job | That job only added the incident read |
| The tool door lives under `mcps/healthcore-company-tools` | The `mcps/` folder already asks for one server per folder. The API stays the business app |
| The door reads one incident and reads stock | This app cannot create an incident or change a status. Stock writes stay on the existing API |
| The door checks the existing staff token | No second login site. The token gains `iss`, `aud`, and the two read scopes |
| The agent incident step calls the door | The upload still fills the store. The graph no longer calls `get_incident()` itself |
| Locked door libraries are FastMCP 4.1.6, mcpauth 0.1.1, and langchain-mcp-adapters 0.3.2 | `uv add` resolved those versions. Cryptography stays at 44.0.3 because 50.0.2 has no installable wheel on this Mac |
| The door checks the staff token with `bearer_auth_middleware(verify_staff_token, audience=...)` | mcpauth 0.1.1's built-in `"jwt"` mode needs a JWKS URI and does not accept HS256. The documented custom function checks the shared-secret signature and the expiry. The middleware then checks issuer and audience |
| The token issuer is `https://healthcore-api` | That middleware requires the issuer to be a URL. The audience stays `healthcore-company-tools`. No second login site was added |
| Streamable HTTP is served at `/mcp` on port 8001 | That is the path FastMCP 4.1.6 uses for Streamable HTTP |
| Agent memory uses a separate SQLite file | The memory set is small and needs transactions, ownership, and audit queries. The standard library matches the existing trace store. No new dependency |
| Agent memory scope is the signed-in user id only | Auth has roles and no clinic membership. A clinic or country name stays inside the sentence. Sharing would invent an authorization model |
| `conversation_id` is separate from `run_id` | A pending proposal needs more than one turn. The checkpoint thread stays the per-turn `run_id` |
| Durable checkpoints and new traces omit question and answer text | Those files were keeping staff text. Pending text lives only in the memory database after the privacy gate |
| Memory lifetimes are course defaults, not a legal retention policy | Pending proposals last 24 hours, incident patterns 30 days, operational corrections 180 days, and presentation preferences last until the same user replaces them. Compliance has not approved these numbers |
| Forgetting is an approved `forget` proposal | It marks a memory deleted and keeps the audit row. No extra HTTP route |
| Cleanup is a function on the memory store | Redis and Celery stay the reporting queue. A beat job would add an operational service |
| Decision confidence below 0.7 does not approve | Silence, a bare "yes", and an unclear label close the proposal without a write |
| The harness screens a turn before `resolve` | A restricted reply must not approve memory, retrieve, or call MCP |
| Unknown non-compliance questions stop before tools | Empty approved evidence still uses the Compliance handoff. Blank and over-long questions still use the existing validation errors |
| The compliance system prompt is agent-only | `build_prompt` keeps the coordinator wording for `POST /knowledge/query` |
| No new compliance documents are added to the knowledge base | Tests inject labeled synthetic passages. Production gaps hand off to Compliance |
| Durable traces and checkpoints omit `incident_id` | The live turn can still route on the id. The stored row keeps route and tool outcome |
| Guard events are a local JSONL file, not an HTTP route | Counts are by guard and category. The file is gitignored and contains no staff text |
| The staff knowledge page calls `POST /agent/query` | The older knowledge route stays available to direct callers and is not the staff entry |
| RFP PDFs resolve from the repo root (`parents[3]` of `app/main.py`) as `data/raw/<ticket_id>.pdf` | Compose WORKDIR is `/app/services/api`; a cwd-relative `data/raw` would hit the SQLite directory. Backend and worker both mount `./data/raw:/app/data/raw` |
| Git ignores `data/raw/*.pdf` only | `healthcore_sales.csv` and the raw-data READMEs stay tracked. Existing telemetry and `*.tmp.*` ignores stay |
| RFP upload cap is 10 MiB | Checked from `Content-Length` and a streaming byte counter. Tests inject a tiny cap so they do not allocate 10 MiB |
| RFP tables are created by the existing `init_db()` | No Alembic. `created_by_user_id` is `str(TinyDB id)`, matching inventory `user_uuid` |
| RFP privacy lives in `data/pipelines/rfp_intake/privacy.py` | `app/agent/privacy.py` refuses clinical memory text and would discard a legitimate occupational-health RFP |
| Any signed-in active user can list and read RFP tickets | Existing staff routes are not owner-scoped. The creator id is stored for audit |
| RFP Celery task is `app.tasks.rfp_intake` on the existing app | One queue. `not_an_rfp` and `phi_detected` are successful task results and do not enter `dead_letter_tasks` |
| RFP model calls use `LLM_API_KEY`, `LLM_BASE_URL`, and `GENERATION_MODEL_ID` from `data/pipelines/rfp_intake/` | The worker does not mount `data/process`. Tests inject a fake client |
| `markitdown==0.0.1a3` belongs to `services/api` and `requirements.txt` | Current `markitdown[pdf]` pulls `onnxruntime`, which has no wheel for this Mac's x86_64 platform. 0.0.1a3 converts PDFs through pdfminer and installs here. It is not added to `scripts/requirements.txt` |
| Readability is calculated in `data/pipelines/rfp_intake/metadata.py` | `textstat` installs a top-level `tests` package that shadows `services/api/tests`. The three scores use the standard formulas and a small syllable count |
| Part 2 attempt history is a new `rfp_section_evaluation` table | `create_all` creates a missing table and does not add columns to existing tables. Draft text stays in the reserved `draft_content` column |
| Part 2 readiness is derived from status and `processing_state` | `task_id` and `outcome_reason_code` remain the Part 1 record. Ready means `succeeded` plus `under_evaluation` or `needs_human_review` |
| Part 2 readability passes at Flesch Reading Ease 40 | The briefing gives no numeric threshold. Empty or short text fails |
| Each department gets three generation attempts | Attempt 1 is the first draft. Attempts 2 and 3 use the previous safe feedback. There is no fourth generation |
| Part 2 does not retrieve from Qdrant | The indexed corpus is clinic policy, not proposal or BAA language |
| Part 2 starts only from an explicit route | Intake does not enqueue generation |
| Part 3 versions live in new tables | `init_db()` cannot add columns, and Part 2 attempt rows stay capped at three |
| Part 3 revisions call `generate_section` and the evaluators for one department | `persist_response()` would move the ticket back to a Part 2 status |
| RFP approval checkpoints use a separate SQLite file | The installed saver is `SqliteSaver`. API and worker already share `services/api/data`. The agent checkpoint file stays separate |
| Capacity comparison uses Part 3 case integers | Part 2 stores `covered_population` only. Tom's choice does not rewrite that metadata field |
| Approver identity is `str(TinyDB user id)` | Profile name and the `admin` or `manager` role do not grant a department decision |
| A capacity action revises the named other department | `add_capacity_assumption` revises Clinical and `reduce_proposed_population` revises Revenue. An approved sibling touched by the new conflict is reopened |
| RFP arrival is a new `rfp_arrival_event` row written after `persist_completion` | Acceptance and `intake_complete` share one commit, so the ticket never stays `analyzing` after it is valid. The event freezes `status: "analyzing"` and the ticket row keeps its real status |
| One arrival per ticket | Unique `(event_kind, ticket_id)`. A retry or a second completion does not emit again. The first successful completion is the arrival, including a discard that later becomes valid |
| Missed journal inserts are backfilled when a stream connects | The worker can stop between the intake commit and the insert. Backfill writes one row for each ticket that already has an `rfp_id` |
| Arrival delivery reads the journal; it does not use Redis or an in-process queue | API and worker share the RFP database. Each connection polls committed rows about every 1 second and keeps its own cursor |
| Replay looks 32 ids behind the cursor | A single-row commit can still become visible out of id order. The overlap plus `ticket_id` dedupe covers that window. Older than the overlap is the documented limit |
| Demo journal rows are kept | There is no expiry job. A missing `Last-Event-ID` starts at the current head. A non-numeric cursor is HTTP 422. A cursor past the head is HTTP 409 `cursor_expired` |
| The stream uses the same staff JWT as ticket reads | Any active signed-in user can see every ticket. The stream does not add a per-ticket rule. Tokens stay in the `Authorization` header |
| The arrival client is a separate `fetch` stream | `apiFetch` times out at 15 seconds and reads JSON. Detail polling stays |
| The stream is a `SPECIAL_ROUTES` entry | It is not a JSON body, so it is not added to `JSON_ROUTES` |
| Request timing does not wrap `/notifications/stream` | `BaseHTTPMiddleware` held the SSE body. Other routes still log timing through a pure ASGI middleware |
| The notice opens a ticket with `setActiveId` | The page has no per-ticket URL |
| Compliance chat `session_id` is 32 hex and maps to `conversation_id` | The memory validator already accepts that form. The graph thread stays the per-turn `run_id`, because one resumed checkpoint would mix turns and does not hold the transcript |
| Chat history is a separate SQLite file | Approved memories and sanitized checkpoints stay as they are. Only screened user text and released assistant text are stored |
| Live tokens pass through the existing `release_answer` holdback | A rolling window alone is not the gate. The tail stays unsent until the finished check can accept it. Fixed refusals do not call the model |
| Chat fan-out is in-process | One API worker, one producer per session, one queue per socket. Redis and Celery stay out of this path |
| The chat socket authenticates from the first frame | The browser cannot set `Authorization` on the WebSocket handshake. The token is not put in the URL |

## Rejected (for now)

| Alternative | Why rejected | Reopen when |
|-------------|--------------|-------------|
| Microservices day one | Ops cost > benefit for current team | Proven scale/deploy split + owner |
| Node backend only to reuse TS `src/` | Future workers/agents not TS-native | Unlikely |
| Single global DB with `region` column | Easy to query across jurisdictions by mistake | Compliance exception for non-PHI only |
| GraphQL / gRPC / event bus initially | Premature complexity | Clear multi-client or async fan-out need |
| Cookie / server-session auth | Course requires JWT bearer + `localStorage` | N/A |
| SendGrid for reset email | Resend selected | Provider change requested |
| Access-token revocation on password change | Needs denylist or `password_changed_at` | If session kill-switch is required |
| Rate limits / HTML email / reset audit logs | AUTH-03 extras; not approved | User asks |
| Jest for `uis/website` enquiry validation in FE-019 | Different app; extra Jest setup; ticket met by `apiClient` helpers | User asks |
| `NEXT_PUBLIC_INVENTORY_API_URL` | Would duplicate `apiBaseUrl()` | Never, unless inventory is hosted separately |
| Inventory UI in leftover `uis/backoffice` | Empty `.next` only; staff app is `uis/web` | Never |
| Postgres or mail containers in the dev stack | Brief is two application services; extras already exist as Supabase/Resend | User asks |
| `NEXT_PUBLIC_API_BASE_URL=http://backend:8000` | Host browser cannot resolve Compose DNS | Never for public Next vars |
| Dockerfiles under `infra/` | Placeholder only; brief pins `uis/Dockerfile` and `services/Dockerfile` | Never for infra-40 |
| `next/dynamic` for website below-fold sections | Delayed LCP; mobile Performance did not rise | Keep Header/Hero eager; ship sections as server children |
| Dual EN/ES markup hidden with CSS | Doubled HTML and delayed LCP | Cookie-selected single language |
| Redis as inventory/HTTP cache | Cache stays in-process TTL; DEV-55 Redis is broker-only | Measured multi-worker stale catalogue reads |
| `services/celery_app.py` as suggested by the assignment sample | Package and Docker WORKDIR are `app` under `services/api` | Never unless the image layout changes |
| Cache `GET /health` or `GET /auth/me` | Health is cheap; me is personalized | Never for `/auth/me` |
| Separate `services/reporting` process | Would duplicate the FastAPI app; use `app/reporting` instead | If a second service is explicitly required |
| Clinic slugs such as `austin-north` | Not in this repo; numeric clinic ids already exist | If clinics gain stable public slugs |
| `total_cost` instead of `unit_cost` | Quantity would become unexplained; product is `unit_cost × quantity` | Never for v1 |
| SQLModel/SQLite `job_runs` | Lock would not sit with telemetry or `pipeline_runs` | Never for DEV-53 |
| Compose scheduler / Celery Beat for nightly export | Nightly stays a host crontab example; DEV-55 worker is for the API producer only | If a later ticket owns scheduling |
| Daily `--target-date` on the clinic-supply CLI | Handoff forbids inventing pipeline CLI semantics | If a later ticket owns pipeline windows |
| XGBoost as the sales-forecast estimator | Extra dependency; RF is enough for 96 monthly rows | Later ticket asks to compare |
| Synthetic 75/25 US/UK rows to compute mix PSI | Would fabricate source data and make PSI circular | If a regional series is actually supplied |
| Numeric MAE/RMSE dollar cap for dashboard go/no-go | Briefing has no threshold; user chose the report card | User supplies a cutoff |
| Adding sklearn/xgboost to `services/api/pyproject.toml` | Would couple ML deps to FastAPI | Never for this feasibility script |
| Retuning the forest during the learning curve | Evaluation must score the frozen settings | If a later ticket owns a new search |
| Scoring 2024–2025 inside the fit diagnosis | The holdout has to stay unused | If a later ticket is explicitly a final test review |
| A shaded band on the learning curve | Each point is one chronological prefix, not a repeated sample | If a later design repeats each prefix |
| Redis as the agent memory store | The broker has no durable audit transaction for approve/reject. Memory stays in its own SQLite file | If a later ticket needs shared multi-process memory with the same constraints |
| A Qdrant collection for agent memory | Exact owner, status, and expiry filters come first. `healthcore_knowledge` stays policy-only | If semantic recall is required after the relational filter |
| A knowledge graph or fine-tune for these memories | The facts are short scoped statements that must be expired and revoked | Not for this milestone |
| Clinic-wide or country-wide memory | The auth model cannot prove clinic membership | If Compliance defines that authorization |
| Celery cleanup for agent memory | Nightly export stays off Beat, and memory cleanup must stay testable in-process | If a later ticket owns a scheduler |
| Owner-scoped RFP tickets | Current staff APIs allow any signed-in user to read shared operational records | If Compliance requires per-user ticket isolation |
| Reusing `validate_memory_text` as the RFP gate | Its clinical patterns reject institutional service requests | Never for RFP intake |
| Alembic for the RFP tables | This repo creates SQLModel tables in `init_db()` | If a later ticket owns migrations |
| A second queue framework for RFP intake | Celery and Redis already run the worker | Never for Part 1 |
| Emit `rfp_ticket_created` when the upload row is `analyzing` | That row exists before classification. Invalid and PHI-blocked uploads would notify | Never for this arrival |
| Hold the ticket at `analyzing` after acceptance | Would change the Milestone 9 status other screens already use | Never for this arrival |
| Redis or an in-memory queue for arrivals | Redis is the Celery broker. An in-process queue does not cross the API and worker processes | If a later ticket replaces the journal |
| `EventSource` for the dashboard | It cannot send the bearer header | Never while auth stays in `Authorization` |
| A second Compliance agent for chat history | The current prompt takes the question and approved memories. The transcript is for the page and the session id | If a later ticket changes prompt history on purpose |
| Redis for Compliance chat | One API process can own the producer. The transcript is already durable | If more than one API worker must share a live generation |
| LangGraph `interrupt()` as the stop control | That pauses for a person. This stop closes the model HTTP stream | Never for this chat |
| Splitting a finished answer into fake tokens | That does not cancel the model and does not satisfy live streaming | Never for this chat |

## OWASP audit

| Decision | Rationale |
|----------|-----------|
| Edition is OWASP Top 10:2021 | The HealthCore brief names A02 and A05 with those 2021 titles |
| `GET /users` stays available to any signed-in user | Existing auth tests require that staff directory. It is not treated as a critical access-control bug |
| Redis and Qdrant host ports bind to loopback; Flower is not published and its unauthenticated API flag is removed | Those services are reachable from the Compose network by DNS. The host publications in the baseline file were the exposure |
| UI Compose service does not load the root env file | The staff and public apps only read `NEXT_PUBLIC_*` values, which Compose already interpolates |
| Container `USER` is unchanged until an image build proves the unprivileged user can write mounted data | A guessed user would break the `.venv` volume and bind mounts without a runtime check |
| No content security policy in this pass | A strict policy can block the staff app, SSE, and the WebSocket before it is tested |
| Issuer is required when an access token is decoded | Tokens already set `iss`. Decode checked audience and rejected reset tokens, and did not require the issuer |
| NIST work is not part of this branch | The brief separates that project |
| python-jose PYSEC-2026-4298 is not an application critical | `decode_token` uses the shared secret and `algorithms=["HS256"]`. The advisory needs a DER public key. No patched release was listed |
| NIST uses the six Cybersecurity Framework functions | The brief forbids substituting the four AI RMF functions or redoing the OWASP matrix |
| Model-call quota is a shared file keyed by TinyDB staff id | The API and the worker both mount `services/api`. Redis remains the Celery broker |
| Default budget is 10 accepted calls per 60 seconds across `/agent/query`, `/knowledge/query`, chat generations, and RFP `live_complete` | Empty and over-long questions are rejected first and do not consume a turn. The shared file is `AGENT_QUOTA_PATH` |
| A memory save fails closed when the guard record cannot be written | Read-only answers still return if the decision log cannot be appended |
| The NIST practice set is in this working tree | Staff budget, safe decision fields, and the six-function report. The OWASP report stays in `docs/security/owasp/` |
| RFP model calls and `/knowledge/query` use the staff budget and the Compliance harness | `live_complete` charges the shared quota file before HTTP. `guarded_query` screens, filters passages, and releases the answer |

## Still provisional

- Exact OAuth scope matrix and first write endpoint ordering (proposal §10).
- TS→Python migration window (proposal suggests ~two sprints after analytics endpoints ship).
- Real Resend inbox delivery depends on a local `RESEND_API_KEY` and a permitted from-address.
