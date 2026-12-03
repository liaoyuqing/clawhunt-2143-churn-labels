"""Source (CRM) tables and the calibration output table.

Source tables model S2-CRM core objects. In a live deployment they live in the
CRM schema; here they are ordinary SQLAlchemy 2 mapped classes.
"""
from __future__ import annotations

import datetime as _dt

from sqlalchemy import Boolean, Date, Integer, String
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


class Company(Base):
    __tablename__ = "company"
    __table_args__ = {"schema": "crm"}

    pid: Mapped[str] = mapped_column(String(64), primary_key=True)
    name: Mapped[str] = mapped_column(String(200))
    lifecycle: Mapped[str | None] = mapped_column(String(32), nullable=True)


class Membership(Base):
    __tablename__ = "membership"
    __table_args__ = {"schema": "crm"}

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    company_pid: Mapped[str] = mapped_column(String(64), index=True)
    start_date: Mapped[_dt.date] = mapped_column(Date)
    end_date: Mapped[_dt.date] = mapped_column(Date)


class Renewal(Base):
    __tablename__ = "renewal"
    __table_args__ = {"schema": "crm"}

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    company_pid: Mapped[str] = mapped_column(String(64), index=True)
    renewal_date: Mapped[_dt.date] = mapped_column(Date)
    effective_date: Mapped[_dt.date] = mapped_column(Date)


class ChurnEvent(Base):
    __tablename__ = "churn_event"
    __table_args__ = {"schema": "crm"}

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    company_pid: Mapped[str] = mapped_column(String(64), index=True)
    event_date: Mapped[_dt.date] = mapped_column(Date)
    # reason values: churn / deregistered / relocated (staff-recorded)
    reason: Mapped[str] = mapped_column(String(32))
    confirmed: Mapped[bool] = mapped_column(Boolean, default=True)


class SnapshotCompany(Base):
    """Per-snapshot company view (one row per active company per month)."""

    __tablename__ = "snapshot_company"
    __table_args__ = {"schema": "crm"}

    snapshot_date: Mapped[_dt.date] = mapped_column(Date, primary_key=True)
    company_pid: Mapped[str] = mapped_column(String(64), primary_key=True)
    lifecycle: Mapped[str | None] = mapped_column(String(32), nullable=True)
    joined_at: Mapped[_dt.date | None] = mapped_column(Date, nullable=True)
    membership_end_date: Mapped[_dt.date | None] = mapped_column(Date, nullable=True)
    membership_active: Mapped[bool] = mapped_column(Boolean, default=True)


class ChurnLabel(Base):
    """Output table: calib.churn_label."""

    __tablename__ = "churn_label"
    __table_args__ = {"schema": "calib"}

    company_pid: Mapped[str] = mapped_column(String(64), primary_key=True)
    snapshot_date: Mapped[_dt.date] = mapped_column(Date, primary_key=True)
    label: Mapped[int | None] = mapped_column(Integer, nullable=True)
    label_reason: Mapped[str] = mapped_column(String(64))
    observed_until: Mapped[_dt.date] = mapped_column(Date)
