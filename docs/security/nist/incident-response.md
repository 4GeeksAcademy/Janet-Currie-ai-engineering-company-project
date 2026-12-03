# Incident response

Roles: Compliance (Claire Whitfield's area) and Technology. This runbook does not send a message to a regulator, a patient, or a vendor.

Use it for a suspected instruction override or a suspected key leak. Record codes and ids. Do not copy the question, the answer, a passage, a memory, or a token into the ticket.

1. **Detect.** Read `summary()` or `uv run python -m app.agent.guard_summary`. Note `reason_code`, `actor_id`, `run_id`, and `timestamp`. `alert_delivered` stays false until a person files the ticket.
2. **Assess.** Count affected staff ids and routes (`compliance_agent`, `compliance_chat`, `memory`). Do not open raw model payloads. Do not print environment values.
3. **Contain.** Technology stops the affected API process or rotates the named secret through the existing secret store. A leaked `LLM_API_KEY` or `SECRET_KEY` is rotated before the process starts again. Do not put the new value in the ticket.
4. **Notify internally.** Technology tells Compliance. Compliance decides whether the US course summary and the UK course summary in [NIST_REPORT.md](NIST_REPORT.md) need a separate assessment. Neither clock starts from this file.
5. **Preserve.** Keep the guard log, the sanitized trace, and the checkpoint's safe keys. Do not attach a database dump or a `.env` file.
6. **Recover.** Follow [recovery.md](recovery.md).
7. **Review.** Compliance records which reason codes fired and whether the staff budget or the harness needs a change. Lessons stay as codes, not quotations of staff text.

No mailbox is named in this repo. Until Compliance and Technology name one, the handoff is a direct assignment between those two roles.
