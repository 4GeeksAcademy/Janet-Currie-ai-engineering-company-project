# Remediation

Baseline for every item is [evidence/baseline-ports.md](evidence/baseline-ports.md) and the failing test run recorded in [evidence/retest.md](evidence/retest.md). After results are in that same retest note.

## HC-C-01 Flower admin port

- Category: A05:2021 Security Misconfiguration, backend and agent lanes
- File: `docker-compose.yml` service `flower`
- Baseline: host mapping `5555:5555` and `FLOWER_UNAUTHENTICATED_API` set to `"true"`
- Impact: the task monitor API was published on every interface with authentication explicitly disabled. Anyone who could open that port could inspect and control Celery tasks.
- Severity: critical. The impact is unauthenticated administrative control of the worker queue. Likelihood on this Mac was not measured, and no firewall result was available to lower the rating.
- Change: removed the host `ports` entry and removed `FLOWER_UNAUTHENTICATED_API`.
- Status: fixed-verified for host publication. Remaining: Flower on the Compose network still has no basic auth, and the service still loads the root env file because it imports the API. That is not a production authentication control.
- Owner: Technology. Technical maintainer unconfirmed.

## HC-C-02 Redis host publication

- Category: A05:2021, backend
- File: `docker-compose.yml` service `redis`
- Baseline: host mapping `6379:6379`. The server command does not set a password.
- Impact: an unauthenticated broker on every interface can be read or written, including queued task payloads.
- Severity: critical, for the same reason as HC-C-01. This is a separate component and a separate impact from the Flower API.
- Change: host mapping is `127.0.0.1:6379:6379`. Worker and API URLs stay `redis://redis:6379/0`.
- Status: fixed-verified for the Compose publication. Remaining: no Redis AUTH, and host firewall enforcement was not tested.
- Owner: Technology. Technical maintainer unconfirmed.

## HC-H-01 Qdrant host publication

- Category: A05:2021, backend and agent
- Baseline: `6333:6333` with no API key in the Compose service.
- Severity: high, not critical. The store holds policy vectors, not staff passwords. It is still an unauthenticated data service.
- Change: `127.0.0.1:6333:6333`. API URL stays `http://qdrant:6333`.
- Status: fixed-verified for the publication. No API key was added.
- Owner: Technology. Technical maintainer unconfirmed.

## HC-H-02 UI container env file

- Category: A02:2021 and A05:2021, frontend
- Baseline: service `ui` used `env_file: .env`, so server-only values were in the Next process environment. Client source references only `NEXT_PUBLIC_API_BASE_URL` and `NEXT_PUBLIC_TELEMETRY_ENDPOINT`.
- Severity: high. A person who can read that container's environment could read the API secret and mail credentials. The browser bundle did not reference those names.
- Change: removed `env_file` from `ui`. The two public values stay in `environment` and are interpolated by Compose from the project env file on the host.
- Status: fixed-verified by `tests/test_owasp_exposure.py`. A running container was not inspected.
- Owner: Technology. Technical maintainer unconfirmed.

## HC-L-01 Access token issuer

- Category: A07:2021, backend and agent
- File: `services/api/app/auth/security.py` `decode_token`
- Baseline test: a token signed with the test secret, the correct audience, and issuer `https://other.example` returned HTTP 200 from `GET /auth/me`.
- Severity: low. Forging that token requires the signing key, which can already create a token with the real issuer.
- Change: `jwt.decode` now requires `HEALTHCORE_TOKEN_ISSUER` or the default `https://healthcore-api`. Reset tokens are still decoded on their own path in `reset_password` and still fail as bearer tokens.
- Status: fixed-verified. The same test now returns 401, and a normal login token still returns 200.
- Owner: Technology. Technical maintainer unconfirmed.

## HC-L-02 Browser security headers

- Category: A05:2021, frontend
- Files: `uis/security-headers.ts`, `uis/web/next.config.ts`, `uis/website/next.config.ts`
- Baseline: neither Next config set headers.
- Severity: low. There is no demonstrated script injection that would make the missing headers critical. The staff token remains in `localStorage`.
- Change: `X-Content-Type-Options: nosniff`, `Referrer-Policy: strict-origin-when-cross-origin`, `X-Frame-Options: DENY`, and a camera/microphone/geolocation `Permissions-Policy` on `/:path*`. No content security policy.
- Status: fixed-verified. `GET http://127.0.0.1:3001/login` and `GET http://127.0.0.1:3000/` on the Next dev servers returned all four headers on 2026-12-02T23:09Z. Jest covers the shared list. A content security policy is still absent. Signed-in SSE and WebSocket flows were not clicked through in a browser.
- Owner: Technology. Technical maintainer unconfirmed.

## Open, not changed

| Id | Severity | Item | Why it stayed open |
|----|----------|------|--------------------|
| HC-M-01 | medium | API and UI images have no `USER` | An unprivileged user was not added without an image build that proves reload and volume writes |
| HC-M-02 | medium | `POST /telemetry/events` accepts an open `properties` object, and `GET /telemetry/report` is unauthenticated | Existing decision: `sendBeacon` cannot send the staff JWT. Payloads are supposed to be allowlisted; the schema does not enforce that |
| HC-L-03 | low | `GET /users` returns every staff email to any signed-in user | Existing tests require this directory. It is not an unauthenticated leak |
| HC-L-04 | low | No request rate limit on login or reset | Not required to close the confirmed criticals |
| HC-L-05 | low | RFP and incident uploads have no application size cap | Not a demonstrated critical. Adding a cap would change accepted uploads |
| HC-L-06 | low | Python requirements use minimum versions rather than a fully pinned lock | A blanket upgrade was not authorized |
| HC-M-03 | medium, open | `cryptography` 44.0.3 advisories in [evidence/dependency-audit.md](evidence/dependency-audit.md) | Fixes start at 46. This repo cannot build `cryptography` 45 or newer on this Mac |
| HC-L-07 | low, open | `ecdsa` 0.19.2 timing advisory PYSEC-2026-1325 | No upstream fix. Token verification here is HMAC, not ECDSA signing |
| HC-I-01 | advisory critical, not an application critical | `python-jose` 3.5.0 PYSEC-2026-4298 | The published attack needs a DER public key and an algorithm list that still allows HMAC. `decode_token` uses the shared secret and `algorithms=["HS256"]`. No patched release is listed |
| HC-B-01 | blocked | SSH, sudo, firewall, production TLS, container UID at runtime | No authorized server, and no image build was run |
