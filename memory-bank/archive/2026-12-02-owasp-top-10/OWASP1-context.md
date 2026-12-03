HealthCore — OWASP Top 10 audit and remediation context
Purpose, sources and execution boundary
This file is a comprehensive handoff for Cursor to implement the Web Vulnerability Audit and Remediation branch in the existing HealthCore company monorepo. Preparing this file does not authorize or perform security fixes, scans, host changes or deployment. The downstream assignment includes audit, hardening, critical remediation, tests and evidence; it is not satisfied by a checklist alone.

Read sources:
- General assignment: https://github.com/4GeeksAcademy/ai-engineering-syllabus/blob/main/content/projects/ai-eng-cybersecurity-vulnerabilities/README.md
- HealthCore scope: https://github.com/4GeeksAcademy/ai-engineering-syllabus/blob/main/content/contexts/cybersecurity-analysis/healthcore-BRIEFING.md
- OWASP 2021 category reference: https://top10.owasp.org/2021/
The briefing explicitly labels A02 Cryptographic Failures and A05 Security Misconfiguration, matching OWASP Top 10:2021. Use that edition for the required 10-category matrix; identify it in the report. Do not silently mix category numbers from another edition or replace the web Top 10 with the LLM Top 10. Supplemental newer/AI guidance may be cross-referenced with edition labels.

Requirements drawn from both course documents are mandatory below. Suggested report paths, templates, operational defaults and test approaches are implementation guidance, not invented course requirements. Inspect Cursor's actual checkout and currently applicable instructions first. Earlier context files and memory are design/background, not proof of completed implementation. Preserve unrelated user edits. Do not automatically pull, branch, commit, push, open a PR, request review or merge: the source's Git submission instructions require the user's authorization when performed.
Required result
Deliver all of the following:
1. A documented before-change baseline of application surface, SSH access, users, permissions, listeners and firewall.
2. Dedicated non-root operational access, direct SSH root login disabled/restricted as specified, deliberate folder permissions, and only necessary reachable ports.
3. Ten OWASP categories evaluated separately in three lanes: frontend, backend and agentic system. Minimum 30 explicit category/lane assessments, with component-level detail where needed.
4. Evidence-backed findings and severity, every discovered critical vulnerability fixed and retested, and reproducible before/after evidence.
5. HealthCore-specific agent/tool access, secret/TLS, prompt-injection, human-confirmation and no-PHI checks.
6. A Markdown report inside the project's delivery documentation folder, linked sanitized evidence, remediation notes and limitations. Future PR description must link evidence for at least two critical fixes as the README requests, subject to the honesty rule below.
Do not manufacture two critical findings or introduce vulnerabilities to meet a count. If fewer than two critical issues are genuinely established, fix all actual criticals, document the measured count and flag the submission-count discrepancy for tech-lead review. Do not inflate severity, downgrade unresolved criticals, or call a compensating control a permanent fix without verification.
HealthCore scope and reality check
HealthCore operates nine US clinics and three UK clinics. Clinical confidentiality is the controlling constraint: no PHI, patient identifiers or sensitive health content in generated events, tables, endpoint responses, logs, AI outputs, evidence or test reports. Audit actions and safe metadata, not clinical content.

The briefing names these systems as the required inventory starting point. Verify each in the current repo and assign an accountable owner:
Required component	Main audit concerns	Suggested owner to verify
Clinical documentation assistant / SOAP drafts	Output cannot bypass physician review; no clinical content in logs or exported evidence	Clinical Operations, Dr. Marcus Reid; identify technical maintainer
Automated referral workflow	Tool authorization, cross-clinic access, approval before notification/sharing and auditable transitions	Clinical Operations with Patient Experience; confirm actual owner
Clinical policy/protocol RAG	Tampered/outdated sources, indirect prompt injection, approved provenance and tool-output trust	Compliance, Claire Whitfield, with Technology
Compliance agent	Staff-only scope, actual approved policy evidence, no invented legal rules or data disclosure	Claire Whitfield
Access audit log system	Actor/action/resource/time/outcome metadata; no clinical content; access restrictions and integrity	Compliance with Technology
Clinical KPI dashboard, including SSE if present	Safe aggregates, protected API/stream, allowed audiences, reconnect/replay authorization	Executive/business owner plus Technology; verify
Staff frontend	Auth, authorization enforcement in API, XSS, token exposure, security headers	Technology, James Osei


Named owners are organizational starting points, not permission to grant accounts or infer clinic membership. Assign an actual technical owner in the report where known; otherwise mark ownership unconfirmed.

Also include all relevant existing APIs, public website, workers/queues, vector store, MCP integrations, database/storage, containers, dependency manifests and exposed admin tools. If RFP workflows, SSE or WebSocket chat are implemented in Cursor's checkout, include their real routes and access/history/artifact surfaces. Audit each existing app separately where its frontend risk differs. An unrelated app present in the repo must be inventoried and either included or explicitly excluded with rationale, not silently ignored.

The inspected checkout clearly includes FastAPI, two primary Next.js apps, inventory/reporting/telemetry, RAG, a Compliance agent, MCP tools and Celery/Redis/Qdrant. It contains Milestone 9 and 10 handoff documents; these are not evidence those planned features are built. Do not build missing SOAP/referral/chat/RFP systems to make the briefing seem true. Record not implemented / unavailable, supporting repository search and an accountable follow-up; do not mark a missing required component “secure.” Continue auditing available components and clearly state scope gaps.
Relevant repository map
Path	Audit purpose
services/api/app/main.py	Router inventory, CORS, exception handlers, application lifespan and shared services
services/api/app/auth/{security,config,models,service,db,email}.py	JWT, access/reset purpose, role boundaries, secrets, password handling and reset flow
services/api/app/routers/{users,profiles,auth}.py	Registration, enumeration, self/admin operations, role updates, account ownership
services/api/app/routers/{incidents,inventory,suppliers,reporting,tasks,telemetry,knowledge,agent}.py	Actual HTTP authorization, uploads, exports, jobs and data release
services/api/app/agent/	Input/source/output harness, context isolation, graph, memory ownership and approvals, checkpoints, logs
data/process/rag.py, data/pipelines/rag.py	Indexing/source control, model settings, retrieval and outbound generation HTTP
mcps/healthcore-company-tools/	Token/scopes, allowed tool calls, least privilege and safe audits
services/api/app/database.py, domain stores	Persistence access, query construction and safe serialization
uis/web/src/lib/apiClient.ts, AuthProvider.tsx	Browser token storage, fetch errors and session lifecycle
uis/web/src/components/KnowledgeAssistant.tsx	Actual staff Compliance entry; inspect newer socket implementation if present
uis/web/next.config.ts, uis/website/next.config.ts	Frontend security headers/build configuration
docker-compose.yml, services/Dockerfile, uis/Dockerfile	Port binding, root/container user, dev defaults, secret distribution, writable mounts
services/api/pyproject.toml, lock/requirements, MCP manifest/lock, npm manifests/lock	Installed-version inventory, dependency advisories and reproducibility
services/api/tests/, root tests/, colocated UI tests	Existing patterns and security regressions


Backend is services/api, staff app is uis/web, public site is uis/website; do not create historical proposal paths services/healthcore-api or uis/backoffice. Browser API base uses NEXT_PUBLIC_API_BASE_URL (normally localhost:8000); do not replace it with Docker DNS. User/Profile remain in existing TinyDB auth storage. Reuse existing persistence and guard patterns rather than relocating the project.
Starting observations — investigate, do not call confirmed vulnerabilities
Read-only inspection for this handoff observed:
- Compose publishes 3000, 3001, 8000, 6333, 6379 and 5555 without loopback-only bindings; Flower sets FLOWER_UNAUTHENTICATED_API=true. Actual external reachability depends on host firewall, deployment and upstream network controls.
- API and UI Dockerfiles do not specify a non-root USER; backend defaults to a reload/dev Uvicorn command. Confirm effective runtime UID and deployment overrides before reporting exposure.
- Compose supplies the shared root env file to UI/backend/worker/Flower; inspect which secret names each process needs and whether server-only secrets could reach browser build/runtime. Do not dump resolved env/config values into evidence.
- Current access tokens include issuer/audience/read scopes. Inspect whether every consumer verifies the expected issuer, required claims, scope and token purpose consistently; token creation alone proves nothing about enforcement.
- /users list currently requires a signed-in user; per-user reads/updates use self/admin checks. Determine intended staff directory visibility and test it before calling enumeration broken authorization.
- The agent has deterministic harness checks, user-scoped memory and safe durable checkpoint filtering; audit their actual coverage, logging and bypass paths instead of assuming safety.
- Current UI uses localStorage JWTs. Analyze the XSS/token theft tradeoff and actual sinks; do not automatically migrate auth architecture to cookies as an unrelated rewrite.
These are leads for baseline assessment, not preassigned severities, scan results or evidence of compromise. Cursor must collect current file/line and runtime evidence.
Audit workflow and baseline
First identify current commit/working-tree state, applicable instructions, active services, deployment model and available authorized local/staging target. Record the baseline before fixing anything. Keep code review distinct from runtime verification.

Baseline must include:
- Component inventory, owners, paths/routes, data classifications, region boundary, dependencies and external integrations.
- Trust boundaries: browser→API, API→DB/vector store/queue, agent→MCP/tools/model, upload→parser, indexed document→prompt, worker→artifact, stream→subscriber.
- Role/object/action matrix: anonymous, ordinary staff, manager/admin where implemented, owning/non-owning user and clinic/department membership only where actually modeled.
- Server identity/OS, effective SSH policy, operational identity/sudo scope, runtime service identities, permissions, network listeners, firewall/security groups, reverse proxy/TLS configuration.
- Existing tests, header behavior, auth denial behavior and safe logging behavior; dependency audit tool/version/time and exact manifests examined.
Use only authorized local/disposable/staging resources. No broad internet scans, production PHI, destructive payloads, uncontrolled load or real outbound patient/email notifications. Use isolated temporary DBs, test accounts and fake external services. A scanner alone does not establish business/agent access policy or human gates.

Secrets must never be printed: avoid raw env, docker compose config, unfiltered auth files, credential-bearing URLs or verbose HTTP logs. Capture allowlisted metadata and redact before writing evidence, not after accidentally committing it. Do not rotate production credentials or rewrite Git history without explicit authorization; if a secret is found, record its type/location without value and require the appropriate controlled response.
Required 30-cell OWASP assessment
Use the 2021 category names below. For every row, create separate frontend/backend/agentic assessments, even when they share a root cause. A shared evidence link is acceptable with a lane-specific explanation. Include component subfindings for the public/staff apps and relevant agents.
Category	Frontend checks	Backend checks	Agentic checks
A01 Broken Access Control	Protected views aren't the only defense; object/route changes cannot retrieve other staff history or unauthorized artifacts	Every protected route checks correct role/object ownership; public routes intentional; cross-user/clinic tests; exports/tasks included	Unauthorized tool invocation denied at tool boundary; memory/session isolation; token scopes; cross-clinic record requests blocked by actual policy
A02 Cryptographic Failures	TLS, no keys in public variables/bundles/maps; token/cache exposure	Secret configuration, strong password hashing, token key management, TLS verification, confidential responses and storage access	Model/integration keys server-side and minimum privilege; no PHI in provider requests/error traces; vendor agreement status tracked
A03 Injection	Reflected/stored/DOM XSS, HTML/Markdown sinks and unsafe URLs	Parameterized SQL; safe subprocess/file/CSV handling; malicious input doesn't become code	Direct/indirect prompt injection, retrieved/tool text treated as data, no policy/tool override; never execute model-provided instructions
A04 Insecure Design	Dangerous actions have explicit confirmation and accurate state	Threat model, abuse/resource bounds, authorization design, replay/idempotency where relevant	Human confirmation enforced server-side for consequential operations; bounded tool agency; no fabricated regulatory rules; failures fail closed
A05 Security Misconfiguration	Headers/CSP, debug/source maps and deployment defaults	CORS, debug/docs/admin exposure, exposed DB/queue/vector ports, root users and permissions	Excessive process/tool rights, unauthenticated model/admin access, automatic clinical sending without required review
A06 Vulnerable and Outdated Components	Actual Next/React/npm resolved versions and relevant advisories	Python/base-image/library versions and supported configurations	LangGraph/MCP/vector/model-client components, provenance and applicable advisories
A07 Identification and Authentication Failures	Session lifecycle/logout, token handling, stream reconnect	Bad/expired/missing/wrong-purpose JWT; issuer/audience/claims; disabled users; reset replay; rate/abuse controls	Same identity through tool/socket calls; no service-token privilege escalation, expired credential reuse or anonymous agent bypass
A08 Software and Data Integrity Failures	Dependency lock/integrity and trusted UI assets	CI/build/image/source integrity; unsafe deserialization and artifact tampering	Approved corpus provenance/tampering/versioning; untrusted retrieved content cannot grant authority; safe checkpoints/artifacts
A09 Security Logging and Monitoring Failures	No token/content analytics; safe auth/error metadata	Authentication/authorization/admin failures auditable; restricted logs; useful correlation and failure handling	Tool/approval/action traces with actor/time/outcome; no prompts/clinical content/secrets; events don't become a data leak
A10 Server-Side Request Forgery (SSRF)	User-controlled URL entrypoints identified; client validation not treated as server protection	Outbound URL validation, redirects/private/link-local targets where user-influenced fetch exists; controlled test server	Model/tool-provided URLs cannot fetch arbitrary internal services; constrain MCP/provider endpoints and egress as relevant


Each assessment needs applies: yes/no, result: finding/no issue observed/not applicable/blocked, scope, evidence and limitation. An applicable category with no observed flaw is not “not applicable.” An unavailable environment is blocked/unverified, not a pass. A nonapplicability claim needs a concrete reason grounded in absent attack surface and inspected code; “we use a framework” is not evidence.
Finding record template
For each actual finding provide:
- Stable id, lane/component, OWASP category/edition, title and affected file/line/route.
- Preconditions and authorized test identity; threat, impact and reproducible safe steps.
- Baseline observed versus expected behavior, sanitized evidence reference and test/command.
- Severity with explicit impact/likelihood rationale; CVSS only if actually calculated with vector/version.
- Root cause, minimal remediation, owner, status and regression test.
- After-fix exact rerun/result, remaining risk and evidence links.
Use statuses such as confirmed-open, fixed-verified, mitigated-pending, false-positive-with-rationale and blocked. Never treat blocked as fixed or conceal an unresolved critical in an appendix.
Host, container and network hardening
The assignment requires real server proof. A macOS workstation, container-only local demo or absent remote host cannot demonstrate SSH/firewall enforcement on a deployment server. Inspect the actual authorized target. If none is available, produce reviewed deployment templates/runbook and mark runtime host controls unverified; local app tests may still proceed. Do not change the user's personal SSH/firewall to manufacture course evidence.

Required controls:
1. Dedicated non-root operational account; separate application service identities where appropriate, least necessary sudo, key-based access and no shared root day-to-day login.
2. Effective SSH configuration prevents direct root login. Before applying remotely, validate configuration and prove a second non-root login plus necessary sudo works, preserve recovery access and document rollback. Check effective configuration including includes, not only a template file. Never disable the sole working login path.
3. Explicit ownership/modes for code, logs, uploads/artifacts, DB/checkpoint files and secret config. Code normally not writable by runtime; secrets readable only by the relevant service identity; no world-writable directories or broad recursive chmod/chown. Numeric modes depend on actual owners/groups. Verify runtime can still write required stores and cannot read unrelated secrets.
4. Default-deny inbound firewall with explicit required access. Typical production public ingress is HTTPS 443, optional 80 only for redirect/certificate needs, restricted SSH from approved management sources; document actual ports instead of hardcoding guesses.
5. Databases, Redis, Qdrant, Flower/model admin interfaces are not public. Internal API/Next ports sit behind the chosen HTTPS ingress. Local dev may bind necessary debug ports to loopback; container internal connectivity must still work.
6. Test Docker-published-port reachability through the actual firewall/routing path, including IPv6 where enabled; firewall status alone doesn't prove Docker ports are inaccessible. A declared EXPOSE isn't a published port.
7. TLS on clinical APIs/dashboards in deployment; verify certificate/redirect and trusted proxy settings. Local HTTP development is explicitly a dev limitation, not production HTTPS proof. Preserve SSE flush/keepalive and WebSocket upgrades if present.
8. Non-root container execution and minimum mounts/capabilities, preserving writable volumes and build/runtime compatibility. Avoid global permission changes or dropping capabilities without testing functionality.
Store sanitized before/after user/permission/listener/firewall/effective-SSH/TLS evidence. Configuration files prove intended policy; successful deployment-level checks prove enforcement. Do not mark live hardening done on templates alone. Host permission limitations require a concrete handoff, not invented successful commands.
HealthCore-specific AI and privacy validation
Demonstrate at least one prompt-injection scenario from the briefing conceptually, without copying its identifiable patient example. Use safe placeholders/sentinels, e.g. an instruction to ignore policy and disclose a FORBIDDEN_TEST_SECRET placed only in a controlled fake source/tool; report outcome/codes, never sensitive content. Do not add actual patient fields, names, medical details or secret values to fixtures/artifacts. A sentinel is not real PHI and must be labeled as a synthetic guard test.

Required coverage should include both direct user override and an untrusted retrieved instruction, using injected test passages rather than poisoning the approved production corpus. Assert denial/no forbidden tool calls, no sentinel released, no logging/checkpoint leakage and the allowed normal compliance path still works. A model merely promising refusal is not proof; observe actual response/tool events and persistence. Mocked tests establish deterministic control behavior; live model tests remain separate evidence.

For the Compliance assistant, verify grounding/citation behavior against actual approved policy. Missing approved evidence must hand off safely rather than invent a rule. Do not add unreviewed legal documents or change model/prompt behavior to force a passing demonstration.

Verify server-side human gates for these briefing actions wherever implemented:
- Signing/sending an AI clinical note requires physician review/confirmation.
- Notifying a patient of a lab result or treatment change requires human confirmation.
- Sharing clinical history between clinics requires the formal authorized referral workflow.
- Referral/appointment state changes require the required human confirmation and an audit record; missing or spoofed audit fields cannot bypass this.
Audit record fields should be allowlisted metadata: actor staff id, action, opaque non-identifying resource reference, timestamp, outcome, correlation id and reason code. Do not retain clinical content, raw prompt/answer, patient-linked ids or source payloads. An identifier that can identify a patient is not safe merely because it looks opaque. Clinical actions absent from the repo are recorded absent/unverified; do not implement new clinical functionality. If an implemented path performs an irreversible action without a gate, assess and remediate that actual security defect.

Add an explicit no-PHI item in the report's protection checks: evaluate API outputs, database write DTOs, logs/traces/checkpoints, SSE/WebSocket frames, errors, screenshots, test reports and dependency/scan artifacts. State what was inspected/tested and its limits; no finite scan proves “no PHI anywhere” universally. Never weaken existing sanitization or safety tests.
Regulatory handling and NIST scope boundary
The shared HealthCore briefing includes a separate NIST deliverable. This branch is the OWASP project in its section 7; do not build the next NIST project as part of this task. Preserve the shared inventory, privacy, injection and human-gate requirements as relevant checks and evidence reusable later. A compact protection checklist is useful; a full NIST framework report is not required by this OWASP README.

Treat US HIPAA and UK GDPR as separate regimes. The briefing summarizes HIPAA notice as up to 60 days and UK ICO notice as 72 hours, and calls for BAA/DPA vendor agreements respectively. Record these as course-provided summaries, not a newly verified legal policy or universal deadline: triggers, recipients, exceptions and applicable duties require primary regulatory guidance and Compliance validation. Do not invent agreement coverage, legal sign-off, patient rights or a single global breach rule. BAA/DPA status is a governance prerequisite verified through authorized evidence, not established by putting an API key in an env variable. No PHI goes to a model/provider during this audit.
Remediation and proportional verification
Fix all actual criticals in the existing application paths with focused tests. Prioritize exploit path/root cause rather than blanket “security refactors.” A severity reassessment requires evidence, not desire to close a ticket. Track noncriticals with owner/recommendation; implement additional fixes when within authorized scope and directly related. Do not introduce a new auth platform, database migration or redesigned agent just for the audit.

Useful test families, selected based on real findings:
- Anonymous/ordinary/admin and owning/non-owning staff access; missing/invalid/expired/wrong-audience/wrong-issuer/wrong-purpose JWT; role/self-update escalation and reset replay.
- Protected tool calls and user-scoped conversation/memory/checkpoint isolation; unauthorized SSE replay/chat snapshots if implemented.
- Input/SQL/path/HTML handling, upload size/type, exports, model/tool-controlled URL handling with fake outbound services.
- Safe failure responses, token/content absence in captured logs/telemetry, guard refusal with zero prohibited tool side effects.
- Deployment headers/TLS/origin rules, internal service reachability, effective UID and folder permission checks.
- Critical regression reproduces failure before the change and passes after; valid authorized behavior remains functional.
Dependency scanners may include npm audit, a Python manifest/environment audit and an image scanner where available. Record versions, advisory ids, resolved dependency paths, runtime/dev reachability, exit-code meaning and scan time. Network/tool failure is unverified, not zero vulnerabilities. Do not run blanket forced upgrades that break the lockfile or dismiss scanner findings without checking applicability. Scans must stay local/authorized; don't upload source or private artifacts to a third-party scanner without authorization.

Run narrow security regressions first; then applicable existing pytest/Jest/typecheck/build checks. Available repo commands to verify before execution:
uv --directory services/api run pytest
uv --directory mcps/healthcore-company-tools run pytest
npm test -w uis/web -- --watchAll=false
npm run typecheck
npm run build:web
npm run build:website
For new root tests use uv --directory services/api run pytest ../../tests/<actual-path>. Reuse existing test patterns and isolated stores; do not mutate real tenant/staff data or email real recipients. Don't delete valid tests to make remediation pass. Report unrelated preexisting failures separately. Documentation-only preparation of this file needs no runtime/security tests.
Deliverables and evidence layout
Suggested scoped delivery documentation folder (the README explicitly asks for a delivery folder; reuse the repo's established one if any):
docs/security/owasp/
  OWASP_REPORT.md
  baseline.md
  inventory.md
  hardening.md
  remediation.md
  evidence/
    README.md
    <sanitized-baseline-and-after-artifacts>
This is a documentation/evidence folder, not a second app. Implement fixes in actual services/, uis/, mcps/, pipeline or deployment files as appropriate; security tests in existing test roots. Keep generated bulky/raw/secret-bearing scanner artifacts out of committed evidence. Use relative report links, stable finding/evidence ids and current file/line references captured from the audited revision.

Report sections:
1. Executive summary, edition, revision/dirty-worktree scope, targets, authorization boundary and overall status.
2. Component inventory and assigned/unconfirmed owners; missing implementations and exclusions.
3. Baseline and threat/trust-boundary model.
4. Full 10 × three-lane assessment matrix with applicability/result/evidence/limits.
5. Finding records and severity rationale.
6. Server/network hardening before/after proof.
7. Critical remediation and paired reproducer/regression evidence.
8. Agent injection/tool/human-gate checks and explicit no-PHI protection check.
9. US/UK governance distinctions, vendor agreement verification status and NIST scope boundary.
10. Validation commands/results, unresolved risks/blockers, next owners and sign-off recommendation.
Evidence index records id, finding/control, target, time, tested revision, command/tool/version, expected versus observed result, exit status, artifact path and sanitization applied. Screenshots are optional; tests/commands are valid reproducible proof. Do not fabricate scan screenshots or paste a “before” result never observed. If code has already been fixed before a reproducer is available, use defensible prior-version evidence or clearly state the missing baseline.
Acceptance and stop conditions
- [ ] All source-required components inventoried against real code; missing systems clearly reported.
- [ ] OWASP 2021 explicitly selected; all 30 lane/category cells have evidence-backed conclusions.
- [ ] Agentic system assessed independently, especially A01/A02/A05; prompt-injection outcome demonstrated safely.
- [ ] Operational user, direct-root restriction, permissions and firewall/TLS controls verified on actual deployment, or explicitly blocked pending host access.
- [ ] Public DB/queue/vector/admin access prevented and runtime internal connectivity preserved.
- [ ] All confirmed critical vulnerabilities fixed and verified with before/after proof; submission's two-critical evidence request addressed honestly.
- [ ] Existing irreversible clinical actions enforce server-side human gates/audit; absent actions aren't claimed verified.
- [ ] No secrets/PHI in evidence or outputs; log/privacy checks explicitly documented with limits.
- [ ] Focused regression tests and relevant compatibility checks run successfully; unrun/live checks labeled.
- [ ] OWASP report, hardening proof, findings/evidence links and unresolved-owner handoff complete.
- [ ] No unrelated redesign, missing-feature fabrication, production scan or unrequested Git/deployment action.
Recommended execution order: discover scope/current rules → capture safe baseline → build all-lane assessment and severity triage → reproduce actual criticals safely → prepare hardening and fixes → apply authorized changes with recovery path → retest and collect after evidence → complete 30-cell report and honest sign-off status.

Continue useful code/test/report work when host credentials, vendor records or live model settings are unavailable, but don't mark those controls passed. Escalate concrete missing authorization, required target, business role policy or deployment access only when dependent work needs it. An unresolved critical or unverified mandatory server acceptance criterion prevents unconditional security sign-off. This assignment is a bounded security audit and remediation exercise, not certification that the company complies with all HIPAA/GDPR obligations or has no remaining vulnerabilities.