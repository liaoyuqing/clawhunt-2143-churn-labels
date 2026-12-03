"""Configuration must come from the environment only, and fail loudly."""

from __future__ import annotations

import pytest

from churn_labels.config import Settings, load_settings


def test_reads_from_environment(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "sqlite+pysqlite:///:memory:")
    monkeypatch.setenv("DATA_CUTOFF", "2025-09-30")
    monkeypatch.setenv("RANDOM_SEED", "7")
    s = load_settings()
    assert s.database_url == "sqlite+pysqlite:///:memory:"
    assert s.data_cutoff.isoformat() == "2025-09-30"
    assert s.random_seed == 7


def test_empty_database_url_means_offline(monkeypatch):
    monkeypatch.delenv("DATABASE_URL", raising=False)
    assert Settings.from_env().database_url is None


def test_bad_cutoff_raises(monkeypatch):
    monkeypatch.setenv("DATA_CUTOFF", "not-a-date")
    with pytest.raises(RuntimeError):
        load_settings()


def test_bad_seed_raises(monkeypatch):
    monkeypatch.setenv("RANDOM_SEED", "abc")
    with pytest.raises(RuntimeError):
        load_settings()
