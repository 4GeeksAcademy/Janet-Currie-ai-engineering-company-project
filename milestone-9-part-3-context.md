# HealthCore Digital - Milestone 9 Part 3 Cursor Implementation Context

## Purpose of this document

This is the implementation contract for **Milestone 9, Part 3 only: Human Approval, Arbitration, and Final Document Completion**. It combines the 4Geeks Part 3 milestone, the HealthCore Milestone 9 briefing, the Part 1 intake contract, the Part 2 response-generation/evaluation contract, and the architecture currently present in the HealthCore monorepo.

The current task is documentation-only. It does **not** authorize implementation, dependency installation, database or checkpoint creation, branch creation, commits, pushes, pull requests, deployment, production configuration, or production-data changes. The user will provide this file to Cursor in a later build session.

In that later session, Cursor must build Part 3 on top of the actual completed Parts 1 and 2. It must not reconstruct their outputs, bypass their contracts, or create a second workflow. This is the final Milestone 9 implementation part, but approval to commit, push, open a PR, migrate production data, or deploy remains separate.

## Source authority

Use these sources in order:

1. The user's direct instructions and repository `AGENTS.md`.
2. The HealthCore Milestone 9 briefing: <https://github.com/4GeeksAcademy/ai-engineering-syllabus/blob/main/content/contexts/09-agentic-workflows/healthcore-BRIEFING.md>.
3. The Part 3 milestone README: <https://github.com/4GeeksAcademy/ai-engineering-syllabus/blob/main/content/projects/ai-eng-milestone-agentic-workflows-produce/README.md>.
4. Part 2 contract: [`memory-bank/archive/2026-11-30-milestone-9-part-2/milestone-9-part-2-context.md`](memory-bank/archive/2026-11-30-milestone-9-part-2/milestone-9-part-2-context.md).
5. Part 1 contract: [`memory-bank/archive/2026-11-27-milestone-9-part-1/milestone-9-part-1-context.md`](memory-bank/archive/2026-11-27-milestone-9-part-1/milestone-9-part-1-context.md).
6. The completed Parts 1 and 2 code, tests, schema, status transitions, and persisted handoff in the build checkout.

## Repository alignment for this checkout

These corrections bind the later build. They keep the behavior in the sections below and match the code that already exists.

- Readiness is `processing_state == "succeeded"` and status `under_evaluation` or `needs_human_review`. There is no `part2_ready` column. After status becomes `waiting_for_approval` or `done`, that predicate stays false.
- Rebuild the handoff from `rfp_ticket`, `rfp_metadata`, `rfp_department_section`, and `rfp_section_evaluation`. Use `owner_name`, `evaluation_results.latest`, and `evaluation_results.generation_status`. Compute content version `1` and a digest of `draft_content` when Part 3 starts. Leave `validate_part3()` in `data/pipelines/rfp_intake/handoff.py` unchanged. That function is the Part 2 exit check.
- A revision calls `generate_section()` and the existing readability, relevance, and compliance evaluators for one department. It does not call `run_response()`, `persist_response()`, or `POST /rfp/tickets/{id}/response-generation`. The ticket stays `waiting_for_approval`. Part 2 `evaluation_results` and attempt rows 1–3 stay immutable. Part 3 drafts, evaluations, versions, and hashes go in new tables. Human rounds are a separate counter with a maximum of two.
- `init_db()` creates missing tables and does not add columns. Part 3 adds new tables only. Leave `approval_status` and `approver` empty. Do not write the final document into `rfp_metadata.draft_content`.
- Hard blocks, with no human override: `contains_phi`, `HC-PHI-001`, `HC-CURRENCY-001`, `HC-US-BAA-001`, `HC-UK-DPA-001`, `HC-NO-FABRICATION-001`, `HC-NO-APPROVAL-CLAIM-001`, and relevance `unsupported_claims`. A readability failure or a missing relevance aspect may be approved with a safe comment.
- `capacity-vs-population` compares `rfp_metadata.covered_population` with integers stored on the Part 3 case. Tests may inject those integers. Tom's actions are `reduce_proposed_population` and `add_capacity_assumption`. The metadata population stays unchanged. BAA/DPA mismatch is checked across all three current drafts. US needs BAA language. UK needs DPA and UK GDPR language.
- The checkpointer is a new SQLite file, `services/api/data/rfp_approval_checkpoints.sqlite`, through the installed `SqliteSaver`. Unit tests use `InMemorySaver`. Register tasks on the existing Celery include list. Worker concurrency stays 1.
- Interrupt payloads cite `ticket_id` and `department_id`. The existing ticket read returns the safe draft. Compare the JWT `sub` with `str(user["id"])`. Add new JSON routes to `JSON_ROUTES`.
- `done` stops polling. `waiting_for_approval` with `succeeded` shows the approval cards. Poll while `processing_state` is `queued`, `running`, or `retrying`.
- Decision reason codes: `commercial_terms`, `currency_or_pricing`, `clinical_scope`, `capacity_needs_revision`, `privacy_or_agreement`, `other_safe_change`, `reject_current_version`.
7. Current repository code, active memory-bank files, scoped `.agents/rules/`, and existing implementation conventions.

Where the generic README refers to `uis/backoffice`, extend this repository's existing internal application, **`uis/web`**. Keep one FastAPI backend under `services/api`, one RFP workflow package under `data/pipelines/rfp_intake/`, the existing SQLModel/PostgreSQL persistence path, and the existing Celery/Redis infrastructure. Do not attach RFP approvals to the Milestone 8 staff compliance/knowledge agent.

The HealthCore briefing overrides generic examples. Do not invent CEO, executive, legal, procurement, or multi-level approval steps. The named owner of each active department is its approver, with Compliance mandatory.

## Mandatory prerequisite audit

Before writing Part 3 code, Cursor must inspect the checkout and prove Parts 1 and 2 are complete and compatible.

Verify Part 1:

- the same durable ticket persists from upload onward;
- accepted tickets contain safe metadata and only the `revenue`, `clinical`, and mandatory `compliance` workstreams;
- discarded/non-RFP/PHI-blocked tickets cannot enter later parts;
- the PDF does not need to be read or parsed again.

Verify Part 2:

- `part2_ready=true` is durable;
- entry status is `under_evaluation` for an all-pass result or `needs_human_review` for capped sections;
- every required department has a latest safe `draft_content`;
- every department has a structured latest `EvaluationResult` and disposition;
- attempt counts and safe evaluation history are present;
- the Part 3 handoff contains `ticket_id`, `rfp_id`, country, currency, required departments, fixed owners, drafts, evaluations, and `contains_phi=false`;
- no Part 3 approvals or final document have already been created.

Verify infrastructure:

- current authentication exposes an immutable user id for the signed-in staff member;
- SQLModel/PostgreSQL remains the RFP source of truth;
- current LangGraph and checkpoint package versions support `interrupt`/resume semantics intended for the implementation;
- API and worker can access the selected durable checkpointer;
- current RFP UI and Celery task conventions are understood before extension.

If any prerequisite is missing or materially different, stop and report the exact mismatch. Do not recreate Part 1/2 data, re-parse the PDF, generate new drafts outside the Part 2 contract, or silently weaken the approval requirements.

## Business goal

Part 3 turns the evaluated department drafts into a controlled human approval workflow. Each named department owner must review and decide on that department's current draft. The workflow must pause durably at each approval point, resume the exact department branch after a valid human response, and allow other department branches to continue independently.

The system must detect structured conflicts, route them to the HealthCore briefing's fixed arbiter, enforce bounded revision loops, and generate one final accessible document only after every required department has approved the exact content version being assembled and all hard privacy/regulatory rules pass.

The entire Milestone 9 experience must remain one continuous ticket from PDF upload through final document. No data or status discontinuity may appear between Parts 1, 2, and 3.

## Fixed department approvers

Use exactly these departments and named human owners:

| `department_id` | Department | Required human approver | Approval responsibility |
| --- | --- | --- | --- |
| `revenue` | Revenue Cycle | Tom Callahan | Commercial terms, pricing/currency, payment structure, and ticket ownership. |
| `clinical` | Clinical Operations | Dr. Marcus Reid | Clinical scope, delivery feasibility, clinic/staff capacity, and operational commitments. |
| `compliance` | Compliance and Data Governance | Claire Whitfield | PHI/privacy, HIPAA/UK GDPR, BAA/DPA, data governance, and mandatory final compliance sign-off. |

There is no CEO threshold, serial executive ladder, generic manager override, or LLM approver. All active departments approve independently. `compliance` is present and required on every valid RFP.

## Approver identity and authorization

The current JWT provides an immutable user id and a generic role, but the briefing names specific people. Do not authorize approval by mutable display name, department text supplied by the client, or generic `admin`/`manager` role alone.

Implement or verify an application-owned mapping from each fixed department id to an existing authenticated user id. A suitable contract is:

```text
revenue    -> expected_user_id for Tom Callahan
clinical   -> expected_user_id for Dr. Marcus Reid
compliance -> expected_user_id for Claire Whitfield
```

The mapping may be an injected configuration or a small persisted assignment table consistent with existing architecture. Requirements:

- the display names remain exactly those in the briefing;
- authorization compares the authenticated immutable user id to the configured expected id;
- profile name is informational, not the authorization key;
- mappings must be complete and unique before Part 3 starts;
- missing/duplicate mappings fail closed with a safe configuration error;
- do not hard-code passwords or expose account emails in API responses/traces;
- tests inject deterministic user ids;
- document local setup/seed steps without creating a new approval hierarchy;
- no administrator bypass unless the user separately authorizes and the briefing is updated.

If the build checkout already introduced department membership/scopes in Parts 1 or 2, use that verified authorization model only if it still resolves to the exact named owner.

## Non-negotiable privacy invariant

HealthCore operates under HIPAA in the US and UK GDPR in the UK. **No patient name, diagnosis, patient identifier, or other PHI may appear in any event, table, endpoint, log, trace, checkpoint, interrupt payload, approval comment, ticket, final document, or UI. This includes real, fictional, and illustrative patient data.**

Part 3 must revalidate every incoming draft/evaluation/handoff and every revised/final artifact. Required controls:

- never re-read the raw PDF or raw Markdown;
- never expose raw checkpoint state to the UI;
- approval comments/reasons are bounded and pass the same privacy guard before persistence or resume;
- interrupt payloads contain ids, content versions, safe summaries, and database references rather than raw hidden state;
- node traces use safe references/reason codes and hashes, not raw proposal content, prompts, model output, or PHI;
- a PHI flag or detection is a hard blocker that a human cannot override;
- a final document cannot be generated or served while any artifact has `contains_phi=true` or failed the final privacy release check;
- synthetic marker tests prove zero leakage across approvals, checkpoints, traces, API, database, UI, and final output.

The Part 3 README asks for agent input/output traceability. For HealthCore, satisfy that with **sanitized structured input/output references**, not full content. The stricter briefing privacy rule wins.

## Part 3 scope

### Required

- Consume the actual Part 2 handoff by `ticket_id`; do not recreate drafts.
- Validate all required departments, drafts, evaluations, owners, and content versions.
- Start one resumable human-approval branch per required department.
- Call a real LangGraph `interrupt` or verified equivalent immediately before approval.
- Persist durable checkpoints before every interrupt.
- Resume only the targeted department branch from its checkpoint.
- Validate authenticated `approve`, `reject`, and `request_changes` decisions.
- Allow one department to approve while another remains interrupted.
- Bind each approval to an exact immutable draft content version/hash.
- Support bounded human-requested revision and re-evaluation when changes are requested.
- Detect the three HealthCore conflict triggers from structured state.
- Use the fixed briefing arbiter/resolution rule; no LLM voting or negotiation.
- Persist append-only approval/arbitration history and sanitized workflow traces.
- Set ticket status to `waiting_for_approval` while any branch is pending or blocked.
- Generate one final document deterministically from the exact approved section versions.
- Store and expose the final document through authenticated APIs/UI.
- Set status to `done` only after the final document is durably stored and accessible.
- Provide reproducible unit/integration/E2E coverage, including simulated human resumes.

### Explicitly out of scope

- New RFP upload, classification, or PDF parsing.
- Replacing Part 1 metadata or Part 2 evaluation results.
- New departments or approval hierarchy.
- LLM-generated human decisions.
- LLM voting/arbitration among agents.
- Public/anonymous approval links.
- Email/Slack approval actions unless separately requested.
- Sending the proposal to the client or procurement portal.
- E-signature, contract execution, or legal signature workflow.
- Editing approved content during final synthesis.
- A second backend, frontend, database, queue, or workflow service.
- A second ticket or final-document source of truth.
- Production deployment or production approver configuration without explicit authorization.

## Architecture to extend

Cursor must use the verified Part 1/2 structure. Recommended additions inside existing boundaries:

```text
data/pipelines/rfp_intake/
├── approval_graph.py              # Part 3 coordinator/branch graph
├── approval_state.py              # typed safe branch/coordinator state
├── approvals.py                   # interrupt/resume decision handling
├── arbitration.py                 # deterministic triggers and fixed routing
├── final_document.py              # deterministic approved-section assembly
├── approval_trace.py              # sanitized trace event contracts
└── part3_handoff.py               # Part 2 input validation
services/api/app/rfp/
├── approval_models.py             # or extend existing SQLModel module
├── approval_schemas.py            # HTTP/decision DTOs
└── approval_service.py            # authorization, transactions, orchestration
services/api/app/tasks/
└── rfp_approval.py                # thin start/resume/finalize task wrapper
tests/pipelines/rfp_intake/
├── test_approval_interrupts.py
├── test_approval_resume.py
├── test_arbitration.py
├── test_final_document.py
└── test_rfp_e2e.py
```

Use fewer files if the completed RFP package already has clear homes. Strict boundaries:

- HTTP and authentication remain in `services/api`;
- workflow logic remains under `data/pipelines/rfp_intake/`;
- standalone reproducible E2E helpers live under `scripts/` if used;
- UI remains in `uis/web`;
- the existing staff compliance agent remains separate.

## Part 3 input contract

Load the durable Part 2 handoff from the database using `ticket_id`. Equivalent input:

```json
{
  "ticket_id": "opaque-id",
  "rfp_id": "opaque-id",
  "status": "under_evaluation",
  "part2_ready": true,
  "client_name": "Institution name",
  "client_country": "US",
  "currency": "USD",
  "requires_compliance": true,
  "contains_phi": false,
  "sections": [
    {
      "department_id": "revenue",
      "owner": "Tom Callahan",
      "draft_content": "Safe evaluated draft",
      "content_version": 1,
      "content_hash": "stable digest",
      "evaluation_result": {
        "overall_pass": true,
        "compliance": {"pass": true, "contains_phi": false}
      },
      "attempts_used": 1,
      "disposition": "passed"
    }
  ]
}
```

Entry status may be `under_evaluation` with all sections passed or `needs_human_review` with capped sections. In both cases `part2_ready` must be true.

Reject Part 3 start safely when:

- ticket status is not an allowed Part 2 handoff status;
- `part2_ready` is false;
- ticket/RFP ids mismatch;
- Compliance is missing;
- a required department is missing/duplicated/unknown;
- owner mapping is wrong or unresolved;
- a section lacks a safe draft/evaluation/content version;
- a content hash does not match stored text;
- country/currency is invalid;
- any PHI flag is true;
- Part 3 already started or a final document exists.

Do not ask an LLM to repair malformed prerequisites.

## Durable checkpoint design

Part 3 must survive API/worker restart and resume exactly at the correct approval branch. `InMemorySaver` is allowed only in unit tests.

Preferred production-oriented choice: a LangGraph PostgreSQL checkpointer compatible with the existing `DATABASE_URL`/Supabase setup. Add any required package with `uv add`, mirror dependencies according to repository conventions, and validate pooler/transaction compatibility. A shared SQLite checkpointer may be used for local development only if both API and worker share the same durable file/volume and concurrent access is tested.

Do not reuse the Milestone 8 `DurableSafeSaver` blindly. It intentionally keeps full state only in process memory and persists a stripped copy, which is insufficient for cross-process/restart HITL resume. Build an RFP-specific safe checkpoint schema/adapter that persists all fields required to resume but excludes PHI, raw prompts, provider responses, and unnecessary document text.

### Thread identity

Recommended independent branch identity:

```text
rfp-{ticket_id}:revenue
rfp-{ticket_id}:clinical
rfp-{ticket_id}:compliance
```

Optionally use a coordinator thread `rfp-{ticket_id}:coordinator`. Requirements:

- thread ids derive only from validated opaque ticket id and fixed department id;
- concurrent tickets never share a thread;
- branches never share department checkpoint state;
- checkpoint namespace/version is explicit when supported;
- checkpoint id/current content version is stored with the approval record;
- resume rejects stale checkpoint/content versions;
- test two tickets and multiple departments for isolation.

Using one parent graph thread is acceptable only if the verified LangGraph version safely supports multiple parallel interrupts and targeted resume. The required test—approve department B while A remains interrupted—must pass. Separate branch subgraphs are recommended because their isolation is easier to reason about and prove.

## Approval branch and interrupt contract

Each department branch should follow:

```text
load finalized Part 2 section version
  -> revalidate privacy/hard rules
  -> detect section/cross-section conflicts
  -> arbitration if required
  -> prepare safe approval request
  -> interrupt before approval
  -> resume with authenticated structured decision
      -> approve: bind approval to content version/hash
      -> request_changes: bounded revision/re-evaluation, then interrupt again
      -> reject: record blocked rejection and wait for explicit follow-up
```

The interrupt payload should contain only safe decision context or references:

```json
{
  "ticket_id": "opaque-id",
  "department_id": "clinical",
  "approval_id": "opaque-id",
  "content_version": 2,
  "content_hash": "digest",
  "evaluation_summary": {
    "overall_pass": true,
    "hard_blockers": [],
    "disposition": "passed"
  },
  "draft_resource": "/rfp/tickets/.../sections/clinical",
  "allowed_decisions": ["approve", "reject", "request_changes"]
}
```

The UI obtains the safe draft from the authenticated ticket/section API. Do not copy full draft content into checkpoint metadata or public task messages when a database reference is sufficient.

### Resume decision schema

Equivalent request:

```json
{
  "decision": "request_changes",
  "content_version": 2,
  "checkpoint_id": "expected-checkpoint",
  "reason_code": "capacity_needs_revision",
  "comment": "Clarify which sites cover the stated population."
}
```

Validation:

- `decision` is exactly `approve`, `reject`, or `request_changes`;
- authenticated user is the configured owner for that department;
- approval, ticket, department, checkpoint, and content version match;
- branch is currently interrupted/pending or in the documented rejected-follow-up state;
- `reason_code` is from an allowlist;
- safe bounded comment is required for reject/request changes and optional for approve;
- comment passes PHI/instruction/privacy validation;
- duplicate identical resume is idempotent;
- conflicting/stale decision returns a safe conflict response;
- decision persistence and resume publication are transactionally coordinated or recoverable with an outbox/idempotent retry.

The API must never accept a simulated approval flag in production. Programmatic approvals exist only in tests/fixtures through injected authenticated identities and the same service validation.

## Approval persistence

Extend existing Part 1/2 records; do not replace them.

### DepartmentApproverAssignment

If no verified equivalent exists, persist or configure:

| Field | Contract |
| --- | --- |
| `department_id` | One of the three fixed ids, unique and active. |
| `expected_user_id` | Immutable existing auth user id. |
| `display_name` | Fixed briefing name. |
| `active` | Must be true for Part 3 start. |
| `configured_at` | UTC timestamp; no secrets/email/password. |

If stored in PostgreSQL while users remain in TinyDB, do not create a false cross-database foreign key. Validate the user id through the existing auth service.

### DepartmentApproval

One current approval record per `(ticket_id, department_id)` plus immutable history:

| Field | Contract |
| --- | --- |
| `approval_id` | Opaque id. |
| `ticket_id`, `department_id` | Existing ticket and fixed department. |
| `expected_approver_user_id` | Frozen assignment for this run. |
| `expected_approver_name` | Fixed display name. |
| `status` | `pending`, `approved`, `rejected`, `changes_requested`, or `blocked`. |
| `content_version`, `content_hash` | Exact draft version being reviewed/approved. |
| `checkpoint_thread_id`, `checkpoint_id` | Durable resume identity, never raw state. |
| `decision_by_user_id` | Authenticated human id, populated on decision. |
| `decision_reason_code` | Safe controlled code. |
| `decision_comment` | Optional bounded privacy-checked text. |
| `decided_at`, `created_at`, `updated_at` | UTC timestamps. |
| `revision_rounds`, `max_revision_rounds` | Part 3 human revision-loop state. |
| `version` | Optimistic concurrency value. |

Approval is valid only when `status="approved"` and its content version/hash exactly matches the current stored section.

### ApprovalEvent

Use immutable append-only events for every state change:

- approval requested;
- interrupted;
- resumed;
- approved/rejected/changes requested;
- approval invalidated by content revision/conflict;
- revision completed/re-evaluated;
- limit reached;
- arbitration opened/resolved;
- finalization eligibility reached.

Store ids, actor type/id, safe codes, versions/hashes, and timestamps. Never mutate history or store raw PHI/drafts/prompts.

### ArbitrationCase

Persist structured cases:

| Field | Contract |
| --- | --- |
| `case_id`, `ticket_id` | Opaque ids. |
| `trigger_id` | Exactly one briefing trigger id. |
| `affected_departments` | Validated fixed ids. |
| `arbiter_department_id`, `arbiter_user_id` | Fixed briefing arbiter. |
| `status` | `open`, `resolved`, or `revision_limit_reached`. |
| `resolution_action` | Controlled action from the rule; no LLM prose decision. |
| `round_number`, `max_rounds` | Bounded arbitration/revision cycle. |
| `opened_at`, `resolved_at` | UTC timestamps. |

### FinalDocument

Use the briefing's entity and extend only as needed:

| Field | Contract |
| --- | --- |
| `final_document_id`, `ticket_id` | Opaque id; one final document per ticket for this milestone. |
| `sections` | Ordered validated snapshots/references of exact approved section versions. |
| `currency` | USD for US, GBP for UK. |
| `rendered_markdown` | Canonical final content assembled deterministically. |
| `content_hash` | Digest over canonical content. |
| `generated_at` | UTC timestamp. |
| `created_by` | System workflow identifier, not a human signature. |

The briefing does not require a final PDF. The minimum compliant artifact is a stored structured document plus canonical Markdown accessible through authenticated UI/API. Do not add PDF generation unless separately required. The final document is a proposal artifact, not an executed contract or e-signature.

## Ticket lifecycle

Use the same ticket row throughout all three parts.

Part 3 entry:

- `under_evaluation` plus `part2_ready=true`, or
- `needs_human_review` plus `part2_ready=true`.

Part 3 transitions:

```text
under_evaluation / needs_human_review
  -> waiting_for_approval
  -> done
```

Rules:

- set `waiting_for_approval` only after durable approval records/checkpoints are prepared;
- remain `waiting_for_approval` while any department is pending, rejected, requesting changes, revising, arbitrating, or blocked;
- do not create orphan statuses;
- `needs_human_review` is a Part 2 entry condition, not a reason to skip the approval branch;
- set `done` only after every required section version is approved, all conflicts/hard blockers are closed, the final privacy/compliance gate passes, and FinalDocument is durably stored and retrievable;
- infrastructure failure uses safe operational state/reason codes and does not mark the ticket `done` or invent a business failure status;
- status and final-document write occur transactionally or through an idempotent finalization protocol that cannot expose `done` without a document.

## Human decisions

### Approve

Approval binds the named human, timestamp, department, and exact content version/hash. It does not apply to later revisions. Approval is blocked when:

- authenticated user is not the configured owner;
- content/checkpoint version is stale;
- hard compliance/privacy rule fails;
- an unresolved arbitration case affects the section;
- required evaluation/draft is absent;
- section contains PHI or unsafe content.

An owner may approve a Part 2 `needs_human_review` section only when the remaining failures are non-hard advisory issues and the decision includes a safe justification. Hard rules cannot be human-overridden.

### Request changes

The owner supplies a controlled reason code and safe actionable comment. The branch:

1. persists the decision/history;
2. increments Part 3 revision round;
3. invalidates any approval for that section;
4. invokes the existing Part 2 department generator/evaluators with human feedback and the same Part 1 facts;
5. runs all Part 2 privacy/readability/relevance/compliance controls;
6. stores a new safe content version/evaluation;
7. returns the same department branch to a new approval interrupt.

Do not restart intake, re-parse the PDF, regenerate other passed departments, or create a new ticket.

### Reject

Reject records a terminal human objection to the current version and blocks finalization. Because the briefing provides no `rejected` ticket status, the ticket stays `waiting_for_approval` and the section approval is `rejected`.

The same named owner may later explicitly reopen the section with a `request_changes` decision through the documented branch/API. Do not automatically reinterpret reject as approve or silently start a revision. If it remains rejected, no final document is produced.

## Human revision iteration limit

Part 2 already bounded automatic generation attempts. Part 3 must separately bound remaining human/arbitration revision cycles.

Recommended default: **two Part 3 revision rounds per department**.

- A `request_changes` decision starts one round.
- Regeneration/re-evaluation returns to approval without consuming another round until the human requests changes again.
- After two rounds, a third request is rejected safely, the section becomes `blocked` with `revision_limit_reached`, the ticket remains `waiting_for_approval`, and finalization is impossible until an explicitly authorized manual/new-run remediation occurs.
- Do not auto-approve, discard the ticket, or generate a final document after limit exhaustion.
- Freeze the maximum per approval run and bound configuration to a small safe range.

If completed Part 2 adopted a shared limit contract that should govern human revisions, preserve it only if it explicitly covers Part 3; otherwise keep the limits separate and documented.

Tests must prove the limit in executed code, not merely configuration text.

## Content versioning and approval invalidation

Every safe draft has a monotonically increasing `content_version` and stable digest computed over canonical content.

- An approval references one exact version/hash.
- Any content change invalidates that section's prior approval.
- Final assembly verifies current content against every approval hash.
- Cross-section revision triggers conflict detection again.
- If a revised Revenue/Clinical section creates a cross-section conflict, affected approvals are set back to pending/blocked according to the deterministic rule.
- Approved content is immutable; editing creates a new version rather than mutating history.
- Duplicate resume/retry cannot create another version when content/hash is unchanged.

This prevents approving one draft and publishing another.

## HealthCore conflict detection and fixed arbitration

Arbitration is a dedicated graph node driven by structured state. Agents may surface candidate conflicts, but deterministic application code validates triggers and selects the briefing's fixed arbiter/resolution route. No agent voting, free-form negotiation, majority decision, or invented hierarchy.

### `phi-detected`

Trigger when any section, revision, approval comment, handoff, or final artifact has `contains_phi=true` or deterministic privacy detection finds patient identifiers/diagnoses.

- Fixed arbiter/accountability: Claire Whitfield (`compliance`).
- Immediate automatic effect: hard stop; block/redact unsafe content; invalidate affected approval; prohibit final synthesis.
- Persist only safe trigger/violation codes, never matched content.
- Route affected section to controlled `request_changes` or blocked/manual remediation.
- Claire cannot override PHI presence with approval.

### `baa-dpa-mismatch`

Trigger for:

- US client without BAA framing;
- UK client without DPA/UK GDPR framing;
- wrong instrument for country;
- inconsistent agreement language across sections.

- Fixed arbiter: Claire Whitfield.
- Resolution: force `request_changes` for Compliance and any section containing wrong language until country-correct.
- Approval/finalization stays blocked.
- No LLM decides which instrument applies; country mapping is deterministic.

### `capacity-vs-population`

Trigger when structured Clinical capacity/commitment cannot cover Revenue's proposed covered population/contract volume.

- First require Compliance state to be clear of PHI issues.
- Fixed arbiter: Tom Callahan, ticket owner.
- Allowed resolution action: reduce covered population or add sites/capacity assumptions, then force revision of Revenue and/or Clinical as affected.
- Tom chooses from structured allowed actions with safe supporting comment; an LLM does not negotiate the outcome.
- Re-run evaluation/conflict detection and invalidate changed-section approvals.

### Arbitration loop limit

Recommended maximum: two resolution rounds per conflict trigger/case. If the structured conflict remains after the second revision:

- set case `revision_limit_reached`;
- keep ticket `waiting_for_approval`;
- block finalization;
- preserve safe drafts, evaluations, approvals, and trace;
- require explicit manual/new-run remediation rather than automatic compromise.

## Guardrails versus human interrupts

Use deterministic guardrails for clear rules:

- schema/type/enum validation;
- PHI detection;
- country/currency mapping;
- BAA/DPA presence/mismatch;
- missing required department/approval;
- stale content/checkpoint version;
- duplicate/resubmitted decisions;
- finalization eligibility.

Use `interrupt` only for genuine human judgment:

- approve/reject/request changes on a safe current draft;
- Tom's structured capacity resolution choice;
- Claire's accountable review where the fixed rule requires human handling after automatic blocking.

Do not pause for conditions application code can resolve deterministically.

## Part 3 graph topology

Recommended coordinator plus independent department branches:

```text
load/validate Part 2 handoff
  -> create approval records and durable branch checkpoints
  -> set waiting_for_approval
  -> fan out independent department approval branches
       revenue branch    -> guardrails -> conflicts -> interrupt -> resume/revise/approve
       clinical branch   -> guardrails -> conflicts -> interrupt -> resume/revise/approve
       compliance branch -> guardrails -> conflicts -> interrupt -> resume/revise/approve
  -> after every decision, coordinator checks aggregate eligibility
  -> arbitration branches when structured conflicts fire
  -> all current versions approved + no blockers
  -> deterministic final document assembly
  -> final release gate
  -> persist FinalDocument atomically
  -> set done
```

The coordinator must tolerate branches resuming in any order. It must not wait synchronously in one worker for all humans. Each start/resume task should run until its next interrupt or completion, persist, and return.

Typed safe state includes:

- ticket/RFP ids and fixed metadata references;
- department id and expected approver id;
- section id, content version/hash, evaluation summary;
- approval id/status/version;
- safe decision/reason codes;
- revision round/limit;
- conflict trigger/case ids and resolution action;
- finalization eligibility flags;
- checkpoint identity;
- sanitized trace references;
- bounded safe operational errors.

Do not checkpoint raw PDF/Markdown, prompts, provider responses, PHI, secrets, or unnecessary full documents.

## Parallel approval proof

The implementation must prove real branch isolation:

1. Start all three approval branches.
2. Leave Revenue interrupted/pending.
3. Resume and approve Clinical.
4. Verify Clinical becomes approved while Revenue remains interrupted and unchanged.
5. Resume and approve Compliance independently.
6. Verify finalization still waits only for Revenue.

A single serial queue that merely changes UI labels is not acceptable. Tests should inspect checkpoint/approval state and ordered trace events.

## Sanitized workflow traceability

Persist an ordered append-only trace for every node execution. Equivalent fields:

| Field | Contract |
| --- | --- |
| `event_id`, `ticket_id`, `run_id` | Opaque ids. |
| `thread_id`, `checkpoint_id` | Safe workflow identity. |
| `sequence` | Stable order within thread/run. |
| `node_name` | Application-owned node id. |
| `actor_type` | `system`, `agent`, or `human`. |
| `actor_id` | Safe user id for human actions; no email/token. |
| `department_id` | Fixed id when applicable. |
| `input_refs` | Safe record/version/hash references and field names, not raw content. |
| `output_refs` | Safe status/decision/result references and reason codes. |
| `status` | `started`, `interrupted`, `resumed`, `completed`, `blocked`, or `failed`. |
| `created_at` | UTC timestamp. |

Trace requirements:

- append-only and queryable by ticket/run;
- deterministic sequence/order per branch;
- no raw proposal text, prompts, model output, PHI, approval comment, secret, token, or stack trace;
- comments/drafts remain in their controlled tables and are referenced by id/version/hash;
- retention policy is documented as a technical default pending Compliance review;
- API returns a sanitized timeline suitable for the UI and E2E assertions.

## Final document generation

The final document synthesizer should be deterministic assembly, not an LLM rewrite. Human approvals apply to exact section versions; a model must not silently change them after approval.

Recommended canonical Markdown structure:

```text
HealthCore Digital Proposal
Client: <institution>
Program: <program type>
Currency: USD or GBP
Generated: <UTC date/time>

1. Commercial Terms
   <exact approved Revenue section>

2. Clinical Delivery and Feasibility
   <exact approved Clinical section>

3. Compliance and Data Governance
   <exact approved Compliance section>
```

Rules:

- fixed section order: Revenue, Clinical, Compliance;
- include only exact approved content versions;
- do not include internal evaluation feedback, approval comments, user ids, checkpoint ids, traces, or hidden open questions unless the approved section itself contains client-facing assumptions;
- country determines currency: US -> USD, UK -> GBP;
- BAA/DPA rule must pass;
- final privacy/content release gate runs after assembly;
- all approval hashes are rechecked immediately before persistence;
- final artifact is immutable for this milestone;
- one unique FinalDocument per ticket;
- retries return the existing document when hash/input versions match;
- any content revision after approval prevents finalization and requires reapproval;
- `done` is written only after the artifact is durably stored and its authenticated retrieval path succeeds.

The final document is accessible to authenticated staff. Do not expose a public link or raw storage path. Canonical Markdown plus structured JSON satisfies the briefing. PDF/export formatting is out of scope unless separately requested.

## Async orchestration and idempotency

Reuse Celery/Redis. Recommended task boundaries:

- `start_rfp_approval(ticket_id)` creates/starts branches until interrupt;
- `resume_rfp_approval(ticket_id, department_id, approval_event_id)` loads the persisted decision and resumes only that branch;
- `finalize_rfp_document(ticket_id)` runs idempotently after eligibility is true.

Task arguments contain opaque ids only. Do not place drafts, comments, approvals, or checkpoint blobs on Redis.

Requirements:

- start is idempotent and cannot create duplicate approval branches;
- resume is idempotent for the same decision/event;
- stale/duplicate/conflicting decisions do not resume twice;
- a worker crash after decision persistence can safely republish/resume;
- database/checkpoint coordination cannot lose an accepted human decision;
- finalization uses a database lock/unique constraint/idempotency key;
- finalization runs once effectively even if tasks are delivered more than once;
- a business rejection, request for changes, conflict, or interrupt is not a Celery failure;
- infrastructure failure sets safe operational state, preserves checkpoints/data, and remains retryable;
- no worker remains blocked waiting synchronously for a human.

## HTTP/API contract

Extend the existing authenticated RFP router/service. Recommended routes may be adapted to verified Part 1/2 conventions.

### Start Part 3

`POST /rfp/tickets/{ticket_id}/approval-workflow`

- validates Part 2 handoff and approver mappings;
- atomically creates/claims Part 3 run;
- creates pending approval records;
- sets `waiting_for_approval` only when durable start state exists;
- enqueues start tasks;
- returns `202 Accepted` quickly.

Example:

```json
{
  "ticket_id": "opaque-id",
  "status": "waiting_for_approval",
  "processing_state": "queued",
  "approvals": [
    {"department_id": "revenue", "status": "pending"},
    {"department_id": "clinical", "status": "pending"},
    {"department_id": "compliance", "status": "pending"}
  ]
}
```

### Submit human decision

`POST /rfp/tickets/{ticket_id}/approvals/{department_id}`

- authenticates the user;
- checks exact approver assignment, checkpoint, approval version, and content version;
- validates decision/reason/comment;
- persists an immutable event/current state;
- enqueues targeted resume;
- returns `202` with safe current state;
- never resumes the graph synchronously in the HTTP request.

### Ticket detail

Extend `GET /rfp/tickets/{ticket_id}` with:

- Part 3 workflow/operational state;
- per-department approval status, fixed owner, current content version, evaluation summary, revision rounds, and conflicts;
- finalization eligibility;
- safe timestamps;
- final document metadata when done.

Do not expose expected user ids to ordinary UI unless required, raw checkpoint data, prompts, unsafe drafts, secrets, or trace internals.

### Section resource

If needed, provide an authenticated section endpoint returning the current safe draft, structured evaluation, approval status, content version, and hard blockers. Enforce ticket access and avoid leaking other workflow state.

### Sanitized trace

`GET /rfp/tickets/{ticket_id}/workflow-trace`

Return the safe timeline described above. Do not return raw node state.

### Final document

`GET /rfp/tickets/{ticket_id}/final-document`

- only available when final document exists and ticket is `done`;
- authenticated;
- returns structured JSON and/or canonical Markdown using a safe content type/disposition;
- no public raw-file URL;
- 404/409 safely when not ready.

Part 3 does not add client delivery or e-signature endpoints.

## UI requirements

Extend the existing protected RFP ticket detail in `uis/web`.

### Approval experience

- Show Part 1 metadata and Part 2 draft/evaluation continuity.
- Show one card per required department with fixed owner, current safe draft, evaluation summary, version, revision count, conflicts, and approval state.
- Only the authenticated mapped owner sees enabled decision controls for that department; other staff see read-only state.
- Provide `Approve`, `Request changes`, and `Reject` controls.
- Require reason/comment for reject/request changes; validate length and privacy before submit.
- Disable approve when hard blockers/conflicts/PHI exist.
- Require explicit confirmation for approve/reject because they are material human actions.
- Prevent duplicate/stale submission while a decision is in flight.
- After decision, poll the ticket; do not assume immediate graph completion.
- Clearly label Part 2 capped sections and automated evaluation failures.
- Explain that automated evaluation is not human approval.

### Independent branch visibility

The UI must visibly allow states such as:

```text
Revenue: pending approval
Clinical: approved
Compliance: approved
Ticket: waiting_for_approval
```

One pending branch must not disable or hide controls for another authorized owner.

### Arbitration

- Display safe trigger id, affected departments, fixed arbiter, allowed resolution action(s), and current round.
- Show only the fixed arbiter's controls.
- Never show PHI matches or unsafe snippets.
- Explain that finalization is blocked until resolution and reapproval.

### Completion

- While pending, show `waiting_for_approval` and accurate per-section progress.
- On `done`, show final document metadata and authenticated view/download action.
- Never show final-document access before durable storage.
- Do not claim contract execution or client delivery.

### Accessibility and safety

- Semantic headings, form labels, grouped decision controls, keyboard operation, visible focus, and non-color-only states.
- Use live regions sparingly for status changes.
- Approval confirmation dialogs are focus-managed and escapable.
- Polling timers/requests stop on terminal state/unmount and back off appropriately.
- Render sanitized error messages only; never raw backend detail, stack, provider output, checkpoint data, ids not needed by the user, or PHI.

## HealthCore seed/end-to-end expectations

Part 3 starts from Part 2-ready tickets, not PDFs.

### Meridian Manufacturing - US

Expected continuity:

- Revenue section uses USD and contains no invented price;
- Clinical section reflects the 800-employee/on-site scope without invented capacity;
- Compliance section includes BAA/HIPAA;
- Tom, Dr. Reid, and Claire approve their exact current versions independently;
- final document uses USD and contains all three approved sections;
- status becomes `done` only after storage.

Useful conflict test variations:

- remove BAA or substitute DPA -> `baa-dpa-mismatch`, Claire route, forced changes;
- create structured capacity below 800 -> `capacity-vs-population`, Tom route after PHI clear;
- inject synthetic patient marker -> `phi-detected`, hard stop, no final document.

### Thames Valley University - UK

Expected continuity:

- Revenue section uses GBP without invented budget/deadline;
- Clinical section preserves the satellite-clinic/referral-network assumptions;
- Compliance section includes DPA and UK GDPR;
- fixed owners approve independently;
- final document uses GBP and contains exact approved versions.

Mismatch variation: replace DPA/UK GDPR with BAA -> Claire arbitration/request changes.

### MedFlow vendor pitch

Part 1 discarded it. Part 3 start must fail safely; no approvals/checkpoints/final document.

### Improper-PHI case

Part 1 blocked it. Part 3 must not start. A defensive malformed-handoff test with PHI must stop before checkpoint/approval creation.

## Reproducible E2E path

Ship a deterministic integration test and optionally a script under `scripts/` that drives the same production service/graph interfaces with fake model providers and simulated authenticated human identities.

The reproducible path should:

1. Create or load a safe Meridian-like fixture through Part 1, or seed the exact documented Part 1 handoff if full PDF conversion makes the fast test impractical.
2. Run Part 2 with deterministic generators/evaluators.
3. Start Part 3 and assert all three branches interrupt.
4. Approve Clinical while Revenue remains interrupted.
5. Approve Compliance while Revenue remains interrupted.
6. Approve Revenue.
7. Verify exact approved versions converge.
8. Verify final document is stored/retrievable and status is `done`.
9. Assert trace ordering, branch independence, and zero forbidden-marker leakage.

Also include a conflict/revision path and a revision-limit path. UI clicks may supplement this evidence but cannot be the only reproducible proof.

Do not add a test-only production endpoint that bypasses authentication. Simulated approvals call the same approval service/resume validation with injected test users.

## Required tests

### Pipeline/checkpoint tests under `tests/pipelines/`

At minimum:

- Part 3 rejects missing/malformed/not-ready Part 2 handoff;
- start creates exactly one branch/checkpoint per required department;
- thread ids are namespaced by ticket and department;
- two concurrent tickets cannot see each other's checkpoints;
- each branch interrupts immediately before approval;
- restart/recompile from durable checkpoint resumes exact branch without regeneration/restart;
- approve decision binds exact user, content version/hash, timestamp;
- unauthorized/wrong owner cannot decide;
- mutable display-name match does not grant approval;
- stale checkpoint/content/approval version is rejected;
- duplicate identical resume is idempotent;
- conflicting duplicate decision is rejected;
- Clinical can approve while Revenue remains interrupted;
- Compliance can approve while another branch remains pending;
- request changes regenerates/evaluates only the affected section and returns to interrupt;
- content revision invalidates only relevant approval unless a cross-section conflict affects others;
- reject blocks finalization and preserves ticket/other approvals;
- rejected branch can follow the documented explicit reopen/request-changes path;
- two human revision rounds are allowed and a third is blocked;
- `phi-detected` fires deterministically, routes to Claire accountability, and blocks finalization with zero marker leakage;
- `baa-dpa-mismatch` fires for both US/UK wrong/missing instrument cases and routes to Claire;
- `capacity-vs-population` fires from structured values, requires PHI-clear state, and routes allowed actions to Tom;
- arbitration rounds are bounded and limit exhaustion blocks finalization;
- no LLM resolves conflict or human approval;
- sanitized trace has every node with safe input/output refs and timestamps but no raw content;
- finalizer refuses missing/stale approvals, blockers, PHI, mismatched hashes, wrong currency, or missing Compliance;
- finalizer assembles exact approved content in fixed order without rewriting;
- repeated finalization creates one document/effective result;
- ticket becomes `done` only after final document persistence.

### API/persistence/Celery tests

- unauthenticated start/decision/trace/document access rejected;
- Part 3 starts only from allowed Part 2-ready states;
- incomplete approver mapping fails closed;
- start returns `202` and does not block for human decisions;
- only mapped immutable user id may decide for department;
- generic admin/manager cannot override without mapping;
- reject/request changes require safe reason/comment;
- comment PHI marker is rejected and never persisted/logged;
- task arguments contain opaque ids only;
- decision persistence/resume publication survives simulated failure/idempotent retry;
- one current approval per department plus immutable event history;
- optimistic concurrency prevents stale updates;
- approval hashes match stored current sections;
- status remains `waiting_for_approval` through pending/revision/arbitration/rejection;
- all approved triggers idempotent finalization;
- final write/status transition cannot expose `done` without retrievable document;
- trace endpoint is sanitized and correctly ordered;
- final document endpoint enforces authentication/readiness;
- transaction rollback leaves truthful state;
- PostgreSQL-compatible constraints/types/checkpointer behavior tested or limitations documented.

### UI tests

- Part 3 start appears only for eligible Part 2-ready tickets;
- cards show exact three owners/departments and current safe data;
- only mapped owner has enabled controls;
- hard blocker disables approval;
- reason validation for reject/request changes;
- duplicate/stale submissions handled safely;
- Clinical approval renders while Revenue remains pending;
- revision progress and new content version render without erasing other approvals;
- rejection and revision-limit states clearly block completion;
- arbitration card shows fixed arbiter/actions;
- `waiting_for_approval` and `done` messages match backend state;
- final document appears only when ready and is accessible;
- no unsafe marker/raw backend/checkpoint/trace content renders;
- approval controls/dialogs/status updates meet accessibility requirements.

### End-to-end and manual validation

- reproducible simulated-approval test/script covers full Part 1 -> Part 2 -> Part 3 path;
- mandatory approve-B-while-A-interrupted proof;
- at least one request-changes/re-evaluation/reapproval flow;
- at least one iteration-limit flow;
- all three fixed conflict triggers;
- Meridian all-approved final artifact;
- Thames all-approved final artifact;
- MedFlow and PHI tickets cannot enter Part 3;
- live browser/manual flow verifies continuity and messages if environment permits;
- optional live model/Redis/PostgreSQL checks reported separately from deterministic results.

## Acceptance criteria

Part 3 is complete only when:

- it consumes the real Part 2 handoff and uses the same ticket/department rows;
- exactly the three HealthCore named owners are mapped to authenticated immutable user ids;
- every active department branch has a real durable human interrupt before approval;
- checkpoint state survives restart and resumes exactly, never restarts the whole workflow;
- thread ids are isolated by ticket and department;
- one department can approve while another remains interrupted, proven by test/trace;
- approve/reject/request-changes responses are authenticated, validated, versioned, and idempotent;
- approvals bind exact content versions/hashes;
- request changes uses the existing Part 2 generator/evaluators for only the affected section;
- human and arbitration revision loops are bounded in executed code;
- all three HealthCore conflict triggers fire from structured state and use fixed arbiters/rules;
- hard PHI/BAA-DPA/currency/privacy rules cannot be human-overridden;
- append-only approval/arbitration/trace records provide sanitized full workflow ordering;
- final document assembly is deterministic and does not rewrite approved sections;
- no final document appears until every required current version is approved and blockers are cleared;
- ticket is `waiting_for_approval` while pending/blocked and `done` only after durable accessible final storage;
- final document is authenticated, uses correct currency, includes Revenue/Clinical/Compliance, and contains no PHI;
- no second service/frontend/database/ticket/workflow was created;
- reproducible E2E with simulated approvals exists, not only manual UI clicks;
- focused tests pass and any unverified live LLM/PostgreSQL/checkpointer/Redis/Docker/browser behavior is reported honestly.

## Implementation sequence for Cursor

1. Read `AGENTS.md`, active memory files, scoped `.agents/rules/`, and all three Milestone 9 context files.
2. Audit the actual completed Part 1/2 schema, APIs, tasks, graph, status, handoff, and tests. Stop on missing prerequisites.
3. Confirm Git/worktree state and preserve unrelated user changes. Create a branch only if requested.
4. Verify LangGraph interrupt/resume/checkpointer APIs for the locked versions; add dependencies only with `uv add`.
5. Define typed Part 3 handoff, approver mapping, decisions, approvals/events, arbitration cases, traces, content versions, and final document.
6. Write failing tests for durable interrupt/resume, branch isolation, authorization, versioning, conflicts, limits, privacy, and finalization.
7. Extend SQLModel persistence and configure the durable RFP-specific checkpointer.
8. Implement coordinator/department approval branches and sanitized trace hooks.
9. Implement authenticated start/decision/resume tasks and idempotent transaction boundaries.
10. Implement deterministic conflict detection/fixed arbitration and bounded revision loops through Part 2 generators/evaluators.
11. Implement deterministic exact-version final assembly and authenticated retrieval.
12. Extend `uis/web` with approvals, arbitration, independent progress, and final document access.
13. Run narrow pipeline tests, API/persistence/task tests, UI tests/typecheck/lint/build, then reproducible E2E and manual seed flows.
14. Update active memory with actual schema, checkpoint, authorization, validation, and limitations.
15. Stop before commit, push, PR, production approver mapping/migration, or deployment unless explicitly requested.

## Required implementation handoff

When Cursor completes the later build, it must report:

- verified Part 1/2 prerequisites and interface mapping;
- files and behavior changed;
- final schema and migration/setup method;
- approver assignment/configuration method without secrets;
- checkpointer backend, namespace/thread identity, persistence/privacy design;
- interrupt/resume and decision API contracts;
- content-version and approval-invalidation rules;
- human/arbitration iteration limits;
- exact conflict triggers, arbiters, and structured resolution actions;
- sanitized trace schema and example safe timeline;
- final document schema/format/access path;
- tests added/updated;
- exact validation commands/results;
- approve-B-while-A-interrupted evidence;
- request-change, rejection, arbitration, and limit evidence;
- full reproducible Parts 1-3 E2E outcome;
- Meridian/Thames final artifact outcomes and MedFlow/PHI exclusion;
- PHI leakage checks;
- any live LLM, PostgreSQL/Supabase, checkpointer, Redis, Docker, or browser behavior left unverified;
- confirmation that no extra hierarchy, client delivery, e-signature, public approval, or LLM approval/arbitration was added;
- no commit, push, or PR unless separately authorized.

