"""Runtime configuration.

Every value that could differ between environments is read from the process
environment. Nothing security-relevant has a hard-coded fallback: an empty
connection string simply selects the offline in-memory database, and a malformed
value raises immediately instead of silently degrading.
"""
from __future__ import annotations

import datetime as _dt
import os
from dataclasses import dataclass


def _optional(name: str) -> str | None:
    value = os.environ.get(name, "").strip()
    return value or None


def _parse_date(value: str | None) -> _dt.date | None:
    if value is None:
        return None
    try:
        return _dt.date.fromisoformat(value)
    except ValueError as exc:
        raise RuntimeError(f"DATA_CUTOFF is not an ISO date: {value!r}") from exc


@dataclass(frozen=True)
class Settings:
    database_url: str | None
    data_cutoff: _dt.date | None
    random_seed: int

    @classmethod
    def from_env(cls) -> "Settings":
        seed_raw = os.environ.get("RANDOM_SEED", "42").strip()
        try:
            seed = int(seed_raw)
        except ValueError as exc:
            raise RuntimeError("RANDOM_SEED must be an integer") from exc
        return cls(
            database_url=_optional("DATABASE_URL"),
            data_cutoff=_parse_date(_optional("DATA_CUTOFF")),
            random_seed=seed,
        )


def load_settings() -> Settings:
    """Read settings from the environment and validate them."""
    return Settings.from_env()
