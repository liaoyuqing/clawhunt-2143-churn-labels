"""Churn-label policy constants and label-reason vocabulary.

The numbers here are the frozen definitions taken from the ticket. Changing any
of them changes the meaning of every historical label, so they live in one place
and are asserted by tests.
"""
from __future__ import annotations

from dataclasses import dataclass

# --- Positive rules -------------------------------------------------------
OBSERVATION_WINDOW_DAYS = 90     # width of the observation window from a snapshot
RENEWAL_GRACE_DAYS = 30          # grace period after membership expiry
# --- Exclusion rules ------------------------------------------------------
ONBOARDING_GRACE_DAYS = 30       # membership considered still onboarding this long

# --- Label-reason vocabulary ---------------------------------------------
# label == 1 (流失正例):
NO_RENEWAL = "no_renewal"                    # expiry passed, no renewal within grace
CONFIRMED_CHURN = "confirmed_churn"          # staff confirmed the company churned
NON_RECOVERABLE = "non_recoverable"          # deregistered / relocated: excluded from evaluation
# label == 0 (未流失负例):
NEGATIVE = "negative"
# label is NULL (排除，不进训练/评估):
EXCL_ONBOARDING = "onboarding_grace"
EXCL_MEMBERSHIP_TERMINATED = "membership_terminated"
EXCL_WINDOW_OPEN = "observation_window_open"

EXCLUSION_REASONS = frozenset(
    {EXCL_ONBOARDING, EXCL_MEMBERSHIP_TERMINATED, EXCL_WINDOW_OPEN}
)


@dataclass(frozen=True)
class LabelPolicy:
    observation_window_days: int = OBSERVATION_WINDOW_DAYS
    renewal_grace_days: int = RENEWAL_GRACE_DAYS
    onboarding_grace_days: int = ONBOARDING_GRACE_DAYS


DEFAULT_POLICY = LabelPolicy()
