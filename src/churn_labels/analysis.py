"""Reporting helpers: monthly sample counts, grouped split, dual evaluation.

These functions never mutate the label rows; they are pure projections used by
tests and by the CLI report commands.
"""
from __future__ import annotations

import random
from dataclasses import dataclass
from typing import Iterable, Sequence

from .build_churn_labels import LabeledRow


def is_evaluated(row: LabeledRow) -> bool:
    """A row enters the evaluation set only when its label is resolved (not NULL)."""
    return row.label is not None


@dataclass
class MonthStat:
    month: str
    total: int
    positive: int
    negative: int
    excluded: int

    def to_row(self) -> tuple:
        return (self.month, self.total, self.positive, self.negative, self.excluded)


def monthly_stats(rows: Iterable[LabeledRow]) -> list[MonthStat]:
    """Per-snapshot-month counts of positive / negative / excluded rows."""
    buckets: dict[str, MonthStat] = {}
    for r in rows:
        key = r.snapshot_date.strftime("%Y-%m")
        bucket = buckets.setdefault(key, MonthStat(key, 0, 0, 0, 0))
        bucket.total += 1
        if r.label == 1:
            bucket.positive += 1
        elif r.label == 0:
            bucket.negative += 1
        else:
            bucket.excluded += 1
    return [buckets[k] for k in sorted(buckets)]


@dataclass(frozen=True)
class Split:
    train: frozenset[str]
    test: frozenset[str]


def group_split(
    company_pids: Sequence[str], test_fraction: float = 0.2, seed: int = 42
) -> Split:
    """Split companies (not rows) so no company lands in both train and test."""
    unique = sorted(set(company_pids))
    if len(unique) < 2:
        return Split(frozenset(unique), frozenset())
    rng = random.Random(seed)
    shuffled = unique[:]
    rng.shuffle(shuffled)
    n_test = max(1, round(len(shuffled) * test_fraction))
    n_test = min(n_test, len(shuffled) - 1)
    test = frozenset(shuffled[:n_test])
    train = frozenset(shuffled[n_test:])
    return Split(train, test)


def assert_group_disjoint(split: Split) -> None:
    overlap = split.train & split.test
    if overlap:
        raise AssertionError(f"company leakage across split: {sorted(overlap)}")


@dataclass
class EvalView:
    name: str
    positive: int
    negative: int

    @property
    def total(self) -> int:
        return self.positive + self.negative

    @property
    def positive_rate(self) -> float:
        return 0.0 if self.total == 0 else self.positive / self.total


def evaluation_views(rows: Iterable[LabeledRow]) -> dict[str, EvalView]:
    """Positive/negative counts for the with and without non_recoverable views."""
    with_nr = EvalView("with_non_recoverable", 0, 0)
    without_nr = EvalView("without_non_recoverable", 0, 0)
    for r in rows:
        if not is_evaluated(r):
            continue
        if r.label == 1:
            with_nr.positive += 1
        else:
            with_nr.negative += 1
        if r.label_reason == "non_recoverable":
            continue
        if r.label == 1:
            without_nr.positive += 1
        else:
            without_nr.negative += 1
    return {"with_non_recoverable": with_nr, "without_non_recoverable": without_nr}
