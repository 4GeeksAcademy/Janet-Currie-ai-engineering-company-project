# Baseline listeners and Compose publications

- Id: `EV-BASE-PORTS`
- Revision: `11329a3`
- Time: 2026-12-02T22:47:05Z
- Target: local checkout. Docker was not asked to print resolved environment.
- Command: read `docker-compose.yml` port and Flower keys. No `docker compose config`.

Observed host publications in the Compose file, with no loopback address:

- `3000:3000` website
- `3001:3001` staff UI
- `8000:8000` API
- `6333:6333` Qdrant
- `6379:6379` Redis
- `5555:5555` Flower

`flower.environment` sets `FLOWER_UNAUTHENTICATED_API` to `"true"`.

`services/Dockerfile` and `uis/Dockerfile` have no `USER` instruction. The API command is `uvicorn` with `--host 0.0.0.0` and `--reload`.

The `ui`, `backend`, `worker`, and `flower` services all set `env_file: .env`.

Host SSH, sudo, folder modes on a server, firewall, and TLS were not collected. There is no authorized remote host. This file is configuration evidence, not proof of what a firewall allows.
