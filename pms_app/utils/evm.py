# Path: pms_app/utils/evm.py
"""
Earned Value Management (EVM) + S-Curve.
PV priority: planned_progress_percentage → linear baseline dates.
BAC: adjusted_amount → original_amount → qty×unit_price (via item.bac).
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, timedelta
from decimal import Decimal, ROUND_HALF_UP
from typing import List, Optional, Sequence, Union

from pms_app.services.project_baseline_resolver import (
    has_project_baseline_history,
    resolve_project_baseline,
)
from pms_app.services.actual_cost_ledger import actual_cost_as_of

Number = Union[int, float, Decimal, None]


def _d(value: Number, default: Decimal = Decimal("0")) -> Decimal:
    if value is None:
        return default
    try:
        parsed = Decimal(str(value))
        return parsed if parsed.is_finite() else default
    except Exception:
        return default


def _q(value: Decimal, places: str = "0.01") -> Decimal:
    return value.quantize(Decimal(places), rounding=ROUND_HALF_UP)


def _safe_div(numerator: Decimal, denominator: Decimal) -> Optional[Decimal]:
    if denominator == 0:
        return None
    return numerator / denominator


def _ledger_actual_cost(item, project, as_of: Optional[date]) -> Optional[Decimal]:
    """Resolve cumulative posted AC in project currency without legacy date leakage."""
    if item is None:
        return None
    item_id = getattr(item, "id", None)
    company_id = getattr(project, "company_id", None)
    project_id = getattr(project, "id", None)
    # Pure calculation callers may pass detached, non-persisted objects.
    if not item_id or not getattr(item, "company_id", None):
        project_data_date = getattr(project, "data_date", None)
        if as_of is not None and project_data_date is not None and as_of < project_data_date:
            return None
        return getattr(item, "actual_cost", None)
    currency = (getattr(project, "base_currency", None) or "").strip().upper()
    if not company_id or not project_id or not currency:
        return None
    report_date = as_of or getattr(project, "data_date", None) or date.today()
    try:
        return actual_cost_as_of(
            company_id=company_id, project_id=project_id,
            contract_item_id=item_id, as_of=report_date, currency=currency,
        )
    except (ValueError, TypeError):
        # Mixed currencies or invalid ledger data must not produce cost indices.
        return None


@dataclass
class EVMResult:
    bac: Decimal = Decimal("0")
    ev: Decimal = Decimal("0")
    ac: Optional[Decimal] = Decimal("0")
    pv: Optional[Decimal] = None
    percent_complete: Decimal = Decimal("0")
    cv: Optional[Decimal] = None
    sv: Optional[Decimal] = None
    cpi: Optional[Decimal] = None
    spi: Optional[Decimal] = None
    eac: Optional[Decimal] = None
    etc: Optional[Decimal] = None
    vac: Optional[Decimal] = None
    tcpi: Optional[Decimal] = None
    # False means one or more cost records are unknown, not zero.
    ac_complete: bool = True
    baseline_complete: bool = True
    baseline_version: Optional[int] = None
    baseline_effective_from: Optional[date] = None
    baseline_basis: str = "current_operational_fields"

    def as_dict(self) -> dict:
        def fmt(v: Optional[Decimal]):
            if v is None:
                return None
            return float(_q(v))

        return {
            "bac": fmt(self.bac) if self.baseline_complete else None,
            "ev": fmt(self.ev) if self.baseline_complete else None,
            "ac": fmt(self.ac),
            "ac_complete": self.ac_complete,
            "pv": fmt(self.pv) if self.baseline_complete else None,
            "percent_complete": float(_q(self.percent_complete, "0.01")) if self.baseline_complete else None,
            "cv": fmt(self.cv),
            "sv": fmt(self.sv),
            "cpi": float(_q(self.cpi, "0.0001")) if self.cpi is not None else None,
            "spi": float(_q(self.spi, "0.0001")) if self.spi is not None else None,
            "eac": fmt(self.eac),
            "etc": fmt(self.etc),
            "vac": fmt(self.vac),
            "tcpi": float(_q(self.tcpi, "0.0001")) if self.tcpi is not None and self.baseline_complete else None,
            "baseline_complete": self.baseline_complete,
            "baseline_version": self.baseline_version,
            "baseline_effective_from": self.baseline_effective_from.isoformat() if self.baseline_effective_from else None,
            "baseline_basis": self.baseline_basis,
        }


def calculate_item_evm(
    *,
    bac: Number,
    progress_percent: Number,
    actual_cost: Number = None,
    planned_progress_percent: Number = None,
    baseline_start: Optional[date] = None,
    baseline_end: Optional[date] = None,
    as_of: Optional[date] = None,
    weight: Number = None,
) -> EVMResult:
    bac_d = _d(bac)
    progress = max(Decimal("0"), min(_d(progress_percent), Decimal("100")))
    ac_d = _d(actual_cost) if actual_cost is not None else None

    ev = _q(bac_d * (progress / Decimal("100")))

    # PV: prefer explicit planned %; else linear from baseline dates
    pv = None
    as_of = as_of or date.today()
    if planned_progress_percent is not None:
        planned = max(Decimal("0"), min(_d(planned_progress_percent), Decimal("100")))
        pv = _q(bac_d * (planned / Decimal("100")))
    elif baseline_start and baseline_end and baseline_end >= baseline_start:
        if baseline_end == baseline_start:
            # A one-day activity earns its full planned value on its scheduled day.
            pv = _q(bac_d if as_of >= baseline_end else Decimal("0"))
        else:
            total_days = (baseline_end - baseline_start).days
            elapsed = max(0, min((as_of - baseline_start).days, total_days))
            planned_pct = Decimal(elapsed) / Decimal(total_days)
            pv = _q(bac_d * planned_pct)

    cv = _q(ev - ac_d) if ac_d is not None else None
    sv = _q(ev - pv) if pv is not None else None

    # Unknown AC is not equivalent to a recorded zero-cost value.
    cpi = _safe_div(ev, ac_d) if ac_d is not None and ac_d > 0 else None
    spi = _safe_div(ev, pv) if pv and pv > 0 else None

    eac = None
    if ac_d is not None:
        if cpi and cpi > 0:
            eac = _q(bac_d / cpi)
        elif ac_d > 0 and progress > 0:
            eac = _q(ac_d + (bac_d - ev))

    etc = _q(eac - ac_d) if eac is not None and ac_d is not None else None
    vac = _q(bac_d - eac) if eac is not None else None

    remaining_work = bac_d - ev
    remaining_funds = bac_d - ac_d if ac_d is not None else None
    # TCPI is not decision-useful once the remaining budget is exhausted or negative.
    tcpi = _safe_div(remaining_work, remaining_funds) if remaining_funds is not None and remaining_funds > 0 else None

    return EVMResult(
        bac=bac_d,
        ev=ev,
        ac=ac_d,
        pv=pv,
        percent_complete=progress,
        cv=cv,
        sv=sv,
        cpi=_q(cpi, "0.0001") if cpi is not None else None,
        spi=_q(spi, "0.0001") if spi is not None else None,
        eac=eac,
        etc=etc,
        vac=vac,
        tcpi=_q(tcpi, "0.0001") if tcpi is not None else None,
        ac_complete=ac_d is not None,
    )


def aggregate_evm(results: Sequence[EVMResult]) -> EVMResult:
    if not results:
        return EVMResult()

    total_bac = sum((r.bac for r in results), Decimal("0"))
    total_ev = sum((r.ev for r in results), Decimal("0"))
    ac_complete = all(r.ac_complete and r.ac is not None for r in results)
    total_ac = sum(((r.ac or Decimal("0")) for r in results), Decimal("0"))

    # Partial PV totals are misleading: require a planned-value basis for every result.
    total_pv = None
    if all(r.pv is not None for r in results):
        total_pv = sum((r.pv for r in results), Decimal("0"))

    percent = Decimal("0")
    if total_bac > 0:
        percent = _q((total_ev / total_bac) * Decimal("100"), "0.01")

    cv = _q(total_ev - total_ac) if ac_complete else None
    sv = _q(total_ev - total_pv) if total_pv is not None else None

    cpi = _safe_div(total_ev, total_ac) if ac_complete and total_ac > 0 else None
    spi = _safe_div(total_ev, total_pv) if total_pv and total_pv > 0 else None

    eac = None
    if ac_complete:
        if cpi and cpi > 0:
            eac = _q(total_bac / cpi)
        elif total_ac > 0 and percent > 0:
            eac = _q(total_ac + (total_bac - total_ev))

    etc = _q(eac - total_ac) if eac is not None else None
    vac = _q(total_bac - eac) if eac is not None else None

    remaining_work = total_bac - total_ev
    remaining_funds = total_bac - total_ac if ac_complete else None
    # TCPI is not decision-useful once the remaining budget is exhausted or negative.
    tcpi = _safe_div(remaining_work, remaining_funds) if remaining_funds is not None and remaining_funds > 0 else None

    return EVMResult(
        bac=total_bac,
        ev=total_ev,
        ac=total_ac if ac_complete else None,
        pv=total_pv,
        percent_complete=percent,
        cv=cv,
        sv=sv,
        cpi=_q(cpi, "0.0001") if cpi is not None else None,
        spi=_q(spi, "0.0001") if spi is not None else None,
        eac=eac,
        etc=etc,
        vac=vac,
        tcpi=_q(tcpi, "0.0001") if tcpi is not None else None,
        ac_complete=ac_complete,
    )


def _approved_baseline_context(project, as_of: Optional[date] = None):
    """Return the effective immutable baseline and its project-wide BAC scale."""
    baseline = resolve_project_baseline(project, as_of=as_of)
    if baseline is None:
        return None, False, Decimal("1")
    rows = list(getattr(baseline, "items", []) or [])
    values = [getattr(row, "bac", None) for row in rows]
    budget = getattr(baseline, "budget_at_completion", None)
    complete = bool(rows) and budget is not None and all(value is not None for value in values)
    item_total = sum((_d(value) for value in values if value is not None), Decimal("0"))
    if complete and _d(budget) > 0 and item_total <= 0:
        complete = False
    scale = (_d(budget) / item_total) if complete and item_total > 0 else Decimal("1")
    return baseline, complete, scale


def _baseline_unavailable_result(baseline, basis: str) -> EVMResult:
    result = aggregate_evm([])
    result.baseline_complete = False
    result.ac = None
    result.ac_complete = False
    result.baseline_basis = basis
    if baseline is not None:
        result.baseline_version = baseline.version
        result.baseline_effective_from = baseline.effective_from
    return result


def _snapshot_item_result(snapshot, live, scale: Decimal, as_of: Optional[date], project=None) -> EVMResult:
    """Calculate an item against frozen BAC/dates and live progress plus ledger AC."""
    ledger_item = live
    if ledger_item is None and project is not None:
        ledger_item = type("LedgerItemRef", (), {
            "id": snapshot.contract_item_id,
            "company_id": getattr(project, "company_id", None),
        })()
    return calculate_item_evm(
        bac=_d(snapshot.bac) * scale,
        progress_percent=getattr(live, "actual_progress_percentage", 0) if live is not None else 0,
        actual_cost=_ledger_actual_cost(
            ledger_item,
            project or getattr(getattr(live, "contract", None), "project", None),
            as_of,
        ),
        planned_progress_percent=None,
        baseline_start=snapshot.baseline_start_date,
        baseline_end=snapshot.baseline_end_date,
        as_of=as_of,
        weight=getattr(live, "weight_factor", None) if live is not None else None,
    )


def item_evm(item, as_of: Optional[date] = None, *, use_approved_baseline: bool = True) -> EVMResult:
    """Calculate item EVM from its project's effective approved snapshot when available."""
    contract = getattr(item, "contract", None)
    project = getattr(contract, "project", None) if contract is not None else None
    if use_approved_baseline and project is not None:
        report_date = as_of or getattr(project, "data_date", None)
        baseline, complete, scale = _approved_baseline_context(project, report_date)
        if baseline is None and has_project_baseline_history(project):
            return _baseline_unavailable_result(None, "no_baseline_effective_on_report_date")
        if baseline is not None:
            if not complete:
                return _baseline_unavailable_result(baseline, "approved_snapshot_incomplete")
            item_id = getattr(item, "id", None)
            snapshot = next(
                (row for row in baseline.items if row.contract_item_id == item_id),
                None,
            )
            if snapshot is None:
                return _baseline_unavailable_result(baseline, "item_not_in_approved_baseline")
            result = _snapshot_item_result(snapshot, item, scale, report_date, project)
            result.baseline_version = baseline.version
            result.baseline_effective_from = baseline.effective_from
            result.baseline_basis = "approved_snapshot_linear_pv"
            return result

    # Legacy fallback is retained only when no approved baseline history exists.
    bac = getattr(item, "bac", None)
    if bac is None:
        adjusted = getattr(item, "adjusted_amount", None)
        bac = adjusted if adjusted is not None else getattr(item, "original_amount", None)
    return calculate_item_evm(
        bac=bac,
        progress_percent=getattr(item, "actual_progress_percentage", 0) or 0,
        actual_cost=_ledger_actual_cost(item, project, as_of),
        planned_progress_percent=getattr(item, "planned_progress_percentage", None),
        baseline_start=getattr(item, "baseline_start_date", None),
        baseline_end=getattr(item, "baseline_end_date", None),
        as_of=as_of,
        weight=getattr(item, "weight_factor", None),
    )


def contract_evm(contract, as_of: Optional[date] = None) -> EVMResult:
    """Aggregate contract EVM using only its rows in the effective project baseline."""
    items = list(contract.items) if hasattr(contract, "items") else []
    project = getattr(contract, "project", None)
    report_date = as_of or getattr(project, "data_date", None)
    if project is not None:
        baseline, complete, scale = _approved_baseline_context(project, report_date)
        if baseline is None and has_project_baseline_history(project):
            return _baseline_unavailable_result(None, "no_baseline_effective_on_report_date")
        if baseline is not None:
            if not complete:
                return _baseline_unavailable_result(baseline, "approved_snapshot_incomplete")
            contract_id = getattr(contract, "id", None)
            snapshots = [
                row for row in baseline.items
                if contract_id is not None and row.contract_id == contract_id
            ]
            if not snapshots:
                return _baseline_unavailable_result(baseline, "contract_not_in_approved_baseline")
            live_by_id = {
                getattr(item, "id", None): item
                for item in items
                if getattr(item, "id", None) is not None
            }
            results = [
                _snapshot_item_result(row, live_by_id.get(row.contract_item_id), scale, report_date, project)
                for row in snapshots
            ]
            result = aggregate_evm(results)
            result.baseline_version = baseline.version
            result.baseline_effective_from = baseline.effective_from
            result.baseline_basis = "approved_snapshot_linear_pv"
            return result

    results = [item_evm(it, as_of=report_date, use_approved_baseline=False) for it in items]
    result = aggregate_evm(results)
    result.baseline_basis = "unapproved_current_fields"
    return result


def project_evm(project, as_of: Optional[date] = None) -> EVMResult:
    """Calculate project EVM from the effective approved snapshot when available.

    Operational progress and actual cost remain live; BAC and schedule dates are
    frozen in the selected baseline. Without an approved snapshot, legacy live
    fields remain available but are explicitly labelled as an unapproved basis.
    """
    report_date = as_of or getattr(project, "data_date", None)
    baseline = resolve_project_baseline(project, as_of=report_date)
    live_items = {}
    all_live_items = []
    for contract in getattr(project, "contracts", []):
        for item in getattr(contract, "items", []) or []:
            all_live_items.append(item)
            item_id = getattr(item, "id", None)
            if item_id is not None:
                live_items[item_id] = item

    if baseline is None and has_project_baseline_history(project):
        result = aggregate_evm([])
        result.baseline_complete = False
        result.ac = None
        result.ac_complete = False
        result.baseline_basis = "no_baseline_effective_on_report_date"
        return result

    if baseline is None:
        results = [item_evm(item, as_of=report_date) for item in all_live_items]
        result = aggregate_evm(results)
        result.baseline_basis = "unapproved_current_fields"
        return result

    snapshot_items = list(getattr(baseline, "items", []) or [])
    known_bac = [getattr(row, "bac", None) for row in snapshot_items]
    budget = getattr(baseline, "budget_at_completion", None)
    complete = bool(snapshot_items) and budget is not None and all(value is not None for value in known_bac)
    if complete and _d(budget) > 0 and sum((_d(value) for value in known_bac), Decimal("0")) <= 0:
        complete = False
    if not complete:
        result = aggregate_evm([])
        result.baseline_complete = False
        result.ac = None
        result.ac_complete = False
        result.baseline_basis = "approved_snapshot_incomplete"
        result.baseline_version = baseline.version
        result.baseline_effective_from = baseline.effective_from
        return result

    item_total = sum((_d(value) for value in known_bac), Decimal("0"))
    project_budget = _d(budget)
    scale = project_budget / item_total if item_total > 0 else Decimal("1")
    results = []
    for snapshot in snapshot_items:
        live = live_items.get(snapshot.contract_item_id)
        if live is None:
            # A deleted/unlinked WBS item cannot contribute current physical EV.
            # Keep its BAC in the denominator with zero progress and unknown AC.
            results.append(calculate_item_evm(
                bac=_d(snapshot.bac) * scale,
                progress_percent=0,
                actual_cost=_ledger_actual_cost(
                    type("LedgerItemRef", (), {
                        "id": snapshot.contract_item_id,
                        "company_id": getattr(project, "company_id", None),
                    })(),
                    project,
                    report_date,
                ),
                baseline_start=snapshot.baseline_start_date,
                baseline_end=snapshot.baseline_end_date,
                as_of=report_date,
            ))
            continue
        results.append(calculate_item_evm(
            bac=_d(snapshot.bac) * scale,
            progress_percent=live.actual_progress_percentage,
            actual_cost=_ledger_actual_cost(live, project, report_date),
            planned_progress_percent=None,
            baseline_start=snapshot.baseline_start_date,
            baseline_end=snapshot.baseline_end_date,
            as_of=report_date,
            weight=live.weight_factor,
        ))

    result = aggregate_evm(results)
    result.bac = project_budget
    result.baseline_version = baseline.version
    result.baseline_effective_from = baseline.effective_from
    result.baseline_basis = "approved_snapshot_linear_pv"
    return result


@dataclass
class SCurveData:
    labels: List[str] = field(default_factory=list)
    pv: List[Optional[float]] = field(default_factory=list)
    ev: List[Optional[float]] = field(default_factory=list)
    ac: List[Optional[float]] = field(default_factory=list)
    dates: List[str] = field(default_factory=list)
    baseline_valid: bool = False
    ev_history: bool = False
    ev_history_partial: bool = False
    ac_history: bool = False
    ac_complete: bool = True
    baseline_complete: bool = True
    baseline_version: Optional[int] = None
    baseline_effective_from: Optional[date] = None
    baseline_basis: str = "current_operational_fields"

    def as_dict(self) -> dict:
        return {
            "labels": self.labels,
            "pv": self.pv,
            "ev": self.ev,
            "ac": self.ac,
            "dates": self.dates,
            "baseline_valid": self.baseline_valid,
            "ev_history": self.ev_history,
            "ev_history_partial": self.ev_history_partial,
            "ac_history": self.ac_history,
            "ac_complete": self.ac_complete,
            "baseline_complete": self.baseline_complete,
            "baseline_version": self.baseline_version,
            "baseline_effective_from": self.baseline_effective_from.isoformat() if self.baseline_effective_from else None,
            "baseline_basis": self.baseline_basis,
        }


def _month_end(d: date) -> date:
    if d.month == 12:
        return date(d.year, 12, 31)
    return date(d.year, d.month + 1, 1) - timedelta(days=1)


def _add_months(d: date, months: int) -> date:
    month = d.month - 1 + months
    year = d.year + month // 12
    month = month % 12 + 1
    day = min(
        d.day,
        [
            31,
            29 if year % 4 == 0 and (year % 100 != 0 or year % 400 == 0) else 28,
            31, 30, 31, 30, 31, 31, 30, 31, 30, 31,
        ][month - 1],
    )
    return date(year, month, day)


def _linear_cum(bac: Decimal, start: Optional[date], end: Optional[date], as_of: date) -> Decimal:
    if bac <= 0 or not start or not end or end < start:
        return Decimal("0")
    if end == start:
        return _q(bac) if as_of >= end else Decimal("0")
    if as_of <= start:
        return Decimal("0")
    if as_of >= end:
        return bac
    total_days = (end - start).days
    elapsed = (as_of - start).days
    return _q(bac * Decimal(elapsed) / Decimal(total_days))


def _jalali_label(d: date) -> str:
    try:
        from pms_app.utils.jalali import format_jalali_month
        return format_jalali_month(d) or d.strftime("%Y-%m")
    except Exception:
        return d.strftime("%Y-%m")


def _progress_percent(value: Number) -> Decimal:
    return max(Decimal("0"), min(_d(value), Decimal("100")))


def _history_by_item(progress_history: Optional[Sequence]) -> dict:
    grouped: dict = {}
    for row in progress_history or []:
        if not isinstance(row, dict):
            continue
        item_id = row.get("contract_item_id")
        report_date = row.get("report_date")
        if item_id is None or report_date is None or row.get("progress_percent") is None:
            continue
        try:
            item_key = int(item_id)
        except (TypeError, ValueError):
            continue
        grouped.setdefault(item_key, []).append(row)
    for rows in grouped.values():
        rows.sort(key=lambda row: (row["report_date"], row.get("applied_at") or row["report_date"]))
    return grouped


def _historical_item_ev(entry: dict, point: date, grouped: dict) -> Optional[Decimal]:
    """Return monotonic approved progress through the requested date.

    Daily report dates can be back-dated and approved out of order. The model
    deliberately prevents physical progress from decreasing, so historical EV
    must use the highest approved progress recorded by the point, rather than
    blindly taking the last report-date row (which could be an older, lower
    report approved later and create an artificial S-curve drop).
    """
    item_id = entry.get("id")
    if item_id not in grouped:
        return None

    effective_percent = Decimal("0")
    has_history = False
    for row in grouped[item_id]:
        if row["report_date"] > point:
            break
        has_history = True
        reported_percent = _progress_percent(row["progress_percent"])
        effective_percent = max(effective_percent, reported_percent)

    if not has_history:
        return Decimal("0")
    return _q(entry["bac"] * effective_percent / Decimal("100"))


def approved_progress_history(project) -> list:
    """Dated EV points from approved-and-applied daily reports.

    Returns an empty list for unsaved objects and outside an app context.
    Actual cost is intentionally absent: the model has no dated AC ledger.
    """
    project_id = getattr(project, "id", None)
    if isinstance(project_id, bool) or not isinstance(project_id, int):
        return []
    try:
        from flask import has_app_context
        from sqlalchemy.exc import SQLAlchemyError

        if not has_app_context():
            return []
        from pms_app.extensions import db
        from pms_app.models.daily_report import DailyReport, DailyReportProgress

        rows = (
            db.session.query(DailyReportProgress, DailyReport.report_date)
            .join(DailyReport, DailyReport.id == DailyReportProgress.report_id)
            .filter(DailyReport.project_id == project_id)
            .filter(DailyReport.status == "approved")
            .filter(DailyReport.progress_applied.is_(True))
            .all()
        )
    except (RuntimeError, ImportError, SQLAlchemyError):
        return []

    history = []
    for progress, report_date in rows:
        if report_date is None or progress.progress_percent is None:
            continue
        history.append(
            {
                "contract_item_id": progress.contract_item_id,
                "report_date": report_date,
                "progress_percent": progress.progress_percent,
                "applied_at": progress.created_at,
            }
        )
    return history


def generate_s_curve(
    project,
    *,
    months: int = 12,
    as_of: Optional[date] = None,
    jalali_labels: bool = True,
    progress_history: Optional[Sequence] = None,
) -> SCurveData:
    as_of = as_of or getattr(project, "data_date", None) or date.today()
    grouped_history = _history_by_item(progress_history)
    selected_baseline = resolve_project_baseline(project, as_of=as_of)
    baseline_history_exists = selected_baseline is None and has_project_baseline_history(project)
    baseline_complete = not baseline_history_exists
    baseline_version = None
    baseline_effective_from = None
    baseline_basis = (
        "no_baseline_effective_on_report_date"
        if not baseline_complete
        else "unapproved_current_fields"
    )

    live_items = []
    for contract in getattr(project, "contracts", []):
        live_items.extend(list(getattr(contract, "items", [])))

    if selected_baseline is not None:
        from types import SimpleNamespace

        baseline_version = selected_baseline.version
        baseline_effective_from = selected_baseline.effective_from
        baseline_basis = "approved_snapshot_linear_pv"
        snapshots = list(getattr(selected_baseline, "items", []) or [])
        values = [getattr(row, "bac", None) for row in snapshots]
        budget = getattr(selected_baseline, "budget_at_completion", None)
        baseline_complete = bool(snapshots) and budget is not None and all(v is not None for v in values)
        item_total = sum((_d(v) for v in values if v is not None), Decimal("0"))
        if baseline_complete and _d(budget) > 0 and item_total <= 0:
            baseline_complete = False
        scale = (_d(budget) / item_total) if baseline_complete and item_total > 0 else Decimal("1")
        live_by_id = {getattr(item, "id", None): item for item in live_items}
        items = []
        for snapshot in snapshots:
            live = live_by_id.get(snapshot.contract_item_id)
            items.append(SimpleNamespace(
                id=snapshot.contract_item_id,
                bac=(_d(snapshot.bac) * scale) if snapshot.bac is not None else None,
                adjusted_amount=None,
                original_amount=None,
                actual_progress_percentage=getattr(live, "actual_progress_percentage", 0) if live else 0,
                actual_cost=_ledger_actual_cost(live, project, as_of) if live else None,
                company_id=(getattr(live, "company_id", None) if live else getattr(project, "company_id", None)),
                baseline_start_date=snapshot.baseline_start_date,
                baseline_end_date=snapshot.baseline_end_date,
                actual_start_date=getattr(live, "actual_start_date", None) if live else None,
            ))
        project_baseline_start = selected_baseline.baseline_start_date
        project_baseline_end = selected_baseline.baseline_finish_date
    elif has_project_baseline_history(project):
        items = []
        project_baseline_start = None
        project_baseline_end = None
    else:
        items = live_items
        project_baseline_start = getattr(project, "baseline_start_date", None)
        project_baseline_end = getattr(project, "baseline_finish_date", None)
    project_baseline_valid = bool(
        project_baseline_start
        and project_baseline_end
        and project_baseline_end >= project_baseline_start
    )

    item_baselines = []
    for item in items:
        item_start = getattr(item, "baseline_start_date", None)
        item_end = getattr(item, "baseline_end_date", None)
        item_baselines.append(bool(item_start and item_end and item_end >= item_start))

    # A project baseline can cover every item; otherwise every item needs
    # its own complete baseline. Current dates are never substituted for an
    # approved baseline because that would fabricate Planned Value.
    baseline_valid = baseline_complete and (project_baseline_valid or (
        bool(items) and all(item_baselines)
    ))

    starts = []
    ends = []
    if project.start_date:
        starts.append(project.start_date)
    if project.finish_date:
        ends.append(project.finish_date)
    if project_baseline_valid:
        starts.append(project_baseline_start)
        ends.append(project_baseline_end)

    for item in items:
        if getattr(item, "baseline_start_date", None):
            starts.append(item.baseline_start_date)
        if getattr(item, "baseline_end_date", None):
            ends.append(item.baseline_end_date)
        if getattr(item, "actual_start_date", None):
            starts.append(item.actual_start_date)

    if not starts:
        starts.append(as_of.replace(day=1))
    if not ends:
        ends.append(as_of)

    start_date = min(starts)
    end_date = max(ends)
    if end_date < as_of:
        end_date = as_of

    points: List[date] = []
    cursor = date(start_date.year, start_date.month, 1)
    while cursor <= end_date:
        points.append(_month_end(cursor))
        cursor = _add_months(cursor, 1)
        if len(points) > 60:
            break

    if not points:
        points = [as_of]
    points = sorted(set(points + [as_of]))

    item_data = []
    tracked_items = 0
    for item in items:
        bac_val = getattr(item, "bac", None)
        bac = _d(bac_val if bac_val is not None else (
            item.adjusted_amount if item.adjusted_amount is not None else item.original_amount
        ))
        progress = _progress_percent(item.actual_progress_percentage)
        ledger_ac = _ledger_actual_cost(item, project, as_of)
        ac_known = ledger_ac is not None
        ac = _d(ledger_ac)
        ev_final = _q(bac * progress / Decimal("100"))

        item_start = getattr(item, "baseline_start_date", None)
        item_end = getattr(item, "baseline_end_date", None)
        if item_start and item_end and item_end >= item_start:
            b_start, b_end = item_start, item_end
        elif project_baseline_valid:
            b_start, b_end = project_baseline_start, project_baseline_end
        else:
            b_start = b_end = None

        item_id = getattr(item, "id", None)
        try:
            item_id = int(item_id) if item_id is not None else None
        except (TypeError, ValueError):
            item_id = None
        if item_id in grouped_history:
            tracked_items += 1

        item_data.append({
            "id": item_id,
            "bac": bac,
            "ev_final": ev_final,
            "ac_final": ac,
            "ac_known": ac_known,
            "item": item,
            "b_start": b_start,
            "b_end": b_end,
        })

    labels = []
    pv_series = []
    ev_series = []
    ac_series = []
    date_strs = []
    current_ev = sum((entry["ev_final"] for entry in item_data), Decimal("0"))
    current_ac_complete = bool(item_data) and all(entry["ac_known"] for entry in item_data) and not (baseline_history_exists and selected_baseline is None)
    current_ac = sum((entry["ac_final"] for entry in item_data), Decimal("0"))
    ev_history = False
    ev_history_partial = bool(grouped_history) and tracked_items < len(item_data)

    for point in points:
        cum_pv = Decimal("0")
        if baseline_valid:
            for entry in item_data:
                cum_pv += _linear_cum(entry["bac"], entry["b_start"], entry["b_end"], point)

        labels.append(_jalali_label(point) if jalali_labels else point.strftime("%Y-%m"))
        date_strs.append(point.isoformat())
        pv_series.append(float(_q(cum_pv)) if baseline_valid else None)
        if not baseline_complete:
            ev_series.append(None)
            ac_series.append(float(_q(current_ac)) if point == as_of and current_ac_complete else None)
        elif point < as_of and grouped_history:
            historical = Decimal("0")
            saw_tracked = False
            for entry in item_data:
                part = _historical_item_ev(entry, point, grouped_history)
                if part is None:
                    continue
                saw_tracked = True
                historical += part
            if saw_tracked:
                ev_series.append(float(_q(historical)))
                ev_history = True
            else:
                ev_series.append(None)
            historical_cost = Decimal("0")
            historical_cost_complete = bool(item_data)
            for entry in item_data:
                item_cost = _ledger_actual_cost(entry["item"], project, point)
                if item_cost is None:
                    historical_cost_complete = False
                    break
                historical_cost += _d(item_cost)
            ac_series.append(float(_q(historical_cost)) if historical_cost_complete else None)
        elif point < as_of:
            ev_series.append(None)
            historical_cost = Decimal("0")
            historical_cost_complete = bool(item_data)
            for entry in item_data:
                item_cost = _ledger_actual_cost(entry["item"], project, point)
                if item_cost is None:
                    historical_cost_complete = False
                    break
                historical_cost += _d(item_cost)
            ac_series.append(float(_q(historical_cost)) if historical_cost_complete else None)
        else:
            ev_series.append(float(_q(current_ev)))
            ac_series.append(float(_q(current_ac)) if current_ac_complete else None)

    return SCurveData(
        labels=labels,
        pv=pv_series,
        ev=ev_series,
        ac=ac_series,
        dates=date_strs,
        baseline_valid=baseline_valid,
        ev_history=ev_history,
        ev_history_partial=ev_history_partial,
        ac_history=any(
            point < as_of and value is not None
            for point, value in zip(points, ac_series)
        ),
        ac_complete=current_ac_complete,
        baseline_complete=baseline_complete,
        baseline_version=baseline_version,
        baseline_effective_from=baseline_effective_from,
        baseline_basis=baseline_basis,
    )


def project_s_curve(project, **kwargs) -> dict:
    kwargs.setdefault("progress_history", approved_progress_history(project))
    return generate_s_curve(project, **kwargs).as_dict()

