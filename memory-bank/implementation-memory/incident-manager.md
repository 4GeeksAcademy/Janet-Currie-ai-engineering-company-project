# Incident manager

## Purpose

Give staff a saved incident list, a registration form, and network totals. The historical CSV is a one-time seed. The CSV analyzer remains a labeled legacy upload.

## Final Behavior

Authenticated staff can create an incident, filter the list, change status along the allowed edges, and read a summary that ignores list filters. Identifying free text is refused and is not stored. A second seed skips the rows already imported.

## Architecture and Data Flow

`packages/shared/incident_rules` holds the CSV rules and the manager vocabulary. `scripts/seed_incidents.py` validates, maps, and inserts. The API routes in `services/api/app/routers/incidents.py` read and write `managed_incident`. The staff pages are `/incidents`, `/incidents/new`, and `/incidents/legacy`.

## Important Files

- `packages/shared/incident_rules/`
- `scripts/seed_incidents.py`
- `services/api/app/incidents/models.py`
- `services/api/app/incidents/repository.py`
- `uis/web/src/components/incidents/`

## Interfaces and Contracts

`POST`, `GET`, `GET /{id}`, `PATCH /{id}/status`, and `GET /summary` under `/api/incidents`. Manager validation is HTTP 400. The analyzer routes do not insert manager rows.

## Decisions and Constraints

No severity, owner, country, or resolution note. User accounts stay in TinyDB. The assistant tool still uses legacy `HC-######` ids. This fixture's branch counts differ from the briefing and are documented in `docs/incidents/incident-manager.md`.

## Validation

`uv --directory services/api run pytest tests/test_incident_manager.py tests/test_incidents_api.py` passed: 21 passed. The form Jest test passed.

## Maintenance Notes

Rebuild the API image before expecting the container to import `incident_rules`. Do not run the seed against a database you cannot replace.
