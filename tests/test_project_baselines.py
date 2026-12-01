from datetime import date
from decimal import Decimal

import pytest

from pms_app.models.company import Company
from pms_app.models.contract import Contract
from pms_app.models.item import ContractItem
from pms_app.models.project import Project
from pms_app.models.project_baseline import ProjectBaseline
from pms_app.models.schedule_dependency import ScheduleDependency
from pms_app.models.user import User
from pms_app.services.project_baseline import approve_baseline, create_draft_baseline


def _project_with_items(session, code="BASELINE"):
    company = Company(name=f"{code} Co")
    session.add(company)
    session.flush()
    user = User(email=f"{code.lower()}@example.com", company_id=company.id)
    user.set_password("Test-password-123!")
    session.add(user)
    project = Project(
        company_id=company.id,
        project_code=code,
        project_name=f"{code} Project",
        industry="construction",
        base_currency="IRR",
        status="active",
        baseline_start_date=date(2026, 1, 1),
        baseline_finish_date=date(2026, 12, 31),
    )
    session.add(project)
    session.flush()
    contract = Contract(
        company_id=company.id,
        project_id=project.id,
        contract_number=f"C-{code}",
        contract_title="Main contract",
        contract_type="EPC",
        pricing_model="lumpsum",
        currency="IRR",
        status="active",
    )
    session.add(contract)
    session.flush()
    item = ContractItem(
        company_id=company.id,
        contract_id=contract.id,
        title="Civil works",
        wbs_code="1.1",
        cbs_code="CIV",
        original_amount=Decimal("1000"),
        adjusted_amount=Decimal("1100"),
        baseline_start_date=date(2026, 1, 1),
        baseline_end_date=date(2026, 6, 30),
        sort_order=1,
    )
    session.add(item)
    session.commit()
    return project, user, item


def test_baseline_draft_snapshots_values_and_does_not_mutate_source(db_session):
    project, user, item = _project_with_items(db_session)
    baseline = create_draft_baseline(project.id, user_id=user.id, effective_from=date(2026, 1, 1))
    db_session.commit()

    assert baseline.version == 1
    assert baseline.status == "draft"
    assert baseline.baseline_start_date == date(2026, 1, 1)
    assert baseline.baseline_finish_date == date(2026, 12, 31)
    assert baseline.budget_at_completion == Decimal("1100")
    assert baseline.currency == "IRR"
    assert len(baseline.items) == 1
    snapshot = baseline.items[0]
    assert snapshot.contract_item_id == item.id
    assert snapshot.bac == Decimal("1100.00")
    assert snapshot.wbs_code == "1.1"
    assert snapshot.planned_progress_curve is None
    assert item.adjusted_amount == Decimal("1100")



def test_baseline_snapshots_schedule_dependencies_and_freezes_them(db_session):
    project, user, first_item = _project_with_items(db_session, "BASELINE_CPM")
    second_item = ContractItem(
        company_id=project.company_id,
        contract_id=first_item.contract_id,
        title="Mechanical installation",
        wbs_code="1.2",
        original_amount=Decimal("500"),
        adjusted_amount=Decimal("500"),
        estimated_duration=Decimal("90"),
        sort_order=2,
    )
    milestone = ContractItem(
        company_id=project.company_id,
        contract_id=first_item.contract_id,
        title="Mechanical completion",
        wbs_code="1.3",
        is_milestone=True,
        sort_order=3,
    )
    db_session.add_all([second_item, milestone])
    db_session.flush()
    dependencies = [
        ScheduleDependency(
            company_id=project.company_id,
            project_id=project.id,
            predecessor_item_id=first_item.id,
            successor_item_id=second_item.id,
            relationship_type="FS",
            lag_days=0,
            created_by_id=user.id,
        ),
        ScheduleDependency(
            company_id=project.company_id,
            project_id=project.id,
            predecessor_item_id=second_item.id,
            successor_item_id=milestone.id,
            relationship_type="FS",
            lag_days=0,
            created_by_id=user.id,
        ),
    ]
    db_session.add_all(dependencies)
    db_session.commit()

    baseline = create_draft_baseline(project.id, user_id=user.id)
    db_session.commit()

    assert len(baseline.dependencies) == 2
    snapshot = baseline.dependencies[0]
    source_to_snapshot = {
        item.contract_item_id: item.id for item in baseline.items
    }
    assert snapshot.predecessor_baseline_item_id == source_to_snapshot[first_item.id]
    assert snapshot.successor_baseline_item_id == source_to_snapshot[second_item.id]
    assert snapshot.relationship_type == "FS"
    assert snapshot.lag_days == 0

    baseline_items_by_source_id = {
        item.contract_item_id: item for item in baseline.items
    }
    duration_snapshot = baseline_items_by_source_id[second_item.id]
    milestone_snapshot = baseline_items_by_source_id[milestone.id]
    assert duration_snapshot.estimated_duration == Decimal("90")
    assert duration_snapshot.is_milestone is False
    assert milestone_snapshot.estimated_duration is None
    assert milestone_snapshot.is_milestone is True

    approve_baseline(baseline.id, approver_id=user.id)
    db_session.commit()

    snapshot.lag_days = 3
    with pytest.raises(ValueError, match="immutable"):
        db_session.flush()
    db_session.rollback()


def test_baseline_budget_is_unknown_when_any_item_bac_is_missing(db_session):
    project, user, item = _project_with_items(db_session, "BASELINE_MISSING_BAC")
    missing_item = ContractItem(
        company_id=project.company_id,
        contract_id=item.contract_id,
        title="Unpriced electrical works",
        wbs_code="1.2",
        sort_order=2,
    )
    db_session.add(missing_item)
    db_session.commit()

    baseline = create_draft_baseline(project.id, user_id=user.id)
    db_session.commit()

    assert len(baseline.items) == 2
    assert baseline.budget_at_completion is None
    assert baseline.items[0].bac == Decimal("1100.00")
    assert baseline.items[1].bac is None


def test_explicit_project_budget_remains_authoritative_when_item_bac_is_missing(db_session):
    project, user, item = _project_with_items(db_session, "BASELINE_EXPLICIT_BAC")
    project.total_budget = Decimal("5000")
    missing_item = ContractItem(
        company_id=project.company_id,
        contract_id=item.contract_id,
        title="Unpriced electrical works",
        wbs_code="1.2",
        sort_order=2,
    )
    db_session.add(missing_item)
    db_session.commit()

    baseline = create_draft_baseline(project.id, user_id=user.id)
    db_session.commit()

    assert baseline.budget_at_completion == Decimal("5000")


def test_approving_new_baseline_supersedes_previous_without_overwriting(db_session):
    project, user, item = _project_with_items(db_session, "BASELINE2")
    first = create_draft_baseline(project.id, user_id=user.id)
    db_session.commit()
    approve_baseline(first.id, approver_id=user.id)
    db_session.commit()

    item.adjusted_amount = Decimal("1250")
    db_session.commit()
    second = create_draft_baseline(project.id, user_id=user.id)
    db_session.commit()

    assert second.version == 2
    assert second.items[0].bac == Decimal("1250.00")

    approve_baseline(second.id, approver_id=user.id)
    db_session.commit()
    db_session.refresh(first)
    db_session.refresh(second)

    assert first.status == "superseded"
    assert second.status == "approved"
    assert first.items[0].bac == Decimal("1100.00")
    assert second.items[0].bac == Decimal("1250.00")


def test_only_one_approved_baseline_per_project_is_allowed(db_session):
    project, user, _ = _project_with_items(db_session, "BASELINE3")
    first = create_draft_baseline(project.id, user_id=user.id)
    second = create_draft_baseline(project.id, user_id=user.id)
    db_session.commit()
    approve_baseline(first.id, approver_id=user.id)
    db_session.commit()

    second.status = "approved"
    with pytest.raises(Exception):
        db_session.commit()
    db_session.rollback()


def test_approved_baseline_snapshot_cannot_be_modified_or_deleted(db_session):
    project, user, _ = _project_with_items(db_session, "BASELINE4")
    baseline = create_draft_baseline(project.id, user_id=user.id)
    db_session.commit()
    approve_baseline(baseline.id, approver_id=user.id)
    db_session.commit()

    baseline.items[0].bac = Decimal("9999")
    with pytest.raises(ValueError, match="immutable"):
        db_session.flush()
    db_session.rollback()

    baseline = db_session.get(ProjectBaseline, baseline.id)
    with pytest.raises(ValueError, match="cannot be deleted"):
        db_session.delete(baseline)
        db_session.flush()
    db_session.rollback()
