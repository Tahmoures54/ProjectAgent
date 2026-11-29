from datetime import date
from types import SimpleNamespace

from pms_app.models import Company, Contract, ContractItem, DailyReport, Project
from pms_app.utils.evm import project_evm

def test_submitted_daily_report_does_not_change_item_progress(db_session):
    company = Company(name="EVM Company")
    db_session.add(company)
    db_session.flush()
    project = Project(company_id=company.id, project_code="EVM-1", project_name="EVM", industry="construction", base_currency="IRR", status="active")
    db_session.add(project)
    db_session.flush()
    contract = Contract(project_id=project.id, company_id=company.id, contract_number="C1", contract_title="C1", contract_type="EPC", pricing_model="lumpsum", currency="IRR")
    item = ContractItem(contract=contract, company_id=company.id, title="Work", description="Work",
                        original_amount=1000, adjusted_amount=1000, actual_progress_percentage=10,
                        actual_cost=100)
    db_session.add_all([project, contract, item])
    db_session.flush()
    report = DailyReport(company_id=company.id, project_id=project.id, submitted_by_id=1,
                         report_date=date.today(), status="submitted",
                         progress_updates=[{"contract_item_id": item.id, "progress_percent": 60, "structure_tag": "ST-01"}])
    db_session.add(report)
    db_session.flush()
    assert float(item.actual_progress_percentage) == 10.0
    assert float(project_evm(project).ev) == 100.0

def test_final_report_progress_changes_evm(db_session):
    company = Company(name="EVM Company 2")
    db_session.add(company)
    db_session.flush()
    project = Project(company_id=company.id, project_code="EVM-2", project_name="EVM", industry="construction", base_currency="IRR", status="active")
    db_session.add(project)
    db_session.flush()
    contract = Contract(project_id=project.id, company_id=company.id, contract_number="C2", contract_title="C2", contract_type="EPC", pricing_model="lumpsum", currency="IRR")
    item = ContractItem(contract=contract, company_id=company.id, title="Work", description="Work",
                        original_amount=1000, adjusted_amount=1000, actual_progress_percentage=10,
                        actual_cost=100)
    db_session.add_all([project, contract, item])
    db_session.flush()
    report = DailyReport(company_id=company.id, project_id=project.id, submitted_by_id=1,
                         report_date=date.today(), status="submitted",
                         progress_updates=[{"contract_item_id": item.id, "progress_percent": 60, "structure_tag": "ST-01"}])
    db_session.add(report)
    db_session.flush()
    report.approve(2, comment="ok", apply_progress=True)
    db_session.flush()
    assert report.progress_applied is True
    assert float(item.actual_progress_percentage) == 60.0
    assert float(project_evm(project).ev) == 600.0


def test_approved_daily_report_cannot_regress_progress(db_session):
    company = Company(name="EVM Company 3")
    db_session.add(company)
    db_session.flush()
    project = Project(company_id=company.id, project_code="EVM-3", project_name="EVM", industry="construction", base_currency="IRR", status="active")
    db_session.add(project)
    db_session.flush()
    contract = Contract(project_id=project.id, company_id=company.id, contract_number="C3", contract_title="C3", contract_type="EPC", pricing_model="lumpsum", currency="IRR")
    item = ContractItem(contract=contract, company_id=company.id, title="Work", description="Work",
                        original_amount=1000, adjusted_amount=1000, actual_progress_percentage=60,
                        actual_cost=600)
    db_session.add_all([project, contract, item])
    db_session.flush()

    report = DailyReport(company_id=company.id, project_id=project.id, submitted_by_id=1,
                         report_date=date.today(), status="submitted",
                         progress_updates=[{"contract_item_id": item.id, "progress_percent": 40, "structure_tag": "ST-01"}])
    db_session.add(report)
    db_session.flush()
    report.approve(2, comment="stale report", apply_progress=True)
    db_session.flush()

    assert float(item.actual_progress_percentage) == 60.0
    assert float(project_evm(project).ev) == 600.0


def test_daily_report_progress_is_clamped_to_zero_and_hundred(db_session):
    company = Company(name="EVM Company 4")
    db_session.add(company)
    db_session.flush()
    project = Project(company_id=company.id, project_code="EVM-4", project_name="EVM", industry="construction", base_currency="IRR", status="active")
    db_session.add(project)
    db_session.flush()
    contract = Contract(project_id=project.id, company_id=company.id, contract_number="C4", contract_title="C4", contract_type="EPC", pricing_model="lumpsum", currency="IRR")
    item = ContractItem(contract=contract, company_id=company.id, title="Work", description="Work",
                        original_amount=1000, adjusted_amount=1000, actual_progress_percentage=0,
                        actual_cost=100)
    db_session.add_all([project, contract, item])
    db_session.flush()

    report = DailyReport(company_id=company.id, project_id=project.id, submitted_by_id=1,
                         report_date=date.today(), status="submitted",
                         progress_updates=[{"contract_item_id": item.id, "progress_percent": 150, "structure_tag": "ST-01"}])
    db_session.add(report)
    db_session.flush()
    report.approve(2, comment="clamp", apply_progress=True)
    db_session.flush()

    assert float(item.actual_progress_percentage) == 100.0


def test_daily_report_cannot_be_approved_twice(db_session):
    company = Company(name="EVM Company 5")
    db_session.add(company)
    db_session.flush()
    project = Project(company_id=company.id, project_code="EVM-5", project_name="EVM", industry="construction", base_currency="IRR", status="active")
    db_session.add(project)
    db_session.flush()
    contract = Contract(project_id=project.id, company_id=company.id, contract_number="C5", contract_title="C5", contract_type="EPC", pricing_model="lumpsum", currency="IRR")
    item = ContractItem(contract=contract, company_id=company.id, title="Work", description="Work",
                        original_amount=1000, adjusted_amount=1000, actual_progress_percentage=20,
                        actual_cost=200)
    db_session.add_all([project, contract, item])
    db_session.flush()

    report = DailyReport(company_id=company.id, project_id=project.id, submitted_by_id=1,
                         report_date=date.today(), status="submitted",
                         progress_updates=[{"contract_item_id": item.id, "progress_percent": 70, "structure_tag": "ST-01"}])
    db_session.add(report)
    db_session.flush()

    report.approve(2, comment="first approval", apply_progress=True)
    db_session.flush()
    assert float(item.actual_progress_percentage) == 70.0
    assert report.progress_applied is True

    try:
        report.approve(2, comment="second approval", apply_progress=True)
    except ValueError:
        pass
    else:
        raise AssertionError("An approved Daily Report must not be approved twice")

    assert float(item.actual_progress_percentage) == 70.0


def test_approved_report_without_progress_application_is_explicit(db_session):
    company = Company(name="EVM Company 6")
    db_session.add(company)
    db_session.flush()
    project = Project(company_id=company.id, project_code="EVM-6", project_name="EVM", industry="construction", base_currency="IRR", status="active")
    db_session.add(project)
    db_session.flush()
    contract = Contract(project_id=project.id, company_id=company.id, contract_number="C6", contract_title="C6", contract_type="EPC", pricing_model="lumpsum", currency="IRR")
    item = ContractItem(contract=contract, company_id=company.id, title="Work", description="Work",
                        original_amount=1000, adjusted_amount=1000, actual_progress_percentage=20,
                        actual_cost=200)
    db_session.add_all([project, contract, item])
    db_session.flush()

    report = DailyReport(company_id=company.id, project_id=project.id, submitted_by_id=1,
                         report_date=date.today(), status="submitted",
                         progress_updates=[{"contract_item_id": item.id, "progress_percent": 80, "structure_tag": "ST-01"}])
    db_session.add(report)
    db_session.flush()

    assert report.progress_application_status == "pending"
    report.approve(2, comment="approved for record only", apply_progress=False)
    db_session.flush()

    assert report.status == "approved"
    assert report.progress_applied is False
    assert report.progress_application_status == "approved_not_applied"
    assert float(item.actual_progress_percentage) == 20.0
    assert float(project_evm(project).ev) == 200.0


def test_approved_report_progress_can_be_applied_later(db_session):
    company = Company(name="EVM Company 7")
    db_session.add(company)
    db_session.flush()
    project = Project(company_id=company.id, project_code="EVM-7", project_name="EVM", industry="construction", base_currency="IRR", status="active")
    db_session.add(project)
    db_session.flush()
    contract = Contract(project_id=project.id, company_id=company.id, contract_number="C7", contract_title="C7", contract_type="EPC", pricing_model="lumpsum", currency="IRR")
    item = ContractItem(contract=contract, company_id=company.id, title="Work", description="Work",
                        original_amount=1000, adjusted_amount=1000, actual_progress_percentage=20,
                        actual_cost=200)
    db_session.add_all([project, contract, item])
    db_session.flush()

    report = DailyReport(company_id=company.id, project_id=project.id, submitted_by_id=1,
                         report_date=date.today(), status="submitted",
                         progress_updates=[{"contract_item_id": item.id, "progress_percent": 80, "structure_tag": "ST-01"}])
    db_session.add(report)
    db_session.flush()
    report.approve(2, comment="record only", apply_progress=False)
    db_session.flush()

    assert float(item.actual_progress_percentage) == 20.0
    assert report.progress_application_status == "approved_not_applied"

    report.apply_approved_progress()
    db_session.flush()

    assert report.progress_applied is True
    assert report.progress_application_status == "applied"
    assert float(item.actual_progress_percentage) == 80.0
    assert float(project_evm(project).ev) == 800.0


def test_apply_approved_progress_requires_approved_status(db_session):
    company = Company(name="EVM Company 8")
    db_session.add(company)
    db_session.flush()
    project = Project(company_id=company.id, project_code="EVM-8", project_name="EVM", industry="construction", base_currency="IRR", status="active")
    db_session.add(project)
    db_session.flush()
    report = DailyReport(company_id=company.id, project_id=project.id, submitted_by_id=1,
                         report_date=date.today(), status="submitted",
                         progress_updates=[])
    db_session.add_all([project, report])
    db_session.flush()

    try:
        report.apply_approved_progress()
    except ValueError:
        pass
    else:
        raise AssertionError("Unapproved report must not apply progress")


def test_daily_report_progress_batch_is_atomic_on_invalid_item(db_session):
    company = Company(name="EVM Company 9")
    db_session.add(company)
    db_session.flush()
    project = Project(company_id=company.id, project_code="EVM-9", project_name="EVM", industry="construction", base_currency="IRR", status="active")
    db_session.add(project)
    db_session.flush()
    contract = Contract(project_id=project.id, company_id=company.id, contract_number="C9", contract_title="C9", contract_type="EPC", pricing_model="lumpsum", currency="IRR")
    item = ContractItem(contract=contract, company_id=company.id, title="Work", description="Work",
                        original_amount=1000, adjusted_amount=1000, actual_progress_percentage=20)
    db_session.add_all([project, contract, item])
    db_session.flush()

    report = DailyReport(
        company_id=company.id, project_id=project.id, submitted_by_id=1,
        report_date=date.today(), status="submitted",
        progress_updates=[
            {"contract_item_id": item.id, "progress_percent": 80, "structure_tag": "ST-01"},
            {"contract_item_id": "not-an-id", "progress_percent": 90},
        ],
    )
    db_session.add(report)
    db_session.flush()

    try:
        report.approve(2, comment="invalid batch", apply_progress=True)
    except ValueError:
        pass
    else:
        raise AssertionError("Invalid Progress batch must be rejected")

    assert float(item.actual_progress_percentage) == 20.0
    assert report.status == "approved"
    assert report.progress_applied is False


def test_daily_report_progress_rejects_duplicate_item_ids(db_session):
    company = Company(name="EVM Company 10")
    db_session.add(company)
    db_session.flush()
    project = Project(company_id=company.id, project_code="EVM-10", project_name="EVM", industry="construction", base_currency="IRR", status="active")
    db_session.add(project)
    db_session.flush()
    contract = Contract(project_id=project.id, company_id=company.id, contract_number="C10", contract_title="C10", contract_type="EPC", pricing_model="lumpsum", currency="IRR")
    item = ContractItem(contract=contract, company_id=company.id, title="Work", description="Work",
                        original_amount=1000, adjusted_amount=1000, actual_progress_percentage=20)
    db_session.add_all([project, contract, item])
    db_session.flush()

    report = DailyReport(
        company_id=company.id, project_id=project.id, submitted_by_id=1,
        report_date=date.today(), status="submitted",
        progress_updates=[
            {"contract_item_id": item.id, "progress_percent": 40, "structure_tag": "ST-01"},
            {"contract_item_id": item.id, "progress_percent": 60, "structure_tag": "ST-01"},
        ],
    )
    db_session.add(report)
    db_session.flush()

    try:
        report.approve(2, comment="duplicate", apply_progress=True)
    except ValueError:
        pass
    else:
        raise AssertionError("Duplicate Progress item IDs must be rejected")

    assert float(item.actual_progress_percentage) == 20.0
    assert report.progress_applied is False


def test_daily_report_progress_rejects_invalid_quantity(db_session):
    company = Company(name="EVM Company 11")
    db_session.add(company)
    db_session.flush()
    project = Project(company_id=company.id, project_code="EVM-11", project_name="EVM", industry="construction", base_currency="IRR", status="active")
    db_session.add(project)
    db_session.flush()
    contract = Contract(project_id=project.id, company_id=company.id, contract_number="C11", contract_title="C11", contract_type="EPC", pricing_model="lumpsum", currency="IRR")
    item = ContractItem(contract=contract, company_id=company.id, title="Work", description="Work",
                        original_amount=1000, adjusted_amount=1000, actual_progress_percentage=20,
                        actual_quantity=10)
    db_session.add_all([project, contract, item])
    db_session.flush()

    report = DailyReport(
        company_id=company.id, project_id=project.id, submitted_by_id=1,
        report_date=date.today(), status="submitted",
        progress_updates=[{"contract_item_id": item.id, "progress_percent": 50, "quantity_done": -5, "structure_tag": "ST-01"}],
    )
    db_session.add(report)
    db_session.flush()

    try:
        report.approve(2, comment="invalid quantity", apply_progress=True)
    except ValueError:
        pass
    else:
        raise AssertionError("Negative quantity must be rejected")

    assert float(item.actual_progress_percentage) == 20.0
    assert float(item.actual_quantity) == 10.0
    assert report.progress_applied is False


def test_daily_report_progress_requires_location_or_structure_tag(db_session):
    company = Company(name="EVM Location Company")
    db_session.add(company)
    db_session.flush()
    project = Project(company_id=company.id, project_code="EVM-LOC", project_name="EVM", industry="construction", base_currency="IRR", status="active")
    db_session.add(project)
    db_session.flush()
    contract = Contract(project_id=project.id, company_id=company.id, contract_number="CL", contract_title="CL", contract_type="EPC", pricing_model="lumpsum", currency="IRR")
    item = ContractItem(contract=contract, company_id=company.id, title="Tagged Work", description="Tagged Work",
                        original_amount=1000, adjusted_amount=1000, actual_progress_percentage=10)
    db_session.add_all([project, contract, item])
    db_session.flush()
    report = DailyReport(
        company_id=company.id, project_id=project.id, submitted_by_id=1,
        report_date=date.today(), status="submitted",
        progress_updates=[{"contract_item_id": item.id, "progress_percent": 50}],
    )
    db_session.add(report)
    db_session.flush()
    try:
        report.approve(2, comment="missing reference", apply_progress=True)
    except ValueError as exc:
        assert "لوکیشن" in str(exc) or "تگ سازه" in str(exc)
    else:
        raise AssertionError("Progress must identify a location or structure tag")
    assert float(item.actual_progress_percentage) == 10.0
    assert report.progress_applied is False


def test_daily_report_progress_history_records_location_and_structure_tag(db_session):
    from pms_app.models import DailyReportProgress

    company = Company(name="Co HIST")
    db_session.add(company)
    db_session.flush()
    project = Project(
        company_id=company.id, project_code="PRJ-HIST", project_name="History",
        industry="construction", base_currency="IRR", status="active",
        finish_date=date.today(),
    )
    db_session.add(project)
    db_session.flush()
    contract = Contract(
        company_id=company.id, project_id=project.id, contract_number="CNT-HIST",
        contract_title="Main", contract_type="EPC", pricing_model="lumpsum",
        currency="IRR", status="active",
    )
    db_session.add(contract)
    db_session.flush()
    item = ContractItem(
        company_id=company.id, contract_id=contract.id, title="Pipe Rack",
        status="open", actual_progress_percentage=10,
        original_amount=1000, adjusted_amount=1000,
    )
    db_session.add(item)
    db_session.flush()
    report = DailyReport(
        company_id=company.id, project_id=project.id, report_date=date.today(),
        progress_updates=[{
            "contract_item_id": item.id, "progress_percent": 45,
            "quantity_done": 12, "location": "Grid B4 / EL+12.000",
            "structure_tag": "PR-101", "notes": "Erection complete"
        }],
        status="approved", progress_applied=False,
    )
    db_session.add(report)
    db_session.commit()

    report.apply_approved_progress()
    db_session.commit()

    history = DailyReportProgress.query.filter_by(report_id=report.id).one()
    assert history.contract_item_id == item.id
    assert history.project_id == project.id
    assert history.company_id == company.id
    assert history.location == "Grid B4 / EL+12.000"
    assert history.structure_tag == "PR-101"
    assert float(history.progress_percent) == 45.0
    assert float(history.quantity_done) == 12.0


def test_approved_progress_is_visible_on_the_s_curve(db_session):
    from pms_app.utils.evm import project_s_curve

    company = Company(name="EVM Curve")
    db_session.add(company)
    db_session.flush()
    project = Project(
        company_id=company.id,
        project_code="EVM-CURVE",
        project_name="Curve",
        industry="construction",
        base_currency="IRR",
        status="active",
        start_date=date(2024, 1, 1),
        finish_date=date(2024, 4, 30),
        baseline_start_date=date(2024, 1, 1),
        baseline_finish_date=date(2024, 4, 30),
    )
    db_session.add(project)
    db_session.flush()
    contract = Contract(
        project_id=project.id,
        company_id=company.id,
        contract_number="C-CURVE",
        contract_title="Curve",
        contract_type="EPC",
        pricing_model="lumpsum",
        currency="IRR",
    )
    item = ContractItem(
        contract=contract,
        company_id=company.id,
        title="Work",
        description="Work",
        original_amount=1000,
        adjusted_amount=1000,
        actual_progress_percentage=10,
        actual_cost=100,
        baseline_start_date=date(2024, 1, 1),
        baseline_end_date=date(2024, 4, 30),
    )
    db_session.add_all([contract, item])
    db_session.flush()
    report = DailyReport(
        company_id=company.id,
        project_id=project.id,
        submitted_by_id=1,
        report_date=date(2024, 2, 10),
        status="submitted",
        progress_updates=[{"contract_item_id": item.id, "progress_percent": 60, "structure_tag": "ST-01"}],
    )
    db_session.add(report)
    db_session.flush()
    report.approve(2, comment="ok", apply_progress=True)
    db_session.commit()

    curve = project_s_curve(project, as_of=date(2024, 3, 15), jalali_labels=False)
    february = curve["dates"].index("2024-02-29")

    assert curve["baseline_valid"] is True
    assert curve["ev_history"] is True
    assert curve["ac_history"] is False
    assert curve["ev"][february] == 600.0
    assert curve["ac"][february] is None
    assert curve["pv"][february] is not None
    assert curve["ev"][curve["dates"].index("2024-01-31")] == 0.0


def test_locked_review_serializes_stale_decisions(db_session):
    from pms_app.services.daily_report_workflow import review_daily_report_locked

    company = Company(name="Review Lock Company")
    db_session.add(company)
    db_session.flush()
    project = Project(
        company_id=company.id, project_code="LOCK-1", project_name="Review Lock",
        industry="construction", base_currency="IRR", status="active",
    )
    db_session.add(project)
    db_session.flush()
    report = DailyReport(
        company_id=company.id, project_id=project.id, submitted_by_id=1,
        report_date=date.today(), status="submitted", progress_updates=[],
    )
    db_session.add(report)
    db_session.flush()

    locked = review_daily_report_locked(
        report.id, user_id=2, action="approve", comment="approved",
        apply_progress=False, allow=lambda row: row.project_id == project.id,
    )
    assert locked.status == "approved"
    db_session.commit()

    try:
        review_daily_report_locked(
            report.id, user_id=3, action="reject", comment="stale rejection",
            allow=lambda row: row.project_id == project.id,
        )
        assert False, "a second review decision must be rejected"
    except ValueError as exc:
        assert "وضعیت فعلی" in str(exc)
    db_session.rollback()
    assert db_session.get(DailyReport, report.id).status == "approved"


def test_approved_stale_report_cannot_regress_cumulative_quantity(db_session):
    from pms_app.models.daily_report import DailyReportProgress

    company = Company(name="Quantity Monotonic Company")
    db_session.add(company)
    db_session.flush()
    project = Project(
        company_id=company.id, project_code="QTY-MONO", project_name="Quantity",
        industry="construction", base_currency="IRR", status="active",
    )
    db_session.add(project)
    db_session.flush()
    contract = Contract(
        project_id=project.id, company_id=company.id, contract_number="QTY-1",
        contract_title="Quantity", contract_type="EPC",
        pricing_model="lumpsum", currency="IRR",
    )
    item = ContractItem(
        contract=contract, company_id=company.id, title="Cumulative Work",
        description="Cumulative Work", original_amount=1000,
        adjusted_amount=1000, actual_progress_percentage=60,
        actual_quantity=100,
    )
    db_session.add_all([project, contract, item])
    db_session.flush()

    report = DailyReport(
        company_id=company.id, project_id=project.id, submitted_by_id=1,
        report_date=date.today(), status="submitted",
        progress_updates=[{
            "contract_item_id": item.id,
            "progress_percent": 40,
            "quantity_done": 60,
            "structure_tag": "ST-QTY",
        }],
    )
    db_session.add(report)
    db_session.flush()

    report.approve(2, comment="Back-dated quantity snapshot", apply_progress=True)
    db_session.flush()

    assert float(item.actual_quantity) == 100.0
    history = DailyReportProgress.query.filter_by(report_id=report.id).one()
    # Keep the submitted snapshot unchanged for audit and traceability.
    assert float(history.quantity_done) == 60.0
    assert float(item.actual_progress_percentage) == 60.0
