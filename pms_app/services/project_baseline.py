from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import Optional

from sqlalchemy import func, select
from sqlalchemy.orm import lazyload

from pms_app.extensions import db
from pms_app.models.contract import Contract
from pms_app.models.item import ContractItem
from pms_app.models.project import Project
from pms_app.models.project_baseline import ProjectBaseline, ProjectBaselineItem, ProjectBaselineDependency
from pms_app.models.schedule_dependency import ScheduleDependency
from pms_app.utils.cpm import calculate_cpm


def create_draft_baseline(
    project_id: int,
    *,
    user_id: Optional[int],
    effective_from: Optional[date] = None,
    source: Optional[str] = None,
    notes: Optional[str] = None,
) -> ProjectBaseline:
    """Create the next numbered draft and snapshot the project's current WBS/CBS values.

    Callers must enforce project authorization before invoking this service.
    """
    project = db.session.execute(
        select(Project).options(lazyload("*")).where(Project.id == project_id).with_for_update()
    ).scalar_one_or_none()
    if project is None:
        raise LookupError("Project not found")

    latest_version = db.session.query(func.max(ProjectBaseline.version)).filter(
        ProjectBaseline.project_id == project.id
    ).scalar()
    baseline = ProjectBaseline(
        company_id=project.company_id,
        project_id=project.id,
        version=int(latest_version or 0) + 1,
        status="draft",
        effective_from=effective_from,
        baseline_start_date=project.baseline_start_date,
        baseline_finish_date=project.baseline_finish_date,
        budget_at_completion=None,
        currency=project.base_currency,
        source=(source or "").strip()[:80] or None,
        notes=(notes or "").strip() or None,
        created_by_id=user_id,
    )
    db.session.add(baseline)
    db.session.flush()

    items = (
        db.session.query(ContractItem)
        .join(Contract, Contract.id == ContractItem.contract_id)
        .filter(Contract.project_id == project.id)
        .order_by(Contract.id.asc(), ContractItem.sort_order.asc(), ContractItem.id.asc())
        .all()
    )
    item_bac_values = [item.bac for item in items]
    if project.total_budget is not None:
        # An explicit project-level BAC is authoritative even when item-level
        # breakdown is incomplete; the snapshot still preserves each known item BAC.
        baseline.budget_at_completion = project.total_budget
    elif items and all(value is not None for value in item_bac_values):
        baseline.budget_at_completion = sum(item_bac_values, start=Decimal("0"))
    else:
        # A partial sum is not a valid project BAC. Keep it unknown rather than
        # presenting an understated total as if it were complete.
        baseline.budget_at_completion = None

    for item in items:
        baseline.items.append(
            ProjectBaselineItem(
                contract_item_id=item.id,
                contract_id=item.contract_id,
                wbs_code=item.wbs_code,
                cbs_code=item.cbs_code,
                item_title=item.title,
                currency=item.currency or item.contract.currency or project.base_currency,
                bac=item.bac,
                baseline_start_date=item.baseline_start_date,
                baseline_end_date=item.baseline_end_date,
                estimated_duration=item.estimated_duration,
                is_milestone=bool(item.is_milestone),
                # Do not fabricate a time-phased profile from a single data-date %
                planned_progress_curve=None,
                sort_order=item.sort_order or 0,
            )
        )
    db.session.flush()

    # Capture the current working schedule graph into this baseline version.
    # Future edits to working dependencies must never rewrite an approved snapshot.
    baseline_item_by_source_id = {
        snapshot.contract_item_id: snapshot
        for snapshot in baseline.items
        if snapshot.contract_item_id is not None
    }
    source_dependencies = (
        db.session.query(ScheduleDependency)
        .filter_by(project_id=project.id, company_id=project.company_id)
        .order_by(ScheduleDependency.id.asc())
        .all()
    )
    for dependency in source_dependencies:
        predecessor = baseline_item_by_source_id.get(dependency.predecessor_item_id)
        successor = baseline_item_by_source_id.get(dependency.successor_item_id)
        if predecessor is None or successor is None:
            raise ValueError(
                "A schedule dependency references an item outside the baseline snapshot."
            )
        baseline.dependencies.append(
            ProjectBaselineDependency(
                predecessor_baseline_item_id=predecessor.id,
                successor_baseline_item_id=successor.id,
                relationship_type=dependency.relationship_type,
                lag_days=dependency.lag_days,
            )
        )

    db.session.flush()
    return baseline


def approve_baseline(baseline_id: int, *, approver_id: int) -> ProjectBaseline:
    """Atomically promote a draft; retain the previously approved version."""
    baseline = db.session.execute(
        select(ProjectBaseline).options(lazyload("*")).where(ProjectBaseline.id == baseline_id).with_for_update()
    ).scalar_one_or_none()
    if baseline is None:
        raise LookupError("Baseline not found")
    if baseline.status != "draft":
        raise ValueError("Only a draft baseline can be approved")

    project = db.session.execute(
        select(Project).options(lazyload("*")).where(Project.id == baseline.project_id).with_for_update()
    ).scalar_one()
    if project.company_id != baseline.company_id:
        raise ValueError("Baseline tenant does not match its project")
    if not baseline.items:
        raise ValueError("A baseline must contain at least one WBS item")

    for item in baseline.items:
        if item.baseline_start_date and item.baseline_end_date:
            if item.baseline_end_date < item.baseline_start_date:
                raise ValueError(f"Invalid baseline dates for item {item.item_title}")

    if baseline.dependencies:
        cpm = calculate_cpm(
            baseline.items,
            baseline.dependencies,
            project_start=baseline.baseline_start_date,
        )
        if not cpm["ok"]:
            raise ValueError("Baseline schedule logic is invalid: " + " ".join(cpm["errors"][:3]))

    active = (
        db.session.query(ProjectBaseline)
        .filter(
            ProjectBaseline.project_id == project.id,
            ProjectBaseline.status == "approved",
            ProjectBaseline.id != baseline.id,
        )
        .with_for_update()
        .all()
    )
    now = datetime.utcnow()
    for previous in active:
        previous.status = "superseded"
        previous.updated_at = now

    baseline.status = "approved"
    baseline.approved_by_id = approver_id
    baseline.approved_at = now
    baseline.updated_at = now
    db.session.flush()
    return baseline
