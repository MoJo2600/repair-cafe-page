"""
One-time startup tasks that write to the database. They run once per deployment
start (entrypoint.backend.sh, dev-start.sh) after the migrations, not in every
create_app(), so tests, CLI tools and every Gunicorn worker get an app without
side effects.
"""

import os
import secrets

from flask import Flask
from werkzeug.security import generate_password_hash

from app.extensions import db
from app.models import User
from app.services.document_service import ensure_system_document_templates
from app.services.pin_service import ensure_pin_state
from app.services.runtime_settings import seed_from_environment


def run_startup_tasks(app: Flask) -> None:
    """
    Make the database ready for the app: an admin exists, the built-in document
    templates exist, every runtime setting has a row and the PIN mode is set
    (both seeded once from the environment). An invalid configuration raises
    RuntimeError and must stop the start.
    """
    if not app.config["OIDC_SCOPES"].strip():
        raise RuntimeError("OIDC_SCOPES must not be empty")
    with app.app_context():
        # Only for tests and throwaway setups; migrations create the real schema
        if os.environ.get("CREATE_TABLES_ON_STARTUP") == "1":
            db.create_all()
        ensure_admin_user(app)
        ensure_system_document_templates()
        seed_from_environment()
        ensure_pin_state()


def ensure_admin_user(app: Flask) -> None:
    """Create a default admin user if no admin exists, logging the generated password prominently."""
    try:
        if os.environ.get("RESET_ADMIN_PASSWORD"):
            app.logger.warning(
                "RESET_ADMIN_PASSWORD is no longer supported and ignored; run "
                "'reset-admin-password' in the backend container instead."
            )

        if User.query.filter_by(is_admin=True).first():
            return  # at least one admin already exists

        password = secrets.token_urlsafe(16)
        admin = User(
            username="admin",
            vorname="Admin",
            nachname="Administrator",  # the user form requires a last name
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
        app.logger.warning("  Change this password immediately after first login!")
        app.logger.warning(border)
    except Exception as e:
        app.logger.error(f"Could not ensure admin user: {e}")
