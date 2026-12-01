"""
create_app() has no database side effects; run_startup_tasks() (run once per
deployment start after the migrations) creates what the app needs.
"""

import pytest

from app import create_app
from app.extensions import db
from app.models import DocumentTemplate, PinState, User
from app.startup import run_startup_tasks


@pytest.fixture
def bare_app(tmp_path, monkeypatch):
    monkeypatch.setenv("DATA_DIR", str(tmp_path / "data"))
    app = create_app("development")
    with app.app_context():
        db.create_all()
    yield app
    with app.app_context():
        db.session.remove()
        db.drop_all()


def test_create_app_writes_nothing(bare_app):
    with bare_app.app_context():
        assert User.query.count() == 0
        assert DocumentTemplate.query.count() == 0
        assert db.session.get(PinState, 1) is None


def test_startup_tasks_prepare_the_database(bare_app):
    run_startup_tasks(bare_app)

    with bare_app.app_context():
        admin = User.query.filter_by(username="admin", is_admin=True).one()
        # The user edit form requires every name field
        assert admin.vorname and admin.nachname
        assert {t.role for t in DocumentTemplate.query} == {"disclaimer", "cancellation"}
        assert db.session.get(PinState, 1).mode == "oidc"  # PIN_MODE from conftest


def test_startup_tasks_are_idempotent(bare_app):
    run_startup_tasks(bare_app)
    run_startup_tasks(bare_app)

    with bare_app.app_context():
        assert User.query.filter_by(is_admin=True).count() == 1
        assert DocumentTemplate.query.count() == 2


def test_pin_mode_variable_only_seeds_the_first_start(bare_app, monkeypatch):
    run_startup_tasks(bare_app)
    monkeypatch.setenv("PIN_MODE", "local")

    run_startup_tasks(bare_app)

    with bare_app.app_context():
        assert db.session.get(PinState, 1).mode == "oidc"


def test_empty_oidc_scopes_stop_the_start(bare_app):
    bare_app.config["OIDC_SCOPES"] = " "

    with pytest.raises(RuntimeError, match="OIDC_SCOPES"):
        run_startup_tasks(bare_app)
