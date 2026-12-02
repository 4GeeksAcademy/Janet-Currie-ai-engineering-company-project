Milestone 10, Part 1 — HealthCore authenticated SSE notifications
Purpose and authority
This is an implementation handoff for Cursor, not evidence that the feature exists. Build Part 1 only in the existing HealthCore company monorepo: push an RFP arrival notification to the authenticated staff dashboard using Server-Sent Events (SSE). Do not build WebSocket chat, add model calls, or redesign the RFP workflow.

Sources read on 2026-12-01 (Chicago):
- Assignment: https://github.com/4GeeksAcademy/ai-engineering-syllabus/blob/main/content/projects/ai-eng-real-time-notification/README.md
- HealthCore requirements: https://github.com/4GeeksAcademy/ai-engineering-syllabus/blob/main/content/contexts/real-time-notification/healthcore-BRIEFING.md
- Local AGENTS.md, the four active memory-bank files, applicable rules, architecture proposal, current API/auth/UI code, and Milestone 9 handoff contracts.
The source requirements are restated below. Suggested route names, recovery design, retry values, and file names are implementation decisions for this handoff, not additional requirements quoted from the syllabus. Prefer equivalent existing repository interfaces when Cursor finds them. Repository safety rules override the syllabus's automatic branch/commit/push/PR/merge directions: perform Git mutations only when the user explicitly requests them.
Outcome
Tom Callahan's Revenue Cycle team can leave the existing RFP dashboard open and see a distinct notification when a valid institutional RFP enters processing with status="analyzing". Nobody has to refresh. Two signed-in viewers each receive the notification. After an interruption, the dashboard reconnects progressively, reconciles missed arrivals, and never renders the same ticket twice.

The communication layer performs no inference, embeddings, retrieval, agent invocations, or graph execution. Existing upstream RFP processing may still use its existing agents; emitting, streaming, consuming, and testing notifications must not invoke them.
Required startup and prerequisite gate
Before implementation, read in order:
1. memory-bank/context.md
2. memory-bank/spec.md
3. memory-bank/progress.md
4. memory-bank/decisions.md
5. Relevant .agents/rules/ files, especially global-working-rules.md, services-apis.md, and ui-conventions.md.
6. docs/architecture_proposal.md before backend changes. Its older services/healthcore-api and uis/backoffice paths are proposals; the running applications are services/api and uis/web.
7. Relevant RFP implementation and, where necessary, the Milestone 9 contracts at docs/milestone-9/part-1/context.md, docs/milestone-9/part-2/milestone-9-part-2-context.md, and docs/milestone-9/part-3/milestone-9-part-3-context.md.
Inspect working-tree status and preserve existing user changes. Do not read memory-bank/archive/ unless explicitly requested. Do not install, create, or modify skills without permission. Use the existing pre-delivery verification procedure for delivery-status documentation and future UI delivery.

Observed checkout limitation: at preparation time, the RFP documents exist, but services/api/app/routers/ has no RFP router, services/api/app/ has no RFP domain, and the protected staff routes have no RFP dashboard. Milestone 9 memory describes a documentation handoff, not a completed implementation. Cursor may have a newer checkout: inspect actual code before concluding anything is missing.

Cursor must identify and record these actual integration points before coding:
Integration	Required finding
Ticket persistence	Existing Ticket/RFP models, database/repository, stable identifiers, creation timestamp and visibility rule
Validity boundary	Where classification accepts a valid RFP and privacy validation permits processing
Creation lifecycle	Distinguish provisional upload row from accepted RFP registration
Writer process	API versus Celery worker, transaction commit point, retry behavior
Dashboard	Existing RFP list/detail components, list endpoint, pagination and refresh behavior
Authorization	Same ticket visibility policy on list, detail, recovery and SSE


If these prerequisites are absent, stop dependent implementation and report the missing Milestone 9 surfaces. Do not fabricate a working RFP system, substitute the incident dashboard, implement all of Milestone 9, or create a mock production RFP service merely to finish this milestone. Existing RFP fixture creation for tests is fine once the actual persistence/integration exists.
Scope boundaries
Required: one authenticated SSE route, safe named creation event, real registration integration, incremental dashboard updates, visible connection state, reconnect/backoff, missed-ticket recovery, deduplication, endpoint framing tests, recovery verification and design documentation.

Excluded: Part 2 WebSockets/chat, notification email/SMS, model/agent functionality, new frontend/backend applications, EHR or patient integration, full workflow progress streaming, approval redesign, inbox/read receipts, new global authorization model, unrelated refactors, and production deployment.

The README permits at most one optional second event. Do not implement an optional case in this scope. For reference only, HealthCore's optional KPI thresholds are no-show rate strictly above 25% or denial rate strictly above 10%, notifying Sandra and the relevant department head. Aggregate-only kpi_threshold_alert could be a separate extension. Do not implement patient-related escalation as an example.
Repository constraints and map
Existing surface	Use
services/api/app/main.py	Register the SSE router; preserve existing lifespan, routers and CORS
services/api/app/auth/security.py	Reuse get_current_user, existing JWT validation and active-user check
services/api/app/database.py	Existing SQLModel engine/session conventions; ensure new models are registered if needed
services/api/app/celery_app.py	Existing app.celery_app worker; do not add import-time dotenv loading
services/api/app/middleware.py	Timing middleware; verify streaming actually flushes through the real stack
uis/web/src/lib/apiClient.ts	apiBaseUrl, getAccessToken, sanitized error helpers and existing auth behavior
uis/web/src/components/AuthProvider.tsx	Session identity, logout and protected route lifecycle
uis/web/src/components/BackofficeShell.tsx	Existing staff shell; extend actual RFP view rather than a parallel dashboard
services/api/tests/, root tests/	Existing pytest patterns; add SSE endpoint/integration tests under root tests/ where practical
uis/web/src/**/__tests__/	Existing Jest/React Testing Library patterns


Possible additions, adapted to actual RFP package names: services/api/app/routers/notifications.py, a small services/api/app/notifications/ package, uis/web/src/lib/rfpEvents.ts, a stream lifecycle hook, and a notification component inside the existing RFP dashboard. SSE transport and HTTP logic belong under services/, not the graph package or Next.js business endpoints.

Keep APIs on port 8000 and staff UI on 3001. Browser API base remains NEXT_PUBLIC_API_BASE_URL, normally http://localhost:8000; browser code must not use Docker's http://backend:8000. Public uis/website remains public and does not subscribe. Use existing dependencies where sufficient; add necessary backend dependencies through uv add and maintain the existing requirements/lockfile workflow. Use the npm workspace setup for UI dependencies. Do not invent new version pins.

Do not modify CONTEXT.md, src/types/**, src/utils/**, uis/index.html, uis/application.html, uis/validation.js, memory-bank/archive/**, credentials files or .git/ internals. User/Profile stay in TinyDB; event persistence must not migrate auth. Preserve existing inventory caching, reporting/Celery behavior, agent harness and US/UK deployment isolation. Redis currently serves the queue, not application cache or notification storage; the design below does not require changing that decision.
Event semantics: exactly which moment counts
Event name: rfp_ticket_created. It means a newly accepted institutional RFP ticket has entered processing with initial business status analyzing. It does not mean a draft finished or an approval is needed.

There is a real integration ambiguity to resolve: the Milestone 9 Part 1 contract creates an analyzing provisional ticket on upload, before asynchronous classification. The new HealthCore briefing defines notification after valid-RFP classification. Therefore:
- Do not emit merely because an upload row says analyzing.
- Emit at the first durable registration/acceptance boundary after the existing classifier and PHI gate accept the document, while the ticket is still analyzing and before later lifecycle transitions.
- Reuse existing ticket_id and rfp_id; do not create another Ticket or RFP.
- If acceptance and a later status update currently share a transaction, preserve a durable creation event at acceptance without waiting for a completed proposal. A narrow integration change is allowed; do not redesign classification.
- Never rerun or add classification, metadata extraction, or any agent from the notification code.
- A non-RFP, PHI-blocked upload, failed/rolled-back registration, worker retry, reprocessing action or later status update must not create a new arrival event.
- Record the safe event atomically with accepted registration if using the journal design below. Publish to clients only after commit. A unique constraint on event kind plus ticket_id prevents duplicate logical arrivals under retries/concurrency.
- If the actual implementation has no distinguishable acceptance boundary, document the mismatch and resolve that integration before claiming completion. Do not silently send invalid uploads as accepted RFPs.
Privacy and payload contract
HealthCore's non-negotiable requirement: no patient identifier or PHI in any event, payload, notification, log, trace or example. Institutional contracts with employers, universities and insurers are the domain. Do not include source PDF/Markdown, original filenames, clinical details, prompt/model text, department drafts, approvals, budgets, raw exceptions, auth tokens or user profile information.

Construct an explicit allowlisted DTO; never serialize a Ticket/RFP ORM object wholesale. All permitted text must come from the existing safe metadata boundary, not unfiltered uploads. Prefer minimal ids/status/time when optional metadata is unavailable. A notification field being named client_name does not itself make arbitrary content safe.

Required payload fields for this handoff:
Field	Contract
ticket_id	Existing opaque ticket identifier, exact domain field name
rfp_id	Existing opaque RFP identifier; verify it exists at accepted registration
status	Literal analyzing at creation, not current status on replay
created_at	Existing canonical creation timestamp, UTC ISO-8601
client_name	Optional validated institutional metadata; omit if not yet available
client_country	Optional existing US or UK, omit if unknown
program_type	Optional existing domain value, never a newly invented enum


The briefing's full suggested fields are useful but its minimal contract is identifier plus initial status. Do not delay an accepted arrival to run new metadata extraction or invent placeholder client metadata. If the existing schema uses another canonical timestamp representation, serialize it deliberately at the transport boundary and document it. Reuse exact names for existing entities, including existing metadata covered_population, deadline, budget_range, and departments_needed; these latter fields are not needed in an arrival payload.

Domain statuses remain the existing enum. Briefing values are analyzing, intake_complete, drafting, under_evaluation, waiting_for_approval, done, and discarded. Prior Part 2 handoff additionally describes needs_human_review; preserve an implemented prior status rather than deleting it for this communication layer. Add no notification-specific business status.

Example SSE frame using institutional data only:
id: 508
event: rfp_ticket_created
data: {"ticket_id":"tkt_0508","rfp_id":"rfp_0193","client_name":"Westbrook Manufacturing","client_country":"US","program_type":"occupational_health","status":"analyzing","created_at":"2026-07-24T14:32:00Z"}

Terminate every frame with a blank line. id is a transport cursor, not a renamed ticket id. data contains ticket fields directly; do not wrap it in {"event":...,"data":...}. JSON encoding must escape embedded newlines so text cannot inject SSE fields. Heartbeat example: : keep-alive followed by a blank line; heartbeats are not arrivals.
Backend transport and recovery design
Suggested route: GET /notifications/stream in the existing FastAPI application; reuse an equivalent existing route if present. Require the same bearer JWT and ticket-read authorization as the backoffice before sending stream headers. Missing, invalid, expired, reset-purpose or inactive-user tokens must receive an ordinary authentication error and zero event bytes. Do not introduce a stream API key, token-in-query-string, anonymous route, cookie login or second issuer.

Response requirements:
- HTTP 200 and Content-Type: text/event-stream (charset suffix acceptable).
- Cache-Control: no-cache; use X-Accel-Buffering: no where applicable.
- No response-body buffering, compression delay, JSON serialization of the whole stream or fixed content length. Do not force HTTP/1-only Connection headers under HTTP/2.
- Flush a comment promptly so fetch receives headers; emit heartbeat comments about every 15 seconds during idle periods. Confirm real middleware/proxy behavior; headers alone do not prove streaming.
- Detect disconnect/cancellation, release database sessions and generators, stop pending waits. Do not keep a DB transaction open for the life of a connection. Use async waits and offload synchronous DB work appropriately.
- At token expiry, stop releasing data and close; the reconnect must authenticate again. Periodically revalidate active-user/access eligibility or use a bounded stream lifetime that forces reauthentication. Document the bound; do not leave deactivated users subscribed indefinitely.
- Preserve CORS's explicit origin allowlist and allow Authorization and, if used, Last-Event-ID. SSE is a streaming route, not an addition to a JSON-only serialization assertion list.
Selected recovery approach: small durable event journal with cursor replay; snapshot reconciliation on initial load and any replay gap. This is a concrete recommendation to handle the existing API/worker process split without an unreliable in-process queue or a new broker service. Equivalent implementations are acceptable only if they demonstrate the same delivery/recovery properties and document the choice.

Journal behavior:
1. Store one safe immutable arrival record per accepted ticket in the existing RFP relational persistence, transactionally with acceptance. Suggested fields: transport event id/cursor, ticket_id, event kind, safe DTO, event timestamp, and existing access-scope identifiers if necessary. Do not store PHI or auth data. Add a unique constraint for (event_kind, ticket_id).
2. Each SSE connection independently reads committed journal rows after its cursor and applies the same authorization as the ticket list. A short server-side database check (for example 0.5–1 second while idle, with heartbeat scheduling) is acceptable: the browser receives a push stream and never polls arrivals. This small delivery delay must be documented rather than described as zero latency.
3. API and Celery processes share the journal. A module-global queue cannot carry worker events to API processes and a single destructive consumer queue would distribute events among viewers instead of broadcasting them.
4. Each viewer has an independent cursor. A slow reader must not block other readers or the registration transaction. Read bounded batches; bound per-client buffers and close a persistently slow connection for recoverable reconnect instead of growing memory without limit.
5. Cursor ordering must reflect committed visibility. A bare database sequence can allocate ids in transactions that commit out of order: advancing past a later id would skip the earlier uncommitted event. Use a documented commit-order-safe allocator/serialization or another proven cursor/read strategy, and test overlapping registration transactions. Do not assume timestamp ordering alone solves this.
6. Client sends its last successfully applied cursor with Last-Event-ID on reconnect. Validate cursor format/length before streaming; scope reads to authorized records. Replay at least the documented window (24 hours is a suggested local default, not a legal retention rule), or retain all bounded course-demo journal rows and explicitly document the limit.
7. Do not silently drop records when the requested cursor is outside retention or cannot be recovered after restoration. Signal a defined recovery condition before streaming (for example a sanitized HTTP 409 with a machine-readable recovery code), then have the client reconcile the authoritative list and obtain a fresh baseline. A malformed cursor is a validation error, not arbitrary SQL/input interpolation.
8. Paginate replay until caught up; never truncate to a fixed first page and declare success. Data stays in its deployment/region and within the actual ticket visibility policy. A client_country filter alone is not authorization.
If using no durable replay instead, the README permits refetch-on-reconnect; explicitly revise this design and prove stream-before-snapshot race handling, missed-ticket pagination, cross-process fan-out, deduplication and restart recovery. Do not half-implement both strategies.
Initial connection and reconciliation ordering
Avoid the gap where a ticket arrives between fetching the dashboard list and subscribing:
1. Establish an authenticated stream subscription with a defined baseline cursor. A named transport-only control event such as stream_ready can carry that cursor; it is not an RFP notification or optional business case.
2. Start consuming/buffering subsequent arrivals immediately, then fetch the existing authorized ticket list snapshot. Merge snapshot and buffered arrivals by ticket_id; never overwrite new events with a late snapshot response.
3. On normal reconnect replay after the last applied cursor. On a replay gap, establish a new baseline and reconcile a complete bounded/paginated missed-ticket set using the authoritative list.
4. Keep the historical event's status="analyzing" in the arrival notice, but never downgrade a list row whose newer authoritative status is already drafting, done, etc. An old creation replay is not a workflow status update.
Document baseline semantics, how pagination is exhausted or bounded honestly, how recovered records are identified, and how events arriving during recovery are merged. Do not label a recovery snapshot complete if it only fetched the first dashboard page. A retry of a snapshot must not create duplicate notices or overwrite newer row state.
Frontend contract
Extend the actual protected RFP dashboard in uis/web, normally the prior /backoffice/rfp experience. Mount one stream per dashboard instance/signed-in identity, with cleanup on unmount, logout and identity change. React Strict Mode must not leave two active subscriptions. No stream on the public site or login screen.

Use fetch + ReadableStream, not bare EventSource. Send Authorization: Bearer <current token> and Accept: text/event-stream. Read the token again for each connection attempt. Never put tokens in URLs, logs, analytics or browser storage beyond the existing auth mechanism.

Inspect apiClient.ts rather than assuming ordinary JSON fetch helpers support streaming. Its apiFetch is designed around ordinary request headers and a 15-second request timeout; a stream needs separate handshake/idle behavior and a reader whose cancellation stays connected to the owning abort controller. Reuse apiBaseUrl, token access and sanitized error conventions; do not change normal request behavior globally to accommodate SSE.

The stream client must:
- Check HTTP status and text/event-stream before reading. Treat unexpected EOF as a disconnection even if the last read() simply returns done=true.
- Stop retries on logout/unmount, abort intentionally without displaying a connection failure, and cancel readers/timers/listeners.
- On 401 clear/expire the session through existing auth behavior and require sign-in. On 403 stop with a safe access message. Do not endlessly retry either. Retry transient network/5xx failures with bounded progressive backoff.
- Suggested retry delays: 1, 2, 4, 8, 16, then 30 seconds maximum, with small jitter; document/test actual values. Reset after a healthy established connection, not merely after headers from an immediately failing stream. Avoid parallel retries from EOF, offline/online handlers and errors.
- Show connecting, live, reconnecting and unavailable/session-expired states with plain safe text. An idle live stream with heartbeats is healthy; do not reconnect every 15 seconds. An idle watchdog may detect a stalled stream using a bound longer than the heartbeat interval, e.g. 45 seconds.
- Use incremental TextDecoder handling and buffer partial frames. One network chunk is not one event: support split UTF-8, split lines, LF/CRLF, multiple frames per chunk, multiline data, comments, unknown event types and optional SSE retry fields. Bound incomplete-frame size; malformed known-event data must not crash the dashboard or be echoed to logs.
- Validate parsed JSON against the known event contract at runtime. Ignore unknown named event types safely. On an unusable known event, perform documented reconciliation or show degraded state; do not advance a cursor and silently lose the arrival.
- Advance replay cursor only after a complete valid frame is successfully applied; maintain deduplication by ticket_id across reconnect/replay/snapshot. Reset user-scoped event state when identity changes. Cross-tab cursor sharing must not cause another tab to skip unseen events.
- Upsert the new safe row/notification locally. Do not reload the page or refetch every dataset on each event. A bounded initial/recovery list fetch is allowed; detail/workflow polling may remain for purposes unrelated to arrival detection.
Display a visually distinct “New RFP — needs processing” notice with ticket id, optional institutional name and an existing authorized ticket link. A banner/card/list entry is sufficient; a toast library is unnecessary. Do not show “waiting for approval” for an analyzing ticket. Provide aria-live="polite" or an appropriate status region; use text/icon plus color, sensible keyboard links, and HealthCore blue/white styling. Keep historical recovered arrivals distinct from current workflow status if that avoids misleading users.
Testing: required observable behavior
Add focused tests using existing patterns; no external model/API key should be needed. All identifiers/fixtures are institutional or opaque and contain no patient example. Record test file names and exact results in delivery notes.
Area	Required cases
Registration	Accepted safe RFP emits once; no event for provisional upload, discarded/non-RFP/PHI-blocked or rolled-back registration; retries and concurrent duplicate writers do not duplicate
Endpoint	Real ASGI route/middleware returns authenticated text/event-stream, correctly framed named event, JSON data with exact allowlisted shape, blank delimiter and usable id; test actual bytes, not only an event factory dict
Auth	Missing/invalid/expired/reset token, inactive user and insufficient ticket access get no event data; permission filters cover replay/snapshot/live; expiry ends release
Stream lifecycle	Prompt header/comment flush, idle heartbeat, cancellation/disconnect cleanup, transient failures and independent viewers
Recovery	Disconnect, create several accepted tickets, reconnect from cursor, receive all missed arrivals, deduplicate existing ids; restart API preserves recovery; retention-gap fallback and recovery pagination work
Ordering	Initial snapshot race, events during recovery, overlapping out-of-order transaction commits, no downgrading current row status on old arrival replay
Parser	Split UTF-8/frames, LF and CRLF, multiple frames/chunk, multiline data, comment-only frame, unknown event, malformed JSON/shape, oversized incomplete input and EOF
UI	Notice renders without reload, local upsert without all-data refetch/event, duplicate frames render once, visible reconnect state, progressive retry timers, logout/unmount aborts, 401/403 stop, Strict Mode cleanup
Isolation	Two viewers each get the same visible arrival; two tickets stay distinct; unauthorized ticket and other deployment data never leak
Safety	Serialized payload and captured logs contain allowlisted safe fields only; no raw document/draft/token logging; notification modules never call model/agent APIs


Long-lived streams can hang ordinary buffered TestClient/httpx transports. Use an existing streaming-aware ASGI harness or a bounded local server fixture with a real streaming client and explicit cancellation. For tests only, inject a finite event source/clock so endpoint framing tests terminate. At least one check must verify actual incremental flushing with the real middleware stack; do not substitute an abstract dictionary test or disable auth in the endpoint test being claimed as auth coverage.

Run narrow new tests first, then applicable regression suites. Repository commands available at preparation time:
uv --directory services/api run pytest
npm test -w uis/web -- --watchAll=false
npm run typecheck
npm run build:web
For new root tests/ files, use uv --directory services/api run pytest ../../tests/<actual-path>. Use the actual new Jest paths for narrow runs. Verify applicable tooling/scripts before running them; do not invent a successful lint command (the current UI script uses next lint, so confirm support before relying on it). Runtime implementation requires tests; this context-file preparation itself does not.
Mandatory live/manual demonstration
1. Start existing API, staff UI, database and worker as needed; sign in with existing test staff accounts. Do not print credentials. Open the RFP dashboard in two authorized sessions.
2. Register a valid safe RFP through its real existing entry path; observe exactly one named creation notification in each dashboard without refresh. Capture response headers/framing with an authenticated client while redacting the token.
3. Confirm idle streaming survives several heartbeat intervals and does not become a buffered response.
4. Disconnect one viewer, create two further accepted RFPs from a connected session or test writer, then restore connectivity. Observe backoff, missed-arrival recovery, no duplicate rows/notices, and a live state afterward.
5. Disconnect/reconnect repeatedly and reload/re-enter the dashboard; prove initial/recovery snapshot ordering does not lose arrivals or regress statuses. Verify logout stops the stream.
6. Verify unauthenticated access receives no event data and a discarded upload sends no creation event.
7. Record exactly what was automated, manually observed, blocked or unverified. If live Milestone 9 processing needs unavailable model credentials, test the real acceptance service with safe deterministic fixtures and explicitly report the live-upload limitation; never claim the full live path passed.
Required design explanations and submission notes
Write a concise implementation/design note (e.g. docs/milestone-10/part-1/sse-design.md) answering all README questions:
1. Two versus 50 viewers: independent authenticated HTTP streams with independent cursors; shared durable committed event source, not destructive competing consumers. Explain bounded batches, connection/database costs, async handling, deployment/proxy limits and slow-client policy. Do not claim a 50-client load test was run unless it was.
2. Recovery: exact journal cursor/baseline semantics, retention/gap behavior, snapshot race resolution, authorization, pagination, and ticket_id deduplication. State restart guarantees and remaining limits.
3. Why SSE: arrivals are server-to-browser notifications over ordinary HTTP with bearer-authenticated fetch. Bidirectional interactive chat is Part 2 and may justify WebSockets; existing action buttons can still call ordinary authenticated HTTP APIs. Do not build Part 2 now.
Include actual stream route, payload schema, acceptance hook, startup/verification instructions, chosen defaults and evidence. No repository restructuring or separate delivery application/folder. This scoped documentation folder is not an application delivery folder.

The syllabus eventually expects branch feature/sse-notifications, a separate Part 1 PR against main, test instructions, design answers and tech-lead review, followed by approved merge. These are future submission instructions, not authorization to branch, commit, push, open a PR, request review or merge. Perform only requested Git actions.
Acceptance checklist
- [ ] Real implemented Milestone 9 prerequisites and exact integration points verified in Cursor's checkout.
- [ ] Valid safe RFP acceptance produces one durable rfp_ticket_created event while analyzing; invalid/provisional uploads do not.
- [ ] Exact existing Ticket/RFP identity and naming reused; minimal safe fields only.
- [ ] Same JWT and ticket-read authorization protect stream, replay and reconciliation; no token in URL.
- [ ] Actual endpoint flushes named SSE JSON frames with correct content type, comments/keepalive and cleanup.
- [ ] API/worker and multiple-viewer delivery work across processes; no in-memory-only production event path.
- [ ] Dashboard uses authenticated fetch/ReadableStream and incremental local update without manual reload or full refetch per event.
- [ ] Progressive reconnect, visible degraded state and bounded resources work; expired/forbidden sessions stop.
- [ ] Missed events recover through documented cursor/reconciliation behavior with no duplicates or snapshot race loss.
- [ ] Historical analyzing events do not regress newer authoritative ticket states.
- [ ] No PHI, raw document content, unsafe log payloads or new model/agent calls in this communication layer.
- [ ] Endpoint wire tests, parser/UI tests, recovery checks and proportional regressions pass; typecheck passes for UI changes.
- [ ] Design questions and reproducible manual evidence documented; unverified limits stated candidly.
- [ ] Memory-bank progress/decisions updated; protected paths and unrelated changes preserved; Git actions only if requested.
Implementation order and stop conditions
First verify prerequisites and resolve the accepted-registration boundary. Then define/test the DTO and event journal transaction/idempotency. Add the real acceptance hook and authenticated streaming/replay endpoint, verify wire flushing and auth, then build the incremental parser/lifecycle hook and existing-dashboard notice. Test disconnect/recovery/order/deduplication and run regressions. Document design answers/evidence, perform pre-delivery checks and update active memory.

Stop dependent work if RFP persistence/dashboard/acceptance is missing, visibility cannot be enforced, rfp_id is not established, the only available metadata is unsafe, or the existing classifier cannot establish accepted registration before leaving analyzing. Explain the concrete prerequisite and smallest necessary resolution. Do not hide gaps with fake production data, anonymous streams, broadened permissions, extra agent calls, guessed configuration or claims of passing tests that were not run.