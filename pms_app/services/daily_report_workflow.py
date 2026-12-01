# Path: pms_app/services/daily_report_workflow.py
"""Transactional approval workflow for daily reports."""
from __future__ import annotations

from typing import Optional

from pms_app.extensions import db
from pms_app.models.daily_report import DailyReport

def apply_review_decision(report: DailyReport, *, user_id: int, action: str, comment: Optional[str] = None, apply_progress: bool = False) -> None:
    """Approve, reject, or return a report. Caller commits the session."""
    decision = (action or "").strip().lower()
    note = (comment or "").strip()
    if decision == "approve":
        report.approve(user_id, comment=note or None, apply_progress=apply_progress)
        return
    if decision == "reject":
        report.reject(user_id, note)
        return
    if decision == "request_revision":
        report.request_revision(user_id, note)
        return
    raise ValueError("عملیات نامعتبر.")

def review_daily_report_locked(report_id: int, *, user_id: int, action: str, comment: Optional[str] = None, apply_progress: bool = False, allow) -> DailyReport:
    """Lock, authorize and decide a report in one transaction."""
    locked = (DailyReport.query.filter(DailyReport.id == int(report_id)).with_for_update(of=DailyReport).populate_existing().first())
    if locked is None: raise LookupError("report not found")
    if not allow(locked): raise PermissionError("report review denied")
    apply_review_decision(locked, user_id=user_id, action=action, comment=comment, apply_progress=apply_progress)
    db.session.flush()
    return locked

def apply_approved_progress_locked(report_id: int, *, allow) -> DailyReport:
    """Lock the report, authorize, then apply progress once. Caller commits."""
    locked = (DailyReport.query.filter(DailyReport.id == int(report_id)).with_for_update(of=DailyReport).first())
    if locked is None: raise LookupError("report not found")
    if not allow(locked): raise PermissionError("report progress denied")
    locked.apply_approved_progress()
    db.session.flush()
    return locked
