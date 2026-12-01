"""
Authentication routes blueprint — DB-backed Flask-Login with session cookies.
"""

import json

import flask_login
from flask import Blueprint, Response, current_app, request
from pydantic import ValidationError
from werkzeug.security import check_password_hash, generate_password_hash

from app.api.responses import error_response, json_response
from app.auth.decorators import login_required_api, public_endpoint
from app.auth.oidc import oidc_enabled
from app.domain import repair_status
from app.extensions import db, login_manager
from app.models import Repair, Setting
from app.models import User as DBUser
from app.schemas import (
    AuthResponse,
    LoginRequest,
    PinAutoLockRequest,
    PinDashboardCategoryCount,
    PinDashboardRepairItem,
    PinDashboardSummaryResponse,
    PinGeneratedResponse,
    PinGenerateRequest,
    PinSessionActionResponse,
    PinSessionStatusResponse,
    PinStatusResponse,
    PinUnlockRequest,
    ProfileUpdate,
    RegistrationRequest,
    RegistrationResponse,
)
from app.schemas import UserResponse as UserResponseSchema
from app.services import runtime_settings
from app.services.login_rate_limit import client_ip, login_limiter, registration_limiter
from app.services.pin_service import PinError, generate_pin, require_pin_mode
from app.services.pin_unlock_service import (
    PinSessionRevoked,
    arm_pin_unlock_session,
    current_pin_session,
    end_browser_session,
    expire_pin_session_if_idle,
    idle_timeout,
    lock_pin_session,
    pin_unlock_available,
    record_pin_activity,
    revoke_pin_unlock_session,
    set_auto_lock,
    unlock_pin_session,
)
from app.services.stats_service import weekly_status_timeline
from app.validation import parse_request, validate_request

auth_bp = Blueprint("auth", __name__)


@login_manager.user_loader
def user_loader(user_id: str):
    """Load a user from the DB by the primary key stored in the session cookie."""
    try:
        user = db.session.get(DBUser, int(user_id))
    except Exception:
        return None
    # Deactivating an account or revoking its approval ends existing sessions.
    if user is None or not user.is_active or not user.is_approved:
        return None
    return user


@auth_bp.route("/auth/register", methods=["POST"])
@public_endpoint
@validate_request(RegistrationRequest)
def api_register(body: RegistrationRequest):
    """
    Register a local account that must be approved by an administrator.
    ---
    tags:
      - Auth
    operationId: register
    parameters:
      - in: body
        name: body
        required: true
        schema:
          $ref: '#/definitions/RegistrationRequest'
    responses:
      201:
        description: Registration received and awaiting approval
        schema:
          $ref: '#/definitions/RegistrationResponse'
      400:
        description: Invalid registration data
      403:
        description: Local registration is disabled while OIDC is enabled
      409:
        description: Username is already in use (an existing e-mail is not revealed)
      429:
        description: Too many registration attempts
    """
    if oidc_enabled():
        return error_response("Registrierung ist bei aktiviertem SSO nicht verfügbar", 403)

    # Every attempt counts, so the endpoint can neither be flooded with pending
    # accounts nor used to probe many usernames.
    limiter, ip = registration_limiter(), client_ip()
    retry_after = limiter.retry_after(ip, body.email)
    if retry_after:
        current_app.logger.warning("Registration blocked from %s (too many attempts)", ip)
        return _too_many_requests(
            "Zu viele Registrierungsversuche, bitte später erneut", retry_after
        )
    limiter.record_failure(ip, body.email)

    # Hash first so the response time does not reveal whether the e-mail exists.
    password_hash = generate_password_hash(body.password)
    username_conflict = DBUser.query.filter(
        db.func.lower(DBUser.username) == body.username.lower()
    ).first()
    if username_conflict:
        return error_response("Benutzername ist bereits vergeben", 409)

    email_conflict = DBUser.query.filter(db.func.lower(DBUser.email) == body.email.lower()).first()
    if email_conflict:
        # Same answer as a new registration, so the form does not reveal which
        # e-mail addresses have an account. Nothing is created.
        current_app.logger.info(
            "Registration for an e-mail address that already has an account ignored"
        )
    else:
        user = DBUser(
            username=body.username,
            vorname=body.vorname,
            nachname=body.nachname,
            email=body.email,
            password_hash=password_hash,
            is_admin=False,
            is_active=True,
            is_approved=False,
        )
        db.session.add(user)
        db.session.commit()
        current_app.logger.info("Local account '%s' registered and awaits approval", user.username)
    return json_response(
        RegistrationResponse(
            reply="done",
            message="Registrierung erfolgreich. Das Konto wartet auf die Freigabe durch einen Administrator.",
            pending_approval=True,
        ),
        201,
    )


def _too_many_requests(message: str, retry_after: int) -> Response:
    return Response(
        json.dumps({"reply": "error", "error": message}),
        status=429,
        mimetype="application/json",
        headers={"Retry-After": str(retry_after)},
    )


@auth_bp.route("/auth/login", methods=["POST"])
@public_endpoint
def api_login():
    """
    Authenticate with username and password.
    ---
    tags:
      - Auth
    operationId: login
    parameters:
      - in: body
        name: body
        required: true
        schema:
          $ref: '#/definitions/LoginRequest'
    responses:
      200:
        description: Login successful, session cookie set
        schema:
          $ref: '#/definitions/AuthResponse'
      401:
        description: Invalid credentials
      403:
        description: Account disabled
      429:
        description: Too many failed logins
    """
    body, err = parse_request(LoginRequest)
    if err:
        return err
    assert body is not None

    # Checked before the password, so a blocked attempt reveals nothing.
    limiter, ip = login_limiter(), client_ip()
    retry_after = limiter.retry_after(ip, body.username)
    if retry_after:
        current_app.logger.warning(
            "Password login blocked for '%s' from %s (too many failures)", body.username, ip
        )
        return _too_many_requests("Too many failed logins, try again later", retry_after)

    user = DBUser.query.filter_by(username=body.username).first()
    if not user or not check_password_hash(user.password_hash, body.password):
        limiter.record_failure(ip, body.username)
        return error_response("Invalid credentials", 401)
    limiter.reset_user(body.username)

    if not user.is_active:
        return error_response("Account is disabled", 403)
    if not user.is_approved:
        return error_response("Konto wartet noch auf die Freigabe durch einen Administrator", 403)

    # With SSO enabled, password login is only the break-glass path for local admins.
    if oidc_enabled() and (user.oidc_sub or not user.is_admin):
        return error_response("Bitte mit SSO anmelden", 403)

    flask_login.login_user(user, remember=False)
    try:
        arm_pin_unlock_session(user.id)
    except Exception:
        db.session.rollback()
        flask_login.logout_user()
        current_app.logger.exception("Could not establish PIN session after login")
        return error_response("Login temporarily unavailable", 503)
    current_app.logger.info(f"User '{user.username}' logged in")
    return json_response(
        {
            "reply": "done",
            "data": UserResponseSchema.model_validate(user).model_dump(mode="json"),
        },
    )


@auth_bp.route("/auth/me", methods=["GET"])
@login_required_api
def api_me():
    """
    Return the currently authenticated user's profile.
    ---
    tags:
      - Auth
    operationId: me
    responses:
      200:
        description: Current user profile
        schema:
          $ref: '#/definitions/AuthResponse'
      401:
        description: Not authenticated
    """
    user = flask_login.current_user
    return json_response(
        {
            "reply": "done",
            "data": UserResponseSchema.model_validate(user).model_dump(mode="json"),
        },
    )


@auth_bp.route("/auth/me", methods=["PUT"])
@login_required_api
@validate_request(ProfileUpdate)
def api_update_me(body: ProfileUpdate):
    """
    Update the authenticated user's editable profile fields.
    ---
    tags:
      - Auth
    operationId: updateMe
    parameters:
      - in: body
        name: body
        required: true
        schema:
          $ref: '#/definitions/ProfileUpdate'
    responses:
      200:
        description: Updated current user profile
        schema:
          $ref: '#/definitions/AuthResponse'
      400:
        description: Invalid profile data
      401:
        description: Not authenticated
      403:
        description: Field is managed by OIDC
      409:
        description: Username or email is already in use
    """
    user = flask_login.current_user._get_current_object()
    sso_enabled = oidc_enabled()

    if body.username is not None and body.username != user.username and sso_enabled:
        return error_response(
            "Der Benutzername kann bei aktiviertem SSO nicht geändert werden", 403
        )
    if user.is_oidc and any(
        value is not None and value != getattr(user, field)
        for field, value in (
            ("username", body.username),
            ("vorname", body.vorname),
            ("nachname", body.nachname),
            ("email", body.email),
        )
    ):
        return error_response("Profildaten werden vom Identitätsanbieter verwaltet", 403)

    if body.username is not None:
        conflict = DBUser.query.filter(
            db.func.lower(DBUser.username) == body.username.lower(),
            DBUser.id != user.id,
        ).first()
        if conflict:
            return error_response("Benutzername ist bereits vergeben", 409)
    if body.email is not None:
        conflict = DBUser.query.filter(
            db.func.lower(DBUser.email) == body.email.lower(),
            DBUser.id != user.id,
        ).first()
        if conflict:
            return error_response("E-Mail-Adresse ist bereits vergeben", 409)

    for field in ("username", "vorname", "nachname", "email"):
        value = getattr(body, field)
        if value is not None:
            setattr(user, field, value)
    db.session.commit()
    return json_response(
        AuthResponse(
            reply="done",
            data=UserResponseSchema.model_validate(user),
        )
    )


@auth_bp.route("/auth/logout", methods=["POST"])
@login_required_api
def api_logout():
    """
    Invalidate the current session cookie.
    ---
    tags:
      - Auth
    operationId: logout
    responses:
      200:
        description: Logged out successfully
        schema:
          $ref: '#/definitions/APIResponse'
      401:
        description: Not authenticated
    """
    username = (
        flask_login.current_user.username if flask_login.current_user.is_authenticated else None
    )
    revoke_pin_unlock_session()
    flask_login.logout_user()
    if username:
        current_app.logger.info("User '%s' logged out", username)
    return json_response({"reply": "done"})


@auth_bp.route("/auth/pin-session", methods=["GET"])
@public_endpoint
def api_pin_session_status():
    """
    Return whether the current browser session is logged in and unlocked.

    Public, so the SPA can check its session without a 401: without a primary
    login the answer is simply ``eligible: false``.
    ---
    tags:
      - Auth
    operationId: pinSessionStatus
    responses:
      200:
        description: PIN session state (eligible=false without a primary login)
        schema:
          $ref: '#/definitions/PinSessionStatusResponse'
    """
    grant = _get_pin_session()
    if isinstance(grant, Response):
        return _pin_response(
            PinSessionStatusResponse(
                eligible=False,
                locked=False,
                pin_unlock_available=pin_unlock_available(),
                auto_lock_enabled=False,
                idle_timeout_seconds=int(idle_timeout().total_seconds()),
            )
        )
    available = pin_unlock_available()
    locked = available and expire_pin_session_if_idle(grant)
    result = PinSessionStatusResponse(
        eligible=True,
        locked=locked,
        pin_unlock_available=available,
        auto_lock_enabled=grant.auto_lock_enabled,
        idle_timeout_seconds=int(idle_timeout().total_seconds()),
        user=(
            None
            if locked
            else UserResponseSchema.model_validate(flask_login.current_user._get_current_object())
        ),
    )
    return _pin_response(result)


@auth_bp.route("/auth/pin-session/lock", methods=["POST"])
def api_pin_lock():
    """
    Lock the current authenticated browser session.
    ---
    tags:
      - Auth
    operationId: lockPinSession
    responses:
      200:
        description: Session locked
        schema:
          $ref: '#/definitions/PinSessionActionResponse'
      401:
        description: Primary login required
    """
    if not pin_unlock_available():
        return _pin_error(_WORKSHOP_ONLY, 403)
    grant = _get_pin_session()
    if isinstance(grant, Response):
        return grant
    lock_pin_session()
    return _pin_response(PinSessionActionResponse(locked=True))


@auth_bp.route("/auth/pin-session/auto-lock", methods=["PUT"])
def api_pin_auto_lock():
    """
    Switch the idle auto-lock for this browser session (e.g. off on a personal device).
    ---
    tags:
      - Auth
    operationId: setPinAutoLock
    parameters:
      - in: body
        name: body
        required: true
        schema:
          $ref: '#/definitions/PinAutoLockRequest'
    responses:
      200:
        description: New auto-lock state
        schema:
          $ref: '#/definitions/PinSessionActionResponse'
      400:
        description: Invalid request
      401:
        description: Primary login required
      403:
        description: Only in the workshop network (elsewhere there is no auto-lock)
      423:
        description: Session is locked
    """
    if not pin_unlock_available():
        return _pin_error(_WORKSHOP_ONLY, 403)
    grant = _get_pin_session()
    if isinstance(grant, Response):
        return grant
    # Switching it off must not be a way around an expired session
    if expire_pin_session_if_idle(grant):
        return _pin_error("Session locked", 423)
    try:
        body = PinAutoLockRequest.model_validate(request.get_json(silent=True) or {})
    except ValidationError:
        return _pin_error("A JSON object with 'enabled' is required", 400)
    set_auto_lock(body.enabled)
    return _pin_response(PinSessionActionResponse(locked=False))


@auth_bp.route("/auth/pin-session/activity", methods=["POST"])
def api_pin_activity():
    """
    Record real user activity for the session idle timeout.
    ---
    tags:
      - Auth
    operationId: recordPinSessionActivity
    responses:
      200:
        description: Session remains unlocked
        schema:
          $ref: '#/definitions/PinSessionActionResponse'
      401:
        description: Primary login required
      423:
        description: Session has expired and is locked
    """
    grant = _get_pin_session()
    if isinstance(grant, Response):
        return grant
    if not pin_unlock_available():
        # Personal devices outside the workshop are not idle-locked
        return _pin_response(PinSessionActionResponse(locked=False))
    if not record_pin_activity():
        return _pin_error("Session locked", 423)
    return _pin_response(PinSessionActionResponse(locked=False))


@auth_bp.route("/auth/pin-session/unlock", methods=["POST"])
def api_pin_unlock():
    """
    Switch to the active helper who owns the submitted PIN.
    ---
    tags:
      - Auth
    operationId: unlockPinSession
    parameters:
      - in: body
        name: body
        required: true
        schema:
          $ref: '#/definitions/PinUnlockRequest'
    responses:
      200:
        description: Session unlocked as the PIN owner
        schema:
          $ref: '#/definitions/AuthResponse'
      400:
        description: Invalid request
      401:
        description: Incorrect PIN or primary login required
      429:
        description: PIN attempts temporarily limited
      423:
        description: Session is not locked
    """
    if not pin_unlock_available():
        return _pin_error(_WORKSHOP_ONLY, 403)
    grant = _get_pin_session()
    if isinstance(grant, Response):
        return grant
    if not grant.is_locked:
        return _pin_error("Session must be locked before PIN unlock", 423)
    if not request.is_json or not isinstance(request.get_json(silent=True), dict):
        return _pin_error("A JSON object is required", 400)
    body, error = parse_request(PinUnlockRequest)
    if error:
        return _pin_error("PIN is incorrect", 401)
    assert body is not None
    try:
        user = unlock_pin_session(body.pin_code)
    except PinSessionRevoked as error:
        db.session.rollback()
        flask_login.logout_user()
        return _pin_error(str(error), error.status)
    except PinError as error:
        db.session.rollback()
        return _pin_error(str(error), error.status)
    flask_login.login_user(user, remember=False, fresh=True)
    return _pin_response(AuthResponse(reply="done", data=UserResponseSchema.model_validate(user)))


@auth_bp.route("/auth/pin-session/dashboard", methods=["GET"])
def api_pin_dashboard_summary():
    """
    Return aggregate dashboard metrics allowed on the PIN lock screen and unified dashboard.
    ---
    tags:
      - Auth
    operationId: pinDashboardSummary
    responses:
      200:
        description: Non-identifying dashboard metrics and next repair ID
        schema:
          $ref: '#/definitions/PinDashboardSummaryResponse'
      401:
        description: Primary login required
    """
    grant = _get_pin_session()
    if isinstance(grant, Response):
        return grant

    from sqlalchemy import func

    counts = dict(
        db.session.query(Repair.status, func.count(Repair.id)).group_by(Repair.status).all()
    )
    total = sum(counts.values())
    repaired = counts.get(repair_status.REPAIRED, 0)
    not_repaired = counts.get(repair_status.NOT_REPAIRED, 0)
    denominator = repaired + not_repaired

    next_open_row = (
        db.session.query(Repair.id, Setting.name)
        .outerjoin(Setting, Repair.repair_type_id == Setting.id)
        .filter(Repair.status == repair_status.OPEN)
        .order_by(Repair.id.asc())
        .first()
    )
    next_repair_id = next_open_row[0] if next_open_row else None
    next_repair_category = next_open_row[1] if next_open_row else None

    in_progress_rows = (
        db.session.query(Repair.id, Setting.name)
        .outerjoin(Setting, Repair.repair_type_id == Setting.id)
        .filter(Repair.status == repair_status.IN_PROGRESS)
        .order_by(Repair.id.asc())
        .all()
    )
    in_progress_items = [
        PinDashboardRepairItem(id=repair_id, category=category_name)
        for repair_id, category_name in in_progress_rows
    ]

    repair_handover_enabled = runtime_settings.load(
        runtime_settings.GENERAL
    ).repair_handover_enabled
    ready_for_pickup_rows = []
    if repair_handover_enabled:
        ready_for_pickup_rows = (
            db.session.query(Repair.id, Setting.name)
            .outerjoin(Setting, Repair.repair_type_id == Setting.id)
            .filter(
                Repair.status.in_(repair_status.CLOSED_STATUSES),
                Repair.handed_over_at.is_(None),
            )
            .order_by(Repair.closed_at.asc(), Repair.id.asc())
            .all()
        )
    ready_for_pickup_items = [
        PinDashboardRepairItem(id=repair_id, category=category_name)
        for repair_id, category_name in ready_for_pickup_rows
    ]

    top_category_rows = (
        db.session.query(Setting.name, func.count(Repair.id))
        .join(Repair, Repair.repair_type_id == Setting.id)
        .group_by(Setting.id, Setting.name)
        .order_by(func.count(Repair.id).desc(), Setting.name.asc())
        .limit(3)
        .all()
    )
    top_categories = [
        PinDashboardCategoryCount(name=category_name, count=category_count)
        for category_name, category_count in top_category_rows
    ]

    result = PinDashboardSummaryResponse(
        total_repairs=total,
        open_repairs=counts.get(repair_status.OPEN, 0),
        next_repair_id=next_repair_id,
        next_repair_category=next_repair_category,
        in_progress_repairs=counts.get(repair_status.IN_PROGRESS, 0),
        in_progress_items=in_progress_items,
        repair_handover_enabled=repair_handover_enabled,
        ready_for_pickup_count=len(ready_for_pickup_items),
        ready_for_pickup_items=ready_for_pickup_items,
        repaired_repairs=repaired,
        not_repaired_repairs=not_repaired,
        success_rate=round(repaired / denominator * 100) if denominator else None,
        top_categories=top_categories,
        timeline=weekly_status_timeline(),
    )
    return _pin_response(result)


def _get_pin_session():
    if not flask_login.current_user.is_authenticated:
        return _pin_error("Primary login required", 401)
    grant = current_pin_session()
    if not grant or grant.active_user_id != flask_login.current_user.id:
        return _pin_error("Primary login required", 401)
    if grant.is_locked and not pin_unlock_available():
        # Locked in the workshop, opened from outside: no PIN pad here, so the
        # browser has to log in again via SSO.
        end_browser_session()
        return _pin_error("Primary login required", 401)
    return grant


_WORKSHOP_ONLY = "PIN unlock is only available in the workshop network"


@auth_bp.route("/auth/me/pin", methods=["GET"])
@login_required_api
def api_pin_status():
    """
    Return the current user's PIN status, never the PIN itself.
    ---
    tags:
      - Auth
    operationId: pinStatus
    responses:
      200:
        description: PIN mode and availability
        schema:
          $ref: '#/definitions/PinStatusResponse'
      401:
        description: Not authenticated
      403:
        description: Account disabled
      503:
        description: PIN storage busy
    """
    if not flask_login.current_user.is_active:
        return _pin_error("Account is disabled", 403)
    try:
        mode = require_pin_mode()
        db.session.refresh(flask_login.current_user._get_current_object())
        result = PinStatusResponse(
            mode=mode,
            has_pin=flask_login.current_user.pin_code_hash is not None,
            can_generate=mode == "local",
        )
        db.session.rollback()
        return _pin_response(result)
    except PinError as error:
        db.session.rollback()
        return _pin_error(str(error), error.status)


@auth_bp.route("/auth/me/pin", methods=["POST"])
@login_required_api
def api_generate_pin():
    """
    Generate or explicitly replace the current user's local PIN, revealing it once.
    ---
    tags:
      - Auth
    operationId: generatePin
    parameters:
      - in: body
        name: body
        required: true
        schema:
          $ref: '#/definitions/PinGenerateRequest'
    responses:
      200:
        description: New PIN, shown only in this response
        schema:
          $ref: '#/definitions/PinGeneratedResponse'
      400:
        description: Invalid request
      401:
        description: Not authenticated
      403:
        description: Provider-managed PIN, disabled account or cross-site request
      409:
        description: PIN exists and replacement was not confirmed
      503:
        description: PIN allocation unavailable
    """
    if not request.is_json:
        return _pin_error("A JSON request body is required", 400)
    if not isinstance(request.get_json(silent=True), dict):
        return _pin_error("A JSON object is required", 400)
    body, error = parse_request(PinGenerateRequest)
    if error:
        return error
    assert body is not None
    try:
        code = generate_pin(flask_login.current_user.id, replace=body.replace)
        return _pin_response(PinGeneratedResponse(pin_code=code))
    except PinError as error:
        db.session.rollback()
        return _pin_error(str(error), error.status)


def _pin_response(result):
    return Response(
        result.model_dump_json(),
        mimetype="application/json",
        headers={"Cache-Control": "no-store"},
    )


def _pin_error(message, status):
    return Response(
        json.dumps({"reply": "error", "error": message}),
        status=status,
        mimetype="application/json",
        headers={"Cache-Control": "no-store"},
    )
