"""Append-only actual-cost ledger with approval and reversal semantics."""
from __future__ import annotations

from datetime import datetime
from decimal import Decimal

from sqlalchemy import event, inspect, select

from pms_app.extensions import db


def utcnow() -> datetime:
    return datetime.utcnow()


class ActualCostEntry(db.Model):
    """A dated cost document. Posted entries are immutable; corrections use reversals."""

    __tablename__ = "actual_cost_entries"

    id = db.Column(db.Integer, primary_key=True)
    company_id = db.Column(db.Integer, db.ForeignKey("companies.id", ondelete="CASCADE"), nullable=False, index=True)
    project_id = db.Column(db.Integer, db.ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True)
    contract_item_id = db.Column(db.Integer, db.ForeignKey("contract_items.id", ondelete="CASCADE"), nullable=False, index=True)
    cost_date = db.Column(db.Date, nullable=False, index=True)
    amount = db.Column(db.Numeric(18, 2), nullable=False)
    currency = db.Column(db.String(10), nullable=False)
    source_reference = db.Column(db.String(120), nullable=True, index=True)
    description = db.Column(db.String(500), nullable=True)
    status = db.Column(db.String(20), nullable=False, default="draft", index=True)
    reversal_of_id = db.Column(db.Integer, db.ForeignKey("actual_cost_entries.id", ondelete="RESTRICT"), nullable=True, unique=True)
    created_by_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    posted_by_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    posted_at = db.Column(db.DateTime, nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    project = db.relationship("Project", lazy="select")
    contract_item = db.relationship("ContractItem", lazy="select")
    company = db.relationship("Company", lazy="select")
    created_by = db.relationship("User", foreign_keys=[created_by_id], lazy="select")
    posted_by = db.relationship("User", foreign_keys=[posted_by_id], lazy="select")
    reversal_of = db.relationship("ActualCostEntry", remote_side=[id], foreign_keys=[reversal_of_id], uselist=False, lazy="select")

    __table_args__ = (
        db.CheckConstraint("amount <> 0", name="ck_actual_cost_entries_nonzero_amount"),
        db.CheckConstraint("status IN ('draft', 'posted')", name="ck_actual_cost_entries_status"),
        db.CheckConstraint("length(currency) BETWEEN 3 AND 10", name="ck_actual_cost_entries_currency_length"),
        db.Index("ix_actual_cost_entries_item_date_status", "contract_item_id", "cost_date", "status"),
        db.Index("ix_actual_cost_entries_project_date_status", "project_id", "cost_date", "status"),
    )


@event.listens_for(ActualCostEntry, "before_update")
def _protect_posted_cost_entry(mapper, connection, target):
    persisted_status = connection.execute(
        select(ActualCostEntry.status).where(ActualCostEntry.id == target.id)
    ).scalar_one_or_none()
    if persisted_status == "posted":
        raise ValueError("سند هزینه ثبت‌شده قابل ویرایش نیست؛ برای اصلاح، سند معکوس ثبت کنید.")


@event.listens_for(ActualCostEntry, "before_delete")
def _protect_posted_cost_entry_delete(mapper, connection, target):
    persisted_status = connection.execute(
        select(ActualCostEntry.status).where(ActualCostEntry.id == target.id)
    ).scalar_one_or_none()
    if persisted_status == "posted":
        raise ValueError("سند هزینه ثبت‌شده قابل حذف نیست.")
