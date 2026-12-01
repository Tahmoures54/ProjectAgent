"""Application services for the append-only actual-cost ledger."""
from __future__ import annotations

from datetime import date, datetime, time, timedelta
from decimal import Decimal, InvalidOperation
from typing import Optional

from sqlalchemy import func

from pms_app.extensions import db
from pms_app.models.actual_cost import ActualCostEntry
from pms_app.models.item import ContractItem
from pms_app.models.contract import Contract
from pms_app.models.project import Project


def _money(value) -> Decimal:
    try:
        amount = Decimal(str(value))
    except (InvalidOperation, TypeError, ValueError):
        raise ValueError("مبلغ هزینه نامعتبر است.")
    if not amount.is_finite() or amount <= 0 or amount.quantize(Decimal("0.01")) != amount:
        raise ValueError("مبلغ باید مثبت و حداکثر دارای دو رقم اعشار باشد.")
    return amount


def create_draft_cost_entry(*, company_id: int, project_id: int, contract_item_id: int,
                            cost_date: date, amount, currency: str,
                            created_by_id: Optional[int] = None,
                            source_reference: Optional[str] = None,
                            description: Optional[str] = None) -> ActualCostEntry:
    item = (
        ContractItem.query.join(Contract, ContractItem.contract_id == Contract.id)
        .join(Project, Contract.project_id == Project.id)
        .filter(
            ContractItem.id == int(contract_item_id),
            ContractItem.company_id == int(company_id),
            Contract.company_id == int(company_id),
            Contract.project_id == int(project_id),
            Project.company_id == int(company_id),
        )
        .with_for_update(of=ContractItem)
        .first()
    )
    if item is None:
        raise LookupError("آیتم متعلق به این شرکت یا پروژه نیست.")
    code = (currency or "").strip().upper()
    if not 3 <= len(code) <= 10:
        raise ValueError("کد ارز نامعتبر است.")
    if not isinstance(cost_date, date):
        raise ValueError("تاریخ هزینه نامعتبر است.")
    entry = ActualCostEntry(
        company_id=int(company_id), project_id=int(project_id),
        contract_item_id=item.id, cost_date=cost_date, amount=_money(amount),
        currency=code, status="draft", created_by_id=created_by_id,
        source_reference=(source_reference or "").strip()[:120] or None,
        description=(description or "").strip()[:500] or None,
    )
    db.session.add(entry)
    db.session.flush()
    return entry


def post_cost_entry(entry_id: int, *, company_id: int, posted_by_id: Optional[int] = None) -> ActualCostEntry:
    entry = (
        ActualCostEntry.query.filter_by(id=int(entry_id), company_id=int(company_id))
        .with_for_update(of=ActualCostEntry).populate_existing().first()
    )
    if entry is None:
        raise LookupError("سند هزینه پیدا نشد.")
    if entry.status != "draft":
        raise ValueError("فقط سند پیش‌نویس قابل ثبت نهایی است.")
    if entry.amount is None or Decimal(str(entry.amount)) <= 0:
        raise ValueError("سند هزینه باید مبلغ مثبت داشته باشد.")
    entry.status = "posted"
    entry.posted_by_id = posted_by_id
    from pms_app.models.actual_cost import utcnow
    entry.posted_at = utcnow()
    db.session.flush()
    return entry


def reverse_cost_entry(entry_id: int, *, company_id: int, cost_date: date,
                       created_by_id: Optional[int] = None,
                       posted_by_id: Optional[int] = None,
                       reason: Optional[str] = None) -> ActualCostEntry:
    original = (
        ActualCostEntry.query.filter_by(id=int(entry_id), company_id=int(company_id))
        .with_for_update(of=ActualCostEntry).populate_existing().first()
    )
    if original is None:
        raise LookupError("سند هزینه پیدا نشد.")
    if original.status != "posted":
        raise ValueError("فقط سند ثبت‌شده قابل معکوس‌سازی است.")
    if original.reversal_of_id is not None:
        raise ValueError("سند معکوس را نمی‌توان دوباره معکوس کرد.")
    if not isinstance(cost_date, date):
        raise ValueError("تاریخ سند معکوس نامعتبر است.")
    if cost_date < original.cost_date:
        raise ValueError("تاریخ سند معکوس نمی‌تواند قبل از سند اصلی باشد.")
    if ActualCostEntry.query.filter_by(reversal_of_id=original.id).first() is not None:
        raise ValueError("برای این سند قبلاً سند معکوس ثبت شده است.")
    from pms_app.models.actual_cost import utcnow
    reversal = ActualCostEntry(
        company_id=original.company_id, project_id=original.project_id,
        contract_item_id=original.contract_item_id, cost_date=cost_date,
        amount=-Decimal(str(original.amount)), currency=original.currency,
        source_reference=original.source_reference,
        description=("معکوس سند #" + str(original.id) + ": " + (reason or "").strip())[:500],
        status="posted", reversal_of_id=original.id,
        created_by_id=created_by_id, posted_by_id=posted_by_id, posted_at=utcnow(),
    )
    db.session.add(reversal)
    db.session.flush()
    return reversal


def actual_cost_as_of(*, company_id: int, project_id: int, contract_item_id: int,
                      as_of: date, currency: str) -> Optional[Decimal]:
    """Return posted cumulative AC through a date; None means no ledger evidence."""
    rows = (
        db.session.query(ActualCostEntry.currency, func.sum(ActualCostEntry.amount))
        .filter(
            ActualCostEntry.company_id == int(company_id),
            ActualCostEntry.project_id == int(project_id),
            ActualCostEntry.contract_item_id == int(contract_item_id),
            ActualCostEntry.cost_date <= as_of,
            ActualCostEntry.status == "posted",
            # A back-dated document posted after the reporting cut-off must
            # not rewrite what was knowable in a historical report.
            ActualCostEntry.posted_at < datetime.combine(as_of + timedelta(days=1), time.min),
        )
        .group_by(ActualCostEntry.currency)
        .all()
    )
    if not rows:
        return None
    wanted = (currency or "").strip().upper()
    if len(rows) != 1 or (rows[0][0] or "").upper() != wanted:
        raise ValueError("هزینه‌های آیتم دارای ارزهای متفاوت یا ناسازگار هستند؛ تبدیل ارز لازم است.")
    return Decimal(str(rows[0][1] or 0)).quantize(Decimal("0.01"))
