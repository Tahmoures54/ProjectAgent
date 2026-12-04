from datetime import date

from pms_app.models import Company, Contract, ContractItem, Project, ProjectMembership, Role, ScheduleDependency, User


def _company_admin(session, company_id):
    user = User(
        email=f"schedule-admin-{company_id}@example.com",
        full_name="Schedule Admin",
        is_active=True,
        company_id=company_id,
    )
    user.set_password("pass1234")
    role = Role.query.filter_by(name="owner").first()
    if role is None:
        role = Role(name="owner", title="Test Owner", permissions="projects.read,projects.write")
        session.add(role)
        session.flush()
    user.roles = [role]
    session.add(user)
    session.commit()
    return user


def _login_project_admin(client, session, company, project):
    user = _company_admin(session, company.id)
    session.add(
        ProjectMembership(
            project_id=project.id,
            user_id=user.id,
            role="admin",
            status="active",
        )
    )
    session.commit()
    response = client.post(
        "/login",
        data={"email": user.email, "password": "pass1234"},
        follow_redirects=False,
    )
    assert response.status_code in (301, 302), response.get_data(as_text=True)[:1200]
    return user


def _schedule_project(session):
    company = Company(name="Schedule Test Co")
    session.add(company)
    session.flush()

    project = Project(
        company_id=company.id,
        project_code="CPM-001",
        project_name="CPM Test Project",
        industry="epc",
        base_currency="IRR",
        start_date=date(2026, 1, 1),
        status="active",
    )
    session.add(project)
    session.flush()

    contract = Contract(
        company_id=company.id,
        project_id=project.id,
        contract_number="CPM-CON-1",
        contract_title="EPC Package",
        contract_type="EPC",
        pricing_model="lumpsum",
        currency="IRR",
        status="active",
    )
    session.add(contract)
    session.flush()

    first = ContractItem(
        company_id=company.id,
        contract_id=contract.id,
        title="Engineering",
        wbs_code="ENG-001",
        baseline_start_date=date(2026, 1, 1),
        baseline_end_date=date(2026, 1, 2),
        actual_progress_percentage=0,
    )
    second = ContractItem(
        company_id=company.id,
        contract_id=contract.id,
        title="Procurement",
        wbs_code="PROC-001",
        baseline_start_date=date(2026, 1, 1),
        baseline_end_date=date(2026, 1, 4),
        actual_progress_percentage=0,
    )
    session.add_all([first, second])
    session.commit()
    return company, project, first, second


def test_schedule_page_displays_cpm_and_dependency_form(client, db_session):
    company, project, first, second = _schedule_project(db_session)
    _login_project_admin(client, db_session, company, project)

    response = client.get(f"/projects/{project.id}/schedule")
    assert response.status_code == 200
    html = response.get_data(as_text=True)
    assert "تعریف رابطه پیش‌نیازی" in html
    assert "مدت کل شبکه" in html
    assert "Engineering" in html
    assert "Procurement" in html


def test_schedule_dependency_create_and_cycle_rejection(client, db_session):
    company, project, first, second = _schedule_project(db_session)
    _login_project_admin(client, db_session, company, project)

    response = client.post(
        f"/projects/{project.id}/schedule/dependencies/new",
        data={
            "predecessor_item_id": str(first.id),
            "successor_item_id": str(second.id),
            "relationship_type": "SS",
            "lag_days": "1",
        },
    )
    assert response.status_code == 302
    saved_dependency = ScheduleDependency.query.filter_by(project_id=project.id).one()
    assert saved_dependency.relationship_type == "SS"

    cycle_response = client.post(
        f"/projects/{project.id}/schedule/dependencies/new",
        data={
            "predecessor_item_id": str(second.id),
            "successor_item_id": str(first.id),
            "lag_days": "0",
        },
    )
    assert cycle_response.status_code == 302
    assert ScheduleDependency.query.filter_by(project_id=project.id).count() == 1

    page = client.get(f"/projects/{project.id}/schedule")
    assert page.status_code == 200
    assert "Engineering" in page.get_data(as_text=True)
    assert "→ SS →" in page.get_data(as_text=True)


def test_schedule_dependency_rejects_self_link(client, db_session):
    company, project, first, _second = _schedule_project(db_session)
    _login_project_admin(client, db_session, company, project)

    response = client.post(
        f"/projects/{project.id}/schedule/dependencies/new",
        data={
            "predecessor_item_id": str(first.id),
            "successor_item_id": str(first.id),
            "lag_days": "0",
        },
    )
    assert response.status_code == 302
    assert ScheduleDependency.query.filter_by(project_id=project.id).count() == 0
