"""Create schemas/tables and load the fictional fixture into an engine.

The ten-company fixture under ``tests/fixtures/manual_timeline.json`` is the
single source of truth shared by the demo CLI and the AC1 test.
"""
from __future__ import annotations

import datetime as _dt
import json
from pathlib import Path

from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from .models import Base, ChurnEvent, Company, Renewal, SnapshotCompany


def default_fixture_path() -> Path:
    return Path(__file__).resolve().parents[2] / "tests" / "fixtures" / "manual_timeline.json"


def load_fixture(path: str | Path | None = None) -> dict:
    p = Path(path) if path is not None else default_fixture_path()
    with p.open("r", encoding="utf-8") as fh:
        return json.load(fh)


def create_all(engine: Engine) -> None:
    Base.metadata.create_all(engine)


def _d(value: str) -> _dt.date:
    return _dt.date.fromisoformat(value)


def seed_companies(session: Session, fixture: dict | None = None) -> int:
    """Insert every company/snapshot from the fixture and return the snapshot count."""
    fixture = fixture if fixture is not None else load_fixture()
    added = 0
    for c in fixture["companies"]:
        session.add(Company(pid=c["pid"], name=c["name"], lifecycle="active"))
        for r in c.get("renewals", []):
            session.add(Renewal(company_pid=c["pid"],
                                renewal_date=_d(r["renewal_date"]),
                                effective_date=_d(r["effective_date"])))
        for ev in c.get("churns", []):
            session.add(ChurnEvent(company_pid=c["pid"],
                                   event_date=_d(ev["event_date"]),
                                   reason=ev["reason"], confirmed=True))
        for s in c["snapshots"]:
            session.add(SnapshotCompany(
                snapshot_date=_d(s["snapshot_date"]),
                company_pid=c["pid"],
                lifecycle="active",
                joined_at=_d(c["joined_at"]),
                membership_end_date=_d(s["membership_end_date"]),
                membership_active=s["membership_active"],
            ))
            added += 1
    session.commit()
    return added
