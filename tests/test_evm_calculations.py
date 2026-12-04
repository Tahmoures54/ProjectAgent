from datetime import date
from decimal import Decimal
from types import SimpleNamespace

from pms_app.utils.evm import EVMResult, aggregate_evm, generate_s_curve


def test_aggregate_evm_does_not_report_partial_planned_value():
    first = EVMResult(bac=Decimal("100"), ev=Decimal("50"), ac=Decimal("40"), pv=Decimal("60"))
    second = EVMResult(bac=Decimal("100"), ev=Decimal("20"), ac=Decimal("30"), pv=None)

    result = aggregate_evm([first, second])

    assert result.bac == Decimal("200")
    assert result.ev == Decimal("70")
    assert result.pv is None
    assert result.sv is None
    assert result.spi is None


def test_s_curve_does_not_invent_historical_actual_ev_or_cost():
    item = SimpleNamespace(
        bac=Decimal("100"),
        adjusted_amount=Decimal("100"),
        original_amount=Decimal("100"),
        actual_progress_percentage=Decimal("50"),
        actual_cost=Decimal("60"),
        baseline_start_date=date(2024, 1, 1),
        baseline_end_date=date(2024, 4, 30),
        actual_start_date=date(2024, 1, 10),
    )
    contract = SimpleNamespace(items=[item])
    project = SimpleNamespace(
        contracts=[contract],
        start_date=date(2024, 1, 1),
        finish_date=date(2024, 4, 30),
        baseline_start_date=date(2024, 1, 1),
        baseline_finish_date=date(2024, 4, 30),
        data_date=date(2024, 3, 15),
    )

    curve = generate_s_curve(project, as_of=date(2024, 3, 15), jalali_labels=False)
    before = [i for i, value in enumerate(curve.dates) if value < "2024-03-15"]
    data_date_index = curve.dates.index("2024-03-15")

    assert before
    assert all(curve.ev[i] is None and curve.ac[i] is None for i in before)
    assert curve.ev[data_date_index] == 50.0
    assert curve.ac[data_date_index] == 60.0
    assert curve.ev_history is False
    assert curve.ac_history is False


def test_s_curve_plots_approved_progress_without_inventing_past_cost():
    item = SimpleNamespace(
        id=7,
        bac=Decimal("100"),
        adjusted_amount=Decimal("100"),
        original_amount=Decimal("100"),
        actual_progress_percentage=Decimal("80"),
        actual_cost=Decimal("90"),
        baseline_start_date=date(2024, 1, 1),
        baseline_end_date=date(2024, 4, 30),
        actual_start_date=date(2024, 1, 10),
    )
    project = SimpleNamespace(
        contracts=[SimpleNamespace(items=[item])],
        start_date=date(2024, 1, 1),
        finish_date=date(2024, 4, 30),
        baseline_start_date=date(2024, 1, 1),
        baseline_finish_date=date(2024, 4, 30),
        data_date=date(2024, 3, 15),
    )
    history = [
        {
            "contract_item_id": 7,
            "report_date": date(2024, 2, 10),
            "progress_percent": Decimal("40"),
        }
    ]

    curve = generate_s_curve(
        project,
        as_of=date(2024, 3, 15),
        jalali_labels=False,
        progress_history=history,
    )
    january = curve.dates.index("2024-01-31")
    february = curve.dates.index("2024-02-29")
    data_date_index = curve.dates.index("2024-03-15")

    assert curve.baseline_valid is True
    assert curve.ev_history is True
    assert curve.ev_history_partial is False
    assert curve.ac_history is False
    assert curve.ev[january] == 0.0
    assert curve.ac[january] is None
    assert curve.ev[february] == 40.0
    assert curve.ac[february] is None
    assert curve.pv[february] is not None
    assert curve.ev[data_date_index] == 80.0
    assert curve.ac[data_date_index] == 90.0


def test_cpi_and_eac_remain_undefined_when_no_actual_cost_exists():
    from pms_app.utils.evm import calculate_item_evm

    result = calculate_item_evm(
        bac=1000,
        progress_percent=0,
        actual_cost=0,
        planned_progress_percent=0,
    )

    assert result.cpi is None
    assert result.eac is None


def test_empty_contract_does_not_hide_project_planned_value():
    from pms_app.utils.evm import project_evm

    item = SimpleNamespace(
        bac=Decimal("100"),
        actual_progress_percentage=Decimal("50"),
        actual_cost=Decimal("40"),
        planned_progress_percentage=Decimal("60"),
        baseline_start_date=None,
        baseline_end_date=None,
        weight_factor=None,
    )
    project = SimpleNamespace(contracts=[SimpleNamespace(items=[item]), SimpleNamespace(items=[])])

    result = project_evm(project)

    assert result.pv == Decimal("60.00")
    assert result.spi is not None

def test_missing_actual_cost_is_not_treated_as_zero():
    from pms_app.utils.evm import calculate_item_evm

    result = calculate_item_evm(
        bac=1000,
        progress_percent=50,
        actual_cost=None,
        planned_progress_percent=40,
    )

    assert result.ac is None
    assert result.ac_complete is False
    assert result.ev == Decimal("500.00")
    assert result.cv is None
    assert result.cpi is None
    assert result.eac is None
    assert result.etc is None
    assert result.vac is None
    assert result.tcpi is None
    assert result.as_dict()["ac"] is None
    assert result.as_dict()["ac_complete"] is False


def test_partial_project_actual_cost_does_not_produce_project_cost_indices():
    from pms_app.utils.evm import calculate_item_evm

    complete = calculate_item_evm(
        bac=100,
        progress_percent=50,
        actual_cost=40,
        planned_progress_percent=45,
    )
    missing = calculate_item_evm(
        bac=100,
        progress_percent=20,
        actual_cost=None,
        planned_progress_percent=25,
    )

    result = aggregate_evm([complete, missing])

    assert result.ac is None
    assert result.ac_complete is False
    assert result.cv is None
    assert result.cpi is None
    assert result.eac is None
    assert result.etc is None
    assert result.vac is None
    assert result.tcpi is None
    # Schedule indices remain valid because PV is complete.
    assert result.sv is not None
    assert result.spi is not None

def test_late_approved_older_progress_report_cannot_drop_historical_ev():
    from pms_app.utils.evm import _historical_item_ev, _history_by_item

    # A report with 70% progress was approved first. A back-dated report
    # carrying 40% is approved later; current item progress remains 70%.
    history = _history_by_item(
        [
            {
                "contract_item_id": 7,
                "report_date": date(2024, 2, 10),
                "progress_percent": Decimal("70"),
                "applied_at": date(2024, 2, 11),
            },
            {
                "contract_item_id": 7,
                "report_date": date(2024, 3, 20),
                "progress_percent": Decimal("40"),
                "applied_at": date(2024, 4, 5),
            },
        ]
    )

    earned_value = _historical_item_ev(
        {"id": 7, "bac": Decimal("1000")},
        date(2024, 3, 31),
        history,
    )

    assert earned_value == Decimal("700.00")




def test_project_evm_uses_approved_snapshot_for_bac_and_schedule(monkeypatch):
    from types import SimpleNamespace
    import pms_app.utils.evm as evm

    live = SimpleNamespace(
        id=11,
        bac=Decimal("999"),
        actual_progress_percentage=Decimal("50"),
        actual_cost=Decimal("40"),
        planned_progress_percentage=Decimal("99"),
        baseline_start_date=date(2025, 1, 1),
        baseline_end_date=date(2025, 1, 2),
        weight_factor=None,
    )
    baseline_item = SimpleNamespace(
        contract_item_id=11,
        bac=Decimal("100"),
        baseline_start_date=date(2026, 1, 1),
        baseline_end_date=date(2026, 1, 11),
    )
    baseline = SimpleNamespace(
        items=[baseline_item],
        budget_at_completion=Decimal("100"),
        version=3,
        effective_from=date(2026, 1, 1),
    )
    project = SimpleNamespace(
        id=1,
        company_id=2,
        data_date=date(2026, 1, 6),
        contracts=[SimpleNamespace(items=[live])],
    )
    monkeypatch.setattr(evm, "resolve_project_baseline", lambda project, as_of=None: baseline)

    result = evm.project_evm(project, as_of=date(2026, 1, 6))

    assert result.bac == Decimal("100")
    assert result.ev == Decimal("50.00")
    assert result.pv == Decimal("50.00")
    assert result.baseline_version == 3
    assert result.baseline_basis == "approved_snapshot_linear_pv"


def test_project_evm_suppresses_metrics_for_incomplete_approved_baseline(monkeypatch):
    from types import SimpleNamespace
    import pms_app.utils.evm as evm

    baseline = SimpleNamespace(
        items=[SimpleNamespace(contract_item_id=12, bac=None)],
        budget_at_completion=None,
        version=4,
        effective_from=date(2026, 1, 1),
    )
    project = SimpleNamespace(id=1, company_id=2, data_date=date(2026, 2, 1), contracts=[])
    monkeypatch.setattr(evm, "resolve_project_baseline", lambda project, as_of=None: baseline)

    result = evm.project_evm(project)

    assert result.baseline_complete is False
    assert result.as_dict()["bac"] is None
    assert result.as_dict()["ev"] is None
    assert result.as_dict()["pv"] is None
    assert result.as_dict()["baseline_version"] == 4


def test_s_curve_uses_approved_snapshot_not_mutated_live_baseline(monkeypatch):
    from types import SimpleNamespace
    import pms_app.utils.evm as evm

    live = SimpleNamespace(
        id=21,
        bac=Decimal("999"),
        adjusted_amount=Decimal("999"),
        original_amount=Decimal("999"),
        actual_progress_percentage=Decimal("80"),
        actual_cost=Decimal("90"),
        baseline_start_date=date(2025, 1, 1),
        baseline_end_date=date(2025, 1, 2),
        actual_start_date=date(2026, 1, 5),
    )
    snapshot = SimpleNamespace(
        contract_item_id=21,
        bac=Decimal("100"),
        baseline_start_date=date(2026, 1, 1),
        baseline_end_date=date(2026, 4, 30),
    )
    baseline = SimpleNamespace(
        items=[snapshot],
        budget_at_completion=Decimal("100"),
        version=5,
        effective_from=date(2026, 1, 1),
        baseline_start_date=date(2026, 1, 1),
        baseline_finish_date=date(2026, 4, 30),
    )
    project = SimpleNamespace(
        id=1,
        company_id=2,
        data_date=date(2026, 3, 15),
        contracts=[SimpleNamespace(items=[live])],
        start_date=date(2026, 1, 1),
        finish_date=date(2026, 4, 30),
        baseline_start_date=date(2025, 1, 1),
        baseline_finish_date=date(2025, 1, 2),
    )
    monkeypatch.setattr(evm, "resolve_project_baseline", lambda project, as_of=None: baseline)

    curve = evm.generate_s_curve(project, as_of=date(2026, 3, 15), jalali_labels=False)
    current = curve.dates.index("2026-03-15")

    assert curve.baseline_valid is True
    assert curve.ev[current] == 80.0
    assert curve.ac[current] == 90.0
    assert curve.baseline_version == 5
    assert curve.baseline_basis == "approved_snapshot_linear_pv"
    assert curve.pv[current] is not None



def test_historical_evm_does_not_fall_back_to_mutable_fields_before_baseline(monkeypatch):
    from types import SimpleNamespace
    import pms_app.utils.evm as evm

    live = SimpleNamespace(
        id=31,
        bac=Decimal("500"),
        actual_progress_percentage=Decimal("80"),
        actual_cost=Decimal("100"),
        planned_progress_percentage=Decimal("90"),
        baseline_start_date=date(2025, 1, 1),
        baseline_end_date=date(2025, 12, 31),
        weight_factor=None,
    )
    project = SimpleNamespace(
        id=1,
        company_id=2,
        data_date=date(2025, 12, 31),
        contracts=[SimpleNamespace(items=[live])],
    )
    monkeypatch.setattr(evm, "resolve_project_baseline", lambda project, as_of=None: None)
    monkeypatch.setattr(evm, "has_project_baseline_history", lambda project: True)

    result = evm.project_evm(project, as_of=date(2025, 12, 31))

    assert result.baseline_complete is False
    assert result.baseline_basis == "no_baseline_effective_on_report_date"
    assert result.as_dict()["bac"] is None
    assert result.as_dict()["ev"] is None


def test_historical_s_curve_does_not_use_live_baseline_before_effective_date(monkeypatch):
    from types import SimpleNamespace
    import pms_app.utils.evm as evm

    live = SimpleNamespace(
        id=32,
        bac=Decimal("500"),
        adjusted_amount=Decimal("500"),
        original_amount=Decimal("500"),
        actual_progress_percentage=Decimal("80"),
        actual_cost=Decimal("100"),
        baseline_start_date=date(2025, 1, 1),
        baseline_end_date=date(2025, 12, 31),
        actual_start_date=date(2025, 1, 1),
    )
    project = SimpleNamespace(
        id=1,
        company_id=2,
        data_date=date(2025, 12, 31),
        contracts=[SimpleNamespace(items=[live])],
        start_date=date(2025, 1, 1),
        finish_date=date(2025, 12, 31),
        baseline_start_date=date(2025, 1, 1),
        baseline_finish_date=date(2025, 12, 31),
    )
    monkeypatch.setattr(evm, "resolve_project_baseline", lambda project, as_of=None: None)
    monkeypatch.setattr(evm, "has_project_baseline_history", lambda project: True)

    curve = evm.generate_s_curve(project, as_of=date(2025, 12, 31), jalali_labels=False)
    current = curve.dates.index("2025-12-31")

    assert curve.baseline_complete is False
    assert curve.baseline_basis == "no_baseline_effective_on_report_date"
    assert curve.ev[current] is None
    assert curve.pv[current] is None
    assert curve.ac[current] is None



def test_contract_evm_uses_approved_snapshot_and_project_bac_allocation(monkeypatch):
    from types import SimpleNamespace
    import pms_app.utils.evm as evm

    live = SimpleNamespace(
        id=11,
        bac=Decimal("999"),
        actual_progress_percentage=Decimal("50"),
        actual_cost=Decimal("80"),
        planned_progress_percentage=Decimal("99"),
        baseline_start_date=date(2025, 1, 1),
        baseline_end_date=date(2025, 1, 2),
        weight_factor=None,
    )
    contract = SimpleNamespace(id=5, items=[live])
    project = SimpleNamespace(
        id=1,
        company_id=2,
        data_date=date(2026, 1, 6),
    )
    contract.project = project
    snapshot = SimpleNamespace(
        contract_id=5,
        contract_item_id=11,
        bac=Decimal("100"),
        baseline_start_date=date(2026, 1, 1),
        baseline_end_date=date(2026, 1, 11),
    )
    baseline = SimpleNamespace(
        items=[snapshot],
        budget_at_completion=Decimal("200"),
        version=7,
        effective_from=date(2026, 1, 1),
    )
    monkeypatch.setattr(evm, "resolve_project_baseline", lambda project, as_of=None: baseline)

    result = evm.contract_evm(contract)

    assert result.bac == Decimal("200")
    assert result.ev == Decimal("100.00")
    assert result.pv == Decimal("100.00")
    assert result.ac == Decimal("80")
    assert result.baseline_version == 7
    assert result.baseline_basis == "approved_snapshot_linear_pv"


def test_item_evm_uses_approved_snapshot_not_mutable_item_baseline(monkeypatch):
    from types import SimpleNamespace
    import pms_app.utils.evm as evm

    live = SimpleNamespace(
        id=11,
        bac=Decimal("999"),
        adjusted_amount=Decimal("999"),
        original_amount=Decimal("999"),
        actual_progress_percentage=Decimal("50"),
        actual_cost=Decimal("80"),
        planned_progress_percentage=Decimal("99"),
        baseline_start_date=date(2025, 1, 1),
        baseline_end_date=date(2025, 1, 2),
        weight_factor=None,
    )
    project = SimpleNamespace(id=1, company_id=2, data_date=date(2026, 1, 6))
    contract = SimpleNamespace(project=project)
    live.contract = contract
    snapshot = SimpleNamespace(
        contract_item_id=11,
        bac=Decimal("100"),
        baseline_start_date=date(2026, 1, 1),
        baseline_end_date=date(2026, 1, 11),
    )
    baseline = SimpleNamespace(
        items=[snapshot],
        budget_at_completion=Decimal("100"),
        version=8,
        effective_from=date(2026, 1, 1),
    )
    monkeypatch.setattr(evm, "resolve_project_baseline", lambda project, as_of=None: baseline)

    result = evm.item_evm(live)

    assert result.bac == Decimal("100")
    assert result.ev == Decimal("50.00")
    assert result.pv == Decimal("50.00")
    assert result.baseline_version == 8
    assert result.baseline_basis == "approved_snapshot_linear_pv"


def test_item_outside_approved_baseline_is_not_calculated_from_live_fields(monkeypatch):
    from types import SimpleNamespace
    import pms_app.utils.evm as evm

    live = SimpleNamespace(
        id=99,
        bac=Decimal("500"),
        actual_progress_percentage=Decimal("80"),
        actual_cost=Decimal("100"),
        baseline_start_date=date(2026, 1, 1),
        baseline_end_date=date(2026, 12, 31),
    )
    live.contract = SimpleNamespace(
        project=SimpleNamespace(id=1, company_id=2, data_date=date(2026, 6, 1))
    )
    baseline = SimpleNamespace(
        items=[
            SimpleNamespace(contract_item_id=11, bac=Decimal("100"))
        ],
        budget_at_completion=Decimal("100"),
        version=9,
        effective_from=date(2026, 1, 1),
    )
    monkeypatch.setattr(evm, "resolve_project_baseline", lambda project, as_of=None: baseline)

    result = evm.item_evm(live)

    assert result.baseline_complete is False
    assert result.baseline_basis == "item_not_in_approved_baseline"
    assert result.as_dict()["bac"] is None
    assert result.as_dict()["ev"] is None


def test_s_curve_accepts_single_day_project_and_item_baseline():
    from pms_app.utils.evm import generate_s_curve

    scheduled_day = date(2026, 6, 15)
    item = SimpleNamespace(
        id=91,
        bac=Decimal("100"),
        adjusted_amount=Decimal("100"),
        original_amount=Decimal("100"),
        actual_progress_percentage=Decimal("50"),
        actual_cost=Decimal("20"),
        baseline_start_date=scheduled_day,
        baseline_end_date=scheduled_day,
        actual_start_date=scheduled_day,
    )
    project = SimpleNamespace(
        contracts=[SimpleNamespace(items=[item])],
        start_date=scheduled_day,
        finish_date=scheduled_day,
        baseline_start_date=scheduled_day,
        baseline_finish_date=scheduled_day,
        data_date=scheduled_day,
    )

    curve = generate_s_curve(project, as_of=scheduled_day, jalali_labels=False)
    point = curve.dates.index(scheduled_day.isoformat())

    assert curve.baseline_valid is True
    assert curve.pv[point] == 100.0
    assert curve.ev[point] == 50.0
    assert curve.ac[point] == 20.0
