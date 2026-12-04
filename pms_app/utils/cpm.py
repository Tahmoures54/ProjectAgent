"""Deterministic Critical Path Method (CPM) for project schedule activities.

Supports FS, SS, FF and SF relationships, signed integer lag and calendar-day
durations. Working calendars and resource constraints are deliberately outside
this engine's current scope; unsupported or cyclic networks fail closed.
"""
from __future__ import annotations

from collections import defaultdict, deque
from datetime import date, timedelta
from math import ceil
from typing import Any, Iterable

RELATIONSHIP_TYPES = frozenset({"FS", "SS", "FF", "SF"})


def _duration_days(item: Any) -> int | None:
    if bool(getattr(item, "is_milestone", False)):
        return 0

    start = getattr(item, "baseline_start_date", None)
    finish = getattr(item, "baseline_end_date", None)
    if start and finish:
        days = (finish - start).days + 1
        if days < 1:
            raise ValueError(
                f"Activity {getattr(item, 'id', '?')} has finish before start."
            )
        return days

    raw = getattr(item, "estimated_duration", None)
    if raw is None:
        return None
    days = float(raw)
    if days < 0:
        raise ValueError(
            f"Activity {getattr(item, 'id', '?')} has a negative duration."
        )
    return int(ceil(days))


def _relationship_offset(
    relationship_type: str,
    lag_days: int,
    predecessor_duration: int,
    successor_duration: int,
) -> int:
    """Return the minimum successor-start minus predecessor-start in days.

    Activities use inclusive finish dates in the UI and exclusive finish
    boundaries internally. For start-to-start and finish-to-finish constraints,
    this offset is derived from each activity's duration.
    """
    if relationship_type == "FS":
        return predecessor_duration + lag_days
    if relationship_type == "SS":
        return lag_days
    if relationship_type == "FF":
        return predecessor_duration + lag_days - successor_duration
    if relationship_type == "SF":
        return lag_days - successor_duration
    raise ValueError(f"Unsupported relationship type: {relationship_type}")


def calculate_cpm(
    activities: Iterable[Any],
    dependencies: Iterable[Any],
    *,
    project_start: date | None = None,
) -> dict:
    """Calculate ES/EF/LS/LF, total float and critical activities.

    Dates use inclusive activity finish dates in the UI. Internally, EF/LF are
    exclusive boundaries. The supported relation semantics are:
      FS: successor start >= predecessor finish + lag
      SS: successor start >= predecessor start + lag
      FF: successor finish >= predecessor finish + lag
      SF: successor finish >= predecessor start + lag
    Positive lag is waiting time; negative lag is overlap. All durations and
    lag are calendar days, not working days.
    """
    items = list(activities)
    by_id = {
        int(item.id): item
        for item in items
        if getattr(item, "id", None) is not None
    }
    if not by_id:
        return {
            "ok": True,
            "errors": [],
            "activity_count": 0,
            "scheduled_count": 0,
            "unscheduled_count": 0,
            "project_start": project_start,
            "project_finish": None,
            "total_duration_days": 0,
            "critical_item_ids": [],
            "activities": {},
        }

    errors: list[str] = []
    durations: dict[int, int] = {}
    unscheduled: list[int] = []
    starts: dict[int, date | None] = {}

    for item_id, item in by_id.items():
        try:
            duration = _duration_days(item)
        except (TypeError, ValueError) as exc:
            errors.append(str(exc))
            continue
        if duration is None:
            unscheduled.append(item_id)
            continue
        durations[item_id] = duration
        starts[item_id] = getattr(item, "baseline_start_date", None)

    if errors:
        return {
            "ok": False, "errors": errors, "activity_count": len(by_id),
            "scheduled_count": 0, "unscheduled_count": len(unscheduled),
            "project_start": project_start, "project_finish": None,
            "total_duration_days": None, "critical_item_ids": [], "activities": {},
        }

    if not durations:
        return {
            "ok": True, "errors": [], "activity_count": len(by_id),
            "scheduled_count": 0, "unscheduled_count": len(unscheduled),
            "project_start": project_start, "project_finish": None,
            "total_duration_days": None, "critical_item_ids": [], "activities": {},
        }

    anchor = project_start or min(
        (value for value in starts.values() if value is not None),
        default=date.today(),
    )

    # Edges store the start-to-start offset after translating the selected
    # relationship and activity durations into a single difference constraint.
    successors: dict[int, list[tuple[int, int, str, int]]] = defaultdict(list)
    predecessors: dict[int, list[tuple[int, int, str, int]]] = defaultdict(list)
    seen: set[tuple[int, int]] = set()

    for dependency in dependencies:
        pred = int(getattr(dependency, "predecessor_item_id", 0) or 0)
        succ = int(getattr(dependency, "successor_item_id", 0) or 0)
        relation = (getattr(dependency, "relationship_type", "FS") or "FS").upper()
        try:
            lag = int(getattr(dependency, "lag_days", 0) or 0)
        except (TypeError, ValueError):
            errors.append(f"Dependency {pred} → {succ} has an invalid lag.")
            continue

        if relation not in RELATIONSHIP_TYPES:
            errors.append(
                f"Unsupported relationship type: {relation}. "
                "Supported types are FS, SS, FF and SF."
            )
            continue
        if not -3650 <= lag <= 3650:
            errors.append(f"Dependency {pred} → {succ} has lag outside the supported range.")
            continue
        if pred == succ:
            errors.append(f"Activity {pred} cannot depend on itself.")
            continue
        if pred not in durations or succ not in durations:
            errors.append(
                f"Dependency {pred} → {succ} references an activity without a schedulable duration."
            )
            continue
        key = (pred, succ)
        if key in seen:
            errors.append(f"Duplicate dependency between activities {pred} and {succ}.")
            continue
        seen.add(key)

        offset = _relationship_offset(
            relation, lag, durations[pred], durations[succ]
        )
        edge = (succ, offset, relation, lag)
        reverse_edge = (pred, offset, relation, lag)
        successors[pred].append(edge)
        predecessors[succ].append(reverse_edge)

    if errors:
        return {
            "ok": False, "errors": errors, "activity_count": len(by_id),
            "scheduled_count": len(durations), "unscheduled_count": len(unscheduled),
            "project_start": anchor, "project_finish": None,
            "total_duration_days": None, "critical_item_ids": [], "activities": {},
        }

    indegree = {item_id: len(predecessors[item_id]) for item_id in durations}
    queue = deque(sorted(item_id for item_id, degree in indegree.items() if degree == 0))
    order: list[int] = []
    while queue:
        current = queue.popleft()
        order.append(current)
        for successor_id, _offset, _relation, _lag in sorted(
            successors[current], key=lambda edge: edge[0]
        ):
            indegree[successor_id] -= 1
            if indegree[successor_id] == 0:
                queue.append(successor_id)

    if len(order) != len(durations):
        cycle_ids = sorted(item_id for item_id, degree in indegree.items() if degree > 0)
        return {
            "ok": False,
            "errors": [f"Schedule dependency cycle detected involving activities: {cycle_ids}"],
            "activity_count": len(by_id),
            "scheduled_count": len(durations),
            "unscheduled_count": len(unscheduled),
            "project_start": anchor,
            "project_finish": None,
            "total_duration_days": None,
            "critical_item_ids": [],
            "activities": {},
            "cycle_item_ids": cycle_ids,
        }

    early_start: dict[int, date] = {}
    early_finish: dict[int, date] = {}
    for item_id in order:
        candidates = [starts[item_id] or anchor]
        candidates.extend(
            early_start[pred] + timedelta(days=offset)
            for pred, offset, _relation, _lag in predecessors[item_id]
        )
        early_start[item_id] = max(candidates)
        early_finish[item_id] = early_start[item_id] + timedelta(days=durations[item_id])

    project_finish = max(early_finish.values())
    late_start: dict[int, date] = {}
    late_finish: dict[int, date] = {}
    for item_id in reversed(order):
        # Every activity must finish by the project finish boundary, even when
        # its outgoing relationship is SS or SF and therefore does not constrain
        # its own finish directly.
        latest_start_candidates = [
            project_finish - timedelta(days=durations[item_id])
        ]
        latest_start_candidates.extend(
            late_start[succ] - timedelta(days=offset)
            for succ, offset, _relation, _lag in successors[item_id]
        )
        latest_start = min(latest_start_candidates)
        late_start[item_id] = latest_start
        late_finish[item_id] = latest_start + timedelta(days=durations[item_id])

    results: dict[int, dict] = {}
    critical_ids: list[int] = []
    for item_id in order:
        total_float = (late_start[item_id] - early_start[item_id]).days
        critical = total_float <= 0
        if critical:
            critical_ids.append(item_id)
        duration = durations[item_id]
        results[item_id] = {
            "item_id": item_id,
            "duration_days": duration,
            "early_start": early_start[item_id],
            "early_finish": early_finish[item_id] - timedelta(days=1) if duration else early_start[item_id],
            "late_start": late_start[item_id],
            "late_finish": late_finish[item_id] - timedelta(days=1) if duration else late_start[item_id],
            "total_float_days": total_float,
            "critical": critical,
            "predecessor_ids": [pred for pred, _offset, _relation, _lag in predecessors[item_id]],
            "successor_ids": [succ for succ, _offset, _relation, _lag in successors[item_id]],
        }

    return {
        "ok": True,
        "errors": [],
        "activity_count": len(by_id),
        "scheduled_count": len(durations),
        "unscheduled_count": len(unscheduled),
        "unscheduled_item_ids": sorted(unscheduled),
        "project_start": min(early_start.values()),
        "project_finish": project_finish - timedelta(days=1),
        "total_duration_days": (project_finish - min(early_start.values())).days,
        "critical_item_ids": critical_ids,
        "activities": results,
    }
