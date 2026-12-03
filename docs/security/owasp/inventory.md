# Component inventory

Revision inspected before remediation: `11329a3` on branch `OWASP`. Working tree at inspection also had a local edit to `OWASP1-context.md` and an untracked `services/api/.coverage`. This is a local checkout. It is not a clinic server.

Edition for the assessment is OWASP Top 10:2021. The NIST project is out of scope.

## In scope

| Component | Path | What it actually is | Owner |
|-----------|------|---------------------|-------|
| Public website | `uis/website` | Next.js site on Compose port 3000. No staff session. | Technology. Technical maintainer unconfirmed. |
| Staff application | `uis/web` | Next.js app on Compose port 3001. JWT in `localStorage`. | Technology, James Osei as the organizational owner. Technical maintainer unconfirmed. |
| HTTP API | `services/api` | FastAPI on Compose port 8000. Auth, users, profiles, incidents, suppliers, inventory, telemetry, reporting, tasks, knowledge, Compliance agent, RFP, notifications, chat. | Technology. Technical maintainer unconfirmed. |
| Compliance agent | `services/api/app/agent/` | Staff-only graph, harness, memory, checkpoints, traces, WebSocket chat. | Compliance, Claire Whitfield. Technical maintainer unconfirmed. |
| Policy RAG | `data/process/rag.py`, `data/pipelines/rag.py`, `docs/company-knowledge-base/` | Approved policy corpus and retrieval. | Compliance, Claire Whitfield, with Technology. Technical maintainer unconfirmed. |
| Tool door | `mcps/healthcore-company-tools` | Read-only incident and inventory tools. Scopes `incidents:read` and `inventory:read`. | Technology. Technical maintainer unconfirmed. |
| Worker and broker | `docker-compose.yml` services `worker`, `redis` | Celery worker. Redis is the broker, not the app cache. | Technology. Technical maintainer unconfirmed. |
| Vector store | Compose service `qdrant` | Policy vectors. Host port 6333 in the baseline file. | Technology. Technical maintainer unconfirmed. |
| Task monitor | Compose service `flower` | Celery Flower. Baseline publishes host port 5555 and sets `FLOWER_UNAUTHENTICATED_API` to true. | Technology. Technical maintainer unconfirmed. |
| Arrival stream | `GET /notifications/stream` | Authenticated SSE for RFP arrivals. This is not a clinical KPI feed. | Technology for the implementation. Executive owner of a clinical KPI dashboard is unconfirmed because that dashboard is not this stream. |
| RFP workflow | `services/api/app/rfp/`, `uis/web` `/backoffice/rfp` | Upload, drafting, and department approval. Any signed-in staff member can read tickets. | Technology. Business owner unconfirmed. |
| Incident CLI | `scripts/` | Local CSV analysis. Not a published web app. | Technology. Technical maintainer unconfirmed. |

There is one local deployment in this checkout. The architecture note about separate US and UK deployments is a future decision, not a running split.

## Unavailable

Search basis: repository search for SOAP signing, physician confirmation of a generated clinical note, patient lab notification, and a cross-clinic referral API. Matches are policy prose, sample staff roles, and the course brief. No route implements those actions.

| Briefing component | Result | Follow-up |
|--------------------|--------|-----------|
| Clinical documentation assistant / SOAP drafts | Not implemented. | Clinical Operations, Dr. Marcus Reid. Technical maintainer unconfirmed. Do not mark it secure. |
| Automated referral workflow | Not implemented. `docs/company-knowledge-base/healthcore-referral-process.en.md` is corpus text. | Clinical Operations with Patient Experience. Owner unconfirmed. |
| Patient notification of a lab result or treatment change | Not implemented. | Patient Experience. Owner unconfirmed. |
| Sharing clinical history between clinics | Not implemented. The auth model has no clinic membership. | Clinical Operations. Owner unconfirmed. |
| Clinical KPI dashboard | Not implemented as a patient or clinic dashboard. Telemetry and reporting exist and are assessed with the API. | Executive owner unconfirmed. |

Human gates for signing a clinical note, notifying a patient, and sharing clinical history cannot be verified. RFP approval does require the mapped TinyDB user. Chat memory still requires confirm-before-save.

## Excluded from the 30 cells

These apps are named so they are not skipped. Compose does not build or publish them, and they are not the HealthCore public site or the staff app.

| Path | Why excluded |
|------|----------------|
| `uis/talent-pipeline-tracker` | Separate tracker UI. It calls `NEXT_PUBLIC_API_URL`, defaulting to a playground host, not the HealthCore API. |
| `uis/programming-fundamentals` | Course exercise with sample staff records. It is not served by `docker-compose.yml`. |

`src/types/**` and `src/utils/**` stay import-only. Sample staff records there are fixtures, not a live directory.
