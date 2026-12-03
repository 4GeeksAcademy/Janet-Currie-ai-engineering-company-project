# AI component inventory

Owners are organizational. A technical maintainer is unconfirmed unless a person is named in the repo. A model or mail provider does not own HealthCore authorization, prompt composition, or output checks. An env key is not a BAA or a DPA. Agreement status below is unknown.

| Id | Purpose | Path | Status | Data | Business owner | HealthCore controls | Provider controls |
|----|---------|------|--------|------|----------------|---------------------|-------------------|
| compliance-agent | Staff policy assistant | `POST /agent/query`, `services/api/app/agent/graph.py` | Implemented | Policy questions, no chart | Claire Whitfield. Technical maintainer unconfirmed. | Auth, harness, tool choice, release gate | Model weights and the HTTP generation service, when configured |
| knowledge-helper | Older signed-in answer path | `POST /knowledge/query` | Implemented | Same policy questions | Claire Whitfield, with Technology | Auth, the length check, `screen_question`, `keep_passages`, and `release_answer` | The same generation service |
| policy-rag | Approved policy retrieval | `data/pipelines/rag.py`, `docs/company-knowledge-base/` | Implemented | Company policy text | Claire Whitfield, with Technology | Corpus files, chunking, `keep_passages` | Embedding API, when configured |
| qdrant | Vector store for that corpus | Compose service `qdrant`, host `127.0.0.1:6333` | Implemented | Policy vectors | Technology. Technical maintainer unconfirmed. | Who can publish the port | The Qdrant process. No API key is set |
| mcp-tools | Read incident status and inventory | `mcps/healthcore-company-tools` | Implemented | Operational ids and stock | Technology | Token scopes and the read-only rejection | None for authorization |
| memory | Confirm-before-save notes | `services/api/app/agent/memory_store.py` | Implemented | Staff-scoped operational notes | Claire Whitfield | Owner scope, confirm, expiry | None |
| chat | Live Compliance transcript | `/agent/chat/ws`, `uis/web` `/knowledge` | Implemented | Screened questions and released answers | Claire Whitfield. Technology operates the socket | Auth frame, holdback, one producer | The generation stream, when configured |
| guard-log | Decision codes | `services/api/app/agent/guard_events.py` | Implemented | Reason codes | Compliance with Technology, James Osei for the access-log concern | Which fields are written | None |
| sse-arrivals | RFP arrival notices | `GET /notifications/stream` | Implemented | Allowlisted ticket metadata | Technology. A clinical KPI owner is unconfirmed because this is not that dashboard | Bearer token and the payload allowlist | None |
| rfp-worker | Intake and department drafts | Celery `app.tasks.rfp_intake` | Implemented | Uploaded institutional PDFs and drafts | Technology. Business owner unconfirmed | Privacy gate, human approval by mapped user id, and the shared staff model budget | Model calls inside the worker |
| website | Public site | `uis/website` port 3000 | Implemented | Marketing content | Technology | No staff session | None |
| staff-ui | Staff application | `uis/web` port 3001 | Implemented | Browser token in `localStorage` | Technology, James Osei | Route guards and the bearer header | None |

## Unavailable

Repository search found no SOAP signing route, no patient lab notification, and no cross-clinic history API. Policy prose about referrals is corpus text. These components are not marked secure.

| Component | Owner to confirm | Future gate |
|-----------|------------------|-------------|
| Clinical documentation / SOAP | Clinical Operations, Dr. Marcus Reid. Technical maintainer unconfirmed. | A physician confirms on the server before a note is signed or sent. |
| Automated referral and patient notification | Clinical Operations with Patient Experience. Named owner unconfirmed. | No notification or cross-clinic share without the authorized workflow and an audit record. |
| Clinical KPI dashboard | Executive owner unconfirmed. | Safe aggregates and an authorized subscriber list, separate from the RFP arrival stream. |
