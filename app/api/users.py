"""
Users API endpoints (Reparateur accounts).
"""

from flask import Blueprint, send_file
from werkzeug.security import generate_password_hash

from app.api.responses import error_response, json_response
from app.auth.decorators import admin_required
from app.extensions import db
from app.models import User
from app.schemas import UserCreate, UserResponse, UserUpdate
from app.services.avatar_service import AvatarError, avatar_file_path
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
    users = User.query.order_by(User.vorname, User.nachname).all()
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
    return json_response(
        {
            "reply": "done",
            "data": UserResponse.model_validate(user).model_dump(mode="json"),
        },
    )


@users_bp.route("/users/<int:user_id>/avatar", methods=["GET"])
def api_get_user_avatar(user_id):
    """
    Serve a user's uploaded avatar image.
    ---
    operationId: getUserAvatar
    tags:
      - Users
    produces:
      - image/png
    parameters:
      - name: user_id
        in: path
        required: true
        type: integer
        description: User ID
    responses:
      200:
        description: User avatar image
        schema:
          type: file
      404:
        description: User or avatar not found
    """
    user = db.session.get(User, user_id)
    if not user or not user.avatar_filename:
        return error_response("Avatar not found", 404)

    try:
        path = avatar_file_path(user.avatar_filename)
    except AvatarError:
        return error_response("Avatar not found", 404)
    if not path.is_file():
        return error_response("Avatar not found", 404)
    return send_file(path, mimetype="image/png", download_name=f"user-{user.id}.png")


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

    if User.query.filter_by(email=body.email).first():
        return error_response("Email already in use", 409)

    from datetime import datetime

    user = User(
        username=body.username,
        vorname=body.vorname,
        nachname=body.nachname,
        email=body.email,
        password_hash=generate_password_hash(body.password),
        is_admin=body.is_admin,
        is_active=body.is_active,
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

    if body.username is not None:
        if User.query.filter(User.username == body.username, User.id != user_id).first():
            return error_response("Username already in use", 409)
        user.username = body.username
    if body.vorname is not None:
        user.vorname = body.vorname
    if body.nachname is not None:
        user.nachname = body.nachname
    if body.email is not None:
        conflict = User.query.filter(User.email == body.email, User.id != user_id).first()
        if conflict:
            return error_response("Email already in use", 409)
        user.email = body.email
    if body.password is not None:
        user.password_hash = generate_password_hash(body.password)
    if body.is_admin is not None:
        user.is_admin = body.is_admin
    if body.is_active is not None:
        user.is_active = body.is_active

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
