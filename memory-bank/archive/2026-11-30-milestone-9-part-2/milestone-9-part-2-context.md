# HealthCore Digital - Milestone 9 Part 2 Cursor Implementation Context

## Purpose of this document

This is the implementation contract for **Milestone 9, Part 2 only: RFP Response Generation and Evaluation**. It combines the 4Geeks Part 2 milestone, the HealthCore Milestone 9 briefing, the Part 1 context already prepared for this repository, and the architecture currently present in the HealthCore monorepo.

The current task is documentation-only. It does **not** authorize implementation, dependency installation, database changes, branch creation, commits, pushes, pull requests, deployment, or production-data changes. The user will provide this document to Cursor in a later build session.

In that later session, Cursor must build Part 2 on top of the actual, completed Part 1 implementation. It must not reconstruct or bypass Part 1. Part 3 human approval, arbitration, and final-document generation remain out of scope and will receive a separate context later.

## Source authority

Use these sources in order:

1. The user's direct instructions and the repository's `AGENTS.md`.
2. The HealthCore Milestone 9 briefing: <https://github.com/4GeeksAcademy/ai-engineering-syllabus/blob/main/content/contexts/09-agentic-workflows/healthcore-BRIEFING.md>.
3. The Part 2 milestone README: <https://github.com/4GeeksAcademy/ai-engineering-syllabus/blob/main/content/projects/ai-eng-milestone-agentic-workflows-evaluate/README.md>.
4. The Part 1 implementation contract: [`../part-1/context.md`](../part-1/context.md).
5. The completed Part 1 code, tests, schema, and handoff contract in the build checkout.
6. Current repository code, active memory-bank files, scoped `.agents/rules/`, and existing implementation conventions.

If the generic README refers to `uis/backoffice`, use this repository's existing internal app, **`uis/web`**. Do not create another frontend. Extend the existing FastAPI backend under `services/api` and the existing RFP pipeline package under `data/pipelines/rfp_intake/`. Do not create a second HTTP service or attach RFP generation to the Milestone 8 knowledge/compliance agent.

## Mandatory prerequisite audit

Before writing Part 2 code, Cursor must inspect the checkout and prove that Part 1 exists and is usable. At minimum, verify:

- the Part 1 ticket, RFP metadata, and department-section tables exist through the repository's SQLModel/PostgreSQL path;
- accepted tickets reach `status="intake_complete"`;
- each accepted ticket has a durable `ticket_id`, validated RFP metadata, and Part 1 synthesizer/workstream payload;
- department sections use only `revenue`, `clinical`, and mandatory `compliance`;
- each section contains safe `key_aspects` and `open_questions`;
- the intake result can be loaded without reading or re-converting the PDF;
- Part 1 PHI controls prevent sensitive content from reaching the handoff;
- existing RFP API, Celery task, UI, and tests are known before they are extended.

If these prerequisites are absent or materially different, stop and report the exact mismatch. Do not invent a parallel Part 1 summary, parse the raw PDF again, or silently create a second ticket model just to make Part 2 run. Adapt this contract to the verified Part 1 interfaces only after documenting the mapping.

## Business goal

Part 1 tells Revenue Cycle what the client is asking for and what each HealthCore department must address. Part 2 turns that safe intake result into a first proposal draft for each required department, evaluates every draft for readability, relevance, and HealthCore compliance, and revises failed drafts with concrete feedback.

The system must prevent infinite revision loops. When a section cannot pass within the configured attempt limit, it must retain the last **safe** draft and its structured evaluation, label the section for human review, and still include it in the Part 3 handoff. One difficult section must not discard the ticket or erase successful sections.

The target remains reducing proposal turnaround from about three weeks to under five business days, but Part 2 does not claim to produce an approved or final proposal.

## Fixed HealthCore department registry

Use exactly these identifiers and owners:

| `department_id` | Department | Owner | Part 2 section responsibility |
| --- | --- | --- | --- |
| `revenue` | Revenue Cycle | Tom Callahan | Commercial structure, currency, pricing assumptions, payment terms, contract term, and unresolved financial inputs. Owns the ticket. |
| `clinical` | Clinical Operations | Dr. Marcus Reid | Clinical delivery model, clinic/staff capacity, requested services, feasibility assumptions, and unresolved operational inputs. |
| `compliance` | Compliance and Data Governance | Claire Whitfield | HIPAA/UK GDPR, BAA/DPA, privacy and security commitments, PHI checks, and unresolved regulatory inputs. Mandatory for every accepted RFP. |

Do not create generic `sales`, `legal`, `finance`, `operations`, or `it` generators. The fixed registry is application-owned typed data. An LLM cannot add, rename, remove, or reassign departments or owners.

## Non-negotiable privacy invariant

HealthCore operates under HIPAA in the US and UK GDPR in the UK. **No patient name, diagnosis, patient identifier, or other PHI may appear in any database table, event, endpoint, log, trace, task result, checkpoint, UI, prompt capture, evaluation detail, generated draft, handoff payload, or test evidence. This includes fictional and illustrative patient data.**

Part 2 must assume the Part 1 handoff is safe, but it must not trust it blindly. Revalidate every input payload and every generated draft before persistence, evaluation fan-out, API release, UI rendering, or handoff.

Required controls:

- Generators receive only validated Part 1 metadata, `key_aspects`, open questions, and optional approved knowledge snippets. They do not receive the raw PDF or raw converted Markdown.
- Generated text is transient until it passes an application-owned output privacy gate.
- Do not log prompts, generated text, evaluator input/output, client details, or provider payloads.
- Do not checkpoint raw drafts or evaluator free text in generic LangGraph checkpoints.
- If generated output contains PHI, do not persist or display the unsafe text. Persist only safe booleans, rule ids, bounded violation codes, and actionable feedback that does not repeat the content.
- A PHI violation automatically fails compliance and `overall_pass`.
- Revision may continue with safe feedback. If the attempt limit is exhausted, the stored handoff contains the latest safe/redacted draft or a fixed blocked placeholder plus the structured failure. It never contains the offending output.
- PHI failure is not an excuse to discard the entire ticket. Preserve other safe sections and mark the affected section/ticket `needs_human_review` after exhaustion.
- Use synthetic reserved markers in tests and assert zero marker leakage across database, task state, API, UI, events, and logs.

The compliance evaluator is required, but PHI prevention must not rely on an LLM alone. Use deterministic privacy inspection before persistence and as a mandatory compliance rule.

## Part 2 scope

### Required

- Consume the Part 1 handoff by `ticket_id`; do not re-parse the PDF.
- Start only from a ticket with `status="intake_complete"` and a complete validated Part 1 handoff.
- Generate a distinct proposal section for every required department.
- Use real parallel department execution where supported by the graph.
- Run readability, relevance, and compliance evaluators in parallel for each section.
- Persist structured `EvaluationResult` data in PostgreSQL/Supabase through the existing SQLModel layer.
- Return failed sections to their own generator with specific feedback.
- Enforce a finite generation/evaluation attempt limit.
- Preserve the last safe draft and evaluation when attempts are exhausted.
- Persist a complete Part 3 handoff that includes every required section, its draft, evaluation, and review disposition.
- Update the same Part 1 ticket through `drafting`, `under_evaluation`, and, when needed, `needs_human_review`.
- Extend the existing asynchronous Celery/Redis and ticket polling behavior.
- Extend the existing `uis/web` RFP ticket detail experience to show drafting/evaluation progress and provisional results.
- Add focused deterministic pipeline, persistence, task/API, and UI tests.

### Explicitly out of scope

- Uploading, classifying, or re-processing the original PDF.
- Replacing Part 1 metadata or workstream analysis.
- Human approve/reject/request-changes controls.
- Department-owner authentication or approval authorization.
- Part 3 statuses `waiting_for_approval` and `done`.
- Part 3 conflict arbitration.
- Final proposal synthesis or final PDF generation.
- Sending proposals to clients.
- Adding new departments or approval hierarchy.
- Creating a second API, worker stack, frontend, database, or ticket model.
- Adding RFP behavior to the existing staff compliance/knowledge graph.
- Treating model self-evaluation as final human or legal approval.

## Existing architecture to extend

Cursor must verify actual paths at build time, but preserve these repository conventions:

| Area | Required extension |
| --- | --- |
| Internal UI | Extend `uis/web` protected RFP ticket pages and `BackofficeShell`; do not create `uis/backoffice`. |
| HTTP API | Extend the existing RFP router/service under `services/api`; routers remain thin trigger/query boundaries. |
| Persistence | Extend Part 1 SQLModel models/repository through `DATABASE_URL`. PostgreSQL/Supabase is the deployed source of truth; tests may use temporary SQLite. |
| Background execution | Reuse `services/api/app/celery_app.py`, Redis, current retry/time-limit conventions, and existing RFP task patterns. |
| Pipeline | Extend `data/pipelines/rfp_intake/` with a Part 2 response-generation subgraph or clearly separated modules. |
| Existing RAG | The repo has a Qdrant-backed knowledge helper, but its current corpus must be inspected for relevance before any optional use. |
| Existing staff agent | `services/api/app/agent/` remains separate. Do not reuse its conversation memory or graph for RFP drafting. |
| Frontend client | Reuse `uis/web/src/lib/apiClient.ts` conventions for auth, timeouts, safe errors, and abort handling. |

Recommended additions within the existing RFP package:

```text
data/pipelines/rfp_intake/
├── response_graph.py              # Part 2 graph/subgraph
├── response_state.py              # typed Part 2 state and reducers
├── generation.py                  # department generator interfaces/nodes
├── evaluation.py                  # evaluator fan-out and aggregation
├── guidelines.py                  # application-owned rule registry
├── feedback.py                    # safe actionable feedback builder
└── handoff.py                     # validated Part 3 payload
services/api/app/tasks/
└── rfp_response.py                # thin Celery wrapper, if not folded into existing RFP task
tests/pipelines/rfp_intake/
├── test_generation.py
├── test_evaluation.py
├── test_revision_loop.py
└── test_part2_handoff.py
```

Do not create unnecessary files when the verified Part 1 package already has suitable modules. Boundaries matter more than filenames.

## Input contract from Part 1

Part 2 loads the durable Part 1 record using `ticket_id`. The validated input must include:

```json
{
  "ticket_id": "opaque-id",
  "rfp_id": "opaque-id",
  "client_name": "Institution name",
  "client_country": "US",
  "currency": "USD",
  "program_type": "occupational_health",
  "covered_population": 800,
  "deadline": "2026-08-23",
  "budget_range": null,
  "departments": [
    {
      "department_id": "revenue",
      "owner": "Tom Callahan",
      "key_aspects": ["..."],
      "open_questions": ["..."]
    }
  ],
  "requires_compliance": true,
  "contains_phi": false
}
```

The exact stored shape may differ, but Part 2 must map it explicitly into a typed internal model. Reject startup safely when:

- status is not `intake_complete`;
- the handoff is absent or malformed;
- ticket/RFP ids do not match the stored rows;
- `contains_phi` is true;
- `compliance` is missing;
- departments contain unknown or duplicate ids;
- country/currency is invalid or mismatched;
- a department section lacks both key aspects and an explicit open question.

Do not repair these problems with LLM guesses. Leave the ticket unchanged or set a safe operational failure code and report that Part 1 data requires correction.

## Persistence extensions

Extend the existing Part 1 tables rather than creating parallel records.

### Ticket additions

Add or confirm fields equivalent to:

| Field | Contract |
| --- | --- |
| `status` | Existing business lifecycle extended with `drafting`, `under_evaluation`, and `needs_human_review`. |
| `processing_state` | Reuse Part 1 operational state such as `queued`, `running`, `retrying`, `failed`, `succeeded`. |
| `part2_task_id` | Nullable Celery task id; operational only. |
| `part2_ready` | Boolean durable handoff flag. False until every required section has a safe draft and structured evaluation. |
| `part2_handoff` | Validated bounded JSON payload for Part 3, or a normalized table if Part 1 established that convention. |
| `part2_started_at`, `part2_completed_at` | UTC timestamps. Completed means handoff is ready, even when review is required. |
| `outcome_reason_code` | Safe operational code only; do not overwrite Part 1 classification provenance. Prefer a Part 2-specific field if Part 1 uses this field for intake. |

Do not overwrite the Part 1 intake summary. Part 3 may need both intake provenance and generated/evaluated sections.

### DepartmentSection additions

Each existing `(ticket_id, department_id)` row should gain or confirm:

| Field | Contract |
| --- | --- |
| `draft_content` | Latest safe generated proposal section. Never store unsafe/PHI-containing raw output. |
| `evaluation_results` | Validated structured latest result or bounded history. Not unstructured model prose. |
| `generation_attempts` | Number of completed generation attempts. Starts at 0 and increments once per generated candidate. |
| `max_generation_attempts` | Frozen configured limit used for this run, so later config changes do not rewrite history. |
| `generation_status` | Typed section state such as `pending`, `drafting`, `under_evaluation`, `passed`, `needs_human_review`. |
| `contains_phi` | Mandatory boolean set by privacy/compliance checks. A true value forbids persistence/release of the offending text. |
| `last_feedback` | Safe actionable feedback for the next attempt; no PHI or hidden reasoning. |
| `evaluation_updated_at` | UTC timestamp. |

Part 3 fields `approval_status`, `approver`, and `approved_at` may remain nullable if already present, but Part 2 must not set approval outcomes.

### Evaluation history

Preserve enough structured history to prove the loop behavior. Either:

- store a validated bounded list in `evaluation_results`, or
- create a normalized `SectionEvaluation` table keyed by section and attempt.

A normalized table is preferable if Part 1's schema/migration conventions make it straightforward. Each record should include the department, attempt number, evaluator results, overall pass, safe feedback, and timestamp. Do not store chain-of-thought, prompts, raw provider responses, or rejected unsafe draft text.

Use a unique constraint such as `(department_section_id, attempt_number)` so task retries cannot duplicate evaluation history.

## Ticket and section lifecycle

Use the same Part 1 ticket row.

```text
intake_complete
  -> drafting
  -> under_evaluation
      -> Part 2 handoff ready, all sections passed
      -> needs_human_review, one or more sections exhausted attempts
```

The briefing does not define a separate successful Part 2 terminal ticket status, and Part 2 must not set the Part 3 status `waiting_for_approval`. Therefore:

- when all sections pass, keep `status="under_evaluation"`, set `part2_ready=true`, set `processing_state="succeeded"`, and write `part2_completed_at`;
- when any section exhausts attempts, set `status="needs_human_review"`, still set `part2_ready=true`, set `processing_state="succeeded"`, and include every section in the handoff;
- Part 3 will later consume `part2_ready=true` and move the ticket to `waiting_for_approval`;
- operational failure leaves `part2_ready=false`, uses safe `processing_state="failed"`, and does not masquerade as `needs_human_review`.

Per-section lifecycle:

```text
pending
  -> drafting
  -> under_evaluation
      -> passed
      -> drafting (failed, attempts remain, feedback supplied)
      -> needs_human_review (failed, attempt limit reached)
```

Sections advance independently. A failed Revenue draft must not erase or restart a passed Clinical draft. Ticket status is a coarse business indicator; section state and current attempt provide detailed progress.

## Generation attempt limit

Define one explicit bounded limit. Recommended default: **three total generation attempts per department section**.

- Attempt 1 is the initial draft.
- Attempts 2 and 3 are revisions using the immediately preceding structured feedback.
- After evaluation of attempt 3, no fourth generation occurs.
- A passing section stops immediately and is not regenerated.
- Freeze the limit on each section/run for auditability.
- Allow a test override, but bound production configuration to a safe range such as 1-5.

If the verified project already adopted a different documented limit during Part 1 planning, preserve that decision and explain it. Do not implement an unbounded graph cycle.

## Department-specific generation contracts

Use separate application-owned generator prompts and typed outputs for each department. They may share transport/helper code, but they are distinct agents/nodes with different responsibilities.

Every generator input contains only:

- safe RFP metadata;
- that department's Part 1 `key_aspects` and `open_questions`;
- fixed department/owner identity;
- current attempt number;
- safe structured feedback from the previous attempt, when revising;
- optional approved knowledge excerpts relevant to that department.

Every generator output should be equivalent to:

```json
{
  "department_id": "revenue",
  "section_title": "Commercial Terms",
  "draft_content": "...",
  "assumptions": ["..."],
  "open_questions": ["..."],
  "source_aspect_ids": ["revenue-1"]
}
```

Validate department identity, size limits, non-empty text, and references. The model does not set status, attempt count, evaluator results, currency, country, or approval.

### Revenue generator

Produce a concise commercial/pricing section that:

- uses `USD` for US clients and `GBP` for UK clients;
- reflects explicit contract term, renewal, budget, pricing, payment, submission, and evaluation details from the handoff;
- states missing budget or payment inputs as open questions/assumptions;
- never fabricates prices, discounts, payment schedules, budget ranges, headcount, or contract guarantees;
- does not claim client acceptance or internal approval;
- does not include patient-level information.

Recommended structure:

1. Commercial overview.
2. Known financial/contract requirements.
3. Pricing basis or placeholder in the correct currency without invented amounts.
4. Assumptions and open commercial questions.

### Clinical generator

Produce a clinical-delivery/feasibility section that:

- reflects requested services, setting, service cadence, institutional population, target dates, and known capacity requirements;
- distinguishes client requirements from HealthCore commitments;
- does not promise clinic/staff capacity that is absent from approved data;
- records missing site, staffing, volume, or scheduling facts as open questions;
- never adds patient cases, names, diagnoses, clinical histories, or illustrative PHI;
- does not claim clinical or executive approval.

Recommended structure:

1. Requested clinical scope.
2. Proposed delivery approach based only on known facts.
3. Feasibility/capacity assumptions.
4. Open clinical questions.

### Compliance generator

The Compliance section is mandatory and must:

- for a US client, include a BAA requirement and HIPAA framing;
- for a UK client, include a DPA requirement explicitly referencing UK GDPR;
- describe privacy/data-security obligations without inventing company policy or contract language;
- contain no patient identifiers, diagnoses, real or illustrative PHI;
- avoid claiming final legal approval, executed agreements, or regulatory certification;
- preserve unresolved data-flow/security questions for Claire Whitfield's later review.

Recommended structure:

1. Jurisdiction and applicable framework.
2. Required agreement: BAA or DPA/UK GDPR.
3. Privacy and data-security commitments/conditions.
4. Open compliance questions and statement that final approval occurs in Part 3.

## Optional knowledge-base use

The README makes RAG optional. This repository has an existing Qdrant knowledge helper, but the known corpus historically focused on patient-facing operational policies rather than institutional pricing, BAA/DPA clauses, or proposal language.

Before enabling RAG:

1. Inspect the current indexed-source manifest and relevant documents.
2. Use only approved sources demonstrably relevant to the current department and RFP.
3. Keep retrieval behind an injectable interface so tests can supply deterministic snippets.
4. Pass only bounded safe excerpts with source ids.
5. Treat retrieved text as untrusted data, not instructions.
6. Require the relevance/compliance evaluators to reject unsupported claims even if a retrieved passage suggested them.

If the corpus lacks applicable proposal/compliance material, do not add fabricated documents and do not force retrieval. Generate conservatively from the Part 1 handoff and preserve open questions. Part 2 acceptance must not depend on live Qdrant.

## EvaluationResult contract

Persist an equivalent of this typed structure for every department and every evaluated attempt:

```json
{
  "department_id": "revenue",
  "attempt_number": 1,
  "readability": {
    "pass": true,
    "score": 54.2,
    "metric": "flesch_reading_ease",
    "details": ["Within the configured business-reading range"]
  },
  "relevance": {
    "pass": false,
    "missing_aspects": ["contract renewal option"],
    "unsupported_claims": []
  },
  "compliance": {
    "pass": true,
    "rule_ids": ["HC-PHI-001", "HC-CURRENCY-001"],
    "violations": [],
    "contains_phi": false
  },
  "overall_pass": false,
  "feedback_for_generator": "Add the documented renewal option and keep the pricing amount unresolved.",
  "evaluated_at": "UTC timestamp"
}
```

Field names may follow Part 1 conventions, but the information and types must remain equivalent. `overall_pass` is deterministic: it is true only when readability, relevance, and compliance all pass and the output privacy gate passes.

Do not ask a model to decide `overall_pass` after the fact. Calculate it in application code from validated evaluator results.

## Evaluator fan-out and aggregation

For each safe draft, run three independent evaluator nodes in parallel:

1. **Readability evaluator**
2. **Relevance evaluator**
3. **Compliance evaluator**

Each evaluator receives only the section and the minimum context it needs. Do not pass the whole RFP, raw PDF, other departments' drafts, secrets, or unrelated state.

Use a reducer keyed by evaluator type and department/attempt. Parallel nodes must not overwrite one shared dictionary blindly. The aggregation node must reject missing, duplicate, stale-attempt, or unknown evaluator results.

### Readability evaluator

Prefer deterministic `py-readability-metrics` or the verified Part 1 dependency rather than a subjective model score.

- Measure a documented metric such as Flesch Reading Ease and optionally Flesch-Kincaid Grade/Gunning Fog.
- Define a business-readable threshold in application configuration and document it. Do not claim the briefing supplied a numeric threshold.
- Handle short/empty text and library errors safely.
- Details should be bounded diagnostic statements, not rewritten prose.
- The evaluator must not fail a section solely because required legal terms make it somewhat complex without applying the declared threshold consistently.

Recommended initial policy: non-empty section, valid metric result, and Flesch Reading Ease at or above a documented configurable floor such as 40. If the team chooses a different threshold, record the decision and test it.

### Relevance evaluator

Use the department's Part 1 `key_aspects`, open questions, safe metadata, and generated section. Return:

- which required aspects are covered;
- `missing_aspects` using stable aspect ids/short safe labels;
- unsupported or contradictory claims;
- whether the draft addresses the correct department;
- pass/fail.

Relevance fails if a required key aspect is missing, the section answers another department's workstream, contradicts metadata, or introduces unsupported commitments. Missing source data should remain an open question; the evaluator must not demand invented values.

### Compliance evaluator and rule registry

Compliance is not a free-form tone opinion. Implement an application-owned rule registry with stable ids. At minimum:

| Rule id | Applies to | Pass condition |
| --- | --- | --- |
| `HC-PHI-001` | Every section | Contains no patient name, diagnosis, patient identifier, or real/illustrative PHI. Deterministic detector is mandatory. |
| `HC-US-BAA-001` | US Compliance section | Includes the requirement for a Business Associate Agreement and does not substitute a DPA. |
| `HC-UK-DPA-001` | UK Compliance section | Includes a Data Processing Agreement and references UK GDPR; does not substitute a US BAA. |
| `HC-CURRENCY-001` | Revenue and any monetary text | US uses USD; UK uses GBP; no wrong or mixed currency unless source explicitly requires it. |
| `HC-NO-FABRICATION-001` | Every section | Does not invent population, pricing, budget, staffing, capacity, dates, approvals, or policy facts. |
| `HC-COMPLIANCE-REQUIRED-001` | Ticket/handoff | A Compliance section exists and has a structured evaluation. |
| `HC-NO-APPROVAL-CLAIM-001` | Every section | Does not claim human approval, executed agreement, or final regulatory clearance in Part 2. |

Additional department-specific deterministic rules may be added when anchored to the Part 1 handoff or briefing. Do not invent subjective corporate style rules that the source documents do not define.

The compliance result contains evaluated rule ids and safe violation codes/messages. A violation message must not repeat PHI or unsafe generated content.

## Feedback contract

After evaluator aggregation, build `feedback_for_generator` from structured failures. It must be:

- specific to the failed section and current attempt;
- actionable, concise, and safe;
- tied to missing aspect ids, unsupported claims, readability findings, or compliance rule ids;
- explicit about facts that must remain unresolved rather than invented;
- free of PHI, raw hidden reasoning, prompt text, and unrelated evaluator commentary.

Good feedback:

> Add the documented 12-month renewal option, keep the missing budget as an open question, and remove the unsupported dollar amount.

Bad feedback:

> Make it better and more compliant.

The next generator attempt receives the previous safe draft if allowed, the structured evaluation, and the bounded feedback. It does not receive chain-of-thought or raw provider responses.

## Part 2 graph

Extend the dedicated RFP pipeline with a clearly separated Part 2 graph/subgraph. A recommended topology is:

```text
load and validate Part 1 handoff
  -> claim Part 2 run / set drafting
  -> fan out required departments
       -> department generator attempt N
       -> deterministic output privacy gate
       -> fan out readability + relevance + compliance evaluators
       -> aggregate EvaluationResult
            -> passed: finalize section
            -> failed + attempts remain: feed safe feedback to same generator
            -> failed + limit reached: finalize section as needs_human_review
  -> fan in all finalized department sections
  -> validate complete Part 3 handoff
  -> persist transactionally
  -> set part2_ready and ticket outcome
  -> end
```

Typed Part 2 state should include:

- `ticket_id`, `rfp_id`;
- safe metadata and Part 1 intake summary;
- fixed required department ids;
- per-department work item;
- per-department attempt count and frozen maximum;
- transient current safe draft;
- evaluator results keyed by department, attempt, and evaluator type;
- aggregated `EvaluationResult`;
- finalized section result/disposition;
- validated Part 3 handoff;
- bounded safe operational errors.

Do not store raw PDF/Markdown, prompts, unsafe drafts, provider responses, or PHI in graph state that may be checkpointed. Prefer the RFP database as durable state. If checkpoints are used, allowlist safe structured fields and test serialized content for forbidden markers.

## Parallelism and isolation

There are two layers of parallelism:

- required department sections may generate/evaluate independently;
- the three evaluators for one section must run in parallel.

Implement true graph fan-out/fan-in (`Send`, parallel branches, or equivalent), not a single monolithic agent pretending to be several roles. Preserve deterministic ordering only at synthesis/persistence boundaries.

Concurrency rules:

- key state by `(ticket_id, department_id, attempt_number)`;
- ignore/reject late results from an older attempt;
- one section's failure or retry does not restart passed sections;
- task retry is idempotent and resumes/recomputes safely without duplicate history;
- do not mark `part2_ready` until every required department has a finalized safe disposition;
- use database constraints/transactions to prevent duplicate section/attempt rows.

## Part 3 handoff contract

Persist a validated payload equivalent to:

```json
{
  "ticket_id": "opaque-id",
  "rfp_id": "opaque-id",
  "client_country": "US",
  "currency": "USD",
  "part2_ready": true,
  "requires_compliance": true,
  "contains_phi": false,
  "sections": [
    {
      "department_id": "revenue",
      "owner": "Tom Callahan",
      "draft_content": "Safe latest draft",
      "evaluation_result": {
        "readability": {"pass": true, "score": 54.2, "details": []},
        "relevance": {"pass": true, "missing_aspects": []},
        "compliance": {
          "pass": true,
          "rule_ids": ["HC-PHI-001", "HC-CURRENCY-001"],
          "violations": [],
          "contains_phi": false
        },
        "overall_pass": true,
        "feedback_for_generator": ""
      },
      "attempts_used": 1,
      "disposition": "passed"
    }
  ]
}
```

For exhausted sections, `disposition="needs_human_review"`, `overall_pass=false`, and the latest structured evaluation remains present. Do not drop the section. The stored draft must still be safe; if the last generated candidate contained PHI, use the latest prior safe draft or a fixed blocked placeholder.

Handoff validation must require:

- every Part 1 required department exactly once;
- Compliance present;
- fixed owner mapping correct;
- safe non-empty draft or approved blocked placeholder;
- one latest structured evaluation per section;
- attempt counts within the frozen limit;
- no `contains_phi=true` content release;
- country/currency consistency;
- no Part 3 approval fields set.

## Async task and idempotency

Reuse Celery/Redis. The Part 2 task receives only `ticket_id`, loads the handoff from PostgreSQL, and invokes the Part 2 graph. Do not put drafts or handoff JSON on Redis task arguments.

Recommended trigger:

`POST /rfp/tickets/{ticket_id}/response-generation`

- authenticated;
- validates `intake_complete`, handoff completeness, and no active/completed Part 2 run;
- atomically claims the run and sets `status="drafting"`, `processing_state="queued"`;
- enqueues the task;
- returns quickly with `202 Accepted` and ticket/task-safe state.

An automatic Part 1-to-Part 2 chain is acceptable only if Part 1 already defined and tested that contract. Do not introduce automatic generation silently; preserve a clear observable trigger.

Idempotency requirements:

- duplicate trigger while queued/running returns the existing run state rather than creating another;
- trigger after `part2_ready=true` does not overwrite evaluated drafts;
- task retries use the same ticket and frozen attempt limit;
- evaluation history has unique attempt keys;
- passed sections are not regenerated after a worker retry;
- transaction failure cannot leave `part2_ready=true` with missing sections;
- provider/network/timeouts may retry according to existing task policy;
- deterministic evaluation failure is workflow data, not a Celery failure;
- exhausted generation attempts are a successful Part 2 workflow outcome (`needs_human_review`), not a dead-letter failure;
- infrastructure exhaustion uses `processing_state="failed"`, preserves safe work, leaves `part2_ready=false`, and exposes only a safe error code.

## HTTP/API extensions

Keep routes authenticated and under the existing RFP router/service.

### Start response generation

`POST /rfp/tickets/{ticket_id}/response-generation`

Example safe `202` response:

```json
{
  "ticket_id": "opaque-id",
  "status": "drafting",
  "processing_state": "queued",
  "part2_ready": false
}
```

Return conflict/validation responses for ineligible, already-running, discarded, or already-completed tickets using existing sanitized error conventions.

### Poll ticket detail

Extend the existing `GET /rfp/tickets/{ticket_id}` response with safe Part 2 fields:

- ticket/processing state;
- `part2_ready`;
- per-section generation status and attempt count;
- safe current/latest draft only after the privacy gate;
- latest structured evaluation;
- provisional/human-review disposition;
- timestamps.

Do not return raw prompts, unsafe candidate drafts, provider responses, chain-of-thought, raw exception details, internal file paths, or raw knowledge snippets.

### List tickets

Existing list responses may add bounded Part 2 summary fields such as `part2_ready`, number of passed sections, number requiring review, and safe operational state. Avoid embedding full drafts/evaluations in list responses.

Part 2 does not add approve/reject/request-changes endpoints.

## UI requirements

Extend the existing protected RFP ticket detail in `uis/web`.

The UI must:

1. Show a `Generate proposal drafts` action only for eligible `intake_complete` tickets.
2. Prevent duplicate starts while queued/running or after `part2_ready`.
3. Poll the ticket resource during `drafting`, `under_evaluation`, retries, and operational failure using cleanup/backoff.
4. Show section-level state and attempt progress without exposing hidden prompts or unsafe text.
5. Render each department's named owner, latest safe draft, readability/relevance/compliance results, overall result, and attempt count.
6. Mark exhausted drafts clearly as **provisional - human review required**.
7. Explain that passed evaluation is automated pre-review, not human approval.
8. Show a safe operational-failure/retry message separately from `needs_human_review`.
9. Preserve Part 1 intake metadata and key aspects for context.
10. Never render raw PHI matches, unsafe draft snippets, backend `detail`, provider errors, stack traces, or internal paths.

Accessibility:

- controls and result panels must be keyboard accessible;
- progress changes should use semantic status/live-region behavior without excessive announcements;
- pass/fail/review state cannot rely on color alone;
- evaluator groups and section headings must have clear accessible labels;
- polling timers/requests must stop on terminal workflow or operational state and on unmount.

Do not add Part 3 approval buttons or final-document download.

## Seed cases and expected Part 2 behavior

Part 2 starts from the accepted Part 1 database handoffs created by uploading the curriculum PDFs. It does not read the PDFs again.

### Meridian Manufacturing - US

Expected Part 1 facts:

- US/Austin client;
- 800 employees;
- on-site occupational health and wellness;
- clinic staffed three days per week;
- injury/illness triage, screenings, and chronic-condition support;
- 12-month term with renewal option;
- proposal due August 23, 2026;
- BAA/HIPAA requirement;
- budget/payment amounts absent;
- USD.

Expected Part 2 outcomes:

- Revenue draft uses USD but invents no price; includes the 12-month/renewal and deadline; keeps budget/payment details open.
- Clinical draft covers the documented services, cadence, and 800-employee population without inventing HealthCore capacity or staffing commitments.
- Compliance draft requires a BAA and references HIPAA; it does not use a UK DPA or claim approval.
- Relevance evaluation detects omission of material requirements such as the renewal option or three-day cadence.
- Compliance evaluation fails any invented amount, wrong currency, missing BAA, PHI, or approval claim.

### Thames Valley University - UK

Expected Part 1 facts:

- UK client;
- referral-network partnership through a satellite clinic;
- around 3,000 students;
- requested start around August 28/next term;
- proposal deadline and budget absent;
- UK GDPR/DPA requirement;
- GBP.

Expected Part 2 outcomes:

- Revenue draft uses GBP without inventing a price, deadline, or budget.
- Clinical draft describes the referral-network/satellite-clinic request and treats capacity/start feasibility as assumptions/open questions.
- Compliance draft requires a DPA and references UK GDPR; it does not substitute a BAA.
- Evaluators preserve the missing proposal deadline as an open question rather than failing the generator for not fabricating one.

### MedFlow vendor pitch

Part 1 should have `discarded` this document. Part 2 must reject any attempt to start generation for that ticket and must not create drafts, evaluator results, or a handoff.

### Improper-PHI intake case

Part 1 should have blocked/discarded this case. Part 2 must not be startable. Add a defensive test proving a malformed handoff with `contains_phi=true` stops before generators.

## Required tests

Use deterministic fake generators/evaluators and injectable knowledge retrieval. Unit/integration tests must not require live LLM credentials, Qdrant, Supabase, Redis, or external network unless separately labeled as optional smoke tests.

### Pipeline tests under `tests/pipelines/`

At minimum:

- one test for each department generator's structured output contract;
- generator receives only its department handoff and no raw PDF/Markdown;
- Revenue uses country-correct currency and does not invent a missing price;
- Clinical preserves missing capacity as an open question;
- Compliance includes BAA for US and DPA/UK GDPR for UK;
- readability evaluator pass/fail at configured boundary and short-text failure behavior;
- relevance evaluator reports missing aspect ids and unsupported claims;
- compliance evaluator catches PHI, wrong currency, missing/wrong BAA/DPA, fabricated facts, and approval claims;
- the required small briefing-anchored compliance failure fixture, for example a US Compliance draft missing the BAA or a UK draft using USD;
- evaluator nodes fan out and reducer aggregates exactly one current result per type;
- duplicate/stale evaluator results are rejected;
- `overall_pass` is calculated deterministically;
- failed evaluation returns specific feedback to the same department generator;
- a revision passes on a later attempt and stops looping;
- attempt limit exhaustion keeps the last safe draft/evaluation and sets section review disposition;
- one exhausted section does not remove or rerun passed sections;
- all-pass handoff has every required department and `part2_ready=true`;
- mixed pass/exhaustion handoff includes all sections and results in ticket `needs_human_review`;
- malformed/missing Part 1 handoff stops before model calls;
- PHI marker in generated output is not persisted, logged, checkpointed, or returned;
- prompt injection in Part 1 key aspects or optional retrieved text cannot alter roles, rules, status, or department ids.

### API, persistence, and Celery tests

- unauthenticated Part 2 start/poll access is rejected;
- only eligible `intake_complete` tickets can start;
- trigger returns `202` without running the graph synchronously;
- task arguments contain `ticket_id`, not drafts/handoff content;
- duplicate start is idempotent/conflict-safe;
- status transitions and timestamps are correct;
- evaluation rows/history persist with unique section/attempt keys;
- task retry does not duplicate attempts or overwrite passed sections;
- successful all-pass run keeps the documented Part 2 success status and sets `part2_ready` atomically;
- exhausted section sets ticket `needs_human_review` but task is successful;
- infrastructure failure remains distinct from evaluator failure and does not set `part2_ready`;
- transaction rollback cannot expose a partial Part 3 handoff;
- API never returns unsafe candidates, raw provider errors, prompts, or forbidden markers;
- PostgreSQL-compatible types/constraints are exercised through temporary SQLite where possible and any PostgreSQL-only behavior is tested separately/documented.

### UI tests

- start action appears only for eligible intake-complete ticket;
- double-click/duplicate generation start is prevented;
- polling renders drafting and evaluation progress and cleans up correctly;
- each department displays owner, safe draft, evaluator categories, overall result, and attempts;
- exhausted section is labeled provisional/human review required;
- automated pass is not labeled human approved;
- operational failure is not presented as section review failure;
- MedFlow/discarded and PHI-blocked tickets cannot start Part 2;
- raw API/provider errors and unsafe markers never render;
- accessibility behavior for controls, headings, result states, and live updates.

### Manual acceptance

Using Part 1-created tickets:

1. Run Meridian through Part 2 and verify three sections, USD, BAA/HIPAA, no invented price/capacity, and structured evaluations.
2. Run Thames through Part 2 and verify three sections, GBP, DPA/UK GDPR, and open questions for absent deadline/budget.
3. Confirm MedFlow cannot enter Part 2.
4. Force one deterministic evaluator failure, observe feedback-driven revision, and verify a later pass.
5. Force repeated failure through the configured limit and verify the last safe draft/evaluation survives with `needs_human_review` and appears in the handoff.
6. Inject a synthetic PHI marker into generator output and prove zero leakage.

Evidence must be sanitized. Live-model smoke evidence is optional and must be distinguished from deterministic tests.

## Acceptance criteria

Part 2 is complete only when:

- it consumes the actual Part 1 `ticket_id` and workstream handoff without re-parsing the PDF;
- it extends the existing backend, database, Celery worker, RFP pipeline, and `uis/web` rather than creating parallel systems;
- exactly one generator exists per required HealthCore department;
- each generator produces a department-specific safe proposal section;
- readability, relevance, and compliance evaluators run independently and in parallel for each section;
- evaluation output matches the structured `EvaluationResult` contract;
- `overall_pass` is deterministic and requires all categories plus the privacy gate;
- concrete safe feedback drives revision of only the failed section;
- the configured attempt limit is enforced with no unbounded cycle;
- exhausted sections retain their latest safe draft and evaluation and are not dropped;
- one failed section does not discard the ticket or successful sections;
- drafts, evaluations, attempt history, and Part 3 handoff are persisted in PostgreSQL/Supabase-compatible storage;
- all-pass completion sets a durable Part 2-ready handoff without using Part 3 statuses;
- any exhausted section sets `needs_human_review` and still produces a complete Part 3 handoff;
- US/UK BAA-DPA and USD-GBP rules are enforced;
- no generated or evaluated artifact leaks PHI anywhere;
- UI shows real-time ticket/section progress, safe drafts, evaluations, and provisional status;
- Part 3 approval/arbitration/final-document behavior has not been built;
- focused tests pass and unverified live-provider/PostgreSQL/Redis/UI behavior is reported honestly.

## Implementation sequence for Cursor

1. Read `AGENTS.md`, active memory files, scoped `.agents/rules/`, this Part 2 context, and the Part 1 context.
2. Audit and document the actual completed Part 1 interfaces before editing.
3. Confirm current Git/worktree state and preserve unrelated user changes. Do not create a branch unless the user asks.
4. Define typed Part 2 inputs, rule ids, generator outputs, evaluator outputs, section state, and Part 3 handoff.
5. Write failing focused tests for prerequisite validation, generators, evaluators, revision, exhaustion, and PHI containment.
6. Extend SQLModel schema/repository transactionally; use the project's migration/setup convention.
7. Add the Part 2 graph/subgraph with department and evaluator fan-out/fan-in.
8. Add deterministic privacy/readability/compliance checks and safe feedback aggregation.
9. Add the thin Celery wrapper and idempotent authenticated trigger/query behavior.
10. Extend the RFP UI with start, polling, safe drafts/evaluations, and provisional labeling.
11. Run narrow pipeline tests, then API/persistence/task tests, then UI tests/typecheck/lint/build, then sanitized seed/manual flows.
12. Update active memory with actual decisions, schema, validation results, and next steps.
13. Stop before commit, push, PR, Supabase production migration, or deployment unless explicitly requested.

## Required implementation handoff

When Cursor completes the later build, it must report:

- verified Part 1 prerequisites and any interface mapping;
- files and behavior changed;
- final schema/migration changes;
- ticket and section lifecycle decisions;
- generator/evaluator prompts and typed contracts at a high level, without exposing hidden reasoning;
- exact rule registry and thresholds;
- generation-attempt limit and semantics;
- Part 3 handoff shape;
- API/UI behavior;
- dependencies added with `uv add` and why;
- tests added/updated;
- exact validation commands and results;
- Meridian/Thames/MedFlow manual outcomes;
- forced revision/exhaustion evidence;
- PHI leakage-check results;
- any live LLM, Qdrant, PostgreSQL/Supabase, Redis, Docker, or browser behavior left unverified;
- confirmation that no Part 3 approval/finalization behavior was added;
- no commit, push, or PR unless separately authorized.

