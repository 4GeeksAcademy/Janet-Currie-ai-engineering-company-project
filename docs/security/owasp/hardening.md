# Hardening runbook

Runtime host enforcement is blocked. No authorized deployment server was in scope. Do not apply this file to a laptop SSH daemon or a personal firewall and then call the control verified.

## Intended server controls

1. A dedicated non-root operational account. Application services use their own identities. Sudo is limited to the operations that account must perform. Access is by key. Shared root is not the day-to-day login.
2. Effective `sshd` configuration, including included files, sets `PermitRootLogin no`. Prove a second non-root login and the required sudo before disconnecting the current session. Keep a recovery path.
3. Code is not writable by the runtime user. Secret files are readable only by the service identity that needs them. Logs, uploads, checkpoints, and databases are writable by that identity and not world-writable. Modes depend on the real owner and group.
4. Inbound firewall is default deny. Public ingress is HTTPS 443. Port 80 exists only when a certificate redirect needs it. SSH is limited to approved management sources. Redis, Qdrant, Flower, and the unproxied API and Next ports are not public.
5. Docker published ports must be checked on the host's IPv4 and IPv6 addresses. A firewall rule does not by itself close a port Docker published on `0.0.0.0`. `EXPOSE` is not a published port.
6. Clinical APIs and dashboards terminate TLS at the chosen proxy. Local HTTP is a development limit.

## Local Compose controls this checkout can prove

These change the development file. They do not prove a remote firewall.

- Publish Redis and Qdrant on `127.0.0.1` only. The worker and API keep using the Compose DNS names `redis` and `qdrant`.
- Do not publish Flower's port on the host, and do not set `FLOWER_UNAUTHENTICATED_API`.
- Give the UI service only the `NEXT_PUBLIC_*` values it interpolates. Do not mount the root env file into the UI container.
- Website and staff UI send `X-Content-Type-Options`, `Referrer-Policy`, `X-Frame-Options`, and `Permissions-Policy`. A content security policy is not enabled until it is tested against the staff scripts, the SSE client, and the WebSocket client.
- Container `USER` stays unset until an image build shows the non-root user can install, reload, and write the mounted data directories. Adding it without that check can break the named `.venv` volume and the bind mounts.

## Rollback

Restore the previous `docker-compose.yml` port list if a local tool must reach Redis or Qdrant through a non-loopback interface. Do not restore `FLOWER_UNAUTHENTICATED_API` on a shared network. Host SSH changes are out of scope and have no rollback procedure here because they were not applied.
