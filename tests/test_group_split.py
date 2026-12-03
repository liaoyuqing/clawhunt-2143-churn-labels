"""Company-grouped split must never leak a company across train and test."""
from __future__ import annotations

from collections import Counter

from churn_labels.analysis import assert_group_disjoint, group_split
from churn_labels.build_churn_labels import build_labels


def test_split_is_disjoint(populated_session):
    session, cutoff = populated_session
    pids = [r.company_pid for r in build_labels(session, data_cutoff=cutoff)]
    split = group_split(pids, test_fraction=0.2, seed=42)
    assert_group_disjoint(split)
    assert split.train and split.test


def test_every_company_lands_in_exactly_one_side(populated_session):
    session, cutoff = populated_session
    pids = sorted({r.company_pid for r in build_labels(session, data_cutoff=cutoff)})
    split = group_split(pids, test_fraction=0.2, seed=42)
    assert set(pids) == (split.train | split.test)
    assert not (split.train & split.test)


def test_multiple_snapshots_stay_together(populated_session):
    """A company with several snapshots is always wholly in one side."""
    session, cutoff = populated_session
    rows = build_labels(session, data_cutoff=cutoff)
    counts = Counter(r.company_pid for r in rows)
    multi = {pid for pid, n in counts.items() if n > 1}
    split = group_split([r.company_pid for r in rows], test_fraction=0.2, seed=42)
    for pid in multi:
        assert (pid in split.train) ^ (pid in split.test)
