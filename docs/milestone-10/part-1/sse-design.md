# Milestone 10 Part 1 — SSE arrival design

## What was built

`GET /notifications/stream` on the existing FastAPI app pushes one `rfp_ticket_created` event when a valid institutional RFP is accepted. The staff page at `/backoffice/rfp` shows a “New RFP — needs processing” notice and opens the ticket with the existing `setActiveId` action. The public site does not subscribe.

The stream uses the same bearer token as the rest of the staff API. The token stays in the `Authorization` header.

## When the event is written

`run_rfp_intake` calls `remember_pending` only after `persist_completion` returns, and again if a later run finds the ticket already `intake_complete`. Upload, discard, PHI block, failure, and a second completion do not add another row.

The ticket row is already `intake_complete` at that moment. The event payload still says `"status": "analyzing"`. The dashboard list keeps the ticket’s real status.

Payload fields are `ticket_id`, `rfp_id`, `status`, `created_at`, and, when the existing metadata has them, `client_name`, `client_country` (`US` or `UK`), and `program_type`. `created_at` is the ticket’s upload timestamp in UTC ISO-8601. No PDF, filename, draft, or token is stored.

The table is `rfp_arrival_event`, created by `init_db()`. A unique `(event_kind, ticket_id)` constraint makes the insert idempotent. If the worker stops before the insert, the next stream connection backfills one row for every ticket that already has an `rfp_id`.

## Stream

Response: `200`, `Content-Type: text/event-stream`, `Cache-Control: no-cache`, `X-Accel-Buffering: no`.

The first chunk is `: connected`, then `stream_ready` with the baseline cursor, then arrival frames:

```text
id: 12
event: rfp_ticket_created
data: {"ticket_id":"...","rfp_id":"...","status":"analyzing","created_at":"..."}

```

Heartbeats are `: keep-alive` about every 15 seconds. The connection reads committed rows about every 1 second. It re-checks that the user is still active about every 30 seconds and closes at token expiry. Each poll reads at most 50 rows. The database session is closed between polls.

A missing `Last-Event-ID` starts at the current head, so opening the page does not replay old arrivals as new notices. Those tickets are already on the list. A numeric cursor at or below the head replays from 32 ids behind that cursor. The page dedupes by `ticket_id`. A non-numeric cursor is HTTP 422. A cursor past the head is HTTP 409 `{"recovery_code":"cursor_expired"}`. The page then pages `GET /rfp/tickets` by 100 until a short page, with a cap of 50 pages, and opens a new stream without a cursor.

Journal rows are kept for this demo. There is no expiry job. A 50-client load test was not run.

`RequestTimingMiddleware` does not wrap this path. The previous `BaseHTTPMiddleware` held the body until the stream ended. Other routes still log timing.

## Two viewers and fifty viewers

Each browser holds its own authenticated HTTP stream and its own cursor. Every viewer reads the same committed journal rows. Nothing is consumed by the first reader. A slow client is limited to 50-row batches and can reconnect. The cost is one database poll per connection about once a second, plus the open HTTP connection. At two viewers that is the demo. At fifty viewers the same pattern still broadcasts, but the API process, the database, and any proxy in front of it would be holding fifty long responses. That limit was not measured.

## Why SSE

An arrival is a one-way notice from the server to a signed-in browser. SSE rides on ordinary HTTP and the existing bearer token via `fetch`. The page still posts decisions with normal JSON requests. Bidirectional chat is a later part and is not built here.

## How to try it

1. Start the API, staff UI, database, and worker the same way as the existing RFP flow. The staff UI uses `NEXT_PUBLIC_API_BASE_URL=http://localhost:8000`.
2. Sign in and open `/backoffice/rfp` in two sessions.
3. Accept a valid RFP through the existing upload. Each dashboard should show one notice without a refresh.
4. Disconnect one session, accept two more RFPs, then reconnect. The missed arrivals appear once, and the state returns to live.

If `LLM_API_KEY`, `LLM_BASE_URL`, and `GENERATION_MODEL_ID` are empty, a live PDF cannot reach acceptance. The automated tests drive `persist_completion` and the worker with an institutional fixture instead.

## What was verified

From `services/api`:

`uv run pytest tests/test_rfp_notifications.py tests/test_rfp_api.py tests/test_rfp_persistence.py tests/test_serialization_audit.py -q --tb=line`

22 passed, 1 existing Starlette deprecation warning, in 65.02s. That includes the wire frames, auth failures with no event bytes, two replay readers, the flush of `: connected` through the real app, and the serialization matrix.

From the repo root:

`npm test -w uis/web -- --watchAll=false --testTimeout=20000 src/lib/__tests__/rfpEvents.test.ts src/components/__tests__/RfpArrivals.test.tsx src/lib/__tests__/rfp.test.ts --coverage=false`

11 passed. Parser, backoff, 401/403 stop, and the notice are covered.

The two-browser session and a live PDF upload were not run.
