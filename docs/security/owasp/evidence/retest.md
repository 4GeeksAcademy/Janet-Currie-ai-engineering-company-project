# Retest

Times are UTC on 2026-12-02.

## Before the Compose and issuer edits

From `services/api`:

```text
uv run pytest tests/test_owasp_exposure.py tests/test_owasp_token.py tests/test_owasp_injection.py -q --tb=short
```

Result: 4 failed, 2 passed, 11.28s.

The exposure failure listed published ports `3000:3000`, `3001:3001`, `8000:8000`, `6333:6333`, `6379:6379`, `5555:5555`. The UI block still contained `env_file:`. `GET /auth/me` with a wrong issuer returned 200. The two injection tests passed.

## After the edits

From `services/api`:

```text
uv run pytest tests/test_owasp_exposure.py tests/test_owasp_token.py tests/test_owasp_injection.py tests/test_tokens.py tests/test_reset_password.py tests/test_users.py -q --tb=line
```

Result: 31 passed in 100.85s, exit 0. Finished 22:55:31Z.

```text
uv run pytest tests/test_agent_chat.py tests/test_rfp_notifications.py tests/test_serialization_audit.py -q --tb=line
```

Result: 27 passed, 1 existing Starlette deprecation warning, in 143.63s, exit 0. Finished 23:03:07Z.

From the repo root:

```text
npm test -w uis/web -- --watchAll=false --coverage=false src/lib/__tests__/securityHeaders.test.ts
npm run typecheck
```

Result: Jest 2 passed. `tsc --noEmit` for `uis/website` and `uis/web` exit 0. Finished 22:54:03Z.

Dev servers then returned the four security headers: `http://127.0.0.1:3001/login` and `http://127.0.0.1:3000/` at 23:09Z. The servers were stopped after that check.

Not run: `npm run build:web`, `npm run build:website`, the MCP pytest suite, a Docker build, and a live Compose ping.
