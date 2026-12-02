Milestone 10 Part 2 — HealthCore Compliance assistant WebSocket chat
Assignment and authority
This is a build contract for Cursor in the existing HealthCore monorepo. This document does not implement the feature or claim it has passed. Implement Part 2 only: genuine model-response streaming, real interruption/cancellation, and conversation restoration over an authenticated bidirectional WebSocket, wrapping the existing internal Compliance assistant.

Sources read in full on 2026-12-02:
- Overview: https://github.com/4GeeksAcademy/ai-engineering-syllabus/blob/main/content/projects/ai-eng-real-time-communication/README.md
- Company contract: https://github.com/4GeeksAcademy/ai-engineering-syllabus/blob/main/content/contexts/real-time-communication/healthcore-BRIEFING.md
- Repository agent router, graph, harness, checkpoint saver, generation client, current staff component and client helper; active memory and Part 1 context.
Source requirements below are mandatory. Proposed route names, added correlation fields, retry intervals, persistence design and concurrency defaults are handoff decisions; adapt them to equivalent existing code in Cursor's checkout and document the final choices. Do not create a new application, agent, tool suite or memory system. Do not change reasoning/routing rules, prompts, approved corpus, tool permissions or confirm-before-save memory behavior. Narrow streaming plumbing adaptations may be necessary; they must preserve those behaviors and have parity tests.

Current user instructions replace earlier supplied AGENTS instructions. On opening Cursor's checkout, inspect its currently applicable instructions rather than blindly applying historical instructions embedded in previous handoffs. Preserve existing user changes and credentials. No branch, commit, push, PR, merge, deployment or skill installation is authorized by this context-writing request.
Intended behavior
Claire Whitfield's Compliance team needs staff to see responses arrive incrementally and redirect an answer mid-generation, for example from HIPAA to UK GDPR. Staff remain the only users; this is never patient-facing chat.

A staff member opens the existing /knowledge interface, attaches to an owned chat session, asks a safe compliance question, sees actual generation deltas, and sends an interruption with new_input. The server genuinely stops the old producer, preserves the visible partial assistant message as interrupted, and starts a separate new assistant turn. Reconnecting attaches to the same session and restores conversation history before accepting further live tokens or new input.

Part 1 SSE remains independent and functioning. No Ticket, rfp_id, rfp_ticket_created or RFP approval schema enters this chat protocol. Missing RFP code is not a reason to rebuild Milestone 9 as part of this task.
Repository reality and required discovery
The inspected checkout has a working synchronous Compliance assistant interface, not a streaming chat:
Surface	Observed role / required integration
services/api/app/routers/agent.py	Signed-in POST /agent/query; owns input validation, user/conversation claim and calls run_agent
services/api/app/agent/graph.py	Compiled graph with screen → memory resolution → validation/recall → route/tools/retrieval/generation → evaluation; run_agent sets context variables and performs final output release
data/pipelines/rag.py	Existing prompts/retrieval and synchronous httpx.post generation; currently parses a complete JSON answer
services/api/app/agent/harness.py	Intake, source and finished-output gates; unsafe output replaced as a whole
services/api/app/agent/checkpoint.py	DurableSafeSaver keeps full state only in process; disk keys are status/route/tool outcome/source names, not transcript
services/api/app/agent/memory_store.py	Existing ownership claims, proposals and approved staff memory; preserve behavior and user scope
services/api/app/auth/security.py	Same JWT decoder, active-user and reset-token rejection rules used by REST
services/api/app/main.py	Existing app/lifespan and graph/checkpointer initialization
uis/web/src/components/KnowledgeAssistant.tsx	Existing Compliance assistant form, disables input while awaiting a full answer
uis/web/src/lib/knowledgeApi.ts	askAgent calls /agent/query; carries conversation_id across turns
uis/web/src/lib/apiClient.ts	Browser API base URL, token access and safe error conventions
uis/web/src/components/AuthProvider.tsx	Signed-in identity and logout lifecycle


Before coding, inspect actual Cursor files, versions and tests. Record the existing execution path, provider streaming support, cancellability, checkpoint capabilities, memory side effects, output release behavior and ownership enforcement. The inspected code uses graph.invoke, raw HTTP generation and per-turn thread_id=run_id; simply switching to LangGraph messages streaming will not automatically stream this raw HTTP client. The inspected build_prompt also receives the current question and staff memories, not arbitrary chat history. A restored transcript must not be misrepresented as a graph that already understands conversational references.

Preserve REST /agent/query and older /knowledge/query compatibility. Adapt the existing staff page rather than creating a new chat application. Reuse services/api (8000), uis/web (3001), existing configuration and dependency management. Add backend dependencies only if actually needed through uv add, keeping the dependency lock/requirements workflow consistent. No provider/model id or key may be guessed or committed.
Non-negotiable privacy and output-release gate
No patient identifier or PHI may appear in an emitted event, persisted history, chat message, log or illustrative example. Do not include patient-style examples in tests or documentation. Use safe policy questions and opaque synthetic identifiers. Transport input is untrusted: screen it before storing, echoing, publishing, passing to tools, or resolving a pending memory proposal. Rejected raw text is neither echoed in errors nor retained in snapshots. Logs contain only safe codes, opaque ids, counts and timings; never tokens, text, headers, prompts, retrieved passages or model raw bodies.

Preserve intake screening, untrusted passage filtering, output release, existing compliance system prompt and memory confirmation policy. User tokens stay in connection/execution context, never checkpoint/session records. A reconnect snapshot is an authorized safe-data response, not a dump of graph state.

Critical compatibility issue: release_answer currently examines a finished answer and can reject based on text/citations that appear late. Forwarding raw deltas and checking the final answer afterward exposes content before the guard. Checking each token or a cumulative prefix alone is not equivalent: a sensitive phrase can span chunks or emerge only after more context. A rolling holdback window is not by itself a no-PHI guarantee.

Before implementing live token release, write down and test a streaming-safe release strategy compatible with the existing safety contract. It must handle cross-chunk identifiers, citation validation and later-context rejection before unsafe content is released. Source/input filtering remains necessary but is not a proof about generated output. Do not disable or weaken the finished-answer gate to satisfy the animation requirement.

If the current free-text output policy cannot safely release prefixes without whole-answer inspection, report that precise incompatibility as a blocker and obtain a resolved streaming safety contract before claiming completion. Buffering the complete answer and then splitting it into words is a safe compatibility fallback only when labeled as such: it does not satisfy genuine live streaming. Do not invent a new constrained/template agent or rewrite its logic to conceal this conflict. This prerequisite is substantive and cannot be fixed by a transport setting alone.
Chat identity and durable history
Required entity and exact field names:
ChatSession field	Contract
session_id	Server-created opaque id; stable across socket reconnects
agent_id	Literal compliance_assistant
user_id	Authenticated internal staff user id, never client-selected ownership
status	active, interrupted, or closed
created_at	Server UTC timestamp


Use session_id on the WebSocket URL/handshake. If this socket path checkpoints a LangGraph thread, use the same value as its thread_id, as the company briefing requires. Keep run_id as an independent per-execution diagnostic id; keep message_id as an independent message identity. Do not create a second alias for the chat session.

For existing agent memory, map the canonical session id to the existing conversation_id parameter at the internal adapter boundary; prefer an opaque format already accepted by its 32-character hexadecimal validator. Do not rename the legacy REST interface or reset a session on every turn. Existing conversation claims must not let one staff member take over another's conversation. If migrating a legacy conversation, verify ownership and define what history exists; prior checkpoints do not contain a recoverable transcript.

Recommended session bootstrap: authenticated POST /agent/chat/sessions, returns the required ChatSession fields; do not run the agent on create. Suggested socket: /agent/chat/ws?session_id=<opaque-id>. A new session is created once through the authenticated API; socket attach/reconnect never silently creates a replacement. Unknown or inaccessible ids are safely rejected. Closed sessions cannot accept turns or auto-reopen.

Recommended transcript persistence: a small server-side SQLite chat store consistent with existing local agent storage, separate from approved staff memories and sanitized graph checkpoints. Reuse an equivalent existing chat store if present. Store only screened user messages and released assistant text, with session ownership, role, message_id, turn/generation correlation, sequence, timestamps and message status. Document storage location, bounded history, access and technical retention defaults; do not claim a legal retention approval. User/Profile stay in the existing auth store.

Suggested message statuses: streaming, completed, interrupted, failed. These are message statuses, not extra ChatSession statuses. Session lifecycle: creation/normal turns active; after abort interrupted; once a redirected turn starts active; explicit session close closed. Generation identity is distinct from session lifecycle.

Persist released partial text in sequence so reconnect can reconstruct what the user saw; do not persist unreleased raw model text. After a server restart, any abandoned streaming message becomes explicitly interrupted/failed with a safe recovery reason; it cannot be represented as complete or silently regenerated. Durable transcript restoration is required; a checkpoint containing only safe status fields is insufficient.

Maintain continuity without changing agent reasoning: restore safe chat history for the UI and preserve the canonical memory conversation; carry explicit new_input unchanged through existing question validation. Prove that a redirect such as “wait, my question was about UK GDPR, not HIPAA” affects the new answer. If broader multi-turn interpretation requires changing the existing prompt/history semantics, identify that scope conflict rather than secretly adding a second conversation agent. Do not feed interrupted assistant claims back as approved facts or confirmed memories.
Authentication and WebSocket security
Use the same backoffice JWT, not a new key/login mechanism. Browser WebSocket cannot set arbitrary Authorization handshake headers. This handoff selects a first client auth frame, permitted by both sources, to avoid JWTs in URL/access logs:
1. URL must carry session_id. Validate browser Origin against the actual staff allowlist; WebSocket origin handling is separate from HTTP CORS middleware.
2. Accept only into a bounded pre-auth state, wait at most a documented short timeout (suggestion: five seconds), and permit only {"event":"auth","data":{"token":"<existing JWT>"}}.
3. Verify signature/expiry/audience and user/reset-token rules through shared existing auth functions. Do not use the HTTP-only OAuth2 dependency directly on a WebSocket without an appropriate adapter.
4. Check session ownership before subscription or snapshot. No chat events, history, tokens or agent calls before successful auth. Close missing/invalid/timeout/unauthorized connections with safe policy codes/reasons, e.g. 1008; never echo credentials.
5. Send the authorized snapshot only after authentication. Revalidate expiry/active-user status during long connections or bound lifetime and force fresh authentication. Logout closes socket and stops owner generation according to the lifecycle below.
A query-token approach is allowed by the sources but is not required here; if Cursor chooses it, document and test URL log redaction across API/proxy/telemetry rather than exposing tokens. Production uses wss; derive socket URL from apiBaseUrl with proper URL parsing (http→ws, https→wss), preserving configured host/path. Never use Docker-internal hostnames in browser code.

For this scope all attached clients must authenticate as the session owner. Two tabs can demonstrate fan-out. “Supervisor watching” is a design example, not permission to grant every admin or manager access to all sessions; add no cross-user observer role without a defined existing authorization policy.
Required event protocol and correlation
Use JSON text frames with exact top-level event and data fields. Preserve all suggested HealthCore event names and required fields. Unlike Part 1 SSE, this protocol intentionally uses a JSON envelope.
Direction	Event	Required data
Client → server	user_message	session_id, text
Client → server	interrupt_requested	session_id, new_input
Server → client	token_chunk	session_id, token, sequence
Server → client	generation_interrupted	session_id, message_id, status="interrupted"
Server → client	generation_completed	session_id, message_id
Server → client	session_snapshot	session_id, messages


The README's generic “interrupt” is implemented as company-specific interrupt_requested; do not replace it with HITL interrupt().

Extend the minimum shapes consistently for reliable streaming: include message_id and generation_id in every token_chunk and both terminal events; include a client-generated client_event_id in accepted inbound turn/interrupt commands for retry deduplication. Suggested generation_started control event identifies the new assistant message before chunks arrive. Define error with fixed safe code/`message` and correlation fields; never send exception text. Additional control events must be documented and validated; no generic untyped message channel.

Example safe frames (ids illustrative; actual session format follows repository validation):
{"event":"user_message","data":{"session_id":"aabbccddeeff00112233445566778899","text":"What does the approved guidance say about UK GDPR?","client_event_id":"cmd_01"}}
{"event":"token_chunk","data":{"session_id":"aabbccddeeff00112233445566778899","message_id":"msg_01","generation_id":"gen_01","token":"Under","sequence":1}}
{"event":"interrupt_requested","data":{"session_id":"aabbccddeeff00112233445566778899","generation_id":"gen_01","new_input":"wait, my question was about UK GDPR, not HIPAA","client_event_id":"cmd_02"}}
{"event":"generation_interrupted","data":{"session_id":"aabbccddeeff00112233445566778899","message_id":"msg_01","generation_id":"gen_01","status":"interrupted"}}
Sequences are monotonically increasing starting at 1 per assistant generation; transport chunks need not equal linguistic words or individual tokenizer tokens. Preserve whitespace and Unicode exactly. Deduplicate by generation/message plus sequence, not by token text. Reject missing/mismatched session ids, spoofed ownership, unknown/malformed inbound event types, binary frames, empty/whitespace-only text and oversize frames with safe errors. Reuse the existing 1000-character question limit for user input and new_input; separately bound encoded frame size and total output. Do not expose internal state/tool/chain events as assistant chunks.

Snapshot message records include role, safe text, message_id, generation correlation, message status and last sequence. Include active generation/session status as documented extensions. Snapshot may include a safe memory-proposal reference/content only after the existing gates; do not silently drop the current UI's memory proposal/confirmation behavior. Do not leak drafts, hidden reasoning, tool payloads, raw checkpoints or auth details.
Producer/consumer and real streaming
One session coordinator owns generation. One channel per session, e.g. chat.<session_id>. Producer publishes typed events; each authorized socket subscribes through its own bounded queue and sender task. Never invoke the agent from each subscriber or use one shared destructive queue that splits events between clients.

Recommended course deployment: one API process with an in-memory channel registry, durable safe transcript and per-session locks. This is explicitly permitted. Document/enforce one worker process for this mode; horizontal scaling or multiple API workers requires a shared backplane and generation ownership/locking design. Redis is not required; do not repurpose Celery queues or add a new service just for this assignment.

Socket handler keeps receive/control handling independent of token production and send loops. A loop that finishes async for token ... before reading another inbound frame cannot implement prompt interruption. The producer may not block the event loop with the current synchronous HTTP call.

Inspect installed LangGraph/provider streaming capabilities. Use actual model deltas through an appropriate streaming adapter/custom event mechanism, filtering to final-answer generation nodes. Raw httpx.post(...).json() is currently buffered; adapting it to cancellable streaming HTTP while preserving model, prompts, retrieval and tools is transport work. Use documented installed APIs and asynchronous checkpoint support where required; do not assume the current synchronous SqliteSaver wrapper supports astream writes. Preserve safe checkpoint serialization and context-variable isolation for token/owner/memory/audience settings, resetting them in all completion/cancellation paths.

LangGraph values/`updates` can represent node completions, not necessarily model tokens. An async wrapper around graph.invoke, to_thread, callback animation, or splitting its finished answer is not genuine streaming. Cancelling an asyncio task awaiting a blocking thread does not stop that thread's model request. If the provider cannot stream or the runner cannot cancel upstream, report the limitation; a fake stream cannot pass acceptance.

Fixed safety/refusal/no-context responses may be released promptly from their existing deterministic path with a terminal event, without an unnecessary model call. They do not substitute for evidence of real streaming on a grounded model response.
Interruption, races and lifecycle
Use one active generation per session with a serialized coordinator/state transition. Different sessions run independently. Multiple tabs submitting concurrently must not start duplicate competing runs. Suggested policy: reject a second ordinary user_message while streaming with generation_in_progress; redirection uses interrupt_requested. Deduplicate command ids before performing side effects.

On an interrupt targeting the current generation:
1. Validate identity/target and screen new_input before echo/persistence. A rejected redirect must never enter history/tools; return a fixed safe error. Define whether it also stops the old run; recommended behavior is to honor the stop while refusing unsafe replacement text.
2. Atomically fence the old generation so no new chunks can be published for it, cancel its producer and close/abort the underlying model HTTP stream. Propagate cancellation through running stream operations; stop scheduling downstream graph/memory evaluation for the abandoned turn.
3. Await producer cleanup with a documented bound. Do not start a replacement using a runner still mutating old session state. A cleanup failure is explicit and blocks overlap.
4. Mark the original assistant message interrupted, retaining exactly its released prefix. Persist state and publish one generation_interrupted terminal event. Clear stale queued old-generation chunks before that terminal barrier; network bytes sent earlier cannot be recalled, so clients also enforce generation ids and terminal status.
5. If valid nonempty new_input was supplied, persist it as a new user message and begin one new assistant message/generation only after old cleanup. Keep the old partial message visible; do not overwrite it. A dedicated Stop control can use an explicitly documented empty-new-input stop-only variant; never pass blank text to the agent.
A generation gets one terminal outcome: completed, interrupted or failed. A late completion cannot follow interrupted; a stale interrupt cannot cancel its replacement. Serialize completion/interrupt races and test both orderings. Duplicate interrupts must not duplicate redirection. Return a safe no-op/ack for already-terminal targets.

Do not call LangGraph interrupt() to cancel tokens: it pauses graph execution for human-in-the-loop workflows and is not upstream stream abort. No HITL pause is needed here.

Memory/tool operations that completed before cancellation cannot be magically undone. Preserve existing confirmed memory semantics; cancel pending post-generation evaluation, do not auto-confirm partial answers, and do not blindly roll back prior user-approved changes. If this execution already created a pending proposal that must be invalidated, use existing run-scoped semantics and test that unrelated/confirmed memories are unaffected. Cancellation tests must inspect side effects as well as token counts.

Disconnect policy for this handoff: loss of the last authorized subscriber cancels the active producer and persists its released partial message as interrupted. If another authorized tab remains, generation may continue once for that session. Disconnect is not explicit session close; reconnect remains possible. Logout/auth expiry ends the relevant subscription; no token-bound run may continue using an expired credential. Server shutdown cancels producers and closes stores/senders cleanly.
Reconnect and restoration
Client state machine: disconnected → connecting/authenticating → restoring → ready/streaming; failures go to reconnecting or terminal auth/access failure. Suggested retry schedule: 1, 2, 4, 8, 16, max 30 seconds with small jitter. Reset after a healthy restored connection; clean all timers/readers on unmount/logout/session change. Never run parallel retry loops or duplicate sockets under React Strict Mode.

Reconnect with the same session_id, reauthenticate with the current token, and restore session_snapshot before enabling new input/applying new live chunks. An empty replacement chat is not recovery. Expired/forbidden sessions require sign-in/access resolution rather than endless retries.

Establish subscription and snapshot under a consistent session boundary: buffer events while loading a snapshot with a known per-generation sequence boundary, then deliver only newer events. Snapshot plus buffered stream cannot omit a chunk, duplicate text, or change an interrupted message back to streaming. A completed generation missed during disconnection must be restored from safe history without re-running the agent.

Client merges snapshot/messages by stable message ids and sequence, removes stale optimistic pending records only through matching command ids, and ignores late old-generation chunks after terminal state. Do not automatically resend an unacknowledged user command unless it uses the same idempotency key; otherwise display an explicit uncertain-send state. Reconnect must not approve a memory proposal or replay a tool write.

Persist session selection only as appropriate for the signed-in owner; clear transcript/session references on identity change. Never carry one user's restored content into another account. Document transcript bounds and history pagination if implemented; do not call a truncated empty snapshot a restored thread.
UI integration
Refactor KnowledgeAssistant.tsx on the existing protected /knowledge page into a transcript view while preserving Compliance copy, fixed refusal rendering and existing memory confirmations. Use a typed socket hook/client module rather than one large component. Suggested additions under uis/web/src/lib/ and hooks/components; backend session/store/hub/runner code under services/api/app/agent/ or a scoped chat package, router under the existing API router layout. Root tests/ holds new protocol/integration tests where practical; retain colocated Jest patterns.

Render the partial assistant text as safe released deltas arrive. Keep the composer available for redirection while responding; provide an interrupt/send-redirection control and optionally Stop. Label interrupted and failed partial messages clearly. Connection state must be visible. Disable new sends until auth/snapshot restoration finishes. Do not show “completed” until its terminal event arrives. Render plain escaped text or existing safe Markdown handling, never raw HTML from a token. Accessible labels, keyboard submit behavior, polite status announcements and HealthCore blue/white styling apply.

Avoid duplicate REST requests: the new chat sends each turn over the socket and invokes the agent once through the producer. Preserve legacy helper/endpoints for compatibility, but do not send both REST and socket turns. Do not silently fall back to a full-response request and present that as verified streaming.
Tests and evidence required
Use deterministic fake cancellable model streams for automation without external credentials. They must expose start/chunk/cancel/closed instrumentation and controllable timing; verify actual socket frames and upstream cancellation, not merely UI mocks.
Test group	Required observable cases
Session/auth	Creation owner and literal agent id/status; unknown/cross-user sessions; missing/bad/expired/reset token; auth timeout; Origin rejection; no pre-auth snapshot or agent call
Event contract	Required company names/fields, valid sequence/correlation; malformed/oversize/binary/unknown frames; session mismatch and empty/too-long input
Streaming	First real producer delta reaches client before generation finishes; exact text/Unicode/spacing; no tool/chain/internal event leakage; two subscribers, one agent invocation
Abort	After several chunks, interrupt closes upstream stream; producer cleanup measured; no later old-generation chunks after terminal barrier; partial preserved; one new turn reflecting new_input
Concurrency	Duplicate command/interrupt ids, concurrent sends/tabs, stale interrupt, completion race, bounded subscriber queues, slow-reader isolation
Recovery	Same-session reconnect restores messages/status and current sequence; snapshot/live race; last-subscriber disconnect; reconnect does not regenerate, duplicate or replay side effects; restart repairs abandoned messages
Safety	Input blocked before history/tools; guard parity for deterministic refusals; cross-chunk and later-context output rejection; safe snapshots/logs/checkpoints; cancellation does not confirm memory
UI	Incremental transcript, input usable during reply, interrupted old message plus new reply, reconnect backoff/restoration gating, auth failure, logout/unmount/Strict Mode cleanup
Compatibility	Existing REST agent, knowledge helper, routing, tools, memory confirmation and harness tests still pass; Part 1 SSE unchanged where present


Prove streaming safety rather than merely testing a trivial safe prefix. Synthetic safety tests should use existing non-PHI sentinels or mocked unsafe verdicts without inventing patient records. Include failure at provider start/midstream, no-context path and cancellation during retrieval/streaming. Distinguish a safe fixed fallback from a grounded streamed model answer.

Run focused tests first and relevant regressions afterward. Existing commands (adapt new actual filenames):
uv --directory services/api run pytest ../../tests/<new-chat-test-path>
uv --directory services/api run pytest tests/test_agent.py tests/test_agent_harness.py tests/test_agent_memory.py tests/test_memory_privacy.py tests/test_knowledge.py
uv --directory services/api run pytest
npm test -w uis/web -- --watchAll=false src/components/__tests__/KnowledgeAssistant.test.tsx
npm run typecheck
npm run build:web
Use installed TestClient WebSocket support or a bounded real-server fixture. Tests must terminate and close producer/subscriber tasks. Keep existing valid tests; update UI expectations only for intentionally changed behavior. Run the applicable pre-delivery procedure before any later requested commit, according to current checkout instructions.

Manual/live demonstration:
1. Sign in, create/attach one session, receive authorized snapshot and send a safe compliance question through the socket.
2. With actual configured streaming provider, observe chunks before model completion, not a post-completion animation.
3. Redirect from HIPAA to UK GDPR mid-response; observe upstream cancellation, interrupted prefix and a separate new response. Record safe timing/count evidence, not content-bearing logs.
4. Open a second authorized tab of the same session: identical events and one agent call. Close one tab without disrupting the other.
5. Disconnect/reconnect, retain same id and restore actual history/status; test last-subscriber cancellation and restoration. Verify logout and cross-user rejection.
6. Run relevant deterministic safety and compatibility checks; verify Part 1 SSE if implemented in Cursor's checkout.
Live model ids/key and Qdrant were previously unconfigured in this checkout. Do not read/print secrets to document this; verify availability safely in Cursor. Deterministic tests can pass without them, but live model streaming, live answer quality and full tool integration remain unverified until actually run. Document exact commands/results and any blocker. No runtime tests are required merely to write this Markdown handoff.
Design answers and delivery
Write a short design/evidence note, suggested docs/milestone-10/part-2/websocket-chat-design.md, covering:
- Why WebSockets: the same live channel must receive user redirection while sending generated deltas. Part 1's one-way SSE notification does not provide that control channel.
- Multiple subscribers: one session producer, per-subscriber queues and shared snapshot/history; no duplicate model invocation. State the single-process bound and future distributed backplane/ownership requirement.
- Abort versus HITL: actual upstream cancellation plus terminal fencing, preserved interrupted message and distinct replacement turn; no use of graph pause as an abort substitute.
- Safety release strategy and its verified limits; canonical session/thread versus run/message identity; authentication/origin/expiry; recovery ordering; retention and restart behavior.
- Actual routes/event schemas, startup instructions, test evidence, remaining unverified behaviors and configuration needs.
Syllabus submission is eventually its own Part 2 PR against main, branch feature/websocket-chat, with testing instructions, design answers and tech-lead review. These source directions do not authorize Git actions in this documentation task. Do not create a separate implementation delivery folder/application; scoped documentation here is only a handoff.
Acceptance checklist and build order
- [ ] Existing Compliance assistant reused; tools, prompts, reasoning and approved-memory behavior preserved.
- [ ] Streaming-safe release compatibility resolved and tested; unsafe text never emitted/persisted.
- [ ] Exact ChatSession fields/values, canonical session_id and socket thread mapping implemented.
- [ ] Same JWT, owner authorization, Origin validation and bounded auth/expiry handling enforced.
- [ ] All six required company events supported with correlation, sequence and idempotency semantics.
- [ ] Genuine producer deltas arrive before completion; receive loop can process interruption concurrently.
- [ ] Pub/sub fans out one producer's events to all authorized clients.
- [ ] Interrupt measurably cancels upstream, preserves interrupted partial and starts a distinct redirected turn.
- [ ] Same-session reconnect restores safe history/context before live activity; no silent empty session or duplicated commands.
- [ ] Existing protected UI updated, accessible, with live connection/turn status and cleanup.
- [ ] Focused protocol/abort/recovery/safety tests and relevant regressions pass; UI typecheck/build verified.
- [ ] Design answers and honest live-verification evidence supplied; no claim of unrun checks.
- [ ] Existing Part 1 behavior and unrelated user work preserved; no unrequested Git/deployment actions.
Implement in this order: inspect current checkout and instruction scope; resolve streaming/cancellation/output-release compatibility; define typed session/events and safe ownership/history; build one producer/coordinator and pub/sub; add authenticated socket plus snapshot handoff; integrate UI; verify streaming/abort/recovery/security/parity; document results and current progress.

Stop and report concrete unresolved prerequisites when live token release would weaken safeguards, the provider cannot stream/cancel, current checkpoint adapters cannot support the chosen execution mode, or continuity would require an unauthorized agent redesign. Do not substitute fake token animation, background threads that keep generating after cancellation, empty reconnect snapshots, extra model calls or a newly built parallel agent. Those would not complete this assignment.