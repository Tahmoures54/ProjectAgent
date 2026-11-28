from types import SimpleNamespace

from pms_app.models.user import User


def test_inactive_user_cannot_access_project_even_if_platform_owner(db_session):
    user = User(email="inactive-owner@example.test", password_hash="unused", is_active=False)
    project = SimpleNamespace(company_id=1)

    # Inactive accounts must fail the shared project-access predicate.
    assert user.can_access_project(project) is False


def test_suspended_company_cannot_access_its_project(db_session):
    from pms_app.models.company import Company
    from pms_app.models.project import Project

    company = Company(name="Suspended tenant", is_active=False)
    db_session.add(company)
    db_session.flush()
    user = User(email="tenant-user@example.test", password_hash="unused", company_id=company.id)
    project = Project(company_id=company.id, project_name="Hidden project", project_code="H-1", industry="EPC", base_currency="USD")
    db_session.add_all([user, project])
    db_session.flush()

    assert user.can_access_project(project) is False
