# OWASP Top 10:2021 audit

## Purpose

Record the 2021 audit of the existing HealthCore apps and the fixes that were actually verified.

## Final behavior

Flower is not published on the host, and `FLOWER_UNAUTHENTICATED_API` is unset. Redis and Qdrant host ports bind to `127.0.0.1`. The UI Compose service does not load the root env file. Access-token decode requires the HealthCore issuer. Both Next apps send a small security-header set and no content security policy. `GET /users` still lists staff for any signed-in user.

## Architecture and data flow

The report, baseline, inventory, hardening, remediation, and evidence index live in `docs/security/owasp/`. Runtime behavior changes are in `docker-compose.yml`, `services/api/app/auth/security.py`, and the two Next configs via `uis/security-headers.ts`.

## Important files

- `docs/security/owasp/OWASP_REPORT.md`
- `docker-compose.yml`
- `services/api/app/auth/security.py`
- `services/api/tests/test_owasp_exposure.py`
- `services/api/tests/test_owasp_token.py`
- `services/api/tests/test_owasp_injection.py`
- `uis/security-headers.ts`

## Interfaces and contracts

`decode_token` requires issuer `https://healthcore-api` unless `HEALTHCORE_TOKEN_ISSUER` is set. Reset tokens stay on the separate decode path in `reset_password`. Compose DNS names `redis` and `qdrant` are unchanged.

## Decisions and constraints

Two application criticals were the Flower publication and the Redis publication. The python-jose advisory PYSEC-2026-4298 is not an application critical while decode uses the shared secret and `algorithms=["HS256"]`. `cryptography` stays below 45. Container `USER`, host SSH, and the firewall were not verified. SOAP, patient notification, and cross-clinic sharing were not built.

## Validation

See `docs/security/owasp/evidence/retest.md` and `docs/security/owasp/evidence/dependency-audit.md`.

## Maintenance notes

Do not republish `5555`, `6379`, or `6333` on all interfaces. Do not set `FLOWER_UNAUTHENTICATED_API`. Do not put the root env file back on the `ui` service. Do not treat a missing clinic API as secure.
