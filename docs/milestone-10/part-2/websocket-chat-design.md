# Compliance WebSocket chat

The Compliance page needs one live channel that can send a redirect while answer text is still arriving. Part 1 SSE only pushes RFP arrivals. It has no way for the page to stop a model call.

## One producer

`POST /agent/chat/sessions` creates an owned session and does not run the agent. The socket is `GET /agent/chat/ws?session_id=`. One coordinator task runs the existing Compliance graph for that session. Each socket has its own bounded queue (default 32). A slow reader drops its oldest queued event and does not split the run across tabs. A second API worker would need a shared backplane and a single owner for the live generation. Redis and Celery are not used here. Startup logs `chat_single_process_required` when `WEB_CONCURRENCY` is not `1`.

## Stop versus pause

`interrupt_requested` fences the generation, closes the model HTTP stream, and waits up to `CHAT_CLEANUP_SECONDS` (default 5). The released prefix is stored as `interrupted`. A non-empty `new_input` then starts a separate turn. Blank `new_input` only stops. This does not call LangGraph `interrupt()`.

## Release holdback

`generate_answer` stays a buffered `httpx.post` for `POST /agent/query`. The chat path calls `iter_model_deltas`, which sends `stream: true` and closes the client on cancel. Deltas pass through `ReleaseBuffer` before they are published. The last 96 characters stay unsent, citation filenames stay unsent until `release_answer` accepts them, and a prefix that `security_reasons` rejects is not published. If the finished gate replaces the answer, the socket sends `output_withheld` with the existing safe sentence and does not keep the raw model text. Fixed refusals are sent without a model call.

The verified limit: a safe prefix of an answer that later fails can already have been sent. The rejected span itself is not in those chunks, and the page replaces the message with the safe sentence.

## Identity

`session_id` is 32 hex characters and is passed to memory as `conversation_id`. Each turn still uses a fresh `run_id` as the LangGraph `thread_id`. The checkpoint saver does not store a transcript, and resuming one thread across turns would change today's isolation. `message_id` and `generation_id` are separate. The transcript is `services/api/data/agent_chat.sqlite` (`AGENT_CHAT_PATH` in tests). It stores screened user text and released assistant text only. A snapshot returns the latest 100 messages. A row left `streaming` becomes `interrupted` with `recovered_after_restart` when the store opens. That is a local technical default, not a retention approval.

## Auth and recovery

The first frame is `{"event":"auth","data":{"token":"..."}}`. The token is not in the URL. Origin must be one of the staff CORS origins. Missing, invalid, expired, reset, and inactive tokens close with `1008` before a snapshot. The wait is `CHAT_AUTH_SECONDS` (default 5). Reconnect sends `session_snapshot` before live tokens. The page retries at 1, 2, 4, 8, 16, then 30 seconds. Logout and the last socket closing stop the owner’s run.

## Events

Client: `user_message`, `interrupt_requested`. Server: `token_chunk`, `generation_interrupted`, `generation_completed`, `session_snapshot`. Also `generation_started`, `generation_failed`, `output_withheld`, and `error`. Chunks and terminal events carry `message_id` and `generation_id`. Inbound commands carry `client_event_id` and are deduped. A second `user_message` during a run returns `generation_in_progress`.

## Verification

From `services/api`:

`uv run pytest tests/test_stream_release.py tests/test_agent_chat.py tests/test_agent.py tests/test_agent_harness.py tests/test_agent_memory.py tests/test_memory_privacy.py tests/test_knowledge.py tests/test_serialization_audit.py -q --tb=line`

85 passed, 1 existing Starlette deprecation warning, in 97.06s.

`uv run pytest tests/test_agent_chat.py::test_provider_failure_uses_a_safe_terminal_event -q --tb=short`

1 passed in 1.72s.

From the repo root:

`npm test -w uis/web -- --watchAll=false --coverage=false src/lib/__tests__/chatClient.test.ts src/components/__tests__/KnowledgeAssistant.test.tsx`

12 passed.

`npm run typecheck -w uis/web` completed with no errors.

`LLM_API_KEY`, `LLM_BASE_URL`, and `GENERATION_MODEL_ID` are unset in the shell and in the local env files. A live provider stream, a manual HIPAA-to-UK-GDPR redirect, and a signed-in browser session were not run. The deterministic tests use a fake cancellable stream.
