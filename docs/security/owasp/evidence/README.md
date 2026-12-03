# Evidence index

Sanitization: no environment values, tokens, or raw scanner JSON are stored here. Command output below is limited to counts, status codes, and port mappings.

| Id | Control | Target | Command | Result |
|----|---------|--------|---------|--------|
| EV-BASE-PORTS | HC-C-01, HC-C-02, HC-H-01 | `docker-compose.yml` at `11329a3` | File read, no `docker compose config` | [baseline-ports.md](baseline-ports.md) |
| EV-BEFORE-TEST | Same, plus HC-H-02 and HC-L-01 | Working tree before the edits | `uv run pytest tests/test_owasp_exposure.py tests/test_owasp_token.py tests/test_owasp_injection.py -q --tb=short` from `services/api` | 4 failed, 2 passed in 11.28s. Published ports were `3000:3000`, `3001:3001`, `8000:8000`, `6333:6333`, `6379:6379`, `5555:5555`. Wrong-issuer `GET /auth/me` returned 200. Injection tests passed. |
| EV-AFTER-PORTS | HC-C-01, HC-C-02, HC-H-01, HC-H-02 | Working tree after the Compose edit | File read | [after-ports.md](after-ports.md) |
| EV-AFTER-TEST | Those fixes and HC-L-01 | API tests | `uv run pytest tests/test_owasp_exposure.py tests/test_owasp_token.py tests/test_owasp_injection.py tests/test_tokens.py tests/test_reset_password.py tests/test_users.py -q --tb=line` | 31 passed in 100.85s, exit 0. Ended 2026-12-02T22:55:31Z. |
| EV-HEADERS | HC-L-02 | `uis/web` and `uis/website` | Jest, `npm run typecheck`, and curl of the dev servers | Jest 2 passed. Typecheck exit 0 at 2026-12-02T22:54:03Z. At 23:09Z, `/login` on port 3001 and `/` on port 3000 returned the four headers. |
| EV-INJECT | Agent injection and store check | `POST /agent/query` with fakes | Included in EV-BEFORE-TEST and EV-AFTER-TEST | Sentinel absent from the answer, the model context, the guard log, the checkpoint file, the trace file, and the chat file. |
| EV-DEPS | A06 | npm lock and `services/api/requirements.txt` | `npm audit` and `pip-audit` | [dependency-audit.md](dependency-audit.md) |

Live Docker and a host firewall were not run. Dev-server header checks are in EV-HEADERS.
