"""
Auth decorators for protecting API endpoints.
"""

from functools import wraps

import flask_login

from app.api.responses import error_response


def current_user_id() -> int | None:
    """ID of the logged-in user, or None."""
    user = flask_login.current_user
    return user.id if user.is_authenticated else None


def public_endpoint(f):
    """Exempt an /api endpoint from the global login requirement."""
    f.is_public = True
    return f


def login_required_api(f):
    """Like @login_required but returns 401 JSON instead of redirecting."""

    @wraps(f)
    def decorated(*args, **kwargs):
        if not flask_login.current_user.is_authenticated:
            return error_response("Authentication required", 401)
        return f(*args, **kwargs)

    return decorated


def admin_required(f):
    """Requires the current user to be authenticated AND is_admin=True."""

    @wraps(f)
    def decorated(*args, **kwargs):
        if not flask_login.current_user.is_authenticated:
            return error_response("Authentication required", 401)
        if not flask_login.current_user.is_admin:
            return error_response("Admin access required", 403)
        return f(*args, **kwargs)

    return decorated


def may_delete(owner_id):
    """Admins may delete any record, other users only the ones they created."""
    user = flask_login.current_user
    return user.is_admin or (owner_id is not None and owner_id == user.id)


def forbidden(message):
    return error_response(message, 403)
