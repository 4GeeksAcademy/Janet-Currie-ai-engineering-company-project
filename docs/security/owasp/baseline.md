# Baseline

Captured before the remediation in this iteration. Revision `11329a3` on `OWASP`. Dirty at capture: `OWASP1-context.md` modified, `services/api/.coverage` untracked. Target: this checkout. No clinic server, staging host, or production TLS endpoint was authorized.

Evidence: [evidence/baseline-ports.md](evidence/baseline-ports.md).

## Surface

Browser to API uses `NEXT_PUBLIC_API_BASE_URL`, normally `http://localhost:8000`. Staff calls send `Authorization: Bearer`. The chat socket sends the token in the first frame, not the URL. SSE uses the same bearer header.

Public routes include `POST /users`, `POST /auth/login`, `POST /auth/forgot-password`, `POST /auth/reset-password`, `GET /health`, `POST /telemetry/events`, and `GET /telemetry/report`. FastAPI `/docs` is left on. Everything else mounted in `services/api/app/main.py` depends on a staff token, except where a router documents its own rule.

Roles that exist in code: anonymous, `user`, `manager`, and `admin`. Manager is not a separate object-level policy on RFP, inventory, or the agent. Admin is required for role and `is_active` changes. A user may read or update their own credential record. `GET /users` returns every user's id, email, role, and active flag to any signed-in user. Existing tests expect that list. It is a signed-in staff directory, not an admin-only directory.

There is no clinic or department membership on the user record. Any signed-in user can read RFP tickets and the arrival stream. RFP approval still checks the mapped TinyDB user id for the department decision.

## Trust boundaries

- Browser to API: bearer token, CORS origins default to `http://localhost:3001` and `http://127.0.0.1:3001`.
- API to TinyDB: `services/api/data/auth.json` for users and profiles.
- API to SQLModel: inventory, reporting, telemetry, and RFP on `DATABASE_URL`.
- API to Qdrant and the model endpoint: server-side settings. The model variables were unset in the last Milestone 10 check.
- API to Redis: Celery broker only.
- Agent to MCP: staff token, issuer, audience, and read scopes at the tool door.
- Upload to parser: RFP PDF under `data/raw/`, with a privacy gate before a model call.
- Indexed policy text to the prompt: passages are untrusted data and filtered by `keep_passages`.
- Worker to artifacts: Celery receives `ticket_id` for RFP work.
- Stream to subscriber: one cursor per connection, bearer checked on connect.

## Listeners and process identity

See [evidence/baseline-ports.md](evidence/baseline-ports.md). Redis, Qdrant, and Flower are published on all interfaces in the Compose file. Flower's API is explicitly unauthenticated. Neither image sets a non-root user. The UI container receives the same root env file as the API, worker, and Flower. Client code under `uis/web` and `uis/website` references `NEXT_PUBLIC_API_BASE_URL` and `NEXT_PUBLIC_TELEMETRY_ENDPOINT` only. Server-only names were not found in those bundles. The UI process environment would still contain them because of `env_file`.

## Host controls

No authorized server was available. SSH policy, sudo, service accounts, directory modes, firewall, and certificate status are blocked. They are specified in [hardening.md](hardening.md) and are not marked enforced. This Mac's SSH and firewall were not changed.

Local HTTP is the development transport. It is not production HTTPS.
