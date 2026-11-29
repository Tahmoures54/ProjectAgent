from datetime import date, datetime, time, timedelta
from decimal import Decimal

import pytest

from pms_app.extensions import db
from pms_app.models import Company, Contract, ContractItem, Project
from pms_app.models.actual_cost import ActualCostEntry
from pms_app.models import actual_cost as actual_cost_model
from pms_app.services.actual_cost_ledger import (
    actual_cost_as_of,
    create_draft_cost_entry,
    post_cost_entry,
    reverse_cost_entry,
)


def _cost_fixture(db_session):
    company = Company(name="Ledger Company")
    db_session.add(company)
    db_session.flush()
    project = Project(
        company_id=company.id, project_code="AC-1", project_name="Ledger Project",
        industry="construction", base_currency="IRR", status="active",
    )
    db_session.add(project)
    db_session.flush()
    contract = Contract(
        project_id=project.id, company_id=company.id, contract_number="AC-C1",
        contract_title="Ledger Contract", contract_type="EPC",
        pricing_model="lumpsum", currency="IRR",
    )
    item = ContractItem(
        contract=contract, company_id=company.id, title="Ledger WBS",
        description="Ledger WBS", original_amount=1000, adjusted_amount=1000,
    )
    db_session.add_all([project, contract, item])
    db_session.flush()
    return company, project, item


def test_actual_cost_ledger_only_counts_posted_entries_and_respects_as_of(db_session):
    company, project, item = _cost_fixture(db_session)
    today = date.today()
    draft = create_draft_cost_entry(
        company_id=company.id, project_id=project.id, contract_item_id=item.id,
        cost_date=today - timedelta(days=5), amount="125.50", currency="IRR",
    )
    db_session.commit()

    assert actual_cost_as_of(
        company_id=company.id, project_id=project.id, contract_item_id=item.id,
        as_of=today, currency="IRR",
    ) is None

    post_cost_entry(draft.id, company_id=company.id)
    db_session.commit()
    assert actual_cost_as_of(
        company_id=company.id, project_id=project.id, contract_item_id=item.id,
        as_of=today - timedelta(days=6), currency="IRR",
    ) is None
    # Posted today: excluded from earlier historical cut-offs.
    assert actual_cost_as_of(
        company_id=company.id, project_id=project.id, contract_item_id=item.id,
        as_of=today - timedelta(days=1), currency="IRR",
    ) is None
    assert actual_cost_as_of(
        company_id=company.id, project_id=project.id, contract_item_id=item.id,
        as_of=today, currency="IRR",
    ) == Decimal("125.50")


def test_actual_cost_reversal_is_a_new_dated_negative_document(db_session, monkeypatch):
    company, project, item = _cost_fixture(db_session)
    today = date.today()
    entry = create_draft_cost_entry(
        company_id=company.id, project_id=project.id, contract_item_id=item.id,
        cost_date=today - timedelta(days=1), amount="300", currency="IRR",
    )
    monkeypatch.setattr(
        actual_cost_model, "utcnow",
        lambda: datetime.combine(today - timedelta(days=1), time.min),
    )
    post_cost_entry(entry.id, company_id=company.id)
    db_session.commit()

    with pytest.raises(ValueError, match="قبل از سند اصلی"):
        reverse_cost_entry(
            entry.id, company_id=company.id, cost_date=date.today() - timedelta(days=2),
        )

    monkeypatch.setattr(
        actual_cost_model, "utcnow",
        lambda: datetime.combine(today, time.min),
    )
    reversal = reverse_cost_entry(
        entry.id, company_id=company.id, cost_date=today,
        reason="اصلاح سند", 
    )
    db_session.commit()

    before_reversal = actual_cost_as_of(
        company_id=company.id, project_id=project.id, contract_item_id=item.id,
        as_of=today - timedelta(days=1), currency="IRR",
    )
    after_reversal = actual_cost_as_of(
        company_id=company.id, project_id=project.id, contract_item_id=item.id,
        as_of=today, currency="IRR",
    )
    assert before_reversal == Decimal("300.00")
    assert after_reversal == Decimal("0.00")
    assert reversal.amount == Decimal("-300.00")
    assert reversal.reversal_of_id == entry.id


def test_posted_cost_entry_cannot_be_edited_or_deleted(db_session):
    company, project, item = _cost_fixture(db_session)
    entry = create_draft_cost_entry(
        company_id=company.id, project_id=project.id, contract_item_id=item.id,
        cost_date=date(2026, 3, 1), amount="10", currency="IRR",
    )
    post_cost_entry(entry.id, company_id=company.id)
    db_session.commit()

    entry.description = "tampered"
    with pytest.raises(ValueError, match="قابل ویرایش نیست"):
        db_session.flush()
    db_session.rollback()

    entry = db_session.get(ActualCostEntry, entry.id)
    db_session.delete(entry)
    with pytest.raises(ValueError, match="قابل حذف نیست"):
        db_session.flush()
    db_session.rollback()


def test_actual_cost_ledger_rejects_cross_project_item_and_invalid_amount(db_session):
    company, project, item = _cost_fixture(db_session)
    with pytest.raises(LookupError):
        create_draft_cost_entry(
            company_id=company.id, project_id=project.id + 1000,
            contract_item_id=item.id, cost_date=date(2026, 4, 1),
            amount="1", currency="IRR",
        )
    with pytest.raises(ValueError):
        create_draft_cost_entry(
            company_id=company.id, project_id=project.id,
            contract_item_id=item.id, cost_date=date(2026, 4, 1),
            amount="-1", currency="IRR",
        )
    with pytest.raises(ValueError):
        create_draft_cost_entry(
            company_id=company.id, project_id=project.id,
            contract_item_id=item.id, cost_date=date(2026, 4, 1),
            amount="1.001", currency="IRR",
        )


def test_actual_cost_as_of_rejects_mixed_currency_totals(db_session):
    company, project, item = _cost_fixture(db_session)
    for currency in ("IRR", "USD"):
        entry = create_draft_cost_entry(
            company_id=company.id, project_id=project.id, contract_item_id=item.id,
            cost_date=date.today(), amount="10", currency=currency,
        )
        post_cost_entry(entry.id, company_id=company.id)
    db_session.commit()

    with pytest.raises(ValueError, match="ارزهای متفاوت"):
        actual_cost_as_of(
            company_id=company.id, project_id=project.id, contract_item_id=item.id,
            as_of=date.today(), currency="IRR",
        )
