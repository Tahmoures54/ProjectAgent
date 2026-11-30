"""One real Postgres path: Alembic, then an approved daily report.

Skipped unless POSTGRES_TEST_URL is set. CI provides that URL. Each test uses
its own schema so it cannot erase the session-scoped PostgreSQL test database.
"""
from __future__ import annotations

import os
from datetime import date

import pytest
from alembic import command
from sqlalchemy import create_engine

from pms_app import create_app
from pms_app.extensions import db
from pms_app.models import Company, Contract, ContractItem, DailyReport, Project, User
from pms_app.services.daily_report_workflow import apply_review_decision
from pms_app.utils.evm import project_s_curve
from tests.postgres_helpers import isolated_postgres_schema
from tests.test_migrations import _alembic_config


pytestmark = pytest.mark.skipif(
    not os.getenv("POSTGRES_TEST_URL"),
    reason="POSTGRES_TEST_URL is not set",
)


def test_postgres_upgrade_then_approved_report_draws_ev(monkeypatch):
    base_url = os.environ["POSTGRES_TEST_URL"]
    with isolated_postgres_schema(base_url) as url:
        command.upgrade(_alembic_config(url), "head")

        monkeypatch.setenv("PMS_ENV", "testing")
        monkeypatch.setenv("DATABASE_URL", url)
        monkeypatch.setenv("SECRET_KEY", "postgres-scenario-secret")
        app = create_app("testing")
        app.config["SQLALCHEMY_DATABASE_URI"] = url

        with app.app_context():
            company = Company(name="Postgres Co")
            db.session.add(company)
            db.session.flush()
            submitter = User(
                company_id=company.id,
                email="pg-submitter@example.com",
                password_hash="not-a-login",
                full_name="Submitter",
            )
            reviewer = User(
                company_id=company.id,
                email="pg-reviewer@example.com",
                password_hash="not-a-login",
                full_name="Reviewer",
            )
            db.session.add_all([submitter, reviewer])
            db.session.flush()
            project = Project(
                company_id=company.id,
                project_code="PG-1",
                project_name="Postgres",
                industry="construction",
                base_currency="IRR",
                status="active",
                start_date=date(2024, 1, 1),
                finish_date=date(2024, 4, 30),
                baseline_start_date=date(2024, 1, 1),
                baseline_finish_date=date(2024, 4, 30),
            )
            db.session.add(project)
            db.session.flush()
            contract = Contract(
                project_id=project.id,
                company_id=company.id,
                contract_number="PG-C1",
                contract_title="Postgres contract",
                contract_type="EPC",
                pricing_model="lumpsum",
                currency="IRR",
            )
            item = ContractItem(
                contract=contract,
                company_id=company.id,
                title="Concrete",
                description="Concrete",
                original_amount=1000,
                adjusted_amount=1000,
                actual_progress_percentage=0,
                actual_cost=50,
                baseline_start_date=date(2024, 1, 1),
                baseline_end_date=date(2024, 4, 30),
            )
            db.session.add_all([contract, item])
            db.session.flush()
            report = DailyReport(
                company_id=company.id,
                project_id=project.id,
                submitted_by_id=submitter.id,
                report_date=date(2024, 2, 10),
                status="submitted",
                progress_updates=[
                    {"contract_item_id": item.id, "progress_percent": 25, "structure_tag": "F-01"}
                ],
            )
            db.session.add(report)
            db.session.flush()
            apply_review_decision(
                report,
                user_id=reviewer.id,
                action="approve",
                comment="postgres",
                apply_progress=True,
            )
            db.session.commit()

            curve = project_s_curve(project, as_of=date(2024, 3, 15), jalali_labels=False)
            assert curve["ev_history"] is True
            assert curve["ev"][curve["dates"].index("2024-02-29")] == 250.0
            assert curve["ac"][curve["dates"].index("2024-02-29")] is None
            assert float(item.actual_progress_percentage) == 25.0

            db.session.remove()
            db.engine.dispose()
