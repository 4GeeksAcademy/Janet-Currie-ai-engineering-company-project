# NIST security practices

## Purpose

Give the Compliance assistant a staff model budget and a safe decision record, and write the six-function report for the current system.

## Final behavior

`POST /agent/query`, `POST /knowledge/query`, a chat turn that starts generation, and each RFP model call share one staff budget. The default is 10 accepted calls in 60 seconds, keyed by the TinyDB staff id. The counters are in `AGENT_QUOTA_PATH`, so the API and the Celery worker share them. HTTP 429 uses a fixed sentence and `Retry-After`. A store failure is HTTP 503 with a different fixed sentence. A denied chat turn sends `rate_limited` and does not start generation. A denied RFP call does not start the provider HTTP request. Empty and over-long questions do not consume a turn.

`POST /knowledge/query` screens the question, drops unsafe passages, and releases the finished answer through the Compliance harness.

The guard log can store an event id, a UTC timestamp, an actor id, a component, a result, a duration, and an `allow` action. Rows do not contain the question or the answer. Approve and edit do not save when that audit row cannot be written. A read-only answer still returns if the log append fails.

## Architecture and data flow

`StaffQuota.consume` runs under a file lock before `run_agent`, before the knowledge harness, at the start of `ChatHub._begin`, and inside RFP `live_complete`. Redis stays the Celery broker. The intake, response, and approval tasks bind the ticket's staff id for those model calls.

## Important files

- `services/api/app/agent/quota.py`
- `services/api/app/agent/guard_events.py`
- `services/api/app/routers/agent.py`
- `services/api/app/routers/knowledge.py`
- `services/api/app/agent/chat/hub.py`
- `services/api/tests/test_nist_controls.py`
- `docs/security/nist/NIST_REPORT.md`

## Interfaces and contracts

`AGENT_RATE_LIMIT` is 1–1000. `AGENT_RATE_WINDOW_SECONDS` is 1–3600. Unset means 10 and 60. The busy sentence is "The assistant is busy. Please wait a minute and try again." The store-failure sentence is "The assistant is unavailable. Please try again."

## Decisions and constraints

The quota file is shared by every process that uses the same `AGENT_QUOTA_PATH`. The knowledge helper uses `screen_question`, `keep_passages`, and `release_answer`. SOAP signing, patient notification, and cross-clinic share are not built. Test helpers raise the limit to 1000 so older suites keep their existing call volume.

## Validation

See `docs/security/nist/evidence/README.md`. A live model call was not run.

## Maintenance notes

Keep the production default at 10 when the env vars are unset. Do not store quota keys in the Celery Redis broker. Keep `AGENT_QUOTA_PATH` on the shared API volume. Do not add the question text to `record_event`.
