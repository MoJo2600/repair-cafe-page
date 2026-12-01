"""
Users API endpoints (Reparateur accounts).
"""

import flask_login
from flask import Blueprint, current_app
from sqlalchemy.exc import IntegrityError
from werkzeug.security import generate_password_hash

from app.api.responses import error_response, json_response
from app.auth.decorators import admin_required
from app.auth.oidc import oidc_enabled
from app.extensions import db
from app.models import User
from app.schemas import UserCreate, UserResponse, UserUpdate
from app.validation import parse_request

users_bp = Blueprint("users", __name__)


@users_bp.route("/users", methods=["GET"])
def api_list_users():
    """List all users.
    ---
    operationId: listUsers
    tags:
      - Users
    responses:
      200:
        description: Success
        schema:
          $ref: '#/definitions/UserListResponse'
      500:
        description: Internal server error
    """
    query = User.query
    if not flask_login.current_user.is_admin:
        query = query.filter(User.is_active.is_(True), User.is_approved.is_(True))
    users = query.order_by(User.vorname, User.nachname).all()
    data = [UserResponse.model_validate(u).model_dump(mode="json") for u in users]
    return json_response({"reply": "done", "data": data, "count": len(data)})


@users_bp.route("/users/<int:user_id>", methods=["GET"])
def api_get_user(user_id):
    """Get a single user by ID.
    ---
    operationId: getUser
    tags:
      - Users
    parameters:
      - name: user_id
        in: path
        required: true
        type: integer
        description: User ID
    responses:
      200:
        description: Success
        schema:
          $ref: '#/definitions/UserSingleResponse'
      404:
        description: User not found
    """
    user = db.session.get(User, user_id)
    if not user:
        return error_response("User not found", 404)
    if not flask_login.current_user.is_admin and (not user.is_active or not user.is_approved):
        return error_response("User not found", 404)
    return json_response(
        {
            "reply": "done",
            "data": UserResponse.model_validate(user).model_dump(mode="json"),
        },
    )


@users_bp.route("/users", methods=["POST"])
@admin_required
def api_create_user():
    """Create a new user.
    ---
    operationId: createUser
    tags:
      - Users
    parameters:
      - name: body
        in: body
        required: true
        schema:
          $ref: '#/definitions/UserCreate'
    responses:
      201:
        description: Success
        schema:
          $ref: '#/definitions/UserSingleResponse'
      403:
        description: Admin only
      409:
        description: Username or email already in use
    """
    body, err = parse_request(UserCreate)
    if err:
        return err

    if User.query.filter(db.func.lower(User.email) == body.email.lower()).first():
        return error_response("Email already in use", 409)
    if User.query.filter(db.func.lower(User.username) == body.username.lower()).first():
        return error_response("Username already in use", 409)

    from datetime import datetime

    user = User(
        username=body.username,
        vorname=body.vorname,
        nachname=body.nachname,
        email=body.email,
        password_hash=generate_password_hash(body.password),
        is_admin=body.is_admin,
        is_active=body.is_active,
        is_approved=body.is_approved,
        created_at=datetime.utcnow(),
    )
    db.session.add(user)
    db.session.commit()
    return json_response(
        {
            "reply": "done",
            "data": UserResponse.model_validate(user).model_dump(mode="json"),
        },
        201,
    )


@users_bp.route("/users/<int:user_id>", methods=["PUT"])
@admin_required
def api_update_user(user_id):
    """Update an existing user.
    ---
    operationId: updateUser
    tags:
      - Users
    parameters:
      - name: user_id
        in: path
        required: true
        type: integer
        description: User ID
      - name: body
        in: body
        required: true
        schema:
          $ref: '#/definitions/UserUpdate'
    responses:
      200:
        description: Success
        schema:
          $ref: '#/definitions/UserSingleResponse'
      403:
        description: Admin only
      404:
        description: User not found
      409:
        description: Username or email already in use
    """
    user = db.session.get(User, user_id)
    if not user:
        return error_response("User not found", 404)

    body, err = parse_request(UserUpdate)
    if err:
        return err

    if body.username is not None and body.username != user.username and oidc_enabled():
        return error_response(
            "Der Benutzername kann bei aktiviertem SSO nicht geändert werden", 403
        )
    if user.is_oidc and any(
        value is not None and value != getattr(user, field)
        for field, value in (
            ("vorname", body.vorname),
            ("nachname", body.nachname),
            ("email", body.email),
        )
    ):
        return error_response("Profildaten werden vom Identitätsanbieter verwaltet", 403)

    if body.username is not None:
        if User.query.filter(
            db.func.lower(User.username) == body.username.lower(), User.id != user_id
        ).first():
            return error_response("Username already in use", 409)
    if body.email is not None:
        conflict = User.query.filter(
            db.func.lower(User.email) == body.email.lower(), User.id != user_id
        ).first()
        if conflict:
            return error_response("Email already in use", 409)

    if body.username is not None:
        user.username = body.username
    if body.vorname is not None:
        user.vorname = body.vorname
    if body.nachname is not None:
        user.nachname = body.nachname
    if body.email is not None:
        user.email = body.email
    if body.password is not None:
        user.password_hash = generate_password_hash(body.password)
    if body.is_admin is not None:
        user.is_admin = body.is_admin
    if body.is_active is not None:
        user.is_active = body.is_active
    if body.is_approved is not None:
        user.is_approved = body.is_approved

    db.session.commit()
    return json_response(
        {
            "reply": "done",
            "data": UserResponse.model_validate(user).model_dump(mode="json"),
        },
    )


@users_bp.route("/users/<int:user_id>", methods=["DELETE"])
@admin_required
def api_delete_user(user_id):
    """Soft-delete a user by setting is_active=False.
    ---
    operationId: deactivateUser
    tags:
      - Users
    parameters:
      - name: user_id
        in: path
        required: true
        type: integer
        description: User ID
    responses:
      200:
        description: Success
        schema:
          $ref: '#/definitions/APIResponse'
      403:
        description: Admin only
      404:
        description: User not found
    """
    user = db.session.get(User, user_id)
    if not user:
        return error_response("User not found", 404)
    user.is_active = False
    db.session.commit()
    return json_response({"reply": "done"})


@users_bp.route("/users/<int:user_id>/registration", methods=["DELETE"])
@admin_required
def api_reject_registration(user_id):
    """Reject a pending self-registration and delete the account permanently.
    ---
    operationId: rejectRegistration
    tags:
      - Users
    parameters:
      - name: user_id
        in: path
        required: true
        type: integer
        description: User ID
    responses:
      200:
        description: Registration rejected, account deleted
        schema:
          $ref: '#/definitions/APIResponse'
      403:
        description: Admin only
      404:
        description: User not found
      409:
        description: Account is approved, linked to SSO or already referenced
    """
    user = db.session.get(User, user_id)
    if not user:
        return error_response("User not found", 404)
    if user.is_approved or user.is_oidc:
        return error_response("Nur ausstehende Registrierungen können abgelehnt werden", 409)
    db.session.delete(user)
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return error_response(
            "Das Konto wird bereits verwendet und kann nur deaktiviert werden", 409
        )
    current_app.logger.info("Registration of '%s' rejected and deleted", user.username)
    return json_response({"reply": "done"})
