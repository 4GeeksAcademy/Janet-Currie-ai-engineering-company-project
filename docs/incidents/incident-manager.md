# Incident manager

Staff incidents are stored in the existing SQLModel database. The CSV analyzer remains a legacy upload and does not write these rows.

## Start

`init_db()` creates `managed_incident`, `managed_incident_import`, and `managed_incident_status_event` on API startup. It does not import the CSV.

Seed once, against the database in `DATABASE_URL`:

```bash
uv --directory services/api run python ../../scripts/seed_incidents.py
```

A second run inserts nothing and skips the rows already recorded in the import ledger.

## Routes

All five routes require the existing staff JWT.

- `POST /api/incidents`
- `GET /api/incidents`
- `GET /api/incidents/{id}`
- `PATCH /api/incidents/{id}/status`
- `GET /api/incidents/summary`

`GET /summary` is declared before `GET /{id}`. Manager validation returns 400. `/api/incidents/analyze` and `/api/incidents/results/export` stay 422/400 as before and do not insert manager rows.

## Shared package

CSV rules and the manager vocabulary live in `packages/shared/incident_rules`. `scripts/src` reexports the CSV loader and first-match validator. The API image installs the package with `requirements.txt`.

## Seed result on this fixture

The file has 100 rows. The analyzer accepts 94 and rejects 6. Status becomes 28 open, 52 resolved, and 14 discarded. Category becomes 61 patient experience, 20 billing, and 13 other. Origin is customer for all 94.

The briefing's branch totals do not match this fixture. The mapped counts from the 94 valid rows are: central 7, austin_north 7, houston_med_center 7, miami_brickell 7, orlando_east 7, tampa_bay 7, atlanta_midtown 13, savannah 6, london_city 11, london_west 11, manchester_central 11, and dallas_uptown, san_antonio_west, and miami_doral at 0. The seed keeps every valid row.

## Legacy boundary

The assistant incident tool still looks up `HC-######` through the in-memory analyzer. Those ids are not manager ids. There is no reverse clinic map.
