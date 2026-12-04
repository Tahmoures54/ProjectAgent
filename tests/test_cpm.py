from datetime import date
from types import SimpleNamespace

import pytest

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


@pytest.mark.parametrize(
    ("relation", "lag", "expected_start"),
    [
        ("FS", 2, date(2026, 1, 5)),
        ("SS", 2, date(2026, 1, 3)),
        ("FF", 1, date(2026, 1, 3)),
        ("SF", 2, date(2026, 1, 2)),
    ],
)
def test_cpm_supports_all_four_relationship_types(relation, lag, expected_start):
    items = [
        activity(1, date(2026, 1, 1), date(2026, 1, 2)),
        activity(2, date(2026, 1, 1), date(2026, 1, 1)),
    ]
    result = calculate_cpm(
        items,
        [dependency(1, 2, lag=lag, relation=relation)],
        project_start=date(2026, 1, 1),
    )

    assert result["ok"] is True
    assert result["activities"][2]["early_start"] == expected_start
    assert result["activities"][1]["total_float_days"] == 0
    assert result["activities"][2]["total_float_days"] == 0
    assert result["critical_item_ids"] == [1, 2]


def test_cpm_negative_lag_allows_overlap():
    items = [
        activity(1, date(2026, 1, 1), date(2026, 1, 3)),
        activity(2, date(2026, 1, 1), date(2026, 1, 1)),
    ]
    result = calculate_cpm(items, [dependency(1, 2, lag=-1)], project_start=date(2026, 1, 1))

    assert result["ok"] is True
    assert result["activities"][2]["early_start"] == date(2026, 1, 2)


def test_cpm_rejects_dependency_cycles():
    items = [
        activity(1, date(2026, 1, 1), date(2026, 1, 1)),
        activity(2, date(2026, 1, 1), date(2026, 1, 1)),
    ]
    result = calculate_cpm(items, [dependency(1, 2), dependency(2, 1)])

    assert result["ok"] is False
    assert "cycle" in result["errors"][0].lower()
    assert result["cycle_item_ids"] == [1, 2]


def test_cpm_rejects_unknown_relationship_types():
    items = [
        activity(1, date(2026, 1, 1), date(2026, 1, 1)),
        activity(2, date(2026, 1, 1), date(2026, 1, 1)),
    ]
    result = calculate_cpm(items, [dependency(1, 2, relation="XX")])

    assert result["ok"] is False
    assert "FS, SS, FF and SF" in result["errors"][0]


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


def test_cpm_rejects_lag_outside_supported_range():
    items = [
        activity(1, date(2026, 1, 1), date(2026, 1, 1)),
        activity(2, date(2026, 1, 1), date(2026, 1, 1)),
    ]
    result = calculate_cpm(items, [dependency(1, 2, lag=3651)])

    assert result["ok"] is False
    assert "outside the supported range" in result["errors"][0]
