"""AC2 -- rows whose observation window has not closed get a NULL label and
stay out of the evaluation set.
"""
from __future__ import annotations

from churn_labels.analysis import evaluation_views, is_evaluated, monthly_stats
from churn_labels.build_churn_labels import build_labels
from churn_labels import policy


def test_open_window_rows_have_null_label(populated_session):
    session, cutoff = populated_session
    rows = build_labels(session, data_cutoff=cutoff)
    open_rows = [r for r in rows if r.label_reason == policy.EXCL_WINDOW_OPEN]
    assert open_rows, "fixture must contain at least one unfinished window"
    for r in open_rows:
        assert r.label is None
        assert r.observed_until > cutoff


def test_open_window_rows_excluded_from_eval(populated_session):
    session, cutoff = populated_session
    rows = build_labels(session, data_cutoff=cutoff)
    evaluated = [r for r in rows if is_evaluated(r)]
    assert all(r.label_reason != policy.EXCL_WINDOW_OPEN for r in evaluated)
    # The evaluated count equals the rows with a resolved label.
    assert len(evaluated) == sum(1 for r in rows if r.label is not None)


def test_last_snapshot_month_has_excluded_rows(populated_session):
    session, cutoff = populated_session
    stats = {m.month: m for m in monthly_stats(build_labels(session, data_cutoff=cutoff))}
    # HALO snapshots 2025-08 and 2025-09 both have open windows.
    assert stats["2025-08"].excluded >= 1
    assert stats["2025-09"].excluded >= 1


def test_window_boundary_exact(populated_session):
    """A snapshot whose observed_until equals the cutoff is closed, not open."""
    session, cutoff = populated_session
    rows = build_labels(session, data_cutoff=cutoff)
    for r in rows:
        if r.observed_until == cutoff:
            assert r.label_reason != policy.EXCL_WINDOW_OPEN


def test_evaluation_views_drop_window_open(populated_session):
    session, cutoff = populated_session
    rows = build_labels(session, data_cutoff=cutoff)
    views = evaluation_views(rows)
    resolved = sum(1 for r in rows if r.label is not None)
    assert views["with_non_recoverable"].total == resolved
