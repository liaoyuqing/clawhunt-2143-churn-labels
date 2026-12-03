"""Calibration churn-label generator (fictional data only)."""

from .policy import LabelPolicy, DEFAULT_POLICY
from .build_churn_labels import build_labels, write_labels

__all__ = ["LabelPolicy", "DEFAULT_POLICY", "build_labels", "write_labels"]
