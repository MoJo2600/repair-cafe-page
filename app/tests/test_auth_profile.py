"""Local registration, approval and self-service profile behavior."""

import pytest
from flask import g
from werkzeug.security import generate_password_hash

from app.extensions import db
from app.models import User
from app.schemas import SecuritySettingsUpdate
from app.services import runtime_settings
from app.tests.conftest import _make_user, login_as


@pytest.fixture
def admin_client(client):
    _make_user("chefin", is_admin=True)
    return login_as(client, "chefin")


def _forget_cached_user():
    """Tests share one app context; drop Flask-Login's cached user so the next
    request runs the user_loader again, like a fresh request in production."""
    g.pop("_login_user", None)


def _registration(**overrides):
    body = {
        "username": " neuer-user ",
        "vorname": " Neue ",
        "nachname": " Helferin ",
        "email": " NEUE@EXAMPLE.ORG ",
        "password": "geheim123",
    }
    body.update(overrides)
    return body


def test_registration_creates_pending_local_account_without_login(client):
    response = client.post("/api/auth/register", json=_registration())

    assert response.status_code == 201
    assert response.get_json()["pending_approval"] is True
    user = User.query.filter_by(username="neuer-user").one()
    assert (user.vorname, user.nachname, user.email) == (
        "Neue",
        "Helferin",
        "neue@example.org",
    )
    assert user.is_active is True
    assert user.is_approved is False
    assert user.is_admin is False
    assert user.is_oidc is False
    assert client.get("/api/auth/me").status_code == 401


def test_registration_is_disabled_when_oidc_is_enabled(client, monkeypatch):
    monkeypatch.setattr("app.auth.routes.oidc_enabled", lambda: True)

    response = client.post("/api/auth/register", json=_registration())

    assert response.status_code == 403
    assert User.query.filter_by(username="neuer-user").first() is None


@pytest.mark.parametrize(
    "change",
    [
        {"username": "   "},
        {"vorname": ""},
        {"nachname": "   "},
        {"email": "keine-email"},
        {"password": "kurz"},
    ],
)
def test_registration_rejects_invalid_input(client, change):
    assert client.post("/api/auth/register", json=_registration(**change)).status_code == 400


def test_registration_rejects_taken_username_case_insensitively(client, helper_user):
    response = client.post(
        "/api/auth/register", json=_registration(username="HELFER", email="anderes@example.org")
    )

    assert response.status_code == 409
    assert response.get_json()["error"] == "Benutzername ist bereits vergeben"


def test_registration_does_not_reveal_existing_email(client, helper_user):
    taken = client.post(
        "/api/auth/register", json=_registration(username="anderer", email="HELFER@EXAMPLE.ORG")
    )
    fresh = client.post(
        "/api/auth/register", json=_registration(username="dritter", email="neu@example.org")
    )

    assert taken.status_code == fresh.status_code == 201
    assert taken.get_json() == fresh.get_json()
    assert User.query.filter_by(username="anderer").first() is None
    assert User.query.filter(db.func.lower(User.email) == "helfer@example.org").count() == 1


def test_registration_attempts_are_rate_limited_per_ip(client):
    runtime_settings.save(
        runtime_settings.SECURITY, SecuritySettingsUpdate(login_max_failed_per_ip=3)
    )
    db.session.commit()

    def register(n, ip="198.51.100.1"):
        return client.post(
            "/api/auth/register",
            json=_registration(username=f"user{n}", email=f"user{n}@example.org"),
            environ_base={"REMOTE_ADDR": ip},
        )

    for n in (1, 2, 3):
        assert register(n).status_code == 201
    blocked = register(4)
    assert blocked.status_code == 429
    assert int(blocked.headers["Retry-After"]) > 0
    assert User.query.filter_by(username="user4").first() is None
    assert register(5, ip="198.51.100.2").status_code == 201


def test_pending_account_cannot_log_in(client):
    client.post("/api/auth/register", json=_registration())

    response = client.post(
        "/api/auth/login", json={"username": "neuer-user", "password": "geheim123"}
    )

    assert response.status_code == 403
    assert "Freigabe" in response.get_json()["error"]
    assert response.get_json()["reply"] == "error"


def test_local_profile_can_be_edited_and_serializes_identity_flags(helper_client, helper_user):
    response = helper_client.put(
        "/api/auth/me",
        json={
            "username": " helfer-neu ",
            "vorname": " Helferin ",
            "nachname": " Musterfrau ",
            "email": " NEU@EXAMPLE.ORG ",
        },
    )

    assert response.status_code == 200
    data = response.get_json()["data"]
    assert data["username"] == "helfer-neu"
    assert data["vorname"] == "Helferin"
    assert data["nachname"] == "Musterfrau"
    assert data["email"] == "neu@example.org"
    assert data["is_approved"] is True
    assert data["is_oidc"] is False


def test_profile_rejects_duplicate_values_case_insensitively(helper_client, helper_user):
    _make_user("andere")

    assert helper_client.put("/api/auth/me", json={"username": "ANDERE"}).status_code == 409
    assert (
        helper_client.put("/api/auth/me", json={"email": "ANDERE@EXAMPLE.ORG"}).status_code == 409
    )


def test_profile_cannot_change_protected_user_state(helper_client):
    response = helper_client.put(
        "/api/auth/me",
        json={"is_admin": True, "is_approved": True, "is_active": False, "password": "neu12345"},
    )
    assert response.status_code == 400


def test_profile_blocks_oidc_managed_fields(client, helper_user):
    helper_user.oidc_sub = "subject-1"
    db.session.commit()
    login_as(client, "helfer")

    for change in [
        {"username": "neu"},
        {"vorname": "Neu"},
        {"nachname": "Neu"},
        {"email": "neu@example.org"},
    ]:
        assert client.put("/api/auth/me", json=change).status_code == 403


def test_profile_blocks_username_while_oidc_is_enabled(helper_client, monkeypatch):
    monkeypatch.setattr("app.auth.routes.oidc_enabled", lambda: True)
    assert helper_client.put("/api/auth/me", json={"username": "neuer-name"}).status_code == 403


def test_admin_can_approve_pending_user_and_helpers_cannot_see_it(client, app):
    client.post("/api/auth/register", json=_registration())
    pending = User.query.filter_by(username="neuer-user").one()
    helper = _make_user("normal-helper")
    _make_user("chefin", is_admin=True)

    login_as(client, "normal-helper")
    assert pending.id not in {item["id"] for item in client.get("/api/users").get_json()["data"]}
    assert client.get(f"/api/users/{pending.id}").status_code == 404

    helper_browser = app.test_client()
    login_as(helper_browser, "chefin")
    assert pending.id in {
        item["id"] for item in helper_browser.get("/api/users").get_json()["data"]
    }
    response = helper_browser.put(f"/api/users/{pending.id}", json={"is_approved": True})
    assert response.status_code == 200
    assert response.get_json()["data"]["is_approved"] is True

    db.session.refresh(pending)
    assert pending.is_approved is True
    assert helper.id != pending.id


def test_admin_update_checks_oidc_restrictions_before_mutation(client, monkeypatch):
    _make_user("chefin", is_admin=True)
    sso_user = User(
        username="sso-user",
        vorname="Vor",
        nachname="Nach",
        email="sso@example.org",
        password_hash=generate_password_hash("secret"),
        oidc_sub="sso-sub",
        is_approved=False,
    )
    db.session.add(sso_user)
    db.session.commit()
    login_as(client, "chefin")
    monkeypatch.setattr("app.api.users.oidc_enabled", lambda: True)

    assert (
        client.put(
            f"/api/users/{sso_user.id}",
            json={"vorname": "Geändert", "is_approved": True},
        ).status_code
        == 403
    )
    assert (
        client.put(
            f"/api/users/{sso_user.id}",
            json={"username": "anders", "is_approved": True},
        ).status_code
        == 403
    )
    db.session.refresh(sso_user)
    assert sso_user.vorname == "Vor"
    assert sso_user.username == "sso-user"
    assert sso_user.is_approved is False

    response = client.put(
        f"/api/users/{sso_user.id}",
        json={"is_active": False, "is_admin": True, "is_approved": True},
    )
    assert response.status_code == 200
    assert response.get_json()["data"]["is_approved"] is True


def test_revoking_approval_or_deactivating_ends_existing_sessions(helper_client, helper_user):
    assert helper_client.get("/api/auth/me").status_code == 200

    helper_user.is_approved = False
    db.session.commit()
    _forget_cached_user()
    assert helper_client.get("/api/auth/me").status_code == 401


def test_deactivating_ends_existing_sessions(helper_client, helper_user):
    helper_user.is_active = False
    db.session.commit()
    _forget_cached_user()
    assert helper_client.get("/api/auth/me").status_code == 401


def test_admin_can_reject_pending_registration(admin_client):
    admin_client.post("/api/auth/register", json=_registration())
    pending = User.query.filter_by(username="neuer-user").one()

    response = admin_client.delete(f"/api/users/{pending.id}/registration")

    assert response.status_code == 200
    assert db.session.get(User, pending.id) is None


def test_only_pending_local_registrations_can_be_rejected(admin_client, helper_user):
    assert admin_client.delete(f"/api/users/{helper_user.id}/registration").status_code == 409
    sso_user = _make_user("sso-pending")
    sso_user.oidc_sub, sso_user.is_approved = "sub-x", False
    db.session.commit()
    assert admin_client.delete(f"/api/users/{sso_user.id}/registration").status_code == 409
    assert admin_client.delete("/api/users/999999/registration").status_code == 404


def test_helpers_cannot_reject_registrations(helper_client, helper_user):
    assert helper_client.delete(f"/api/users/{helper_user.id}/registration").status_code == 403
