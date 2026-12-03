"""Build the calibration churn-label table ``calib.churn_label``.

Inputs are the CRM source tables (memberships, renewals, staff churn events and
the monthly per-company snapshot). For every company present in a monthly
snapshot this module decides whether the company churned inside the 90-day
observation window that starts on the snapshot date, applying the exclusion
rules first.

Policy (frozen from the ticket):
  Positive rules (either one -> label = 1):
    R1  the membership expired and no renewal was generated within the 30-day
        grace period after expiry;
    R2  staff confirmed the churn (company lifecycle became "churned").
  Exclusion rules (label stays NULL and the row is kept out of train/eval):
    E1  the snapshot falls inside the onboarding grace period (first 30 days);
    E2  the membership was already terminated on the snapshot date;
    E3  the observation window has not finished (observed_until > data cutoff).
  Reason overlay:
    a churn whose cause is deregistration or relocation is recorded with
    label_reason = "non_recoverable"; evaluation reports both with and without
    these rows.
"""
from __future__ import annotations

import argparse
import datetime as _dt
import sys
from dataclasses import dataclass
from typing import Iterable

from sqlalchemy import delete, select, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from . import policy
from .config import load_settings
from .models import ChurnEvent, ChurnLabel, Renewal, SnapshotCompany


@dataclass(frozen=True)
class LabeledRow:
    company_pid: str
    snapshot_date: _dt.date
    label: int | None
    label_reason: str
    observed_until: _dt.date

    def as_tuple(self) -> tuple:
        return (self.company_pid, self.snapshot_date.isoformat(), self.label,
                self.label_reason, self.observed_until.isoformat())


def _load_events(
    session: Session, company_pid: str
) -> tuple[list[Renewal], list[ChurnEvent]]:
    renewals = session.scalars(
        select(Renewal).where(Renewal.company_pid == company_pid)
    ).all()
    churns = session.scalars(
        select(ChurnEvent).where(
            ChurnEvent.company_pid == company_pid,
            ChurnEvent.confirmed.is_(True),
        )
    ).all()
    return list(renewals), list(churns)


def classify_snapshot(
    snapshot: SnapshotCompany,
    renewals: Iterable[Renewal],
    churns: Iterable[ChurnEvent],
    data_cutoff: _dt.date,
    pol: policy.LabelPolicy = policy.DEFAULT_POLICY,
) -> LabeledRow:
    """Return the label row for one company snapshot.

    Order of evaluation matters: the exclusion rules that depend only on the
    snapshot date are checked before any positive rule, and E3 (window still
    open) is checked before looking at events so an unfinished window can never
    produce a positive label.
    """
    snap = snapshot.snapshot_date
    observed_until = snap + _dt.timedelta(days=pol.observation_window_days)

    def row(label: int | None, reason: str) -> LabeledRow:
        return LabeledRow(snapshot.company_pid, snap, label, reason, observed_until)

    # E2 -- membership already terminated on the snapshot date.
    terminated = snapshot.membership_active is False or (
        snapshot.membership_end_date is not None and snapshot.membership_end_date < snap
    )
    if terminated:
        return row(None, policy.EXCL_MEMBERSHIP_TERMINATED)

    # E1 -- still inside the onboarding grace period.
    if snapshot.joined_at is not None:
        onboarding_end = snapshot.joined_at + _dt.timedelta(days=pol.onboarding_grace_days)
        if snap <= onboarding_end:
            return row(None, policy.EXCL_ONBOARDING)

    # E3 -- observation window not finished as of the data cutoff.
    if observed_until > data_cutoff:
        return row(None, policy.EXCL_WINDOW_OPEN)

    window_end = min(observed_until, data_cutoff)

    # R2 -- staff confirmed the churn inside the window.
    # A deregistration / relocation is still a churn (label = 1); its reason is
    # tagged non_recoverable so evaluation can report both the with- and the
    # without-non_recoverable views.
    for ev in sorted(churns, key=lambda e: e.event_date):
        if snap <= ev.event_date <= window_end:
            if ev.reason in ("deregistered", "relocated"):
                return row(1, policy.NON_RECOVERABLE)
            return row(1, policy.CONFIRMED_CHURN)

    # R1 -- membership expired and no renewal generated within the grace period.
    expiry = snapshot.membership_end_date
    if expiry is not None and snap <= expiry <= window_end:
        grace_end = expiry + _dt.timedelta(days=pol.renewal_grace_days)
        renewed = any(
            expiry < r.renewal_date <= grace_end for r in renewals
        )
        if not renewed:
            return row(1, policy.NO_RENEWAL)

    # Survived the window: a genuine negative (label = 0, not churned).
    return row(0, policy.NEGATIVE)


def build_labels(
    session: Session,
    data_cutoff: _dt.date | None = None,
    pol: policy.LabelPolicy = policy.DEFAULT_POLICY,
) -> list[LabeledRow]:
    """Compute a label row for every snapshot row, ordered by company then date."""
    snapshots = session.scalars(
        select(SnapshotCompany).order_by(
            SnapshotCompany.company_pid, SnapshotCompany.snapshot_date
        )
    ).all()
    if data_cutoff is None:
        data_cutoff = _derive_cutoff(session, snapshots)
    rows: list[LabeledRow] = []
    cache: dict[str, tuple[list[Renewal], list[ChurnEvent]]] = {}
    for snap in snapshots:
        if snap.company_pid not in cache:
            cache[snap.company_pid] = _load_events(session, snap.company_pid)
        renewals, churns = cache[snap.company_pid]
        rows.append(classify_snapshot(snap, renewals, churns, data_cutoff, pol))
    return rows


def _derive_cutoff(session: Session, snapshots: list[SnapshotCompany]) -> _dt.date:
    candidates: list[_dt.date] = [s.snapshot_date for s in snapshots]
    candidates += list(session.scalars(select(Renewal.renewal_date)).all())
    candidates += list(session.scalars(select(ChurnEvent.event_date)).all())
    if not candidates:
        raise RuntimeError("cannot derive a data cutoff: no source rows")
    return max(candidates)


def write_labels(
    session: Session, rows: list[LabeledRow], label_schema: str = "calib"
) -> int:
    """Replace the contents of ``<label_schema>.churn_label`` with ``rows``."""
    session.execute(text(f'DELETE FROM "{label_schema}".churn_label'))
    for r in rows:
        session.add(ChurnLabel(
            company_pid=r.company_pid,
            snapshot_date=r.snapshot_date,
            label=r.label,
            label_reason=r.label_reason,
            observed_until=r.observed_until,
        ))
    session.commit()
    return len(rows)


def connect_engine(database_url: str | None) -> Engine:
    """Create an engine. Empty URL -> offline SQLite in-memory with crm/calib schemas."""
    from sqlalchemy import create_engine, event
    from sqlalchemy.pool import StaticPool

    if database_url:
        return create_engine(database_url, future=True)
    engine = create_engine("sqlite+pysqlite:///:memory:", future=True,
                           poolclass=StaticPool,
                           connect_args={"check_same_thread": False})

    @event.listens_for(engine, "connect")
    def _create_schemas(dbapi_conn, _rec):
        cur = dbapi_conn.cursor()
        cur.execute("ATTACH DATABASE ':memory:' AS crm")
        cur.execute("ATTACH DATABASE ':memory:' AS calib")
        cur.close()

    return engine


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Build calib.churn_label")
    parser.add_argument("--database-url", default=None,
                        help="override DATABASE_URL (empty -> offline SQLite)")
    parser.add_argument("--cutoff", default=None, help="override DATA_CUTOFF (ISO date)")
    parser.add_argument("--demo", action="store_true",
                        help="create tables and load the fictional sample data (offline only)")
    parser.add_argument("--print", action="store_true", dest="do_print",
                        help="print the generated rows as a table")
    args = parser.parse_args(argv)

    settings = load_settings()
    url = args.database_url if args.database_url is not None else settings.database_url
    cutoff = settings.data_cutoff
    if args.cutoff:
        cutoff = _dt.date.fromisoformat(args.cutoff)

    if url is None and not args.demo:
        raise SystemExit(
            "offline mode has an empty database: pass --demo to load the fictional "
            "sample, or set DATABASE_URL to a database that already holds the CRM tables"
        )

    engine = connect_engine(url)
    with Session(engine) as session:
        if args.demo:
            from .seed import create_all, load_fixture, seed_companies
            create_all(engine)
            fixture = load_fixture()
            seed_companies(session, fixture)
            if cutoff is None:
                cutoff = _dt.date.fromisoformat(fixture["data_cutoff"])
        rows = build_labels(session, data_cutoff=cutoff)
        if args.do_print:
            header = "company_pid | snapshot_date | label | label_reason | observed_until"
            print(header)
            print("-" * len(header))
            for r in rows:
                cells = ["" if v is None else str(v) for v in r.as_tuple()]
                print(" | ".join(cells))
    return 0


if __name__ == "__main__":
    sys.exit(main())
