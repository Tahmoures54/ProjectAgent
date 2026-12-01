from datetime import date
from types import SimpleNamespace

from pms_app.utils.cpm import calculate_cpm


def activity(item_id, start, finish, *, milestone=False, duration=None):
    return SimpleNamespace(
        id=item_id,
        baseline_start_date=start,
        baseline_end_date=finish,
        estimated_duration=duration,
        is_milestone=milestone,
    )


def dependency(pred, succ, lag=0, relation="FS"):
    return SimpleNamespace(
        predecessor_item_id=pred,
        successor_item_id=succ,
        lag_days=lag,
        relationship_type=relation,
    )


def test_cpm_calculates_chain_and_zero_float():
    items = [
        activity(1, date(2026, 1, 1), date(2026, 1, 2)),
        activity(2, date(2026, 1, 1), date(2026, 1, 3)),
        activity(3, date(2026, 1, 1), date(2026, 1, 1)),
    ]
    result = calculate_cpm(items, [dependency(1, 2), dependency(2, 3)], project_start=date(2026, 1, 1))

    assert result["ok"] is True
    assert result["total_duration_days"] == 6
    assert result["project_finish"] == date(2026, 1, 6)
    assert result["critical_item_ids"] == [1, 2, 3]
    assert result["activities"][1]["early_start"] == date(2026, 1, 1)
    assert result["activities"][2]["early_start"] == date(2026, 1, 3)
    assert result["activities"][3]["early_start"] == date(2026, 1, 6)
    assert result["activities"][2]["total_float_days"] == 0


def test_cpm_identifies_non_critical_parallel_activity_float():
    items = [
        activity(1, date(2026, 1, 1), date(2026, 1, 5)),
        activity(2, date(2026, 1, 1), date(2026, 1, 2)),
        activity(3, date(2026, 1, 1), date(2026, 1, 1)),
    ]
    result = calculate_cpm(items, [dependency(1, 3), dependency(2, 3)], project_start=date(2026, 1, 1))

    assert result["ok"] is True
    assert result["critical_item_ids"] == [1, 3]
    assert result["activities"][2]["total_float_days"] == 3
    assert result["activities"][2]["critical"] is False


def test_cpm_applies_finish_to_start_lag():
    items = [
        activity(1, date(2026, 1, 1), date(2026, 1, 2)),
        activity(2, date(2026, 1, 1), date(2026, 1, 1)),
    ]
    result = calculate_cpm(items, [dependency(1, 2, lag=2)], project_start=date(2026, 1, 1))

    assert result["ok"] is True
    assert result["activities"][2]["early_start"] == date(2026, 1, 5)


def test_cpm_rejects_dependency_cycles():
    items = [
        activity(1, date(2026, 1, 1), date(2026, 1, 1)),
        activity(2, date(2026, 1, 1), date(2026, 1, 1)),
    ]
    result = calculate_cpm(items, [dependency(1, 2), dependency(2, 1)])

    assert result["ok"] is False
    assert "cycle" in result["errors"][0].lower()
    assert result["cycle_item_ids"] == [1, 2]


def test_cpm_rejects_unsupported_relationship_types():
    items = [
        activity(1, date(2026, 1, 1), date(2026, 1, 1)),
        activity(2, date(2026, 1, 1), date(2026, 1, 1)),
    ]
    result = calculate_cpm(items, [dependency(1, 2, relation="SS")])

    assert result["ok"] is False
    assert "FS only" in result["errors"][0]


def test_cpm_reports_unscheduled_activities_without_fabricating_dates():
    items = [
        activity(1, date(2026, 1, 1), date(2026, 1, 2)),
        activity(2, None, None),
    ]
    result = calculate_cpm(items, [], project_start=date(2026, 1, 1))

    assert result["ok"] is True
    assert result["scheduled_count"] == 1
    assert result["unscheduled_item_ids"] == [2]
    assert 2 not in result["activities"]


def test_cpm_rejects_finish_before_start():
    items = [activity(1, date(2026, 1, 3), date(2026, 1, 1))]
    result = calculate_cpm(items, [])

    assert result["ok"] is False
    assert "finish before start" in result["errors"][0].lower()
