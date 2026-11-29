"""
Flask application factory.
"""

import logging
import os
import secrets
import sys
from pathlib import Path

from flask import Flask
from werkzeug.middleware.proxy_fix import ProxyFix

from app.config import get_config
from app.extensions import (
    db,
    init_cors,
    init_swagger,
    login_manager,
    migrate,
)
from app.services.login_rate_limit import LoginRateLimiter
from app.api.responses import error_response

MIN_SECRET_KEY_LENGTH = 32
UNSAFE_METHODS = {"POST", "PUT", "PATCH", "DELETE"}


def create_app(config_name=None):
    """
    Application factory for creating Flask app instance.

    Args:
        config_name: Optional config name ('dev' or 'prod').
                    If None, will use FLASK_ENV environment variable.

    Returns:
        Configured Flask application instance
    """
    app = Flask(__name__)

    # Load configuration
    if config_name:
        os.environ["FLASK_ENV"] = config_name

    config = get_config()
    app.config.from_object(config)
    app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1)  # type: ignore[method-assign]

    # Ensure persistent DATA_DIR exists
    data_dir = Path(app.config["DATA_DIR"])
    data_dir.mkdir(parents=True, exist_ok=True)

    # Ensure SECRET_KEY is always set; in development a random key is acceptable.
    if not app.config.get("SECRET_KEY"):
        if config.DEBUG:
            app.config["SECRET_KEY"] = secrets.token_hex(32)
        else:
            raise RuntimeError(
                "SECRET_KEY environment variable must be set in production. "
                "Set FLASK_SECRET_KEY in your .env file."
            )
    # Production must not run with the .env.example placeholder or a short key:
    # it signs sessions and keys the PIN hashes.
    elif not config.DEBUG and (
        app.config["SECRET_KEY"].startswith("change_me")
        or len(app.config["SECRET_KEY"]) < MIN_SECRET_KEY_LENGTH
    ):
        raise RuntimeError(
            f"FLASK_SECRET_KEY must be a random value of at least "
            f"{MIN_SECRET_KEY_LENGTH} characters in production. "
            "Generate one with: openssl rand -hex 32"
        )

    # Configure logging
    log_level = logging.DEBUG if config.DEBUG else logging.INFO
    log_format = "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
    root_logger = logging.getLogger()
    if not root_logger.handlers:
        handler = logging.StreamHandler(sys.stdout)
        handler.setFormatter(logging.Formatter(log_format))
        root_logger.addHandler(handler)
    root_logger.setLevel(log_level)
    app.logger.setLevel(log_level)

    # Load version
    version = load_version(app)
    app.config["VERSION"] = version

    # Print email status
    if app.config["EMAIL_ENABLED"]:
        print("Mail enabled")
    else:
        print("Mail disabled")

    # Initialize extensions
    db.init_app(app)
    migrate.init_app(app, db)
    login_manager.init_app(app)
    login_manager.session_protection = "strong"
    app.config["SESSION_COOKIE_HTTPONLY"] = True
    app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
    # Largest accepted request body; matches client_max_body_size in
    # nginx.frontend.conf so uploads fail the same way with or without nginx.
    app.config["MAX_CONTENT_LENGTH"] = 25 * 1024 * 1024
    # Allow the operator to override via env var so plain-HTTP deployments
    # (e.g. Raspberry Pi on a local network behind nginx without TLS) still work.
    _secure_env = os.environ.get("SESSION_COOKIE_SECURE", "").lower()
    if _secure_env in ("true", "1", "yes"):
        app.config["SESSION_COOKIE_SECURE"] = True
    elif _secure_env in ("false", "0", "no"):
        app.config["SESSION_COOKIE_SECURE"] = False
    else:
        app.config["SESSION_COOKIE_SECURE"] = not config.DEBUG
    app.config["REMEMBER_COOKIE_HTTPONLY"] = True
    init_cors(app)

    # Initialize Label service and attach to app
    from app.services.label_service import LabelService

    app.label_service = LabelService(  # type: ignore
        printer_name=app.config.get("LABEL_PRINTER_NAME", "SLP650"),
    )

    # Initialize Swagger
    swagger = init_swagger(app)
    app.swagger = swagger  # type: ignore

    # Configure login manager
    login_manager.unauthorized_handler(unauthorized_callback)

    # OIDC client
    from app.auth.oidc import init_oidc

    init_oidc(app)

    # Register blueprints
    register_blueprints(app)
    register_auth_guard(app)
    app.extensions["login_rate_limiter"] = LoginRateLimiter()

    # Register error handlers
    register_error_handlers(app)

    # Optionally create tables on startup (disabled by default)
    if os.environ.get("CREATE_TABLES_ON_STARTUP") == "1":
        with app.app_context():
            db.create_all()

    # Ensure at least one admin user exists on every startup.
    # Safe to run repeatedly — is a no-op when an admin already exists.
    with app.app_context():
        ensure_admin_user(app)
        from app.services.document_service import ensure_system_document_templates

        ensure_system_document_templates()
        from app.services.pin_service import reconcile_pin_mode

        reconcile_pin_mode()

    return app


def load_version(app):
    """Load version from VERSION file."""
    version = "unknown"
    try:
        version_path = os.path.join(
            os.path.dirname(os.path.dirname(__file__)), "VERSION"
        )
        with open(version_path) as ver:
            version = ver.readline().strip()
    except Exception as e:
        print(f"Error loading version: {e}")

    return version


def unauthorized_callback():
    """Return 401 JSON for API requests; redirect to the SPA login page for browser requests."""

    from flask import redirect, request

    if request.path.startswith("/api/"):
        return error_response("Authentication required", 401)
    return redirect("/login")


def register_blueprints(app):
    """Register Flask blueprints."""
    # Import blueprints here to avoid circular imports
    from app.api.attachments import attachments_bp
    from app.api.config import config_bp
    from app.api.customers import customers_bp
    from app.api.document_templates import document_templates_bp
    from app.api.health import health_bp
    from app.api.repair_logs import repair_logs_bp
    from app.api.repairs import repairs_bp
    from app.api.settings import settings_bp
    from app.api.users import users_bp
    from app.api.vde_tests import vde_tests_bp
    from app.auth.oidc import oidc_bp
    from app.auth.routes import auth_bp
    from app.web.routes import web_bp

    app.register_blueprint(auth_bp, url_prefix="/api")
    app.register_blueprint(oidc_bp, url_prefix="/api")
    app.register_blueprint(web_bp, url_prefix="/api")
    app.register_blueprint(health_bp, url_prefix="/api")
    app.register_blueprint(repairs_bp, url_prefix="/api")
    app.register_blueprint(repair_logs_bp, url_prefix="/api")
    app.register_blueprint(attachments_bp, url_prefix="/api")
    app.register_blueprint(vde_tests_bp, url_prefix="/api")
    app.register_blueprint(config_bp, url_prefix="/api")
    app.register_blueprint(customers_bp, url_prefix="/api")
    app.register_blueprint(document_templates_bp, url_prefix="/api")
    app.register_blueprint(users_bp, url_prefix="/api")
    app.register_blueprint(settings_bp, url_prefix="/api")


def register_auth_guard(app):
    """Require an authenticated session for every /api endpoint not marked @public_endpoint."""

    import flask_login
    from flask import request
    from app.auth.csrf import same_origin_request
    from app.services.pin_unlock_service import (
        current_pin_session,
        end_browser_session,
        expire_pin_session_if_idle,
        pin_unlock_available,
    )

    lock_screen_endpoints = {
        "auth.api_pin_session_status",
        "auth.api_pin_lock",
        "auth.api_pin_unlock",
        "auth.api_pin_activity",
        "auth.api_pin_dashboard_summary",
        "auth.api_logout",
    }

    @app.before_request
    def reject_cross_site_writes():
        if request.method not in UNSAFE_METHODS or not request.path.startswith("/api/"):
            return None
        if same_origin_request():
            return None
        return error_response("Cross-site requests are not allowed", 403)

    @app.before_request
    def require_login_for_api():
        if request.method == "OPTIONS" or not request.path.startswith("/api/"):
            return None
        view = app.view_functions.get(
            request.endpoint) if request.endpoint else None
        if view is None or getattr(view, "is_public", False):
            return None  # unknown routes fall through to 404
        if request.endpoint in lock_screen_endpoints:
            return None
        if not flask_login.current_user.is_authenticated:
            return error_response("Authentication required", 401)
        grant = current_pin_session()
        if not grant or grant.active_user_id != flask_login.current_user.id:
            return error_response("Primary login required", 401)
        if not pin_unlock_available():
            if grant.is_locked:
                # Locked in the workshop, opened from outside: re-login via SSO
                end_browser_session()
                return error_response("Primary login required", 401)
            return None  # no idle lock outside the workshop
        if expire_pin_session_if_idle(grant):
            return error_response("Session locked", 423)
        return None


def register_error_handlers(app):
    """Register error handlers."""

    @app.before_request
    def reject_oversized_body():
        """Reject an oversized body before the view starts reading it."""
        from flask import abort, request

        if (request.content_length or 0) > app.config["MAX_CONTENT_LENGTH"]:
            abort(413)

    from flask import request
    from werkzeug.exceptions import HTTPException, RequestEntityTooLarge

    from app.api.responses import error_response

    @app.errorhandler(RequestEntityTooLarge)
    def request_too_large(_error):
        """JSON instead of Werkzeug's HTML page when a body exceeds MAX_CONTENT_LENGTH."""
        limit_mb = app.config["MAX_CONTENT_LENGTH"] // (1024 * 1024)
        return error_response(f"Upload too large (max {limit_mb} MB)", 413)

    @app.errorhandler(HTTPException)
    def http_error(error: HTTPException):
        """API errors as JSON, e.g. 404 from get_or_404 or 405; other paths keep Werkzeug's page."""
        if not request.path.startswith("/api/"):
            return error
        # Werkzeug's default descriptions are long sentences; use the short name
        # unless the code raising the error passed its own description.
        message = (
            error.description
            if error.description != type(error).description
            else error.name
        )
        return error_response(message, error.code or 500)

    @app.errorhandler(Exception)
    def unexpected_error(error: Exception):
        """Any unhandled exception: roll back, log with traceback, answer 500."""
        db.session.rollback()
        app.logger.error(
            "Unhandled error in %s %s", request.method, request.path, exc_info=error
        )
        return error_response("Internal Server Error", 500)

    @app.after_request
    def add_header(response):
        """Add cache control headers."""
        if "Cache-Control" not in response.headers:
            response.headers["Cache-Control"] = "no-cache, no-store, must-revalidate"
        response.headers["Pragma"] = "no-cache"
        response.headers["Expires"] = "0"
        return response


def ensure_admin_user(app):
    """Create a default admin user if no admin exists, logging the generated password prominently."""
    try:
        from werkzeug.security import generate_password_hash

        from app.models import User

        if os.environ.get("RESET_ADMIN_PASSWORD"):
            app.logger.warning(
                "RESET_ADMIN_PASSWORD is no longer supported and ignored; run "
                "'reset-admin-password' in the backend container instead.")

        if User.query.filter_by(is_admin=True).first():
            return  # at least one admin already exists

        password = secrets.token_urlsafe(16)
        admin = User(
            username="admin",
            vorname="Admin",
            nachname="",
            email="admin@repaircafe.local",
            password_hash=generate_password_hash(password),
            is_admin=True,
        )
        db.session.add(admin)
        db.session.commit()

        border = "=" * 72
        app.logger.warning(border)
        app.logger.warning("  INITIAL ADMIN USER CREATED")
        app.logger.warning("  Username: admin")
        app.logger.warning("  Password: %s", password)
        app.logger.warning(
            "  Change this password immediately after first login!")
        app.logger.warning(border)
    except Exception as e:
        app.logger.error(f"Could not ensure admin user: {e}")
