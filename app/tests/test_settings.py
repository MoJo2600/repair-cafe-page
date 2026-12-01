"""Admin-managed dropdown values (/api/settings) and organisation settings."""

import pytest

from app.tests.conftest import _make_user, login_as


@pytest.fixture
def admin_client(helper_client):
    _make_user("settingsadmin", is_admin=True)
    login_as(helper_client, "settingsadmin")
    return helper_client


@pytest.mark.parametrize("category", ["repair_type", "test_device"])
def test_known_categories_can_be_created(admin_client, category):
    resp = admin_client.post("/api/settings", json={"category": category, "name": "Neu"})

    assert resp.status_code == 201
    assert admin_client.get("/api/settings").get_json()[category][0]["name"] == "Neu"


def test_unknown_category_is_rejected(admin_client):
    resp = admin_client.post("/api/settings", json={"category": "repairtype", "name": "Neu"})

    assert resp.status_code == 400


def test_app_config_update_stores_only_sent_values(admin_client):
    admin_client.put("/api/config/app-config", json={"org_name": "Repair Café Test"})
    resp = admin_client.put("/api/config/app-config", json={"repair_handover_enabled": True})

    assert resp.status_code == 200
    assert resp.get_json() == {
        "org_name": "Repair Café Test",
        "org_website": "",
        "repair_handover_enabled": True,
        "public_url": "",
    }


def test_app_config_shows_public_url_from_environment(admin_client, app):
    app.config["PUBLIC_URL"] = "https://rc.example"

    assert admin_client.get("/api/config/app-config").get_json()["public_url"] == (
        "https://rc.example"
    )


def test_user_with_local_mail_domain_can_be_edited(admin_client):
    """The generated admin has admin@repaircafe.local; saving the user form sends it back."""
    from app.models import User

    admin = User.query.filter_by(username="admin").one()
    resp = admin_client.put(
        f"/api/users/{admin.id}",
        json={
            "username": "admin",
            "vorname": "Admin",
            "nachname": "Werkstatt",
            "email": "admin@repaircafe.local",
            "is_admin": True,
            "is_active": False,
        },
    )

    assert resp.status_code == 200, resp.get_json()
    assert resp.get_json()["data"]["is_active"] is False
