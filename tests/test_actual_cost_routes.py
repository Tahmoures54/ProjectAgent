from datetime import date
from decimal import Decimal

from pms_app.models import Company, Contract, ContractItem, Project, Role, User
from pms_app.models.actual_cost import ActualCostEntry


def _setup_cost_user(db_session, *, email, company):
    role = Role.query.filter_by(name="company_admin").first()
    user = User(email=email, full_name="Cost Manager", company_id=company.id, is_active=True)
    user.set_password("pass1234")
    user.roles = [role]
    db_session.add(user)
    db_session.flush()
    project = Project(
        company_id=company.id,
        project_code="COST-UI-1",
        project_name="Cost UI Project",
        industry="construction",
        base_currency="IRR",
        status="active",
        data_date=date.today(),
    )
    contract = Contract(
        project=project,
        company_id=company.id,
        contract_number="COST-UI-C1",
        contract_title="Cost UI Contract",
        contract_type="EPC",
        pricing_model="lumpsum",
        currency="IRR",
    )
    item = ContractItem(
        contract=contract,
        company_id=company.id,
        title="Cost UI Item",
        description="Cost UI Item",
        adjusted_amount=1000,
        original_amount=1000,
    )
    db_session.add_all([project, contract, item])
    db_session.commit()
    return user, project, item


def test_actual_cost_ui_supports_draft_post_and_reversal(client, db_session):
    company = Company(name="Cost UI Company")
    db_session.add(company)
    db_session.flush()
    user, project, item = _setup_cost_user(
        db_session, email="cost-ui@example.com", company=company
    )
    client.post("/login", data={"email": user.email, "password": "pass1234"})

    page = client.get(f"/items/{item.id}/costs")
    assert page.status_code == 200
    assert "دفتر هزینه واقعی آیتم".encode() in page.data

    created = client.post(
        f"/items/{item.id}/costs",
        data={
            "cost_date": date.today().isoformat(),
            "amount": "125.50",
            "source_reference": "INV-001",
            "description": "First cost",
        },
    )
    assert created.status_code == 302
    entry = ActualCostEntry.query.filter_by(contract_item_id=item.id).one()
    assert entry.status == "draft"
    assert entry.amount == Decimal("125.50")

    posted = client.post(f"/items/{item.id}/costs/{entry.id}/post")
    assert posted.status_code == 302
    db_session.refresh(entry)
    assert entry.status == "posted"
    assert entry.posted_by_id == user.id

    reversed_response = client.post(
        f"/items/{item.id}/costs/{entry.id}/reverse",
        data={"cost_date": date.today().isoformat(), "reason": "Correction"},
    )
    assert reversed_response.status_code == 302
    reversal = ActualCostEntry.query.filter_by(reversal_of_id=entry.id).one()
    assert reversal.status == "posted"
    assert reversal.amount == Decimal("-125.50")
    assert reversal.posted_by_id == user.id


def test_actual_cost_ui_rejects_cross_company_item_access(client, db_session):
    company_a = Company(name="Cost UI A")
    company_b = Company(name="Cost UI B")
    db_session.add_all([company_a, company_b])
    db_session.flush()
    user, project, item = _setup_cost_user(
        db_session, email="cost-ui-b@example.com", company=company_b
    )
    # A company administrator must not access another company's item.
    other_project = Project(
        company_id=company_a.id,
        project_code="COST-UI-A",
        project_name="Other Cost Project",
        industry="construction",
        base_currency="IRR",
        status="active",
    )
    other_contract = Contract(
        project=other_project,
        company_id=company_a.id,
        contract_number="COST-UI-A-C1",
        contract_title="Other Contract",
        contract_type="EPC",
        pricing_model="lumpsum",
        currency="IRR",
    )
    other_item = ContractItem(
        contract=other_contract,
        company_id=company_a.id,
        title="Other Item",
        description="Other Item",
    )
    db_session.add_all([other_project, other_contract, other_item])
    db_session.commit()
    client.post("/login", data={"email": user.email, "password": "pass1234"})

    response = client.get(f"/items/{other_item.id}/costs")
    assert response.status_code == 403
