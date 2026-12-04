from __future__ import annotations

from datetime import datetime

from pms_app.extensions import db


def utcnow() -> datetime:
    return datetime.utcnow()


class ScheduleDependency(db.Model):
    """Project-scoped FS/SS/FF/SF dependency between two WBS activities."""

    __tablename__ = "schedule_dependencies"

    id = db.Column(db.Integer, primary_key=True)
    company_id = db.Column(
        db.Integer,
        db.ForeignKey("companies.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    project_id = db.Column(
        db.Integer,
        db.ForeignKey("projects.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    predecessor_item_id = db.Column(
        db.Integer,
        db.ForeignKey("contract_items.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    successor_item_id = db.Column(
        db.Integer,
        db.ForeignKey("contract_items.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    relationship_type = db.Column(db.String(2), nullable=False, default="FS", server_default="FS")
    lag_days = db.Column(db.Integer, nullable=False, default=0, server_default="0")
    created_by_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    predecessor = db.relationship(
        "ContractItem",
        foreign_keys=[predecessor_item_id],
        lazy="joined",
    )
    successor = db.relationship(
        "ContractItem",
        foreign_keys=[successor_item_id],
        lazy="joined",
    )
    created_by = db.relationship("User", foreign_keys=[created_by_id], lazy="joined")

    __table_args__ = (
        db.CheckConstraint(
            "predecessor_item_id <> successor_item_id",
            name="ck_schedule_dependencies_not_self",
        ),
        db.CheckConstraint(
            "relationship_type IN ('FS', 'SS', 'FF', 'SF')",
            name="ck_schedule_dependencies_relationship_type",
        ),
        db.CheckConstraint(
            "lag_days BETWEEN -3650 AND 3650",
            name="ck_schedule_dependencies_lag_range",
        ),
        db.UniqueConstraint(
            "project_id",
            "predecessor_item_id",
            "successor_item_id",
            name="uq_schedule_dependency_project_pair",
        ),
        db.Index(
            "ix_schedule_dependencies_project_predecessor",
            "project_id",
            "predecessor_item_id",
        ),
        db.Index(
            "ix_schedule_dependencies_project_successor",
            "project_id",
            "successor_item_id",
        ),
    )

    def __repr__(self) -> str:
        return (
            f"<ScheduleDependency project_id={self.project_id} "
            f"{self.predecessor_item_id}->{self.successor_item_id} "
            f"lag={self.lag_days}>"
        )
