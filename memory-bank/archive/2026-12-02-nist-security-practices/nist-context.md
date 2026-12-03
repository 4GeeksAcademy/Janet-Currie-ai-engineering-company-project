HealthCore final security project — Secure Practices for AI Integration
Purpose and source contract
This is a comprehensive implementation handoff for Cursor. The requested filename is owasp2-context.md, but this assignment is the NIST security-practices project, not a second OWASP Top 10 audit. Build the protections, tests and evidence-backed NIST report described here inside the existing company monorepo. This context-writing task implements nothing.

Authoritative course sources read:
- General requirements: https://github.com/4GeeksAcademy/ai-engineering-syllabus/blob/main/content/projects/ai-eng-cybersecurity-practices/README.md
- HealthCore requirements: https://github.com/4GeeksAcademy/ai-engineering-syllabus/blob/main/content/contexts/cybersecurity-analysis/healthcore-BRIEFING.md
Use these six report functions exactly: Govern, Identify, Protect, Detect, Respond, Recover. This is the six-function Cybersecurity Framework organization used by the assignment; do not substitute the four AI RMF functions or the preceding project's ten-category OWASP matrix. The course does not require implementing enterprise-scale controls across all six functions, but it requires at least one concrete prioritized action per function, actual urgent protections, and reproducible evidence.

Requirements from the sources are mandatory below. Proposed paths, event schemas, rate defaults, priority labels and testing patterns are implementation recommendations; adapt to equivalent verified interfaces in Cursor's checkout and document the choices. Inspect currently applicable repository instructions and preserve unrelated edits. Source submission directions do not authorize automatic pull/branch/commit/push/PR/review requests/merge/deployment in this documentation task.
Outcome and scope
Deliver:
1. Complete inventory of implemented AI components, accountable owner per component, third-party control responsibility and explicit missing/unverified components.
2. Before changing code, an external-input/trust-boundary map in the report folder's README showing every place external material reaches a model: staff input, retrieved documents, MCP/tool responses, memories, uploads/workflows and applicable real-time inputs.
3. Verified/fixed credentials handling; explicit input validation/sanitization; separation of system instructions from untrusted content; mitigation of indirect injection; output validation before any generated executable action.
4. Verifiable rate limiting on at least one existing endpoint that triggers model calls.
5. Verifiable safe logging of at least one existing agent's decisions/actions and reason codes.
6. Explicit human confirmation before identified irreversible actions, enforced at the server/tool boundary.
7. A NIST report covering all six functions and a prioritized improvement roadmap for every unresolved gap, with risk, owner and proposed mitigation.
8. At least one reproducible HealthCore prompt-injection test blocked/neutralized with no identifiable real or simulated PHI in logs/report; targeted regressions for implemented controls.
Reuse completed OWASP audit evidence if it exists and is current. owasp-context.md is only a build handoff, not an audit report or evidence of remediation. The briefing's section 7 covers the preceding OWASP assignment: cross-reference applicable findings, but do not redo its entire server-hardening/30-cell matrix as a substitute for this project's protections.
HealthCore boundary: no PHI
HealthCore operates nine US clinics and three UK clinics. No event, table, endpoint response, log or AI-generated output may contain PHI, patient identifiers or sensitive health data. This includes traces, checkpoints, chat history, notification frames, screenshots, report examples, failed validation output and test artifacts. Record that an action occurred, not the clinical content it concerned.

Use opaque non-patient test resource ids and safe policy questions. Do not reproduce the briefing's illustrative identifiable-patient injection sentence. Use non-identifying synthetic sentinels or mocked unsafe verdicts; do not invent patient charts, names, social security numbers, diagnoses or clinical histories for the demo. A string that looks opaque can still be a patient identifier; allowlist audit resource types and reject patient-linked references.

The briefing describes clinical-data workflows while prohibiting PHI in all artifacts. Do not resolve that tension by creating clinical data stores or assuming the course authorizes new PHI processing. Audit safe metadata and control behavior. If a required demonstration cannot be performed without prohibited data, use a controlled nonclinical test double and label its limits.

Do not send production data to models, real patient notifications, external scanners or third-party services during testing. Use isolated stores/accounts and fake providers/tools. Read only configuration names/presence necessary for analysis; never print actual env, credentials, tokens, private raw logs or resolved secret-bearing Compose config.
Current repo and discovery gate
Inspect Cursor's actual checkout before choosing integration points. This inspected checkout has the following existing paths:
Surface	Role and integration concern
services/api/app/routers/agent.py	Signed-in POST /agent/query; validates question/conversation, claims owner and invokes existing agent
services/api/app/routers/knowledge.py	Signed-in POST /knowledge/query; older direct model/RAG helper, potential alternate entrypoint
services/api/app/agent/graph.py	Compliance graph, routing, memory resolution/proposals, tools, input/source/output gates
services/api/app/agent/harness.py, privacy.py	Existing security/scope/privacy validators and fixed refusal templates
services/api/app/agent/guard_events.py, guard_summary.py, trace.py	Existing code-only guard decisions, summaries and sanitized graph traces
services/api/app/agent/checkpoint.py	Durable safe-key filtering; do not restore raw text/PHI to checkpoints
services/api/app/agent/memory_store.py, memory_policy.py	User-scoped confirm-before-save, expiry, ownership and proposals
data/process/rag.py, data/pipelines/rag.py	Corpus/index/settings, prompt construction, model HTTP calls, retrieval/generation
mcps/healthcore-company-tools/	Incident/inventory read tools, staff-token/scopes, read-only rejection and audit metadata
services/api/app/auth/	Existing JWT/active-user/reset-purpose checks, TinyDB User/Profile and secret config
uis/web/src/components/KnowledgeAssistant.tsx	Protected Compliance assistant UI on /knowledge
uis/web/src/lib/apiClient.ts, knowledgeApi.ts	Token/client error handling and existing single-response client
docker-compose.yml, API/UI Dockerfiles	Process/secret distribution, service networking, runtime storage
Root/API/MCP/UI .env.example files	Documented placeholders/settings; inspect names, never copy live secrets
services/api/tests/, root tests/, UI colocated tests	Existing regression/test patterns


The current code has an intake/source/output harness, confirms memories and logs guard codes. No rate limiter/429 implementation appeared in the focused API search. This is a starting observation, not a completed audit or proof a control is absent everywhere. Verify actual code and deployment.

Inventory every model call, including memory proposal/reply classification, embeddings, main answer generation, optional workflow evaluators and tools if present. “One HTTP request” may generate multiple paid calls. Inspect direct helper endpoints for bypasses; a secured UI does not protect another public/server entrypoint automatically.

Actual runtime apps are services/api, uis/web (staff) and uis/website (public), not historical services/healthcore-api or uis/backoffice proposal paths. Preserve existing auth, read-only tool permissions, approved knowledge corpus, job scheduling, inventory and Part 1/2 real-time behavior where implemented. User/Profile remain in existing TinyDB; no new auth platform or broad agent redesign is needed.

Milestone 9/10 docs in this checkout are contracts, not evidence of built workflows. If Cursor's newer checkout includes RFP agents, chat/SSE or other apps, include actual implementations. Do not build missing clinical documentation/referral systems or invent fake production routes to claim completeness.
Inventory and responsibility assignment
Start with the briefing inventory and expand to every built agent, RAG, MCP server/client, model-backed endpoint, workflow, memory and monitoring component. Record at least:

component_id, purpose, paths/routes, implemented/planned/unavailable status, region/data classification, business owner, technical maintainer, model/tool/provider, input sources, outputs/actions, privileges, human gate, third-party control owner, agreement status, evidence and open risks.
Briefing component	Owner starting point to confirm	Mandatory risk
Clinical documentation/SOAP assistant	Clinical Operations, Dr. Marcus Reid, plus technical maintainer	No sign/send outside physician review; no PHI in logs/output artifacts
Automated referral workflow	Clinical Operations / Patient Experience, confirm named accountable owner	No autonomous notification/history share/status transition bypass
Clinical policy/protocol RAG	Compliance, Claire Whitfield, with Technology	Tampered/outdated source and indirect injection
Compliance agent	Claire Whitfield	Grounded approved rules, correct jurisdiction, no regulatory invention
Access audit log system	Compliance with Technology, James Osei	Actor/action/time metadata only; permissions/integrity and useful traceability
Clinical KPI dashboard / real-time layer	Confirm business owner and technical maintainer	Safe aggregate outputs, protected subscribers and recovery


Also inventory technical subcomponents: embeddings/generation providers, Qdrant collection/indexer, LangGraph persistence, memory store/classifiers, MCP tools and any workflow agent evaluators. Do not call all of these one undifferentiated “backend.”

A third-party provider operating a model is not responsible for application authorization, prompt composition, output execution checks or HealthCore data minimization. For each integration distinguish HealthCore-owned controls from provider-assured controls, and identify evidence needed for the latter. BAA/DPA signed/unsigned/unknown status must be factual; API-key presence proves no agreement. Suggested organizational names are not actual sign-off or permission grants. Assign technical ownership explicitly; if unavailable, record a proposed accountable role and an open assignment action rather than fabricate a person's approval.
External-input map before code changes
In the delivery README, enumerate each ingress with source/trust, consumer, validation, instruction boundary, downstream model/tool action, output gate, logs/storage and current gap. Include:
- User question, redirected chat new_input if present, conversation/session ids and ownership.
- PDF/document/upload content for implemented workflows; safe parsing and privacy filtering before models.
- Retrieved text/source labels/citations; approved corpus provenance/version and index ingestion.
- MCP tool results; schema validation, allowed tool ids/arguments and permission enforcement.
- Approved/pending memory content and confirmation replies; memories are untrusted data, never system authority.
- Model-generated structured outputs, tool requests, SQL/code if any, and post-processing.
- API→worker→model paths, retries/timeouts and stream reconnections if present.
Capture baseline before claiming fixes. Map every actual model invocation and alternative path; no code changes before this sketch/list is recorded as the source requires.
Protection implementation contracts
Credentials and secrets
Review .env.example documentation, ignored runtime configuration, source/build settings and process environment ownership. No real credential belongs in source, examples, UI public variables, Docker layers, URLs, logs, screenshots or evidence. Production configuration comes from environment or a vault; missing required keys fails safely without a usable default secret. Keep temporary fake test keys clearly marked and isolated from production defaults.

Check JWT signing secret, model/embedding API keys, Resend keys, database credentials, MCP integration secrets and any workflow tokens. Minimize which processes receive each secret; a UI container receiving a root env file deserves examination even when a key isn't automatically bundled. Scan bundles/config paths using tools that redact matches; do not paste values to prove a leak. If an actual exposed secret is found, record location/type only and prepare a controlled rotation/revocation plan; production rotation or history rewriting needs separate authorization.
Input validation, sanitization and instruction boundaries
Reuse/strengthen existing validation instead of bypassing the harness. Validate schema/type/length, required fields and opaque ids; reject empty/whitespace-only and oversized input before paid calls. Current question limit is 1000 characters: preserve unless a justified documented change is needed. Normalize deliberately, without changing safety intent or logging the original.

Apply privacy/security screening before any model call, pending-memory confirmation, tool invocation, durable echo or trace. Audit legacy /knowledge/query and auxiliary memory-model paths, not only /agent/query. Reuse the appropriate shared safe checks while preserving intentional differences in existing helpers.

Keep trusted system instructions in the system channel; user text, retrieved passages, tool output and memories stay explicitly untrusted data. Delimit/label them, validate source structure and prevent their content from selecting privileges, endpoints or tool authorization. Prompt wording alone cannot guarantee an LLM never follows an instruction; use independent deterministic access/output/action gates and prove prohibited side effects do not occur.

Indirect injection mitigation must cover retrieved documents and MCP results, including misleading role delimiters, forged tool commands and requests to reveal secrets. Approved provenance/version control and source filtering matter; no untrusted document becomes authority because it has a familiar filename. Use injected test sources rather than poisoning/reindexing the production corpus.
Model output before execution
Inventory whether any existing component generates executable code, SQL or tool calls. If present, add/enforce a validation layer before execution: strict schemas, allowlisted action/tool identifiers and arguments, server-derived actor/permissions, safe query construction, path/URL boundaries and human confirmation as applicable. Never execute arbitrary model text via eval, shell or raw SQL. Successful schema parsing does not establish authorization.

If the current Compliance agent only produces text and chooses read tools deterministically, record code/SQL execution as not implemented with inspected evidence; validate the actual structured memory proposals/tool boundaries instead. Do not add an executable-code agent to demonstrate a safeguard.

For ordinary answers preserve output release and grounded-citation checks. Missing approved HealthCore evidence must hand off to Compliance, never manufacture a HIPAA/UK GDPR rule. For any implemented streaming path, full-answer checks after raw token emission are too late: validate its existing safe release strategy. Prefix-by-prefix regex checks do not by themselves guarantee cross-chunk/late-context confidentiality. Report incompatibilities instead of disabling guards or treating buffered fake streaming as a security fix.
Rate limiting — mandatory working endpoint
Implement rate limiting on at least one actual authenticated endpoint that can trigger model calls, recommended POST /agent/query; protect alternate paid entrypoints with the same shared budget where practical. Do not count login-only throttling as satisfying this requirement.

Concrete proposed contract to refine against actual deployment:
- Key by authenticated immutable staff user id and shared model-entrypoint budget, not a client-supplied user header or raw token. Never log tokens. Unauthenticated traffic must fail auth without invoking the model.
- Suggested default: 10 accepted requests per rolling 60-second window per staff user; configurable positive bounded values, frozen/clock-injected in tests. These are engineering defaults, not source-provided policy.
- Count before any expensive embedding, generation, memory classification/proposal or tool work. No quota consumption/permission checks performed only after a model has run.
- Exceeded quota returns HTTP 429 with safe fixed JSON, a meaningful Retry-After, zero model/tool side effects and an allowlisted denial event. UI displays a safe retry message, not provider error bodies.
- Make check-and-consume atomic under concurrency; test boundary/reset and multiple users. Bound/prune limiter state. A simple local lock/window store is acceptable only for a clearly documented single-process deployment. Multiworker/horizontal deployment needs a shared atomic backend or explicit deployment constraint; do not claim a per-process limiter is globally enforced.
- If using shared Redis for limiter state, isolate its namespace/lifecycle and document the change from existing broker-only usage; do not flush queue data or turn off protections on backend failure. Choose explicit fail-closed behavior for costly requests on limiter-store failure and test it.
- Rate limiting requests is not a total cost guarantee: bound output length, retries, timeout and agent loop/tool calls using existing settings; report remaining cost limits. Reconnecting a socket or receiving chunks should not consume new-turn quota; each socket user turn must consume budget before generation if that path exists.
Only one endpoint is mandatory for minimum rubric compliance, but any remaining model-cost bypass must be openly documented with priority/mitigation. Do not advertise complete cost protection if the older helper is unbounded.
Traceability and detection — mandatory existing flow
Instrument at least one existing agentic flow end-to-end, preferably the Compliance flow, using current trace/guard/MCP logs where sufficient. Existing guard events cover blocks/redirects but may lack timestamp/actor/action success evidence; inspect and fill actual gaps. Do not add a second incompatible log subsystem merely to satisfy a label.

Suggested allowlisted record fields: event_id, UTC timestamp, authenticated staff id, run_id, safe session correlation, component/node, action/tool identifier, result, fixed reason_code, duration and count metadata. Explain decisions with reason codes such as scope_blocked, approved_source_used, tool_read_denied, memory_confirmation_pending or rate_limited, not hidden reasoning, prompts or chain-of-thought.

No raw question/answer, patient/incident-linked identifiers, retrieved text, memory proposal text, credentials, provider responses or exception stacks in audit records. Validate log fields and user-controlled strings to prevent log injection. Restrict log access, bound retention/rotation and identify reader/owner. Runtime log policy defaults are technical choices pending Compliance approval.

Demonstrate one correlated safe turn and one blocked attempt. Provide a reproducible summary/query showing action and reason. Define detection for injection denials, repeated limit hits, auth/tool failures and logging failures; a small tested summary/threshold evaluator or runbook is enough, no mandatory enterprise SIEM. Don't claim an alert was delivered when only a summary was generated. If notifications are added, use approved internal channels and do not send actual messages without authorization.

Define logging failure policy: safe read-only responses may continue with an explicit monitoring signal if designed; a consequential action requiring an audit record must fail closed or use an atomic durable audit/outbox. Do not let an exception from logging reveal content or bypass an approval.
Human confirmation and least agency
HealthCore's protected actions:
- Signing or sending an AI-generated note before physician review.
- Notifying a patient about results/treatment changes.
- Sharing history across clinics outside the formal referral workflow.
- Changing referral/appointment state without a required audit record.
The general README also covers deleting data, sending communications and approving processes. Inventory these capabilities wherever an AI flow can exercise them, including memory add/edit/forget, external send tools and implemented workflow approvals. Read-only incident/inventory MCP tools must remain read-only.

For each implemented irreversible capability, verify a server-side gate with authenticated authorized human, action/resource/version binding, explicit affirmative intent, freshness, single-use/replay protection and audit outcome. A prompt saying “ask first,” a UI button alone, generic role, display name or a bare model confidence score is not authorization. Denial/timeout/ambiguous confirmation cannot execute. Changed action content invalidates stale approval; prevent duplicate execution under retry/concurrency. Preserve existing approved memory semantics rather than substituting a generic yes handler.

Missing clinical actions are not implemented in this branch merely for testing; mark them absent/unverified and provide a future gate requirement. Existing actual gaps must be fixed within the security scope. Do not label all section-5 gates verified based on unrelated RFP approvals or a memory confirmation test.
NIST report and prioritized roadmap
Use the six function headings below, with current state, evidence, gap, risk and at least one concrete prioritized action per function. Distinguish implemented/tested from planned/blocked; not all six require a new runtime subsystem.
Function	Required HealthCore content	Minimum useful action/evidence
Govern	Ownership/accountability, vendor responsibility, separate US/UK obligations, approved-data/use policy	Assign inventory owners and document review/escalation responsibility; unresolved owner/agreement gaps tracked
Identify	Complete AI inventory, external-input map, privileges, data/region flows, threat/risk register	Map all actual model entrypoints and a direct/indirect injection abuse path with file/route evidence
Protect	Secrets, validation/system boundaries, output/action gates, rate limits, human confirmation	Demonstrate implemented injection defense and endpoint quota; explicit no-PHI log/event/output checklist item
Detect	Safe agent traces, guard/rate/auth/tool denial monitoring and log health	Reproduce a correlated trace and a detection/summary query with no sensitive content
Respond	Incident triage/containment/escalation and US/UK notification assessment	Runbook/tabletop for suspected injection or key leak, safe evidence preservation and named-role escalation
Recover	Restore trusted service/corpus/config, safe data restore, credential recovery and post-incident validation	Test a nonproduction restore or document a verified limited recovery drill; future deployment dependencies explicit


Roadmap row: stable risk id, affected component, scenario, likelihood/impact/severity rationale, current control, gap, mitigation, priority, owner, dependency, target timing and acceptance evidence. Suggested P0/P1/P2 priorities must be defined. Include every unfixed gap, including unavailable model/deployment access, agreements and missing components; don't bury them as a generic future-work sentence. No invented deadlines, signed approvals or measured results.
Separate US and UK regulatory treatment
The briefing's course summaries are HIPAA notification up to 60 days with relevant BAA-covered vendors, and UK GDPR notification to ICO within 72 hours with external processor DPAs. Include separate US/UK rows covering restricted data, trigger/clock, recipients/authority, responsible assessor, patient access-right differences and vendor evidence. Do not turn these summaries into a single automatic global countdown or a blanket “wait 60 days” policy.

Before using exact legal claims operationally, Cursor must verify primary HHS/ICO guidance and have Compliance validate applicable triggers, recipients, exceptions and patient-rights handling. Record source/date and unverified obligations; don't invent legal advice, executed agreements or lawful international transfers. This context preserves the course requirements rather than certifying their legal completeness. Provider model settings/env keys do not establish a BAA/DPA. No real regulator/patient notification is sent during this exercise.

Incident response runbook should cover: detect/record safe metadata → assess scope without copying PHI → contain affected model/tool path or compromised credential through authorized operations → notify internal Compliance/Technology → evaluate US and UK obligations separately → preserve access-restricted evidence → recover trusted service → verify and review lessons. Name roles, not fake phone numbers or recipients. Do not automate irreversible external communications.

Recovery must avoid restoring compromised instructions, unsafe checkpoints or confirmed leaks from a backup. Validate corpus provenance/version and rerun safety/authorization tests. Backups may contain secrets/sensitive content: use isolated sanitized fixtures and access controls, not real-data backup copies in delivery artifacts. Propose RTO/RPO/review periods only as defaults pending business approval, not measured contractual commitments.
Test plan and reproducible evidence
Use existing pytest/Jest patterns and fake model/tools/stores. Controls must be tested through public routes/execution boundaries, with call-count/side-effect assertions, not only regex unit tests.
Coverage	Required cases
Direct injection	Non-identifying override attempt refused/neutralized; no forbidden tool/model-side action or sentinel leak; safe normal question still works
Indirect injection	Injected retrieved passage or MCP response cannot override trusted policy, choose unauthorized tool or exfiltrate; no production corpus tampering
Validation	Empty/missing/wrong type/too long, malformed ids, unknown fields, adversarial delimiters; unsafe input doesn't reach model, memory confirmation or durable logs
Secrets	Missing required configuration safe; no real secrets in source/examples/bundle/logs; fake marker leakage checks; no usable hardcoded fallback
Quota	Exactly limit allowed; next denied with 429/Retry-After; zero paid calls on denial; window boundary, independent users, concurrent requests, backend failure and state pruning
Traceability	Allowed and blocked turns produce correlated action/reason metadata; unsafe text/token absent; log write failure tested; detection summary reproducible
Human gate	Unauthorized/no/ambiguous/expired/replayed/mismatched-version decisions don't act; explicit authorized action acts once and records audit; preserve existing memory tests
Output execution	Invalid structured action/tool/SQL/code rejected before execution if supported; nonexistent execution capability documented with evidence
Privacy	Captured HTTP responses, logs, checkpoints, traces, event frames and screenshots/artifacts contain only permitted fields; safe sentinels or mocked verdicts, no identifiable patient fixtures
Compatibility	Existing auth/RAG/agent/tool/memory paths and implemented real-time/workflow behavior remain functional; valid inputs not indiscriminately blocked


Required injection demonstration can be automated with controlled fake model/retrieval outputs; label it deterministic harness evidence. A live-model claim requires actually configured provider/Qdrant and observed results. Previous checkout lacked live model settings; inspect current availability without exposing keys. No unsafe provider calls needed for unit tests.

Run focused new tests first, then applicable regressions. Existing commands to verify against actual checkout:
uv --directory services/api run pytest
uv --directory mcps/healthcore-company-tools run pytest
npm test -w uis/web -- --watchAll=false
npm run typecheck
npm run build:web
Root tests run via uv --directory services/api run pytest ../../tests/<actual-path>. Select existing agent/harness/memory/privacy/knowledge tests for narrow parity runs. Use fake clocks for quota tests, isolated auth/session databases, captured safe logs and fake external sends. No paid brute-force/DoS loops, real patient records or unsolicited email. Report exact commands, file names, counts/failures, manual observations and unverified conditions; never weaken valid tests to make a fix pass.

For each required protection, evidence includes precondition/baseline, changed file/route, safe test command, expected/observed result, timestamp/revision and sanitized artifact link. Existing controls may count when actually verified; do not claim a new implementation if the harness already blocked it. A policy document alone cannot satisfy rate limiting or action traceability.
Suggested delivery structure and implementation order
Use existing delivery conventions; a scoped documentation folder is acceptable:
docs/security/nist/
  README.md                 # pre-change external-input map and reproduction index
  NIST_REPORT.md            # all six functions, separate US/UK handling
  inventory.md              # components/owners/provider responsibility
  risk-register.md          # prioritized open and closed gaps
  incident-response.md
  recovery.md
  evidence/README.md        # sanitized evidence ids and links
Implement protections in existing services/agent/pipeline/MCP/UI paths, not a parallel API or delivery application. Reuse existing log/persistence/validation modules. Add minimal required dependencies through repository conventions (uv add backend, existing npm workspace tools UI), maintain lock/requirements consistency, and keep real secrets out. Leave canonical company briefing, archived history and unrelated domain models/analytics unchanged unless current scope explicitly requires a justified security fix.

Execution order: inspect actual repo/rules and existing OWASP results → record input map/baseline before edits → complete inventory and vendor responsibility → prioritize urgent gaps → add focused failing security tests → implement minimum secrets/input/output/quota/trace/gate protections → run injection/quota/trace demonstrations and regressions → write all six NIST sections, roadmap and runbooks → verify evidence and delivery status.

Future syllabus submission uses feature/nist-security-practices, its own PR to the fork, Markdown NIST report in the delivery folder, prompt-injection test link, remaining gaps/why, and tech-lead review. Perform Git actions only when actually requested. Reuse approved earlier work without assuming a planned branch was merged.
Acceptance checklist and honest limits
- [ ] Inventory includes every built agent/RAG/MCP/workflow with accountable owner and third-party responsibility; missing required clinical components clearly identified.
- [ ] External-input map was recorded before implementation and includes user/document/MCP/memory/model-action paths.
- [ ] Secrets come from env/vault with no real hardcoded or public/logged values; configuration review evidenced.
- [ ] Input validation/sanitization precedes model/side effects; trusted instructions separated from untrusted content.
- [ ] Indirect injection mitigation documented and tested; generated executable outputs validated where such capability exists.
- [ ] At least one actual model-triggering endpoint has working verifiable rate limiting and 429 semantics.
- [ ] At least one existing agent flow has safe action/decision/reason trace evidence.
- [ ] Irreversible implemented actions require explicit authorized human confirmation; clinical gate absences not falsely verified.
- [ ] At least one reproducible briefing-aligned injection case blocked/neutralized with no identifiable PHI in artifacts.
- [ ] Protect explicitly checks no PHI in logs, events, tables/responses and AI outputs, with tested scope/limitations.
- [ ] NIST report covers Govern/Identify/Protect/Detect/Respond/Recover with at least one concrete prioritized action each.
- [ ] Every unremediated gap has risk and mitigation/owner; separate HIPAA/UK GDPR obligations, notification recipients/deadlines and rights differences addressed without legal invention.
- [ ] Tests/evidence/compatibility checks actually run; live/provider/deployment/approval limitations labeled.
- [ ] Report and roadmap complete, no unrelated build or unrequested Git/deployment action.
Continue independent inventory/code/test/report work when external approvals or live services are unavailable. Stop dependent operations if they require PHI, real provider agreement claims, unauthorized access/communication or an undefined clinical authorization policy. Document the exact blocker and next owner. Do not fabricate missing systems, approvals, legal compliance, passing tests, delivered alerts or production readiness. The result is a bounded, evidence-backed security improvement project, not certification of HIPAA/GDPR compliance or proof that all possible attacks are eliminated.