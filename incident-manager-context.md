HealthCore — Centralized Incident Manager implementation context
Purpose and authoritative sources
This is a comprehensive Cursor implementation handoff for updating the existing HealthCore incident system. This document does not implement the feature. Extend the current monorepo; do not create a new repository, API application or frontend.

Sources read in full:
- General assignment: https://github.com/4GeeksAcademy/ai-engineering-syllabus/blob/main/content/projects/ai-eng-centralized-incident-manager/README.md
- HealthCore contract: https://github.com/4GeeksAcademy/ai-engineering-syllabus/blob/main/content/contexts/centralized-incident-manager/healthcore-BRIEFING.en.md
The source-required entities, mappings, routes and counts below are mandatory. Recommended storage details, response shapes, defaults and file organization resolve implementation choices for this handoff; adapt only to equivalent existing patterns and document final decisions. Read current checkout instructions and preserve user changes. Do not automatically pull/branch/commit/push/open PR/merge/deploy based on syllabus submission instructions; Git/deployment actions need an actual user request.
Goal and boundaries
Replace routine CSV-upload incident operations with a database-backed staff incident manager: register through a browser form, query/filter persistent reports, view detail, advance permitted lifecycle transitions, and show aggregate totals. Historical CSV is a one-time/idempotent administrative seed source, not a new ongoing upload workflow.

Required work: Incident persistence, scripts/seed_incidents.py, actual validation reuse through packages/shared/, five authenticated management endpoints, staff registration/list/summary UI, privacy warnings/server safeguards, robust error/loading/rollback behavior and proportional tests/evidence.

Excluded: embeddings, semantic search, automatic triage, duplicate clustering, autonomous alerts, notifications, new model calls, new patient records/EHR integrations, attachments, assignments, severity/priority, resolution-note workflows, SLA escalation and a new auth system. These may be future product needs but are not required here.

The briefing's stakeholder stories mention date auditing, critical incidents by country, corrective-action documentation and owners. The mandated model has no severity, assignee, resolution note or country field. Do not silently add these features. Preserve timestamps and branch metadata as a foundation; implement the specified status/category/origin/branch summaries. Explicitly document unsupported stakeholder questions rather than invent critical counts or resolution evidence.
Current repository findings and startup discovery
Verify Cursor's checkout before coding; this handoff inspected:
Existing path	Current behavior / planned use
services/api/app/routers/incidents.py	Authenticated /api/incidents/analyze and /api/incidents/results/export, imports analyzer src.* from scripts
services/api/app/incidents/schemas.py	Analyzer response DTO only; retain while adding manager-specific DTOs
services/api/app/store.py	Latest analysis and safe incident lookup in process memory; unsuitable as persistent manager source
scripts/src/{load,models,constants,validate,summarize,export}.py	Phase 1 analyzer and graded first-match validation logic
scripts/incidents-healthcore.csv	Existing 100-row historical fixture; shared validator selects 94 valid and 6 invalid
services/api/app/database.py	Existing SQLModel engine/session, DATABASE_URL, local SQLite fallback; register new manager models here
uis/web/src/components/IncidentAnalyzer.tsx	Current CSV-upload UI
uis/web/src/app/(protected)/incidents/page.tsx	Existing protected incident entry point to extend
uis/web/src/lib/incidentsApi.ts	Analyzer types, no persistent manager client yet
uis/web/src/lib/apiClient.ts	API base, JWT access, timeout/abort and safe field/error handling
uis/web/src/components/BackofficeShell.tsx	Existing navigation
mcps/healthcore-company-tools/src/healthcore_company_tools/readers.py	Current incident lookup calls process-local app.store.get_incident; explicitly notes separate-process limitation
services/api/app/agent/incidents.py	Existing read-only MCP adapter expects legacy HC-###### ids and legacy safe-field payload
services/api/tests/test_incidents_api.py	Analyzer/export/auth regression tests with fixture counts


Existing applications: FastAPI services/api on 8000, staff Next.js uis/web on 3001, public uis/website on 3000. Keep APIs under services/. Browser API URL comes from NEXT_PUBLIC_API_BASE_URL, not Docker DNS. User/Profile remain in existing TinyDB auth; Incident belongs in existing SQLModel persistence, not TinyDB or a new JSON/in-memory store. Use existing SQLModel/PostgreSQL-compatible patterns and temporary SQLite for tests. Do not introduce an unrelated database/service.

Keep existing analytics/business logic and unrelated features intact. Prior security and Milestone 9/10 contexts are plans, not proof they were implemented. Apply actual current safeguards without loading historical archives unnecessarily.
Domain model
Required public Incident fields:
Field	Meaning / rules
id	Automatically generated unique opaque manager identity; not the CSV incident_id
title	Required nonblank short title
description	Required nonblank detailed text; no identifying patient data
category	Exactly one HealthCore category below
status	open, in_progress, resolved, discarded
origin	customer, branch, internal
branch	Required for every origin; exact allowed slug below; no inferred inventory clinic id
created_at	Server generated UTC on ordinary create; historical midnight UTC for seed
updated_at	Server generated UTC on create/change; historical creation time for seed


Recommended form create contract: user supplies title/description/category/origin/branch; server sets status=open, id and timestamps. If an optional submitted status is supported, accept only open; do not let new browser reports bypass the lifecycle. Show id/timestamps/default status as automatic/read-only information rather than editable required inputs. This reconciles “all model fields” in the README with server-managed fields. Seed import is a privileged offline path and may create historical terminal statuses.

Recommended limits: title 1–120 characters after trim; description 1–10,000 characters after nonblank validation; reject oversize rather than truncate user input. These are engineering defaults, not source-specified maxima. Preserve historical description verbatim as required below. Strict request DTOs forbid unknown fields; never accept actor/id/timestamp overrides. SQLModel DB constraints should enforce allowed enums/nonempty fields where practical, not only browser dropdowns. UTC-aware serialized timestamps; account for SQLite timestamp roundtrips deliberately.

For traceability add minimal internal reported_by_user_id (authenticated staff id) and status-change audit metadata if compatible with current policy. Seed actor is a safe import/service designation. These internal fields do not add UI assignment functionality. Audit transition actor/from/to/time without copying description into logs. Do not claim a status implies recorded corrective notes when no such field exists.
Exact HealthCore vocabulary
Branches and labels
Database value	Display name
central	Central — Austin Main Clinic
austin_north	Austin — North
dallas_uptown	Dallas Uptown
houston_med_center	Houston Medical Center
san_antonio_west	San Antonio West
miami_brickell	Miami Brickell
miami_doral	Miami Doral
orlando_east	Orlando East
tampa_bay	Tampa Bay
atlanta_midtown	Atlanta Midtown
savannah	Savannah
london_city	London City
london_west	London West End
manchester_central	Manchester Central


Use every listed value, including units with zero historical rows. HealthCore is described as 12 clinics, but this contract lists 14 operational branch values; preserve the explicit list rather than shortening it. central is the generic/headquarters reporting unit and US-TX-01 mapping. It is required/available for internal/customer cases without a particular clinic. Branch is always required and never hidden for non-branch origins. Do not derive slugs from numeric inventory clinic ids or alter existing inventory data to match.
Categories
Value	Description
clinical_equipment	Clinical equipment failure, without patient data
it_system	EHR, portal, billing platform or integration technology failure
billing_error	Billing/claims coding error
compliance_breach	Potential HIPAA/UK GDPR procedural breach; no identifying data
patient_experience	Appointments, communication, waiting; no identifying data
staff_issue	Staff absence/conflict/required-training issue
facility_issue	Water/electricity/HVAC/cleaning
referral_issue	Inter-clinic referral process issue
other	Other incident


Origins: customer (patient/representative report without identifying data), branch (clinic staff report), internal (technology/compliance/corporate).
Lifecycle
Current	Allowed next
open	in_progress, discarded
in_progress	resolved, discarded
resolved	None
discarded	None


Reject skips, backwards moves, terminal changes and same-state requests with 400; same-state rejection is the selected explicit interpretation of valid transitions. PATCH only status, not title/origin/etc. Check-and-update atomically: use a conditional update or transaction/locking appropriate to DB so concurrent requests cannot advance from stale state or lose an update. Update timestamp/audit only on a committed valid transition. Preserve prior state on failure.
Privacy and authorization
Visible prominent notice before description: “Do not enter patient names, dates of birth, medical record numbers, contact details, or other identifying patient information.” Also warn alongside title and any other free-text input. Use readable high-contrast styling, not small grey text. English is mandatory base language throughout the manager.

The incident-specific briefing permits an opaque internal patient reference if needed, but the required model does not include a patient-id field. Do not import/expose/persist the analyzer's patient_id, add a patient selector or copy it into description. Stronger existing no-PHI policies still apply. Use server-side validation/safe existing privacy gates to reject identifying free text before persistence, without echoing or logging rejected content. Do not silently rewrite seeded description to satisfy a guard; a blocked historical row is reported safely and count mismatch investigated. A visible warning is necessary but not sufficient assurance.

All five management endpoints require the existing staff JWT/active-user checks. Baseline selected policy is existing any-authenticated-staff incident access, unless Cursor's checkout already has stricter role/clinic rules; preserve those consistently across list/detail/summary/create/patch. Branch in a request is reporting metadata, not proof of membership. Do not invent clinic assignments or allow the frontend alone to enforce auth. No anonymous management or patient-facing intake.
Shared validation: mandatory actual extraction
Create a real importable packages/shared/ Python package for the reusable analyzer validation/constants/record types and manager domain validation/maps as needed. The old analyzer and seed/API must use these shared functions rather than copied rules. Preserve legacy import compatibility with thin reexports in scripts/src/ if necessary. Do not point two files at separate duplicated implementations or claim Pydantic model validation alone reuses CSV rules.

Keep two validation layers deliberately:
1. Historical analyzer rules preserve first-match ordering and original valid-record set, including clinic-country checks, CSV categories, minimum description length, opaque patient-id format validation and closed-case satisfaction rules. Legacy-only fields are checked transiently and discarded before manager persistence.
2. Manager request rules validate its required fields/enums/lifecycle/privacy. Browser incidents do not require CSV patient ids, satisfaction scores, CSV clinic codes or uppercase categories. Reuse common helpers/domain constants where applicable, not the entire legacy CSV validator on a form payload.
Current legacy validator does not comprehensively validate date/status; transformation must strictly validate YYYY-MM-DD calendar dates and mapped statuses before insert without altering historic rule statistics. Current loader strips descriptions, while briefing requires copying description verbatim. Preserve the raw CSV description separately in the shared loading/import path (or a raw-field option) while keeping normalized legacy validation semantics unchanged. Do not join rows by position after dropping invalid rows; retain row_number/source identity alignment. Add parity tests for CLI/API analyzer behavior.

Ensure shared-package import works from repo root, direct python scripts/seed_incidents.py, API uv project, tests and Docker. Use existing packaging conventions or an explicit local package dependency, update build copies/requirements as necessary; avoid a web-only sys.path hack. API already exposes scripts/data import paths, which is not sufficient automatically for a new shared package.
Historical seed contract
Script: scripts/seed_incidents.py. Default source: existing scripts/incidents-healthcore.csv; allow an explicit CLI source path and documented target configuration through existing DATABASE_URL. Do not seed implicitly on app startup or browser upload. No credentials printed.

Pipeline: load CSV → same legacy validation → strict manager transformations/privacy checks → duplicate check → transactional insert. Invalid records never insert. Console prints aggregate counts plus row numbers and fixed reason codes, never source descriptions, patient ids, row dumps or credentials. Distinguish invalid, inserted, duplicate-skipped and failed; nonzero exit for unreadable file/schema, target failure or rolled-back import, not ordinary documented rejected rows.
Field/date/title transformations
CSV	Manager result
incident_id	Duplicate control only; not stored as Incident model field/public id
description	title = description[:120].strip(); reject if empty
description	description copied verbatim (preserve raw source whitespace)
date	Strict YYYY-MM-DD → midnight UTC created_at; updated_at equal on initial insert
No CSV origin	Always customer


Do not regenerate timestamps on rerun or update an existing seeded row's changed status. No satisfaction score/patient id/country/raw CSV row persisted on Incident.
Status/category maps
CSV status	Manager status
OPEN	open
CLOSED	resolved
DISCARDED	discarded


CSV category	Manager category
APPOINTMENT	patient_experience
BILLING	billing_error
CLINICAL_CARE	patient_experience
ACCESSIBILITY	patient_experience
ADMINISTRATIVE	other


Unknown status/category cannot map: reject/report. No silent other fallback for arbitrary invalid category.
Branch map
CSV clinic_id	Manager branch
US-TX-01	central
US-TX-02	austin_north
US-TX-03	houston_med_center
US-FL-01	miami_brickell
US-FL-02	orlando_east
US-FL-03	tampa_bay
US-GA-01	atlanta_midtown
US-GA-02	atlanta_midtown
US-GA-03	savannah
UK-LON-01	london_city
UK-LON-02	london_west
UK-MAN-01	manchester_central


Missing/unmapped clinic has mapping fallback central per briefing. However, legacy validation must still reject original invalid-clinic rows before mapping to retain the 94-record set. Do not use fallback to rescue a CSV row rejected by the analyzer. Unit-test mapper fallback separately from full seed validation. Other mapping failures reject safely. This resolves the briefing's general “cannot map” sentence against its explicit branch fallback.

Buckhead (US-GA-02) intentionally rolls into atlanta_midtown, not a new buckhead branch. Kensington (UK-LON-02) intentionally maps to london_west displayed London West End. Keep exact rollups.
Idempotency without storing CSV incident_id on Incident
Use a separate internal import ledger with unique source_namespace + fingerprint, referencing the generated manager id. Recommended fingerprint is deterministic SHA-256 of a namespaced canonical CSV incident_id, preserving duplicate control without storing its raw value on Incident. It is an operational incident id, not patient data. A separate fingerprint ledger is a handoff design choice, not a required public entity.

When source has no usable incident_id, fingerprint canonical derived title + created_at as the briefing specifies. Document field-level blank fallback and source namespace stability; do not key imports by filename because renaming the same CSV must not duplicate it. Never include patient_id in a key. Unique DB constraint plus transaction makes repeated/concurrent seeds safe, not merely a check-then-insert race. Insert Incident+ledger atomically; crash rollback cannot leave one without the other. Seed scope must not deduplicate legitimate new browser incidents just because titles match.
Exact seed acceptance dataset
Read-only verification during context preparation: local CSV has 100 rows; existing validator selects 94 valid, 6 invalid. Original valid statuses OPEN 28/CLOSED 52/DISCARDED 14 and original categories APPOINTMENT 30/BILLING 20/CLINICAL_CARE 14/ACCESSIBILITY 17/ADMINISTRATIVE 13. No import/database changes were run.

On an empty isolated manager DB after seed, total must be 94, every row origin customer, and:
Status	Count
open	28
in_progress	0
resolved	52
discarded	14


Category	Count
patient_experience	61
billing_error	20
other	13
Each other allowed category	0


Branch	Count
manchester_central	15
atlanta_midtown	12
savannah	10
austin_north	9
london_west	9
london_city	9
miami_brickell	8
tampa_bay	7
central	7
houston_med_center	4
orlando_east	4
dallas_uptown	0
san_antonio_west	0
miami_doral	0


Origin counts: customer 94, branch 0, internal 0. Each dimension sums to 94. Second seed inserts zero, skips 94 duplicates, still reports six invalid rows and leaves counts/timestamps/statuses unchanged. Validate in a clean DB, not an already populated developer DB; do not wipe user data for the demonstration.
API and errors
Use prefix /api/incidents, existing JWT dependency, explicit DTOs and durable repository/service. Declare /summary and other static routes before /{id} so summary isn't parsed as an id.
Method/path	Success and behavior
POST /api/incidents	201 plus Incident; validates title/description/category/origin/branch, default open, server id/timestamps/actor
GET /api/incidents	200 JSON list, optional exact status, origin, branch, category AND-filters
GET /api/incidents/{id}	200 Incident or 404 safe not-found
PATCH /api/incidents/{id}/status	Body only { "status": "in_progress" }; 200 updated Incident; 404 missing; 400 bad status/transition
GET /api/incidents/summary	200 aggregate object, no raw free-text/identifiers beyond safe dimension keys


Recommended list order: newest created_at then id for stable ties. Empty result []. The assignment expects a list; do not silently return a pagination envelope. Optional pagination only if all consumers/test/docs agree; not required. Reject invalid filter enums with 400, not an unexplained empty list. Summary is network-wide/all authorized incidents and unaffected by client list filters for this scope; label that clearly. Do not invent date/country filters unless deliberately added as a scoped enhancement.

Selected summary shape:
{"total":0,"by_status":{"open":0,"in_progress":0,"resolved":0,"discarded":0},"by_category":{},"by_origin":{"customer":0,"branch":0,"internal":0},"by_branch":{}}
Actual empty by_category/`by_branch` must include all nine/fourteen declared keys with zeros (abbreviated above for readability). Nonempty counts likewise include zero-valued allowed dimensions. Counts come from persisted Incident rows only, not the import ledger/latest analyzer summary. Calculate a consistent snapshot; no double counting from joins. Each dimension totals total.

Manager validation errors must be 400, including malformed JSON, required fields, enum/type errors and invalid transitions. Current FastAPI global validation returns 422; implement a scoped manager error translation/handler without changing unrelated endpoint or legacy analyzer semantics. Response example:
{"detail":"Please check the highlighted fields.","errors":[{"field":"title","message":"Enter an incident title."}]}
Use fixed allowlisted user copy; never echo offending values, exception stacks, SQL or PHI. Auth remains 401/403 as appropriate; missing resources 404; unexpected backend failure 500 fixed generic message. Ensure these status codes actually occur under tests, including noninteger/malformed ids where applicable to chosen opaque-id format. Do not treat every database exception as field validation.

Frontend must map safe known field codes/messages; current apiClient has shared error helpers and field errors, so add a feature adapter or narrow change preserving other forms. Never display arbitrary server detail, Error.message or stack text. Missing DB/timeout/offline errors get meaningful generic retry messaging. Server logs record metadata/category, not raw request description or DB bind values.
Legacy analyzer and MCP compatibility
Keep the analyzer CLI and existing /analyze + /results/export routes as explicitly labeled legacy analysis compatibility, not manager create/import endpoints. Analyzer upload must never insert or replace manager incidents; browser form is the only routine registration surface. Move/remove upload controls from the primary manager entry/menu; retain a secondary clearly labeled legacy analysis route if needed for existing tests/users. Preserve old analyzer response semantics/422 tests while the new manager uses 400. Updating UI text/tests for the intended primary experience is allowed; do not delete valid analyzer/backend tests just to hide a regression.

The existing agent/MCP incident lookup expects legacy HC-######, uppercase categories/statuses and clinic/country fields, while new manager has generated ids, lowercase statuses and rolled-up branches. Those are not interchangeable. A branch cannot always map back to its original clinic (two Atlanta clinics share one branch), and the CSV source id is not a public model field.

Selected scope boundary: preserve the legacy read-only tool contract/source for now and explicitly document its legacy-only meaning; do not falsely present an uploaded snapshot as current manager status. No silent adapter inventing clinic/country or writing new manager state through MCP. New manager does not depend on MCP/model integration. Record durable manager lookup migration as a follow-up requiring a versioned/compatible tool identity/schema decision. If Cursor's checkout already migrated MCP to durable manager reads, preserve and test that actual contract instead. No new agent tool or auth scope expansion is required by this assignment.
Frontend behavior
Extend protected staff /incidents as list + independent summary panels, add /incidents/new registration route (or equivalent existing protected route), and maintain menu links for manager/register. Optional detail route may use required GET detail; do not build a second staff application. Reuse shell, components, tokens, apiBaseUrl and English labels.

Form:
- Editable title, description, category, origin, branch; automatic status/id/timestamps displayed as appropriate read-only metadata.
- Branch dropdown always visible/required with all exact labels, including central. For origin branch, add visually prominent border/background plus explanatory text; color alone isn't the reminder.
- Prominent privacy notice immediately before description; free-text warnings accessible to assistive tech.
- Client nonblank/enums/length validation before request; field-associated errors and focus/summary for accessibility.
- Pending submit indicator/disabled submit to prevent double clicks; keep inputs on error; success clears form/errors and gives clear confirmation/link. Refresh list/summary only after committed success.
- A timeout may occur after server commit: do not auto-retry POST blindly. Preserve user input and instruct checking list; optional request idempotency is an enhancement, not a fabricated guarantee.
List:
- Shows meaningful title/category/status/origin/branch/date and status action per row; optional detail link for description.
- Filters by status/origin/branch required, category optional UI but required API support. Combine via AND; explicit clear/reset; exact values under display labels.
- Independent loading, empty DB, no filter matches and retryable failure states; never blank/broken page.
- Status control shows only legal next states, terminal rows clearly terminal. Optimistic transition restores previous state on failure and shows safe row error. Disable concurrent updates for same row; guard stale requests/aborts and out-of-order filter responses.
- On successful transition update row from authoritative response, refresh aggregate summary and reconcile active filter membership. An edited row may disappear when it no longer matches selected status.
Summary:
- Four grouped breakdowns from server: status/category/origin/branch, plus total; no legacy satisfaction/uppercase-CSV metrics substituted.
- Independent loading/error/retry; list/form remain usable if summary fails. Label all-incidents scope when list filters are active.
- Zero values meaningful; labels match HealthCore. Refresh after create/status success, not failed optimistic changes.
Use typed React props and DTOs, safe text rendering, English base language and existing HealthCore blue/white UI conventions. Cancel outstanding requests on unmount; caller abort doesn't become an alarming user error. Existing request timeout can support slow API behavior; don't let stale responses overwrite newer filters.
Implementation organization
Recommended additions/adaptations:
- packages/shared/<package>/ for canonical CSV validation/types/constants plus manager vocabulary, mapping and common pure rules.
- scripts/seed_incidents.py thin CLI using shared loader/validation/mapping and manager persistence.
- services/api/app/incidents/{models,schemas,service,repository}.py as needed, existing incident router extended or manager router under same prefix; existing SQLModel init registration.
- Scoped manager error conversion and transition validation, shared by API/seed where appropriate; internal ledger unique constraints and safe transition audit.
- uis/web manager components/client/types/pages and focused tests.
- Docker/local package setup updated only as needed to import shared validation reliably.
No general-purpose monorepo restructure, repository reset, database replacement or new deployment service. Keep mutable production credentials/config out of changes. Existing DB migrations/init patterns must support both a clean test database and an existing developer database without data loss.
Tests and evidence
Area	Required cases
Shared parity	Existing analyzer fixture still 100/94/6 with unchanged first-match counts; CLI and analyzer API import same shared validator
Mapping	Every status/category/clinic mapping; intentional rollups; raw description whitespace preserved; title slice/trim boundary; strict date midnight UTC; unknown status/category rejection; mapper central fallback versus legacy invalid-clinic rejection
Seed	Clean DB 94 exact all-dimension counts; customer-only; second run no duplicates; source id not public/stored on Incident; fallback fingerprint; crash rollback and concurrent uniqueness; safe invalid summary; no patient_id persisted/logged
Persistence	Manager data survives process/repository reinitialization, isolated tests; DB constraints and UTC serialization; actor/audit safe
API	Five endpoints, JWT denial, required/invalid/type/malformed JSON 400+fields, detail 404, strict PATCH body, filter intersections, static summary routing, empty/zero summaries and sanitized 500
Lifecycle	Every allowed edge and every forbidden/backward/terminal/same-state edge; atomic concurrent update; timestamp changes only on committed update
UI	Required field validation, all branch labels/highlight, privacy warning, success reset, slow/timeout/500/field errors, list loading/empty/no-match/retry, optimistic failure rollback, filtered-row removal and summary refresh/isolation
Safety/compatibility	Identifying free text rejected safely, no unsafe echo/log; legacy analyzer never mutates manager; auth/agent/MCP read-only regression stays valid within declared legacy scope


Use temporary SQLite/files/auth stores and synthetic operational incidents, not identifiable patient data. Test frozen clocks and deterministic values. Fix new regressions; report unrelated preexisting failures. Run narrow tests then relevant suites, e.g.:
uv --directory services/api run pytest tests/test_incidents_api.py
uv --directory services/api run pytest ../../tests/<new-manager-or-shared-tests>
uv --directory services/api run pytest
uv --directory mcps/healthcore-company-tools run pytest
npm test -w uis/web -- --watchAll=false
npm run typecheck
npm run build:web
Validate new script command/import setup actually works from repo root and documented environment. Seed twice against a disposable DB, fetch summary and compare exact expected counts. Check package imports/container build when shared code moves. A successful local import with temporary PYTHONPATH alone isn't evidence the shipped Docker image imports it.

Manual smoke: sign in → empty-state view on disposable clean DB → register each origin with required branch → exercise valid transitions/filter → simulate failure and confirm rollback → seed clean separate DB twice and show expected summary → reload/restart and verify persistence. Verify privacy notice and safe errors visually.

Source-required submission screenshots: (1) form showing a visible validation error, (2) incident list with loaded safe data, (3) summary with metrics. Capture actual rendered UI, no mock screenshots, token/PHI or private profiles. Record commands/test counts and remaining unavailable checks. Do not claim screenshots or tests ran until they did.
Acceptance and delivery
- [ ] Persistent Incident has exact mandatory fields/enums, generated identity/timestamps and constraints.
- [ ] All 14 branches/labels and nine categories exact; English privacy warning prominent and server protection applied.
- [ ] Shared validation truly lives in packages/shared and both legacy/script/API paths reuse appropriate canonical rules without requiring CSV-only patient fields on new incidents.
- [ ] Seed applies all specified mappings, imports 94 valid rows, safely excludes/reports six invalids and is transactional/idempotent.
- [ ] Exact transformed status/category/branch/origin summaries match source in a fresh DB; rerun unchanged.
- [ ] Five management endpoints authenticated, correct status/error/empty behavior, static route ordering and lifecycle concurrency verified.
- [ ] Staff registration/list/filter/status/summary UI satisfies loading/empty/error/retry/rollback/success requirements.
- [ ] Primary manager entry is browser form/list; legacy CSV analysis cannot mutate persistent incidents.
- [ ] Legacy MCP/agent contract preserved or an actually existing migration verified; no invented reverse clinic mapping/current-status claim.
- [ ] Focused tests, regressions, typecheck/build/import verification completed and screenshots captured; limitations explicit.
- [ ] Documentation explains startup, schema/init, seed commands, endpoints, shared package and compatibility boundary; no unrequested Git/deployment action.
Build order: verify checkout/instructions → shared-validation extraction with parity tests → persistent model/ledger/init + pure mappings → idempotent seed and count proof → manager API/error/transition tests → staff UI → failure/concurrency/privacy/compatibility tests → runtime smoke/screenshots and handoff documentation. Keep this contract separate from implementation status.

If raw source differs from required counts, do not patch totals or drop valid data to match. Report fixture/rule/mapping difference. If current privacy policy rejects historical source content, keep data out and report the conflict without leaking it. If auth/DB/shared packaging is unavailable, complete independent tests/docs and identify the specific blocker. Do not fill missing requirements with guessed clinic ids, fake audit records, duplicate validation, in-memory persistence or unsupported claims.