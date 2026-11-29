from datetime import date
from decimal import Decimal

from pms_app.models.company import Company
from pms_app.models.contract import Contract
from pms_app.models.item import ContractItem
from pms_app.models.project import Project
from pms_app.services.project_baseline import approve_baseline, create_draft_baseline
from pms_app.services.project_baseline_resolver import (
    baseline_effective_date,
    resolve_project_baseline,
)


def _project(session, suffix):
    company = Company(name=f"Resolver {suffix}")
    session.add(company)
    session.flush()
    project = Project(
        company_id=company.id,
        project_code=f"RES-{suffix}",
        project_name="Resolver test",
        industry="construction",
        base_currency="IRR",
        baseline_start_date=date(2026, 1, 1),
        baseline_finish_date=date(2026, 12, 31),
    )
    session.add(project)
    session.flush()
    contract = Contract(
        company_id=company.id,
        project_id=project.id,
        contract_number=f"RES-C-{suffix}",
        contract_title="Contract",
        contract_type="EPC",
        pricing_model="lumpsum",
        currency="IRR",
        status="active",
    )
    session.add(contract)
    session.flush()
    session.add(ContractItem(
        company_id=company.id,
        contract_id=contract.id,
        title="Work",
        adjusted_amount=Decimal("100"),
        baseline_start_date=date(2026, 1, 1),
        baseline_end_date=date(2026, 12, 31),
    ))
    session.commit()
    return project


def test_current_resolver_returns_only_active_approved_baseline(db_session):
    project = _project(db_session, "CURRENT")
    first = create_draft_baseline(project.id, user_id=None, effective_from=date(2026, 1, 1))
    db_session.commit()
    approve_baseline(first.id, approver_id=None)
    db_session.commit()

    second = create_draft_baseline(project.id, user_id=None, effective_from=date(2026, 7, 1))
    db_session.commit()
    approve_baseline(second.id, approver_id=None)
    db_session.commit()

    assert resolve_project_baseline(project).id == second.id


def test_historical_resolver_selects_baseline_effective_on_report_date(db_session):
    project = _project(db_session, "HISTORY")
    first = create_draft_baseline(project.id, user_id=None, effective_from=date(2026, 1, 1))
    db_session.commit()
    approve_baseline(first.id, approver_id=None)
    db_session.commit()

    second = create_draft_baseline(project.id, user_id=None, effective_from=date(2026, 7, 1))
    db_session.commit()
    approve_baseline(second.id, approver_id=None)
    db_session.commit()

    assert resolve_project_baseline(project, date(2026, 6, 30)).id == first.id
    assert resolve_project_baseline(project, date(2026, 7, 1)).id == second.id


def test_draft_baseline_is_never_selected(db_session):
    project = _project(db_session, "DRAFT")
    draft = create_draft_baseline(project.id, user_id=None, effective_from=date(2026, 1, 1))
    db_session.commit()

    assert resolve_project_baseline(project) is None
    assert resolve_project_baseline(project, date(2026, 12, 31)) is None
    assert baseline_effective_date(draft) == date(2026, 1, 1)


def test_historical_resolver_does_not_use_future_or_undated_baseline(db_session):
    project = _project(db_session, "FUTURE")
    future = create_draft_baseline(project.id, user_id=None, effective_from=date(2027, 1, 1))
    db_session.commit()
    approve_baseline(future.id, approver_id=None)
    db_session.commit()

    assert resolve_project_baseline(project, date(2026, 12, 31)) is None
