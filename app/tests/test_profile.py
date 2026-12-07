"""Self-service profile updates for local login users."""

from werkzeug.security import check_password_hash

from app.extensions import db
from app.models import User
from app.tests.conftest import _make_user


def test_local_user_updates_own_profile(helper_client, helper_user):
    response = helper_client.put(
        "/api/auth/me",
        json={
            "username": "helper.updated",
            "vorname": "Hannah",
            "nachname": "Beispiel",
            "email": "hannah@example.org",
        },
    )

    assert response.status_code == 200
    data = response.get_json()["data"]
    assert data["id"] == helper_user.id
    assert data["username"] == "helper.updated"
    assert data["vorname"] == "Hannah"
    assert data["nachname"] == "Beispiel"
    assert data["email"] == "hannah@example.org"
    assert data["is_admin"] is False
    assert data["is_active"] is True
    assert db.session.get(User, helper_user.id).username == "helper.updated"


def test_local_user_changes_password_with_current_password(helper_client, helper_user):
    assert (
        helper_client.put(
            "/api/auth/me",
            json={"password": "new-secret-password"},
        ).status_code
        == 400
    )
    assert (
        helper_client.put(
            "/api/auth/me",
            json={"password": "new-secret-password", "current_password": "wrong"},
        ).status_code
        == 400
    )

    response = helper_client.put(
        "/api/auth/me",
        json={"password": "new-secret-password", "current_password": "secret"},
    )

    assert response.status_code == 200
    assert check_password_hash(helper_user.password_hash, "new-secret-password")


def test_profile_rejects_duplicate_identity_and_privileged_fields(helper_client):
    other = _make_user("existing")

    duplicate = helper_client.put("/api/auth/me", json={"username": other.username})
    privileged = helper_client.put("/api/auth/me", json={"is_admin": True})

    assert duplicate.status_code == 409
    assert privileged.status_code == 400


def test_oidc_managed_profile_cannot_be_updated(helper_client, helper_user, monkeypatch):
    monkeypatch.setattr("app.auth.routes.oidc_enabled", lambda: True)

    response = helper_client.put("/api/auth/me", json={"vorname": "Changed"})

    assert response.status_code == 403
    assert db.session.get(User, helper_user.id).vorname == "Helfer"
