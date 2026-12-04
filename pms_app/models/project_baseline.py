from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import Optional

from sqlalchemy import event, inspect, select
from sqlalchemy.orm import object_session

from pms_app.extensions import db


def utcnow() -> datetime:
    return datetime.utcnow()


class ProjectBaseline(db.Model):
    """Immutable, versioned snapshot of an approved project plan."""

    __tablename__ = "project_baselines"

    id = db.Column(db.Integer, primary_key=True)
    company_id = db.Column(db.Integer, db.ForeignKey("companies.id", ondelete="CASCADE"), nullable=False, index=True)
    project_id = db.Column(db.Integer, db.ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True)
    version = db.Column(db.Integer, nullable=False)
    status = db.Column(db.String(20), nullable=False, default="draft", index=True)
    effective_from = db.Column(db.Date, nullable=True)
    baseline_start_date = db.Column(db.Date, nullable=True)
    baseline_finish_date = db.Column(db.Date, nullable=True)
    budget_at_completion = db.Column(db.Numeric(18, 2), nullable=True)
    currency = db.Column(db.String(10), nullable=True)
    source = db.Column(db.String(80), nullable=True)
    notes = db.Column(db.Text, nullable=True)
    created_by_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    approved_by_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    approved_at = db.Column(db.DateTime, nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    updated_at = db.Column(db.DateTime, nullable=False, default=utcnow, onupdate=utcnow)

    project = db.relationship("Project", backref=db.backref("baselines", lazy="dynamic"), lazy="select")
    company = db.relationship("Company", lazy="select")
    created_by = db.relationship("User", foreign_keys=[created_by_id], lazy="select")
    approved_by = db.relationship("User", foreign_keys=[approved_by_id], lazy="select")
    items = db.relationship(
        "ProjectBaselineItem",
        back_populates="baseline",
        cascade="all, delete-orphan",
        order_by="ProjectBaselineItem.sort_order.asc(), ProjectBaselineItem.id.asc()",
        lazy="select",
    )

    dependencies = db.relationship(
        "ProjectBaselineDependency",
        back_populates="baseline",
        cascade="all, delete-orphan",
        order_by="ProjectBaselineDependency.id.asc()",
        lazy="select",
    )

    __table_args__ = (
        db.UniqueConstraint("project_id", "version", name="uq_project_baselines_project_version"),
        db.CheckConstraint("version > 0", name="ck_project_baselines_positive_version"),
        db.CheckConstraint("status IN ('draft', 'approved', 'superseded')", name="ck_project_baselines_status"),
        db.Index(
            "uq_project_baselines_one_approved",
            "project_id",
            unique=True,
            sqlite_where=db.text("status = 'approved'"),
            postgresql_where=db.text("status = 'approved'"),
        ),
        db.Index("ix_project_baselines_project_status", "project_id", "status"),
    )

    @property
    def is_editable(self) -> bool:
        return self.status == "draft"


class ProjectBaselineItem(db.Model):
    """Frozen WBS/CBS item values captured when a baseline version is created."""

    __tablename__ = "project_baseline_items"

    id = db.Column(db.Integer, primary_key=True)
    baseline_id = db.Column(db.Integer, db.ForeignKey("project_baselines.id", ondelete="CASCADE"), nullable=False, index=True)
    contract_item_id = db.Column(db.Integer, db.ForeignKey("contract_items.id", ondelete="SET NULL"), nullable=True, index=True)
    contract_id = db.Column(db.Integer, db.ForeignKey("contracts.id", ondelete="SET NULL"), nullable=True, index=True)

    wbs_code = db.Column(db.String(80), nullable=True)
    cbs_code = db.Column(db.String(80), nullable=True)
    item_title = db.Column(db.String(200), nullable=False)
    currency = db.Column(db.String(10), nullable=True)
    bac = db.Column(db.Numeric(18, 2), nullable=True)
    baseline_start_date = db.Column(db.Date, nullable=True)
    baseline_end_date = db.Column(db.Date, nullable=True)
    estimated_duration = db.Column(db.Numeric(18, 4), nullable=True)
    is_milestone = db.Column(db.Boolean, nullable=False, default=False, server_default=db.false())
    planned_progress_curve = db.Column(db.JSON, nullable=True)
    sort_order = db.Column(db.Integer, nullable=False, default=0)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    baseline = db.relationship("ProjectBaseline", back_populates="items")
    contract_item = db.relationship("ContractItem", lazy="select")
    contract = db.relationship("Contract", lazy="select")

    __table_args__ = (
        db.UniqueConstraint("baseline_id", "contract_item_id", name="uq_project_baseline_items_item"),
        db.CheckConstraint("bac IS NULL OR bac >= 0", name="ck_project_baseline_items_nonnegative_bac"),
        db.CheckConstraint(
            "baseline_start_date IS NULL OR baseline_end_date IS NULL OR baseline_end_date >= baseline_start_date",
            name="ck_project_baseline_items_date_order",
        ),
        db.Index("ix_project_baseline_items_baseline_sort", "baseline_id", "sort_order"),
    )

    @property
    def bac_decimal(self) -> Optional[Decimal]:
        return Decimal(str(self.bac)) if self.bac is not None else None


class ProjectBaselineDependency(db.Model):
    """Immutable snapshot of a schedule relationship inside one baseline version."""

    __tablename__ = "project_baseline_dependencies"

    id = db.Column(db.Integer, primary_key=True)
    baseline_id = db.Column(
        db.Integer,
        db.ForeignKey("project_baselines.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    predecessor_baseline_item_id = db.Column(
        db.Integer,
        db.ForeignKey("project_baseline_items.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    successor_baseline_item_id = db.Column(
        db.Integer,
        db.ForeignKey("project_baseline_items.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    relationship_type = db.Column(db.String(2), nullable=False, default="FS", server_default="FS")
    lag_days = db.Column(db.Integer, nullable=False, default=0, server_default="0")
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    baseline = db.relationship("ProjectBaseline", back_populates="dependencies")
    predecessor = db.relationship(
        "ProjectBaselineItem",
        foreign_keys=[predecessor_baseline_item_id],
        lazy="joined",
    )
    successor = db.relationship(
        "ProjectBaselineItem",
        foreign_keys=[successor_baseline_item_id],
        lazy="joined",
    )

    __table_args__ = (
        db.CheckConstraint(
            "predecessor_baseline_item_id <> successor_baseline_item_id",
            name="ck_project_baseline_dependencies_not_self",
        ),
        db.CheckConstraint(
            "relationship_type IN ('FS', 'SS', 'FF', 'SF')",
            name="ck_project_baseline_dependencies_relationship_type",
        ),
        db.CheckConstraint(
            "lag_days BETWEEN -3650 AND 3650",
            name="ck_project_baseline_dependencies_lag_range",
        ),
        db.UniqueConstraint(
            "baseline_id",
            "predecessor_baseline_item_id",
            "successor_baseline_item_id",
            name="uq_project_baseline_dependency_pair",
        ),
        db.Index(
            "ix_project_baseline_dependencies_baseline_predecessor",
            "baseline_id",
            "predecessor_baseline_item_id",
        ),
        db.Index(
            "ix_project_baseline_dependencies_baseline_successor",
            "baseline_id",
            "successor_baseline_item_id",
        ),
    )

    @property
    def predecessor_item_id(self) -> int:
        return int(self.predecessor_baseline_item_id)

    @property
    def successor_item_id(self) -> int:
        return int(self.successor_baseline_item_id)




@event.listens_for(ProjectBaseline, "before_update")
def _protect_approved_baseline(mapper, connection, target):
    # Inspect the persisted state rather than relying on ORM attribute history.
    # Attribute history may have no deleted value when an expired attribute is
    # assigned, which previously rejected legitimate draft edits/approval.
    persisted_status = connection.execute(
        select(ProjectBaseline.status).where(ProjectBaseline.id == target.id)
    ).scalar_one_or_none()

    if persisted_status is None or persisted_status == "draft":
        return

    state = inspect(target)
    changed = {
        attr.key
        for attr in state.attrs
        if attr.history.has_changes()
    }

    # The sole allowed mutation of a previously approved snapshot is the
    # one-way transition to superseded when its replacement is approved.
    if (
        persisted_status == "approved"
        and target.status == "superseded"
        and changed.issubset({"status", "updated_at"})
    ):
        return

    raise ValueError("Approved or superseded baseline snapshots are immutable")

@event.listens_for(ProjectBaseline, "before_delete")
def _protect_baseline_delete(mapper, connection, target):
    if target.status != "draft":
        raise ValueError("Approved or superseded baseline snapshots cannot be deleted")


@event.listens_for(ProjectBaselineDependency, "before_update")
@event.listens_for(ProjectBaselineDependency, "before_delete")
def _protect_baseline_dependency(mapper, connection, target):
    baseline_status = connection.execute(
        select(ProjectBaseline.status).where(ProjectBaseline.id == target.baseline_id)
    ).scalar_one_or_none()
    if baseline_status != "draft":
        raise ValueError("Dependencies in approved or superseded baselines are immutable")


@event.listens_for(ProjectBaselineItem, "before_update")
@event.listens_for(ProjectBaselineItem, "before_delete")
def _protect_baseline_item(mapper, connection, target):
    # When deleting a baseline itself, SQLAlchemy's delete-orphan cascade may
    # visit its items first. Let that cascade reach the parent guard, which
    # raises the more accurate "baseline cannot be deleted" error. Direct
    # deletion of an item from a frozen baseline remains prohibited.
    session = object_session(target)
    if session is not None and any(
        isinstance(obj, ProjectBaseline) and obj.id == target.baseline_id
        for obj in session.deleted
    ):
        return

    baseline_status = connection.execute(
        select(ProjectBaseline.status).where(ProjectBaseline.id == target.baseline_id)
    ).scalar_one_or_none()
    if baseline_status != "draft":
        raise ValueError("Items in approved or superseded baselines are immutable")
