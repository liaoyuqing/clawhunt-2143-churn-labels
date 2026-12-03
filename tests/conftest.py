"""Shared pytest fixtures."""
from __future__ import annotations

import datetime as _dt
import sys
from pathlib import Path

import pytest

SRC = Path(__file__).resolve().parents[1] / "src"
sys.path.insert(0, str(SRC))

from sqlalchemy.orm import Session  # noqa: E402

from churn_labels.build_churn_labels import connect_engine  # noqa: E402
from churn_labels.seed import create_all, load_fixture, seed_companies  # noqa: E402


@pytest.fixture()
def fixture_data() -> dict:
    return load_fixture()


@pytest.fixture()
def populated_session():
    fixture = load_fixture()
    engine = connect_engine(None)
    create_all(engine)
    with Session(engine) as session:
        seed_companies(session, fixture)
        cutoff = _dt.date.fromisoformat(fixture["data_cutoff"])
        yield session, cutoff
