# Evidence index

Recorded 2026-12-02. No secret values. One live generation call was sent on 2026-12-03.

| Check | Command | Result |
|-------|---------|--------|
| NIST controls | `cd services/api && uv run pytest tests/test_nist_controls.py -q --tb=line` | 11 passed in 23.02s, exit 0, finished 2026-12-02T23:41:21Z |
| Agent regressions | `cd services/api && uv run pytest tests/test_agent_chat.py tests/test_agent.py tests/test_agent_harness.py tests/test_agent_memory.py tests/test_memory_privacy.py tests/test_knowledge.py tests/test_owasp_injection.py -q --tb=line` | 78 passed, 1 existing Starlette deprecation, in 109.60s, exit 0, finished 2026-12-02T23:44:17Z |
| Typecheck | `npm run typecheck` from the repo root | Exit 0 for `uis/website` and `uis/web` |
| Staff Jest | `npm test -w uis/web -- --watchAll=false --coverage=false src/lib/__tests__/apiClient.test.ts src/components/__tests__/KnowledgeAssistant.test.tsx` | 2 suites, 17 tests, 21.28s, exit 0, finished 2026-12-02T23:43:18Z |

The NIST file covers the direct override, the retrieved sentinel passage, a normal UK fixture question, the 10th and 11th in-process turns, two staff ids, a fake-clock window, concurrent consumes, a broken store, chat `rate_limited` with one generation, a failed memory audit, a failed log write, and the temp-log copy.

`services/api/tests/helpers.py` sets `AGENT_RATE_LIMIT` to 1000 when the variable is unset, so the older suites do not trip the production default of 10. The NIST tests set a small limit themselves.

## Host and model check, 2026-12-02T23:56Z

No secret values were printed.

| Check | Observation |
|-------|-------------|
| `LLM_API_KEY`, `LLM_BASE_URL`, `GENERATION_MODEL_ID` | Set in `services/api/.env`. A direct chat completion returned HTTP 200 and the word pong. |
| Application firewall | `socketfilterfw --getglobalstate` reported disabled, state 0. The firewall plist `globalstate` is 0. |
| SSH | `netstat` shows `*.22` listening on IPv4 and IPv6. A localhost connection received `SSH-2.0-OpenSSH_9.9`. The system launchd job `com.openssh.sshd` reports `not running`. Naming the process needs an admin password, which was not entered. |
| TLS | Port 8000 answered `HTTP/1.1 200` from uvicorn. Ports 3000, 3001, and 443 were closed. None of the checked listeners completed a TLS handshake. |
| Container user | `docker exec id` returned uid 0 for backend, worker, Flower, Qdrant, and Redis. The UI container was not running. `services/Dockerfile` and `uis/Dockerfile` have no `USER`. |
| Running publications | Flower `GET /` returned 200, Qdrant `GET /` returned 200, and Redis answered `PONG`, all on localhost. Docker reports those ports published on `0.0.0.0`. `FLOWER_UNAUTHENTICATED_API` is set in the running Flower container. The compose file on disk does not publish Flower and binds Qdrant and Redis to `127.0.0.1`. The running containers were not recreated. |

Not run: a live model call, a Docker image rebuild, MCP pytest, and `npm run build:web`.
