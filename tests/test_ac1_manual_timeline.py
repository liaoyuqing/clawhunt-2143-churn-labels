"""AC1 -- ten fictional companies with hand-built timelines.

The expected label of every snapshot is written by hand in the fixture
(tests/fixtures/manual_timeline.json, field "expected"); this test asserts the
generator reproduces those hand results exactly, and that the database matches
the same rows after persistence.
"""
from __future__ import annotations

from sqlalchemy import select

from churn_labels.build_churn_labels import build_labels, write_labels
from churn_labels.models import ChurnLabel


def test_ten_companies_present(fixture_data):
    assert len(fixture_data["companies"]) == 10
    pids = {c["pid"] for c in fixture_data["companies"]}
    assert len(pids) == 10


def test_labels_match_hand_computed(populated_session, fixture_data):
    session, cutoff = populated_session
    rows = build_labels(session, data_cutoff=cutoff)
    got = [r.as_tuple() for r in rows]
    expected = [
        (e["company_pid"], e["snapshot_date"], e["label"], e["label_reason"],
         e["observed_until"])
        for e in fixture_data["expected"]
    ]
    assert got == expected


def test_persisted_table_matches_hand_computed(populated_session, fixture_data):
    session, cutoff = populated_session
    rows = build_labels(session, data_cutoff=cutoff)
    write_labels(session, rows, label_schema="calib")
    stored = session.scalars(
        select(ChurnLabel).order_by(ChurnLabel.company_pid, ChurnLabel.snapshot_date)
    ).all()
    got = [(r.company_pid, r.snapshot_date.isoformat(), r.label, r.label_reason,
            r.observed_until.isoformat()) for r in stored]
    expected = [
        (e["company_pid"], e["snapshot_date"], e["label"], e["label_reason"],
         e["observed_until"])
        for e in fixture_data["expected"]
    ]
    assert got == expected


def test_positive_rules_covered(populated_session):
    session, cutoff = populated_session
    reasons = {r.label_reason for r in build_labels(session, data_cutoff=cutoff)}
    # R1 and R2 both fire in the fixture; the non_recoverable overlay also shows.
    assert "no_renewal" in reasons
    assert "confirmed_churn" in reasons
    assert "non_recoverable" in reasons


def test_day_arithmetic_is_inclusive(populated_session):
    """Guard the exact boundary days (30-day grace, 90-day window)."""
    session, cutoff = populated_session
    by_key = {(r.company_pid, r.snapshot_date.isoformat()): r
              for r in build_labels(session, data_cutoff=cutoff)}
    # JUNIPER renewal lands one day past the grace end -> still positive.
    assert by_key[("CO-JUNIPER", "2025-04-01")].label == 1
    # INDIGO renewal lands inside the grace -> negative.
    assert by_key[("CO-INDIGO", "2025-06-01")].label == 0
