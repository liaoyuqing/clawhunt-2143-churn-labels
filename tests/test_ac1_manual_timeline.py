"""AC1: 10 fictional companies; expected labels are in manual_timeline.json."""
import datetime as dt
from sqlalchemy import select
from churn_labels import policy
from churn_labels.build_churn_labels import build_labels, classify_snapshot, write_labels
from churn_labels.models import ChurnEvent, ChurnLabel, SnapshotCompany

def _hand(fx):
    return [(e["company_pid"], e["snapshot_date"], e["label"],
             e["label_reason"], e["observed_until"]) for e in fx["expected"]]

def test_ten_companies_and_hand_labels(populated_session, fixture_data):
    assert len({c["pid"] for c in fixture_data["companies"]}) == 10
    session, cutoff = populated_session
    rows = build_labels(session, data_cutoff=cutoff)
    assert [r.as_tuple() for r in rows] == _hand(fixture_data)
    write_labels(session, rows, label_schema="calib")
    stored = session.scalars(select(ChurnLabel).order_by(
        ChurnLabel.company_pid, ChurnLabel.snapshot_date)).all()
    assert [(r.company_pid, r.snapshot_date.isoformat(), r.label,
             r.label_reason, r.observed_until.isoformat())
            for r in stored] == _hand(fixture_data)

def test_all_reasons_and_negative_label(populated_session):
    session, cutoff = populated_session
    rows = build_labels(session, data_cutoff=cutoff)
    assert {"no_renewal", "confirmed_churn", "non_recoverable"} <= {
        r.label_reason for r in rows}
    key = {(r.company_pid, r.snapshot_date.isoformat()): r for r in rows}
    assert key[("CO-JUNIPER", "2025-04-01")].label == 1   # renewed after grace
    assert key[("CO-INDIGO", "2025-06-01")].label_reason == "negative"

def test_closed_window_boundary():
    """[snapshot, +90d] closed: event on window_end counts, +1 day does not."""
    snap = SnapshotCompany(snapshot_date=dt.date(2025, 1, 1), company_pid="CO-EDGE",
        lifecycle="active", joined_at=dt.date(2022, 1, 1),
        membership_end_date=dt.date(2026, 1, 1), membership_active=True)
    end = snap.snapshot_date + dt.timedelta(days=policy.OBSERVATION_WINDOW_DAYS)
    assert end == dt.date(2025, 4, 1)
    on = [ChurnEvent(company_pid="CO-EDGE", event_date=end,
                     reason="churn", confirmed=True)]
    assert classify_snapshot(snap, [], on, dt.date(2025, 12, 31)).label == 1
    off = [ChurnEvent(company_pid="CO-EDGE",
                      event_date=end + dt.timedelta(days=1),
                      reason="churn", confirmed=True)]
    r = classify_snapshot(snap, [], off, dt.date(2025, 12, 31))
    assert r.label == 0 and r.label_reason == policy.NEGATIVE
