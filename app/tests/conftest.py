"""
Shared pytest fixtures: a Flask app on an in-memory SQLite database.

Run from the project root:
    python -m pytest app/tests -v
"""

import os

import pytest

os.environ.setdefault("DATABASE_URL", "sqlite://")
os.environ.setdefault("FLASK_SECRET_KEY", "test-secret")
os.environ["CREATE_TABLES_ON_STARTUP"] = "1"
for key in ("OIDC_ISSUER", "OIDC_CLIENT_ID", "OIDC_CLIENT_SECRET", "PUBLIC_URL"):
    os.environ[key] = ""
# Seeds the PIN mode of each fresh test database (as before: provider PINs)
os.environ["PIN_MODE"] = "oidc"
os.environ.pop("PIN_MODE_RESET_ACK", None)
os.environ["OIDC_SCOPES"] = "openid email profile"
os.environ["OIDC_PIN_CLAIM"] = "pin_code"
os.environ["OIDC_ADMIN_CLAIM"] = "repaircafe_admin"
os.environ["OIDC_GROUPS_CLAIM"] = "groups"
os.environ["OIDC_DENIED_GROUPS"] = ""

from werkzeug.security import generate_password_hash  # noqa: E402

from app import create_app  # noqa: E402
from app.extensions import db  # noqa: E402
from app.models import User  # noqa: E402
from app.services.runtime_settings import GROUPS  # noqa: E402
from app.startup import run_startup_tasks  # noqa: E402

# Runtime settings are seeded from the environment at startup; a developer's
# shell (e.g. LABEL_PRINTER_ENABLED in the devcontainer) must not leak into tests.
for _group in GROUPS:
    for _env_name in _group.env.values():
        os.environ.pop(_env_name, None)


@pytest.fixture
def app(tmp_path, monkeypatch):
    monkeypatch.setenv("DATA_DIR", str(tmp_path / "data"))
    app = create_app("development")
    app.config.update(TESTING=True, SESSION_COOKIE_SECURE=False)
    run_startup_tasks(app)
    with app.app_context():
        yield app
        db.session.remove()
        db.drop_all()


@pytest.fixture
def client(app):
    return app.test_client()


def _make_user(username, is_admin=False, password="secret"):
    user = User(
        username=username,
        vorname=username.title(),
        nachname="Test",
        email=f"{username}@example.org",
        password_hash=generate_password_hash(password),
        is_admin=is_admin,
    )
    db.session.add(user)
    db.session.commit()
    return user


@pytest.fixture
def helper_user(app):
    return _make_user("helfer")


@pytest.fixture
def helper_client(client, helper_user):
    resp = client.post("/api/auth/login", json={"username": "helfer", "password": "secret"})
    assert resp.status_code == 200
    return client


def login_as(client, username, password="secret"):
    """Log the client in as another user. Tests share one app context, and
    Flask-Login caches the user in it, so switch users on one client instead
    of using several clients side by side."""
    resp = client.post("/api/auth/login", json={"username": username, "password": password})
    assert resp.status_code == 200
    return client
