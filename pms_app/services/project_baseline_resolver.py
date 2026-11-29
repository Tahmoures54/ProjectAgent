from __future__ import annotations

from datetime import date
from typing import Optional

from pms_app.models.project_baseline import ProjectBaseline


def baseline_effective_date(baseline: ProjectBaseline) -> Optional[date]:
    """Return the date from which a baseline is valid for historical reporting.

    Older snapshots may have no explicit effective_from value. In that case,
    use the frozen baseline start date, then the approval date as a last resort.
    """
    if baseline.effective_from is not None:
        return baseline.effective_from
    if baseline.baseline_start_date is not None:
        return baseline.baseline_start_date
    if baseline.approved_at is not None:
        return baseline.approved_at.date()
    return None


def resolve_project_baseline(project, as_of: Optional[date] = None) -> Optional[ProjectBaseline]:
    """Resolve the approved baseline applicable to a project and reporting date.

    For a current report (as_of=None), only the active approved version is used.
    For a historical report, superseded versions remain eligible, but a version
    effective after the report date is never selected. Draft snapshots are never
    eligible. The project and company predicates are both applied as a tenant
    boundary, even when the caller already holds a Project instance.
    """
    project_id = getattr(project, "id", None)
    company_id = getattr(project, "company_id", None)
    if project_id is None or company_id is None:
        return None

    query = ProjectBaseline.query.filter(
        ProjectBaseline.project_id == project_id,
        ProjectBaseline.company_id == company_id,
        ProjectBaseline.status.in_((["approved"] if as_of is None else ["approved", "superseded"])),
    )
    candidates = query.order_by(
        ProjectBaseline.version.desc(),
        ProjectBaseline.id.desc(),
    ).all()

    if as_of is None:
        return candidates[0] if candidates else None

    eligible = [
        baseline
        for baseline in candidates
        if (effective := baseline_effective_date(baseline)) is not None and effective <= as_of
    ]
    if not eligible:
        return None
    return max(
        eligible,
        key=lambda baseline: (
            baseline_effective_date(baseline),
            baseline.version,
            baseline.id,
        ),
    )



def has_project_baseline_history(project) -> bool:
    """Whether this project has any approved snapshot, even if none is effective yet."""
    project_id = getattr(project, "id", None)
    company_id = getattr(project, "company_id", None)
    if project_id is None or company_id is None:
        return False
    return ProjectBaseline.query.filter(
        ProjectBaseline.project_id == project_id,
        ProjectBaseline.company_id == company_id,
        ProjectBaseline.status.in_(("approved", "superseded")),
    ).first() is not None
