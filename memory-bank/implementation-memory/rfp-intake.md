# RFP intake

The staff page at `/backoffice/rfp` uploads one institutional PDF per ticket. The Celery worker converts it, applies the privacy gate, extracts metadata, classifies the request, and runs Revenue, Clinical, and Compliance analysis in parallel before assembling and saving the handoff. Successful intake enables Generate proposal drafts; drafting and human approval are separate stages.

The department prompts in `data/pipelines/rfp_intake/workers.py` specify exact department IDs, arrays of strings, and array limits. Strict schema, privacy, and handoff checks remain in place. The live Meridian model previously returned non-array `key_aspects` and non-string `source_references`. Do not work around the schema by casting arbitrary model output to strings.

`data/pipelines/rfp_intake/graph.py` logs `rfp_intake_stage_failed` with ticket ID, stage, department where applicable, internal reason, and retryability. It does not include document text, provider response text, or validation inputs. Public ticket failures retain the existing safe reason and message. Retry uses the stored PDF, so replacing a PDF requires a new upload.

Drafting uses the stored handoff rather than rereading the PDF. In `data/pipelines/rfp_intake/generation.py`, the prompt gives the top-level `DraftSection` shape and field limits, and asks for the original aspect wording because the relevance check matches that wording literally. Validation still rejects malformed drafts; the failure diagnostic omits raw model content.

Verified with live intake and drafting on the Meridian ticket and 78 RFP pipeline, task, API, and response tests. Intake persisted all three workstreams, and drafting persisted all three drafts. `needs_human_review` is a successful drafting outcome, not human approval; Meridian reached it because two sections missed the readability floor. Human approval was not run.

Starting approval requires three distinct active staff accounts mapped to Revenue, Clinical, and Compliance. `configure_approvers` in `services/api/app/rfp/approval_repository.py` is the existing setup function. Draft readiness is independent of this configuration; missing mappings cause approval preflight to return a conflict without starting approval or changing the ticket. The staff page recognizes the allowlisted missing-owners error and gives setup guidance.
