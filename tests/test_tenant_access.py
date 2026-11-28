from types import SimpleNamespace

from pms_app.models.user import User


def test_inactive_user_cannot_access_project_even_if_platform_owner(db_session):
    user = User(email="inactive-owner@example.test", password_hash="unused", is_active=False)
    project = SimpleNamespace(company_id=1)

    # Even an owner role/email must not bypass the inactive-account gate.
    assert user.can_access_project(project) is False
