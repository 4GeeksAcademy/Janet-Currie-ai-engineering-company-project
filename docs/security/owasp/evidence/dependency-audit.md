# Dependency audit

Scans stayed local. Raw JSON was not committed.

## npm

- Tool: npm 11.13.0, `npm audit --offline --json`
- Time: 2026-12-02, about 23:03Z
- Manifest: root `package-lock.json`, workspaces `uis/web` and `uis/website`
- Exit: 0
- Dependencies counted: 733 (prod 27, dev 674, optional 77, peer 12)
- Advisories: info 0, low 0, moderate 0, high 0, critical 0
- Limit: an online `npm audit` did not return within four minutes. This result is the offline cache. A stale cache would miss newer advisories. The Next image was not scanned.

## Python

- Tool: `uvx pip-audit -r services/api/requirements.txt`
- Time: 2026-12-02T22:58:35Z to 2026-12-02T23:04:34Z
- Exit: 1
- Summary line from the tool: 13 known vulnerabilities in 3 packages. Several rows repeat the same id.

| Package | Version seen | Advisory | Fix version in the scan | On a request path |
|---------|--------------|----------|-------------------------|-------------------|
| python-jose | 3.5.0 | PYSEC-2026-4298 (CVE-2026-85394) | none listed | Yes. `decode_token` calls it. |
| ecdsa | 0.19.2 | PYSEC-2026-1325 (CVE-2024-23342) | none listed | Transitive through python-jose. This API verifies HMAC, not ECDSA signatures. |
| cryptography | 44.0.3 | PYSEC-2026-2141, PYSEC-2026-35, PYSEC-2026-3552, PYSEC-2026-3553, PYSEC-2026-3554, GHSA-537c-gmf6-5ccf | 46.0.5, 46.0.6, 48.0.1, 49.0.0, or 50.0.0 depending on the id | Yes, as a crypto dependency. Individual exploitability was not re-proven here. |

python-jose PYSEC-2026-4298 is rated critical by the advisory (CVSS 3.1 9.1, vector `CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:H/A:N`). The described attack needs the server to verify with an asymmetric public key, in DER form, while HMAC is also allowed. `decode_token` passes the shared `SECRET_KEY` and `algorithms=["HS256"]`. That call does not meet the advisory's precondition. There is no patched python-jose release in the scan. The pin stays. This is not counted as a confirmed application critical.

ecdsa PYSEC-2026-1325 is a Minerva timing issue on signing. Verification is outside the affected operation, and this service does not sign with that library. No fix is planned upstream. It is not counted as a confirmed application critical.

cryptography fixes require 46 or newer. This repo keeps `cryptography>=42,<45` because 45 and newer failed to compile on this Mac. Those advisories stay open. They were not upgraded and were not each reproduced.

The MCP package was not given its own `pip-audit` run. Its manifest pins `cryptography==44.0.3`.
