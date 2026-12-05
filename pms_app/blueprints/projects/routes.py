# Path: pms_app/blueprints/projects/routes.py
from __future__ import annotations
from datetime import date, datetime
from functools import wraps
from typing import Optional

from flask import abort, current_app, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy import or_

from pms_app.extensions import db
from pms_app.models.project import Project
from pms_app.models.project_membership import ProjectMembership
from pms_app.models.user import User
from pms_app.models.action_item import ActionItem
from pms_app.models.schedule_dependency import ScheduleDependency
from pms_app.models.item import ContractItem
from pms_app.models.contract import Contract
from pms_app.utils.entitlements import can_create
from pms_app.utils.evm import project_evm, project_s_curve
from pms_app.utils.progress import project_progress
from pms_app.utils.access import (
    current_company_id as _current_company_id,
    get_project_or_403,
    scope_projects_query,
)
from . import bp
from .forms import ProjectForm, InviteToProjectForm, ActionItemForm, ScheduleDependencyForm


def _reject_inactive_users():
    if not getattr(current_user, "is_active", True):
        flash("حساب شما غیرفعال است.", "danger")
        return redirect(url_for("main.dashboard"))
    return None


def require_permission(perm: str):
    def decorator(f):
        @wraps(f)
        @login_required
        def wrapper(*args, **kwargs):
            if not current_user.has_permission(perm):
                flash(f"شما دسترسی لازم برای این عملیات را ندارید ({perm}).", "danger")
                return redirect(url_for("projects.projects"))
            return f(*args, **kwargs)
        return wrapper
    return decorator


def set_project_company(project: Project) -> None:
    if not hasattr(project, "company_id"):
        return
    cid = _current_company_id()
    if cid is None and not current_user.is_owner:
        abort(403)
    if getattr(project, "company_id", None) is None:
        project.company_id = cid


def set_owner_fields(project: Project) -> None:
    uid = current_user.id
    for attr in ("created_by_id", "owner_id", "user_id"):
        if hasattr(project, attr) and getattr(project, attr) is None:
            setattr(project, attr, uid)
            break


def current_user_can_manage_members(project: Project) -> bool:
    if current_user.is_company_admin:
        if _current_company_id() != project.company_id and not current_user.is_owner:
            return False
        return True
    membership = ProjectMembership.query.filter_by(
        project_id=project.id, user_id=current_user.id, status="active"
    ).first()
    return bool(membership and membership.role in ("admin", "manager"))


def _project_members_choices(project: Project):
    memberships = (
        ProjectMembership.query.join(User, ProjectMembership.user_id == User.id)
        .filter(
            ProjectMembership.project_id == project.id,
            ProjectMembership.status == "active",
            User.company_id == project.company_id,
        )
        .order_by(User.full_name, User.id)
        .all()
    )
    choices = [(0, "— بدون مسئول —")]
    for membership in memberships:
        label = membership.user.full_name or membership.user.email
        choices.append((membership.user.id, label))
    return choices


def _project_items_choices(project: Project):
    items = (
        ContractItem.query.join(Contract, ContractItem.contract_id == Contract.id)
        .filter(
            ContractItem.company_id == project.company_id,
            Contract.company_id == project.company_id,
            Contract.project_id == project.id,
        )
        .order_by(ContractItem.wbs_code, ContractItem.id)
        .all()
    )
    choices = [(0, "— بدون ارتباط —")]
    for item in items:
        label = f"{item.wbs_code or item.id} — {item.title[:40]}"
        choices.append((item.id, label))
    return choices


def _get_project_action_or_404(project: Project, action_id: int) -> ActionItem:
    return ActionItem.query.filter_by(
        id=action_id,
        project_id=project.id,
        company_id=project.company_id,
    ).first_or_404()


def _sanitize_action_links(action: ActionItem, project: Project) -> None:
    if action.assignee_id == 0:
        action.assignee_id = None
    if action.contract_item_id == 0:
        action.contract_item_id = None
    if action.assignee_id:
        member_ids = {
            user_id
            for (user_id,) in (
                db.session.query(ProjectMembership.user_id)
                .join(User, ProjectMembership.user_id == User.id)
                .filter(
                    ProjectMembership.project_id == project.id,
                    ProjectMembership.status == "active",
                    User.company_id == project.company_id,
                )
                .all()
            )
        }
        if action.assignee_id not in member_ids:
            action.assignee_id = None
    if action.contract_item_id:
        linked = db.session.get(ContractItem, int(action.contract_item_id))
        if (
            not linked
            or int(linked.company_id or 0) != int(project.company_id)
            or not linked.contract
            or int(linked.contract.company_id or 0) != int(project.company_id)
            or linked.contract.project_id != project.id
        ):
            action.contract_item_id = None


@bp.before_request
@login_required
def projects_guard():
    inactive_redirect = _reject_inactive_users()
    if inactive_redirect:
        return inactive_redirect


@bp.route("/projects")
@require_permission("projects.read")
def projects():
    q = request.args.get("q", "").strip()
    status = request.args.get("status", "").strip()
    query = scope_projects_query(Project.query)

    if q:
        like = f"%{q}%"
        filters = []
        if hasattr(Project, "project_code"):
            filters.append(Project.project_code.ilike(like))
        if hasattr(Project, "project_name"):
            filters.append(Project.project_name.ilike(like))
        if filters:
            query = query.filter(or_(*filters))

    if status:
        query = query.filter(Project.status == status)

    page = request.args.get("page", 1, type=int)
    per_page = current_app.config.get("PER_PAGE", 20)
    order_by = Project.updated_at.desc() if hasattr(Project, "updated_at") else Project.id.desc()
    pagination = query.order_by(order_by).paginate(page=page, per_page=per_page, error_out=False)

    progress_map = {}
    for p in pagination.items:
        try:
            progress_map[p.id] = project_progress(p)
        except Exception:
            progress_map[p.id] = {
                "overall_pct": 0,
                "item_count": 0,
                "contract_count": 0,
                "disciplines": [],
            }

    return render_template(
        "projects/projects.html",
        projects=pagination.items,
        pagination=pagination,
        q=q,
        progress_map=progress_map,
    )


@bp.route("/projects/new", methods=["GET", "POST"])
@require_permission("projects.write")
def project_new():
    form = ProjectForm()
    if form.validate_on_submit():
        ok, msg, upgrade_url = can_create("project", current_user.id)
        if not ok:
            flash(msg or "محدودیت پلن اجازه ایجاد پروژه جدید را نمی‌دهد.", "warning")
            if upgrade_url:
                return redirect(upgrade_url)
            return redirect(url_for("billing.pricing"))
        project = Project(
            project_code=(form.project_code.data or "").strip(),
            project_name=form.project_name.data.strip(),
            industry=form.industry.data,
            client_name=form.client_name.data or None,
            location=form.location.data or None,
            base_currency=form.base_currency.data,
            start_date=form.start_date.data,
            finish_date=form.finish_date.data,
            status=form.status.data,
            remarks=form.remarks.data or None,
        )
        set_project_company(project)
        set_owner_fields(project)
        db.session.add(project)
        try:
            # Project and creator membership are one atomic unit. A failed
            # membership insert must never leave an inaccessible orphan project.
            db.session.flush()
            membership = ProjectMembership(
                project_id=project.id,
                user_id=current_user.id,
                role="admin",
                status="active",
                invited_by_id=current_user.id,
                joined_at=datetime.utcnow(),
            )
            db.session.add(membership)
            db.session.commit()
            flash("پروژه جدید با موفقیت ایجاد شد.", "success")
            return redirect(url_for("projects.projects"))
        except IntegrityError:
            db.session.rollback()
            form.project_code.errors.append("این کد پروژه قبلاً استفاده شده است.")
            flash("کد پروژه تکراری است.", "danger")
        except SQLAlchemyError:
            db.session.rollback()
            flash("خطای پایگاه داده هنگام ایجاد پروژه.", "danger")
    return render_template("projects/project_form.html", form=form, title="ایجاد پروژه جدید")


@bp.route("/projects/<int:project_id>")
@require_permission("projects.read")
def project_view(project_id: int):
    project = get_project_or_403(project_id)
    evm = project_evm(project)
    scurve = project_s_curve(project)
    from pms_app.utils.epc import project_epc_controls

    controls = project_epc_controls(project)
    return render_template(
        "projects/project_view.html",
        project=project,
        evm=evm.as_dict(),
        scurve=scurve,
        controls=controls,
    )


@bp.route("/projects/<int:project_id>/epc")
@require_permission("projects.read")
def epc_controls(project_id: int):
    project = get_project_or_403(project_id)
    from pms_app.utils.epc import project_epc_controls
    from pms_app.utils.evm import project_s_curve as _s_curve

    controls = project_epc_controls(project)
    return render_template(
        "projects/epc_controls.html",
        project=project,
        controls=controls,
        scurve=_s_curve(project),
        evm=controls.get("evm") or {},
    )


@bp.route("/projects/<int:project_id>/edit", methods=["GET", "POST"])
@require_permission("projects.write")
def project_edit(project_id: int):
    project = get_project_or_403(project_id)
    form = ProjectForm(obj=project, project_id=project_id)
    if form.validate_on_submit():
        project.project_code = (form.project_code.data or "").strip()
        project.project_name = form.project_name.data.strip()
        project.industry = form.industry.data
        project.client_name = form.client_name.data or None
        project.location = form.location.data or None
        project.base_currency = form.base_currency.data
        project.start_date = form.start_date.data
        project.finish_date = form.finish_date.data
        project.status = form.status.data
        project.remarks = form.remarks.data or None
        if hasattr(project, "updated_at"):
            project.updated_at = datetime.utcnow()
        try:
            db.session.commit()
            flash("پروژه با موفقیت بروزرسانی شد.", "success")
            return redirect(url_for("projects.projects"))
        except IntegrityError:
            db.session.rollback()
            form.project_code.errors.append("این کد پروژه قبلاً استفاده شده است.")
            flash("کد پروژه تکراری است.", "danger")
        except SQLAlchemyError:
            db.session.rollback()
            flash("خطای پایگاه داده هنگام بروزرسانی.", "danger")
    return render_template("projects/project_form.html", form=form, title="ویرایش پروژه", project=project)


@bp.route("/projects/<int:project_id>/delete", methods=["POST"])
@require_permission("projects.write")
def project_delete(project_id: int):
    project = get_project_or_403(project_id)
    try:
        db.session.delete(project)
        db.session.commit()
        flash("پروژه با موفقیت حذف شد.", "info")
    except SQLAlchemyError:
        db.session.rollback()
        flash("خطای پایگاه داده هنگام حذف پروژه.", "danger")
    return redirect(url_for("projects.projects"))


@bp.route("/projects/<int:project_id>/members")
@require_permission("projects.read")
def project_members(project_id: int):
    project = get_project_or_403(project_id)
    memberships = (
        ProjectMembership.query.join(User, ProjectMembership.user_id == User.id)
        .filter(
            ProjectMembership.project_id == project_id,
            User.company_id == project.company_id,
        )
        .all()
    )
    return render_template("projects/project_members.html", project=project, memberships=memberships)


@bp.route("/projects/<int:project_id>/invite", methods=["GET", "POST"])
@require_permission("projects.write")
def project_invite(project_id: int):
    project = get_project_or_403(project_id)
    if not current_user_can_manage_members(project):
        flash("شما مجوز دعوت عضو به این پروژه را ندارید.", "danger")
        return redirect(url_for("projects.project_members", project_id=project_id))
    form = InviteToProjectForm()
    if form.validate_on_submit():
        email = form.email.data.strip().lower()
        role = form.role.data or "member"
        target_user = User.query.filter_by(email=email).first()
        if not target_user:
            flash(
                "ایجاد حساب از مسیر دعوت تا زمان فعال‌سازی ارسال امن لینک دعوت غیرفعال است. "
                "ابتدا سازوکار دعوت ایمیلی/پیامی را پیکربندی کنید؛ هیچ رمز موقتی در صفحه یا گزارش نمایش داده نمی‌شود.",
                "warning",
            )
            return render_template("projects/invite.html", form=form, project=project)
        if target_user.company_id != project.company_id:
            flash("این ایمیل قابل دعوت به این پروژه نیست.", "danger")
            return redirect(url_for("projects.project_members", project_id=project_id))
        existing = ProjectMembership.query.filter_by(project_id=project.id, user_id=target_user.id).first()
        if existing:
            flash("این کاربر قبلاً به پروژه دعوت شده یا عضو است.", "info")
            return redirect(url_for("projects.project_members", project_id=project_id))
        membership = ProjectMembership(
            project_id=project.id,
            user_id=target_user.id,
            role=role,
            status="active",
            invited_by_id=current_user.id,
            invited_at=datetime.utcnow(),
            joined_at=datetime.utcnow(),
        )
        db.session.add(membership)
        try:
            db.session.commit()
            flash(f"{target_user.email} به پروژه اضافه شد.", "success")
            return redirect(url_for("projects.project_members", project_id=project_id))
        except (IntegrityError, SQLAlchemyError):
            db.session.rollback()
            flash("خطا در ذخیره دعوتنامه.", "danger")
    return render_template("projects/invite.html", form=form, project=project, title="دعوت به پروژه")


@bp.route("/projects/<int:project_id>/members/<int:membership_id>/approve", methods=["POST"])
@require_permission("projects.write")
def project_approve_member(project_id: int, membership_id: int):
    project = get_project_or_403(project_id)
    if not current_user_can_manage_members(project):
        flash("شما مجوز تأیید عضو را ندارید.", "danger")
        return redirect(url_for("projects.project_members", project_id=project_id))
    membership = (
        ProjectMembership.query.join(User, ProjectMembership.user_id == User.id)
        .filter(
            ProjectMembership.id == membership_id,
            ProjectMembership.project_id == project_id,
            User.company_id == project.company_id,
        )
        .first_or_404()
    )
    membership.status = "active"
    membership.joined_at = datetime.utcnow()
    try:
        db.session.commit()
        flash("عضویت با موفقیت تأیید شد.", "success")
    except SQLAlchemyError:
        db.session.rollback()
        flash("خطا در تأیید عضویت.", "danger")
    return redirect(url_for("projects.project_members", project_id=project_id))


@bp.route("/projects/<int:project_id>/members/<int:membership_id>/remove", methods=["POST"])
@require_permission("projects.write")
def project_remove_member(project_id: int, membership_id: int):
    project = get_project_or_403(project_id)
    if not current_user_can_manage_members(project):
        flash("شما مجوز حذف عضو را ندارید.", "danger")
        return redirect(url_for("projects.project_members", project_id=project_id))
    membership = (
        ProjectMembership.query.join(User, ProjectMembership.user_id == User.id)
        .filter(
            ProjectMembership.id == membership_id,
            ProjectMembership.project_id == project_id,
            User.company_id == project.company_id,
        )
        .first_or_404()
    )
    if membership.role == "admin":
        admin_count = ProjectMembership.query.filter_by(
            project_id=project_id, role="admin", status="active"
        ).count()
        if admin_count <= 1:
            flash("نمی‌توان آخرین ادمین پروژه را حذف کرد.", "warning")
            return redirect(url_for("projects.project_members", project_id=project_id))
    db.session.delete(membership)
    try:
        db.session.commit()
        flash("عضو با موفقیت از پروژه حذف شد.", "info")
    except SQLAlchemyError:
        db.session.rollback()
        flash("خطا در حذف عضو.", "danger")
    return redirect(url_for("projects.project_members", project_id=project_id))


def _project_schedule_items(project: Project) -> list[ContractItem]:
    items = [
        item
        for contract in project.contracts
        for item in contract.items
        if int(item.company_id or 0) == int(project.company_id or 0)
    ]
    return sorted(items, key=lambda item: (item.baseline_start_date or date.max, item.title or ""))


def _schedule_dependency_form(project: Project) -> ScheduleDependencyForm:
    form = ScheduleDependencyForm()
    choices = [
        (item.id, f"{item.wbs_code or item.activity_id or item.id} — {item.title[:70]}")
        for item in _project_schedule_items(project)
    ]
    form.predecessor_item_id.choices = choices
    form.successor_item_id.choices = choices
    return form


@bp.route("/projects/<int:project_id>/schedule")
@require_permission("projects.read")
def schedule(project_id: int):
    project = get_project_or_403(project_id)
    activities = _project_schedule_items(project)
    dependencies = (
        ScheduleDependency.query
        .filter_by(project_id=project.id, company_id=project.company_id)
        .order_by(ScheduleDependency.id.asc())
        .all()
    )
    from pms_app.utils.cpm import calculate_cpm

    cpm = calculate_cpm(activities, dependencies, project_start=project.start_date)
    progresses = [float(a.actual_progress_percentage or 0) for a in activities]
    avg_progress = sum(progresses) / len(progresses) if progresses else 0
    completed_count = sum(1 for p in progresses if p >= 100)
    today = date.today()
    delayed_count = sum(
        1
        for a in activities
        if a.baseline_end_date
        and a.baseline_end_date < today
        and float(a.actual_progress_percentage or 0) < 100
    )
    return render_template(
        "projects/schedule.html",
        project=project,
        activities=activities,
        avg_progress=avg_progress,
        completed_count=completed_count,
        delayed_count=delayed_count,
        dependencies=dependencies,
        dependency_form=_schedule_dependency_form(project),
        cpm=cpm,
    )


@bp.route("/projects/<int:project_id>/schedule/dependencies/new", methods=["POST"])
@require_permission("projects.write")
def schedule_dependency_new(project_id: int):
    project = get_project_or_403(project_id)
    form = _schedule_dependency_form(project)
    if not form.validate_on_submit():
        flash("اطلاعات رابطه فعالیت‌ها معتبر نیست.", "warning")
        return redirect(url_for("projects.schedule", project_id=project.id))

    items = _project_schedule_items(project)
    item_ids = {item.id for item in items}
    predecessor_id = int(form.predecessor_item_id.data)
    successor_id = int(form.successor_item_id.data)
    if predecessor_id == successor_id:
        flash("یک فعالیت نمی‌تواند پیش‌نیاز خودش باشد.", "danger")
        return redirect(url_for("projects.schedule", project_id=project.id))
    if predecessor_id not in item_ids or successor_id not in item_ids:
        abort(404)

    dependency = ScheduleDependency(
        company_id=project.company_id,
        project_id=project.id,
        predecessor_item_id=predecessor_id,
        successor_item_id=successor_id,
        relationship_type=form.relationship_type.data,
        lag_days=int(form.lag_days.data or 0),
        created_by_id=current_user.id,
    )
    existing = (
        ScheduleDependency.query
        .filter_by(
            project_id=project.id,
            predecessor_item_id=predecessor_id,
            successor_item_id=successor_id,
        )
        .first()
    )
    if existing:
        flash("این رابطه قبلاً ثبت شده است.", "info")
        return redirect(url_for("projects.schedule", project_id=project.id))

    from pms_app.utils.cpm import calculate_cpm

    candidate_dependencies = (
        ScheduleDependency.query
        .filter_by(project_id=project.id, company_id=project.company_id)
        .all()
    )
    validation = calculate_cpm(
        items,
        [*candidate_dependencies, dependency],
        project_start=project.start_date,
    )
    if not validation["ok"]:
        flash("رابطه ثبت نشد: " + " ".join(validation["errors"][:2]), "danger")
        return redirect(url_for("projects.schedule", project_id=project.id))

    db.session.add(dependency)
    try:
        db.session.commit()
        flash("رابطه پیش‌نیازی با موفقیت ثبت شد و مسیر بحرانی محاسبه گردید.", "success")
    except IntegrityError:
        db.session.rollback()
        flash("این رابطه تکراری است یا با محدودیت‌های برنامه سازگار نیست.", "warning")
    except SQLAlchemyError:
        db.session.rollback()
        flash("خطای پایگاه داده هنگام ثبت رابطه فعالیت‌ها.", "danger")
    return redirect(url_for("projects.schedule", project_id=project.id))


@bp.route("/projects/<int:project_id>/schedule/dependencies/<int:dependency_id>/delete", methods=["POST"])
@require_permission("projects.write")
def schedule_dependency_delete(project_id: int, dependency_id: int):
    project = get_project_or_403(project_id)
    dependency = ScheduleDependency.query.filter_by(
        id=dependency_id,
        project_id=project.id,
        company_id=project.company_id,
    ).first_or_404()
    db.session.delete(dependency)
    try:
        db.session.commit()
        flash("رابطه پیش‌نیازی حذف شد.", "info")
    except SQLAlchemyError:
        db.session.rollback()
        flash("خطا در حذف رابطه پیش‌نیازی.", "danger")
    return redirect(url_for("projects.schedule", project_id=project.id))


@bp.route("/projects/<int:project_id>/actions")
@require_permission("projects.read")
def action_plan(project_id: int):
    project = get_project_or_403(project_id)
    status_filter = request.args.get("status", "").strip() or None
    q = ActionItem.query.filter_by(project_id=project.id, company_id=project.company_id)
    if status_filter:
        q = q.filter_by(status=status_filter)
    actions = q.order_by(
        ActionItem.due_date.asc().nullslast(),
        ActionItem.priority.desc(),
        ActionItem.created_at.desc(),
    ).all()
    return render_template(
        "projects/action_plan.html",
        project=project,
        actions=actions,
        status_filter=status_filter,
    )


@bp.route("/projects/<int:project_id>/actions/new", methods=["GET", "POST"])
@require_permission("projects.write")
def action_new(project_id: int):
    project = get_project_or_403(project_id)
    form = ActionItemForm()
    form.assignee_id.choices = _project_members_choices(project)
    form.contract_item_id.choices = _project_items_choices(project)
    if form.validate_on_submit():
        action = ActionItem(
            company_id=project.company_id,
            project_id=project.id,
            title=form.title.data.strip(),
            description=form.description.data or None,
            status=form.status.data,
            priority=form.priority.data,
            assignee_id=form.assignee_id.data or None,
            due_date=form.due_date.data,
            progress_percent=form.progress_percent.data or 0,
            contract_item_id=form.contract_item_id.data or None,
            created_by_id=current_user.id,
        )
        if action.assignee_id == 0:
            action.assignee_id = None
        if action.contract_item_id == 0:
            action.contract_item_id = None
        _sanitize_action_links(action, project)
        if action.status == "done":
            action.mark_done(current_user.id, "ایجاد اقدام در وضعیت انجام‌شده")
        db.session.add(action)
        db.session.flush()
        action.add_history(
            user_id=current_user.id,
            action="created",
            from_status=None,
            to_status=action.status,
            note="اقدام ایجاد شد",
        )
        try:
            db.session.commit()
            flash("اقدام با موفقیت ثبت شد.", "success")
            return redirect(url_for("projects.action_plan", project_id=project.id))
        except SQLAlchemyError:
            db.session.rollback()
            flash("خطا در ذخیره اقدام.", "danger")
    return render_template("projects/action_form.html", form=form, project=project, title="اقدام جدید")


@bp.route("/projects/<int:project_id>/actions/<int:action_id>/edit", methods=["GET", "POST"])
@require_permission("projects.write")
def action_edit(project_id: int, action_id: int):
    project = get_project_or_403(project_id)
    action = _get_project_action_or_404(project, action_id)
    form = ActionItemForm(obj=action)
    form.assignee_id.choices = _project_members_choices(project)
    form.contract_item_id.choices = _project_items_choices(project)
    if form.validate_on_submit():
        old_status = action.status
        old_assignee = action.assignee_id
        old_priority = action.priority
        action.title = form.title.data.strip()
        action.description = form.description.data or None
        action.status = form.status.data
        action.priority = form.priority.data
        action.assignee_id = form.assignee_id.data or None
        if action.assignee_id == 0:
            action.assignee_id = None
        action.due_date = form.due_date.data
        action.progress_percent = form.progress_percent.data or 0
        action.contract_item_id = form.contract_item_id.data or None
        if action.contract_item_id == 0:
            action.contract_item_id = None
        _sanitize_action_links(action, project)
        if action.status == "done" and not action.completed_at:
            action.mark_done(current_user.id, "تکمیل از فرم ویرایش")
        elif action.status != "done":
            action.completed_at = None
        if old_status != action.status and action.status != "done":
            action.add_history(
                user_id=current_user.id, action="status_change",
                from_status=old_status, to_status=action.status,
            )
        if old_assignee != action.assignee_id:
            action.add_history(
                user_id=current_user.id, action="assignee_change",
                note=f"مسئول جدید: {action.assignee_id or 'بدون مسئول'}",
            )
        if old_priority != action.priority:
            action.add_history(
                user_id=current_user.id, action="priority_change",
                note=f"اولویت جدید: {action.priority}",
            )
        try:
            db.session.commit()
            flash("اقدام بروزرسانی شد.", "success")
            return redirect(url_for("projects.action_plan", project_id=project.id))
        except SQLAlchemyError:
            db.session.rollback()
            flash("خطا در بروزرسانی.", "danger")
    return render_template(
        "projects/action_form.html", form=form, project=project, title="ویرایش اقدام", action=action
    )


@bp.route("/projects/<int:project_id>/actions/<int:action_id>/done", methods=["POST"])
@require_permission("projects.write")
def action_done(project_id: int, action_id: int):
    project = get_project_or_403(project_id)
    action = _get_project_action_or_404(project, action_id)
    old_status = action.status
    action.mark_done(current_user.id, "علامت‌گذاری دستی به‌عنوان انجام‌شده")
    if old_status == "done":
        db.session.rollback()
        flash("این اقدام قبلاً انجام‌شده است.", "info")
        return redirect(url_for("projects.action_plan", project_id=project.id))
    try:
        db.session.commit()
        flash("اقدام به‌عنوان انجام‌شده علامت خورد.", "success")
    except SQLAlchemyError:
        db.session.rollback()
        flash("خطا در بروزرسانی وضعیت.", "danger")
    return redirect(url_for("projects.action_plan", project_id=project.id))


@bp.route("/projects/<int:project_id>/actions/<int:action_id>/delete", methods=["POST"])
@require_permission("projects.write")
def action_delete(project_id: int, action_id: int):
    project = get_project_or_403(project_id)
    action = _get_project_action_or_404(project, action_id)
    if action.status == "cancelled":
        flash("این اقدام قبلاً لغو شده است.", "info")
        return redirect(url_for("projects.action_plan", project_id=project.id))
    old_status = action.status
    action.status = "cancelled"
    action.add_history(
        user_id=current_user.id,
        action="cancelled",
        from_status=old_status,
        to_status="cancelled",
        note="لغو از طریق عملیات حذف؛ سابقه برای ممیزی حفظ شد.",
    )
    try:
        db.session.commit()
        flash("اقدام لغو شد و سابقه ممیزی آن حفظ گردید.", "info")
    except SQLAlchemyError:
        db.session.rollback()
        flash("خطا در لغو اقدام.", "danger")
    return redirect(url_for("projects.action_plan", project_id=project.id))
