# NIST security practices

Organization: the six Cybersecurity Framework functions. This is not the AI RMF and it is not a second OWASP Top 10 matrix. OWASP evidence stays in [../owasp/OWASP_REPORT.md](../owasp/OWASP_REPORT.md).

The pre-change input map is [README.md](README.md). The component list is [inventory.md](inventory.md). Open items are in [risk-register.md](risk-register.md).

Priority labels used here:

- **P0** — an open issue that can spend model budget or release protected text.
- **P1** — a known gap with a containment already in place.
- **P2** — governance or deployment work.

## Govern

**Current state.** Claire Whitfield's area owns the Compliance agent and the policy corpus. Technology owns the API and both Next apps. James Osei is the named access-log concern. Technical maintainers are unconfirmed. Model and mail agreements are unknown. An environment key is not a BAA or a DPA.

**Evidence.** [inventory.md](inventory.md).

**Gap.** No recorded agreement with the model or mail provider, and no named technical maintainer for the Compliance agent.

**Action (P2).** Technology records the model and mail agreement status, and names a maintainer, before any clinic data is sent to a provider.

## Identify

**Current state.** The input map lists every model path that exists: `POST /agent/query`, `POST /knowledge/query`, chat `user_message`, a chat interrupt that carries `new_input`, retrieved passages, MCP rows, memories, and the RFP worker. SOAP signing, patient lab notification, and cross-clinic sharing are absent. The RFP arrival stream is not a model path. Each RFP model call now draws from the same staff budget as a Compliance turn. The worker binds the ticket's TinyDB staff id before intake, drafting, and approval.

**Evidence.** [README.md](README.md), [inventory.md](inventory.md), `data/pipelines/rfp_intake/llm.py`.

**Gap.** A worker and an API process share the budget only when they use the same `AGENT_QUOTA_PATH`. The default file is `services/api/data/agent_quota.json`, which both Compose services mount.

**Action (P1).** Keep that path on the shared API volume. See HC-N-06.

## Protect

**Current state.** System instructions stay in the system channel. Staff text, passages, tool rows, and memories stay untrusted data. `screen_question`, `keep_passages`, and `release_answer` still gate the Compliance agent. Approve and edit still require the existing confirm-before-save path. If that audit row cannot be written, the save does not proceed.

One staff budget now applies to `POST /agent/query`, `POST /knowledge/query`, a chat turn that starts generation, and every RFP `live_complete` call. The key is the TinyDB staff id. The counters are stored in `AGENT_QUOTA_PATH`, defaulting to `services/api/data/agent_quota.json`, so the API and the worker share them. The default is 10 accepted model calls in 60 seconds. `AGENT_RATE_LIMIT` and `AGENT_RATE_WINDOW_SECONDS` override that and must be a positive bounded pair. A denied HTTP call returns 429, `Retry-After`, and the fixed sentence "The assistant is busy. Please wait a minute and try again." A store failure returns 503 and the fixed sentence "The assistant is unavailable. Please try again." A denied chat turn sends `rate_limited` and does not start generation. A denied RFP model call raises `rate_limited` and does not start the HTTP request. Empty, whitespace, and over-1000-character questions are still rejected and do not consume a turn. Redis stays the Celery broker.

`POST /knowledge/query` now screens the question, drops unsafe passages, and releases the finished answer through the Compliance harness before the text is returned.

**Evidence.** `services/api/app/agent/quota.py`, `services/api/app/routers/knowledge.py`, `services/api/tests/test_nist_controls.py`, `services/api/tests/test_owasp_injection.py`.

**Gap.** A read-only Compliance answer can still be returned when the guard log cannot be appended.

**Action (P1).** Keep that answer available, and add a health check for a guard-log write failure. See HC-N-03.

No PHI checklist for this pass: tests use the sentinel `FORBIDDEN_TEST_SECRET` and a synthetic UK notice fixture. Guard rows, the 429 body, and the chat error omit the question. The inventory asserts that SOAP, patient notification, and cross-clinic share routes are absent.

## Detect

**Current state.** `record_event` appends `event_id`, a UTC `timestamp`, `actor_id`, `component`, `result`, and optional `duration_ms` beside the existing guard, reason, action, and category. `allow` records one successful Compliance turn (`grounded`, `no_context`, or `decision_only`). Reason codes stay short tokens. A bad field is stored as `malformed_event`. The question, answer, passage, memory text, token, and traceback are not fields. `summary()` adds `counts_by_reason` for block and redirect. `alert_delivered` is false. This is a query. It does not send an alert.

**Evidence.** `services/api/app/agent/guard_events.py`. `uv run python -m app.agent.guard_summary` prints the same summary.

**Gap.** A log write failure on a read-only answer is still swallowed, so a denied or allowed answer can exist without a row.

**Action (P1).** Keep the answer available, and add a health check that notices a guard-log write failure. See HC-N-03. Confirm-before-save already refuses the write when its own audit row fails.

## Respond

**Current state.** [incident-response.md](incident-response.md) names Compliance and Technology. It does not send a regulator or patient message.

**Evidence.** The runbook and the injection test, which leaves the sentinel out of the guard log.

**Gap.** No on-call rota or mailbox is recorded in the repo.

**Action (P2).** Compliance and Technology name the internal mailbox before this runbook is used on a live incident. See HC-N-04.

### Course summaries, not a legal sign-off

Reviewed 2026-12-02 from the course handoff in `memory-bank/archive/2026-12-02-nist-security-practices/nist-context.md`. Primary HHS and ICO pages were not re-fetched for this pass. Compliance has not validated either row.

| | United States | United Kingdom |
|--|---------------|----------------|
| Course summary | HIPAA breach notice up to 60 days, including relevant BAA-covered vendors | UK GDPR notice to the ICO within 72 hours, with processor DPAs |
| Restricted data | PHI under the course's HIPAA summary | Personal data under the course's UK GDPR summary |
| Clock | Up to 60 days in the course summary. Not a reason to delay a shorter duty | 72 hours in the course summary. Not the same clock as the US row |
| Assessor | Compliance, with Technology for the system facts | Compliance, with Technology for the system facts |
| Patient or data-subject access | Course materials treat US access rights and UK access rights as separate. This report does not restate them as policy | Same separation |
| Vendor evidence | An env key is not a BAA | An env key is not a DPA |

## Recover

**Current state.** [recovery.md](recovery.md). The drill copies a temporary guard log and reads it back with `summary()`. Real checkpoints are not restored. Secrets are not printed.

**Evidence.** `test_a_temp_guard_log_can_be_read_back` passed inside the 11 NIST tests recorded in [evidence/README.md](evidence/README.md).

**Gap.** There is no tested restore of Qdrant, the policy corpus, or the API process.

**Action (P1).** Keep the temp-log drill as the verified limit, and add a non-production corpus restore only after Technology names the backup location. See HC-N-05.

## What this report does not claim

Rechecked 2026-12-03T00:21Z. `LLM_API_KEY`, `LLM_BASE_URL`, and `GENERATION_MODEL_ID` are set in `services/api/.env`. One live chat completion returned HTTP 200 and the word pong. `EMBEDDING_MODEL_ID` is `downtown-miami/openrouter/perplexity/pplx-embed-v1-0.6b` and `RAG_MIN_SCORE` is `0.40`. Recall@3 on the practice set is 9 of 9, with the off-topic question unmatched. The API container was restarted afterward and its health check returned 200. The Mac application firewall is off. Port 22 listens on all interfaces and answers `SSH-2.0-OpenSSH_9.9`. The API on port 8000 is plain HTTP. The running backend, worker, Flower, Qdrant, and Redis containers are root. The compose file binds Qdrant and Redis to loopback and does not publish Flower, but the running containers still publish those ports on `0.0.0.0`. This report is not a HIPAA or UK GDPR certification.
