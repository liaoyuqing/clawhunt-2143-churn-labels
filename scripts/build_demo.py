"""Offline demo: load the ten fictional companies, build and persist labels.

Runs entirely on the SQLite in-memory database, so it needs no external service.
It prints the monthly positive/negative/excluded counts, the two evaluation
views (with and without non_recoverable) and the full label table.
"""
from __future__ import annotations

import datetime as _dt
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sqlalchemy import select  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402

from churn_labels.analysis import (  # noqa: E402
    evaluation_views,
    group_split,
    monthly_stats,
    assert_group_disjoint,
)
from churn_labels.build_churn_labels import (  # noqa: E402
    build_labels,
    connect_engine,
    write_labels,
)
from churn_labels.models import ChurnLabel  # noqa: E402
from churn_labels.seed import create_all, load_fixture, seed_companies  # noqa: E402


def main() -> int:
    fixture = load_fixture()
    cutoff = _dt.date.fromisoformat(fixture["data_cutoff"])
    engine = connect_engine(None)
    create_all(engine)
    with Session(engine) as session:
        seed_companies(session, fixture)
        rows = build_labels(session, data_cutoff=cutoff)
        n = write_labels(session, rows, label_schema="calib")
        persisted = session.scalars(
            select(ChurnLabel).order_by(ChurnLabel.company_pid, ChurnLabel.snapshot_date)
        ).all()

    print(f"wrote {n} rows into calib.churn_label; read back {len(persisted)} rows")
    print()
    print("== monthly sample counts (pos = label 1 churned, neg = label 0 retained) ==")
    print("month    | total | pos | neg | excluded")
    print("---------+-------+-----+-----+---------")
    for m in monthly_stats(rows):
        print(f"{m.month:8} | {m.total:5} | {m.positive:3} | {m.negative:3} | {m.excluded:8}")
    print()
    print("== evaluation views ==")
    views = evaluation_views(rows)
    for name, v in views.items():
        print(f"{name:24} pos={v.positive:3} neg={v.negative:3} "
              f"rate={v.positive_rate:.3f}")
    print()
    print("== group split (company-level) ==")
    split = group_split([r.company_pid for r in rows], test_fraction=0.2, seed=42)
    assert_group_disjoint(split)
    print(f"train companies: {sorted(split.train)}")
    print(f"test  companies: {sorted(split.test)}")
    print()
    print("== full label table ==")
    header = "company_pid | snapshot_date | label | label_reason | observed_until"
    print(header)
    print("-" * len(header))
    for r in rows:
        cells = ["" if v is None else str(v) for v in r.as_tuple()]
        print(" | ".join(cells))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
