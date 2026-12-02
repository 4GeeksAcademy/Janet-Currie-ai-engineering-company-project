# After-change Compose publications

- Id: `EV-AFTER-PORTS`
- Target: `docker-compose.yml` after the remediation in this working tree
- Parent baseline: [baseline-ports.md](baseline-ports.md)
- Check: `uv run pytest tests/test_owasp_exposure.py` from `services/api` passed after the edit (see [retest.md](retest.md))

Host publications now:

- `3000:3000` website
- `3001:3001` staff UI
- `8000:8000` API
- `127.0.0.1:6333:6333` Qdrant
- `127.0.0.1:6379:6379` Redis

Flower has no `ports:` entry. `FLOWER_UNAUTHENTICATED_API` is not set. Its process still listens on container port 5555 for the Compose network. The `ui` service has no `env_file`.

The API and worker still use `redis://redis:6379/0` and `http://qdrant:6333`. Those names are Compose DNS, not the host loopback mapping. A live `docker compose up` was not run, so container-to-container connectivity is configuration evidence, not a runtime ping.

This file does not prove a host firewall or production TLS.
