"""AC2: open-window rows get NULL label and are excluded from evaluation."""
from churn_labels import policy
from churn_labels.analysis import evaluation_views, is_evaluated, monthly_stats
from churn_labels.build_churn_labels import build_labels

def test_open_window_null_and_excluded(populated_session):
    session, cutoff = populated_session
    rows = build_labels(session, data_cutoff=cutoff)
    open_rows = [r for r in rows if r.label_reason == policy.EXCL_WINDOW_OPEN]
    assert open_rows
    assert all(r.label is None and r.observed_until > cutoff for r in open_rows)
    evaluated = [r for r in rows if is_evaluated(r)]
    assert all(r.label_reason != policy.EXCL_WINDOW_OPEN for r in evaluated)
    assert len(evaluated) == sum(1 for r in rows if r.label is not None)

def test_late_months_boundary_and_views(populated_session):
    session, cutoff = populated_session
    rows = build_labels(session, data_cutoff=cutoff)
    stats = {m.month: m for m in monthly_stats(rows)}
    assert stats["2025-08"].excluded >= 1 and stats["2025-09"].excluded >= 1
    for r in rows:  # observed_until == cutoff is closed, not open
        if r.observed_until == cutoff:
            assert r.label_reason != policy.EXCL_WINDOW_OPEN
    resolved = sum(1 for r in rows if r.label is not None)
    assert evaluation_views(rows)["with_non_recoverable"].total == resolved
