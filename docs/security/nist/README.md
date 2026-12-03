# External-input map

Recorded before the staff quota and the extra guard fields. This is the baseline. The NIST report describes what changed after this map.

Each row is one way outside material can reach a model or a tool. System instructions stay in the system channel. Staff text, retrieved passages, tool rows, and memories stay untrusted data.

## Model and tool paths

| Ingress | Consumer | Validation today | Boundary | Action | Output gate | Storage | Gap |
|---------|----------|------------------|----------|--------|-------------|---------|-----|
| Staff question on `POST /agent/query` | `ask_agent` then `run_agent` | Signed-in user. Question required, at most 1000 characters, extra fields rejected. Conversation id is 32 hex or omitted. | `screen_question` runs before retrieval. Passages go through `keep_passages`. | One staff turn can embed, retrieve, and generate. An incident id can call the read-only incident tool. | `release_answer` replaces an unsafe finished answer. | Guard codes, sanitized checkpoint, trace steps. The checkpoint keeps status, route, tool outcome, and source names. | No shared budget. A signed-in user can call this route without a quota. |
| Staff question on `POST /knowledge/query` | `ask_knowledge` then `query()` | Signed in through the router dependency. Same question length rule. | The older helper does not use the Compliance harness. | Search and one writing call. | The helper returns the model text. | Request id and category in the server log. | Same missing budget. This route can spend a model call without the Compliance gates. |
| Chat `user_message` | `ChatHub._begin` then `run_agent` | Socket auth, staff origin, owned session. Empty and over-long text is rejected before `_begin`. | Same harness and holdback as the REST agent. | A new generation. Embeddings and generation sit inside that turn. | `ReleaseBuffer` holds the tail. `output_withheld` replaces a rejected answer. | Released transcript in `agent_chat.sqlite`. Guard codes. Sanitized checkpoint. | No budget. The transcript stores screened user text. |
| Chat `interrupt_requested` with `new_input` | Stop, then `_begin` | Stale generation ids are rejected. Blank `new_input` only stops. | The replacement is screened before the new turn. | One new generation. | Same holdback. | The interrupted prefix stays. The new turn gets a new `run_id`. | The replacement is another unpaid-for budget gap. A stop alone does not call the model. |
| Retrieved passage | `search_once` | `keep_passages` drops override markers, patient markers, and malformed rows. | Passage text is data in the user prompt, not the system prompt. | Dropped rows never reach `generate_answer`. | A citation the release gate rejects is replaced with the safe output. | Source names can remain on the checkpoint. Passage text does not. | The approved corpus is git content, not a signed package. |
| MCP tool result | `lookup_one` | The tool door checks issuer, audience, and `incidents:read` or `inventory:read`. Stock changes return read-only. | The tool row is filtered by `tool_row_is_unsafe`. | The graph chooses the tool. The model does not name an arbitrary tool. | Unsafe rows are not turned into the answer. | Tool outcome code on the checkpoint. | No second write tool exists. |
| Pending or approved memory | `resolve_pending` and `recall_memories` | Confirm-before-save. `keep_notes` drops unsafe notes. | Memory text is labeled untrusted in the prompt. | Approve or edit writes one user-scoped memory. | A bare "yes" is not approval. | Memory SQLite. Audit rows for blocked output omit the content. | The save proceeds even when the guard log cannot be written. |
| RFP PDF and worker drafts | Intake and response graphs in the worker | Privacy gate before a model call on intake. Signed-in upload. | Department drafts are generated in the worker, not by the Compliance page. | Several model calls per ticket. | PHI candidates become a fixed withheld sentence. | Ticket rows and section text. | Outside the Compliance budget. Listed as an open cost gap. |
| SSE `GET /notifications/stream` | Arrival journal | Bearer token. Allowlisted payload. | No model call. | None. | Payload status is the literal `analyzing`. | `rfp_arrival_event`. | Not a model path. Included so the real-time route is not mistaken for one. |

## What one accepted Compliance turn can spend

`run_agent` may embed, retrieve, generate, and read one incident. The quota, once added, is consumed once before `run_agent`. Chunks, reconnects, and a stop with no new text do not start another turn.

## Secrets named, not copied

Runtime configuration is read from the environment. Names in use include `SECRET_KEY`, `LLM_API_KEY`, `LLM_BASE_URL`, `GENERATION_MODEL_ID`, `EMBEDDING_MODEL_ID`, `RESEND_API_KEY`, and `DATABASE_URL`. This map does not record values. The UI Compose service does not load the root env file. Backend, worker, and Flower still do.
