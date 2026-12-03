"""Import the historical incident CSV into the manager tables. Does not run at API startup."""

from __future__ import annotations

import argparse
import sys
import uuid
from pathlib import Path

_REPO = Path(__file__).resolve().parents[1]
_API = _REPO / "services" / "api"
_RULES = _REPO / "packages" / "shared" / "incident_rules"
for _path in (str(_API), str(_RULES)):
    if _path not in sys.path:
        sys.path.insert(0, _path)

from sqlmodel import Session  # noqa: E402

from app.agent.privacy import is_phi_block, validate_memory_text  # noqa: E402
from app.database import get_engine, init_db  # noqa: E402
from app.incidents.repository import (  # noqa: E402
    fingerprint_exists,
    insert_incident,
    seed_fingerprint,
)
from incident_rules.load import LoadError, load_incidents  # noqa: E402
from incident_rules.manager import (  # noqa: E402
    MapError,
    map_branch,
    map_category,
    map_status,
    parse_csv_date,
    title_from_description,
)
from incident_rules.models import IncidentRecord  # noqa: E402
from incident_rules.validate import validate_records  # noqa: E402

DEFAULT_CSV = _REPO / "scripts" / "incidents-healthcore.csv"
SEED_ACTOR = "seed"


def _blocked(text: str) -> bool:
    return is_phi_block(validate_memory_text(text))


def import_csv(path: Path) -> int:
    try:
        records = load_incidents(path)
    except LoadError as exc:
        print(f"unreadable reason={type(exc).__name__}")
        return 1
    result = validate_records(records)
    init_db()
    inserted = 0
    skipped = 0
    failed: list[tuple[int, str]] = []
    with Session(get_engine()) as session:
        try:
            for record in result.valid:
                outcome = _import_one(session, record)
                if outcome == "inserted":
                    inserted += 1
                elif outcome == "duplicate":
                    skipped += 1
                else:
                    failed.append((record.row_number, outcome))
            session.commit()
        except Exception:
            session.rollback()
            print("failed reason=rolled_back")
            return 1
    print(f"read={len(records)}")
    print(f"invalid={result.invalid_total}")
    for row_number, reason in result.invalid_rows:
        print(f"invalid row={row_number} reason={reason}")
    print(f"inserted={inserted}")
    print(f"duplicate_skipped={skipped}")
    print(f"failed={len(failed)}")
    for row_number, reason in failed:
        print(f"failed row={row_number} reason={reason}")
    return 0


def _import_one(session: Session, record: IncidentRecord) -> str:
    description = record.source_description
    title = title_from_description(description)
    if not title:
        return "empty_title"
    try:
        status = map_status(record.status)
        category = map_category(record.category)
        created_at = parse_csv_date(record.date)
    except MapError as exc:
        return exc.reason_code
    if _blocked(title) or _blocked(description):
        return "privacy_blocked"
    fingerprint = seed_fingerprint(record.incident_id, title, created_at)
    if fingerprint_exists(session, fingerprint):
        return "duplicate"
    insert_incident(
        session,
        incident_id=uuid.uuid4().hex,
        commit=False,
        title=title,
        description=description,
        category=category,
        status=status,
        origin="customer",
        branch=map_branch(record.clinic_id),
        actor_id=SEED_ACTOR,
        created_at=created_at,
        fingerprint=fingerprint,
    )
    return "inserted"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Seed manager incidents from the historical CSV.")
    parser.add_argument("source", nargs="?", default=str(DEFAULT_CSV))
    args = parser.parse_args(argv)
    return import_csv(Path(args.source))


if __name__ == "__main__":
    raise SystemExit(main())
