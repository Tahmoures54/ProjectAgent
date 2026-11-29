from datetime import date, datetime, time
from decimal import Decimal

from pms_app.extensions import db
from pms_app.models import Company, Contract, ContractItem, Project
from pms_app.models import actual_cost as actual_cost_model
from pms_app.services.actual_cost_ledger import create_draft_cost_entry, post_cost_entry
from pms_app.utils.evm import project_evm, generate_s_curve


def _project_with_item(db_session):
    company = Company(name="EVM Ledger Company")
    db_session.add(company)
    db_session.flush()
    project = Project(
        company_id=company.id,
        project_code="EVM-AC-1",
        project_name="EVM Ledger Project",
        industry="construction",
        base_currency="IRR",
        status="active",
        start_date=date(2026, 1, 1),
        finish_date=date(2026, 3, 31),
        baseline_start_date=date(2026, 1, 1),
        baseline_finish_date=date(2026, 3, 31),
        data_date=date(2026, 3, 31),
    )
    contract = Contract(
        project=project,
        company_id=company.id,
        contract_number="EVM-AC-C1",
        contract_title="EVM Ledger Contract",
        contract_type="EPC",
        pricing_model="lumpsum",
        currency="IRR",
    )
    item = ContractItem(
        contract=contract,
        company_id=company.id,
        title="Ledger WBS",
        description="Ledger WBS",
        adjusted_amount=1000,
        original_amount=1000,
        actual_cost=9999,  # Deliberately stale, undated legacy value.
        actual_progress_percentage=50,
        baseline_start_date=date(2026, 1, 1),
        baseline_end_date=date(2026, 3, 31),
    )
    db_session.add_all([project, contract, item])
    db_session.flush()
    return company, project, item


def _post_cost(db_session, company, project, item, monkeypatch, *, cost_date, amount, posted_at):
    draft = create_draft_cost_entry(
        company_id=company.id,
        project_id=project.id,
        contract_item_id=item.id,
        cost_date=cost_date,
        amount=amount,
        currency="IRR",
    )
    db_session.commit()
    monkeypatch.setattr(actual_cost_model, "utcnow", lambda: posted_at)
    post_cost_entry(draft.id, company_id=company.id)
    db_session.commit()


def test_project_evm_uses_posted_ledger_and_never_legacy_actual_cost(db_session, monkeypatch):
    company, project, item = _project_with_item(db_session)

    without_ledger = project_evm(project, as_of=date(2026, 3, 31))
    assert without_ledger.ac is None
    assert without_ledger.ac_complete is False
    assert without_ledger.cpi is None

    _post_cost(
        db_session, company, project, item, monkeypatch,
        cost_date=date(2026, 3, 20),
        amount="125.50",
        posted_at=datetime.combine(date(2026, 3, 21), time.min),
    )
    with_ledger = project_evm(project, as_of=date(2026, 3, 31))
    assert with_ledger.ac == Decimal("125.50")
    assert with_ledger.ac_complete is True
    assert with_ledger.cpi is not None


def test_s_curve_uses_cost_date_and_posting_cutoff_for_historical_ac(db_session, monkeypatch):
    company, project, item = _project_with_item(db_session)
    _post_cost(
        db_session, company, project, item, monkeypatch,
        cost_date=date(2026, 1, 10),
        amount="100",
        posted_at=datetime.combine(date(2026, 1, 11), time.min),
    )
    _post_cost(
        db_session, company, project, item, monkeypatch,
        cost_date=date(2026, 2, 10),
        amount="50",
        posted_at=datetime.combine(date(2026, 2, 11), time.min),
    )

    curve = generate_s_curve(
        project,
        as_of=date(2026, 3, 31),
        jalali_labels=False,
        progress_history=[],
    )
    january = curve.dates.index("2026-01-31")
    february = curve.dates.index("2026-02-28")
    march = curve.dates.index("2026-03-31")

    assert curve.ac_history is True
    assert curve.ac_complete is True
    assert curve.ac[january] == 100.0
    assert curve.ac[february] == 150.0
    assert curve.ac[march] == 150.0
