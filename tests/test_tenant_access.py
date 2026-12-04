from types import SimpleNamespace

from pms_app.models.user import User
from pms_app.models.company import Company
from pms_app.models.project import Project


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


def test_cross_tenant_manager_membership_cannot_view_managers_only_concern(db_session):
    from pms_app.models.concern import Concern
    from pms_app.models.project_membership import ProjectMembership
    from pms_app.utils.access import user_manages_project

    company_a = Company(name="Manager Scope A")
    company_b = Company(name="Manager Scope B")
    db_session.add_all([company_a, company_b])
    db_session.flush()
    project_a = Project(
        company_id=company_a.id,
        project_code="MGR-SCOPE-A",
        project_name="Tenant A project",
        industry="construction",
        base_currency="IRR",
        status="active",
    )
    user_b = User(
        email="manager-scope-b@example.test",
        password_hash="unused",
        company_id=company_b.id,
        is_active=True,
    )
    db_session.add_all([project_a, user_b])
    db_session.flush()
    # Simulate a corrupt/legacy membership row that must not grant access.
    db_session.add(
        ProjectMembership(
            project_id=project_a.id,
            user_id=user_b.id,
            role="manager",
            status="active",
        )
    )
    concern = Concern(
        company_id=company_a.id,
        project_id=project_a.id,
        title="Tenant A confidential manager concern",
        category="technical",
        priority="high",
        visibility="managers_only",
        raised_by_id=user_b.id,
        status="open",
    )
    db_session.add(concern)
    db_session.commit()

    assert user_b.can_access_project(project_a) is False
    assert user_manages_project(user_b, project_a.id) is False
    assert concern.can_view(user_b) is False
