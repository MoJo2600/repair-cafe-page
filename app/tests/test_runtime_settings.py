"""Runtime settings (app_config "<group>.<field>" rows) and the label printer settings."""

from datetime import date, timedelta

import pytest
from PIL import Image

from app.extensions import db
from app.models import AppConfig, Customer, PinUnlockSession, Repair, Setting
from app.services import label_service, runtime_settings
from app.services.pin_unlock_service import utc_now
from app.services.runtime_settings import LABEL_PRINTER, load, seed_from_environment
from app.tests.conftest import _make_user, login_as


@pytest.fixture
def admin_client(helper_client):
    _make_user("printeradmin", is_admin=True)
    login_as(helper_client, "printeradmin")
    return helper_client


def _drop_group(group):
    AppConfig.query.filter(AppConfig.key.like(f"{group.name}.%")).delete(synchronize_session=False)
    db.session.commit()


def test_startup_writes_every_setting_with_its_default(app):
    keys = {row.key for row in AppConfig.query}

    assert {"general.org_name", "general.repair_handover_enabled"} <= keys
    assert {"label_printer.enabled", "label_printer.printer_name"} <= keys
    assert db.session.get(AppConfig, "label_printer.enabled").value == "false"


def test_environment_seeds_missing_settings(app, monkeypatch):
    _drop_group(LABEL_PRINTER)
    monkeypatch.setenv("LABEL_PRINTER_ENABLED", "yes")
    monkeypatch.setenv("LABEL_PRINTER_NAME", "SII_SLP650")
    monkeypatch.setenv("CUPS_SERVER", "192.168.1.5:631")

    seed_from_environment()

    settings = load(LABEL_PRINTER)
    assert settings.enabled is True
    assert settings.printer_name == "SII_SLP650"
    assert settings.cups_server == "192.168.1.5:631"
    assert db.session.get(AppConfig, "label_printer.enabled").value == "true"


def test_environment_is_ignored_once_a_setting_is_stored(app, monkeypatch, caplog):
    monkeypatch.setenv("LABEL_PRINTER_NAME", "Other")

    seed_from_environment()

    assert load(LABEL_PRINTER).printer_name == "SLP650"
    assert "LABEL_PRINTER_NAME is ignored" in caplog.text


def test_environment_matching_the_stored_value_is_not_reported(app, monkeypatch, caplog):
    monkeypatch.setenv("LABEL_PRINTER_NAME", "SLP650")

    seed_from_environment()

    assert "is ignored" not in caplog.text


def test_invalid_environment_value_seeds_the_default(app, monkeypatch):
    _drop_group(LABEL_PRINTER)
    monkeypatch.setenv("LABEL_PRINTER_NAME", "bad name; rm")

    seed_from_environment()

    assert load(LABEL_PRINTER).printer_name == "SLP650"


def test_invalid_stored_value_falls_back_to_default(app):
    db.session.get(AppConfig, "label_printer.enabled").value = "maybe"
    db.session.get(AppConfig, "label_printer.printer_name").value = "Q1"
    db.session.commit()

    settings = load(LABEL_PRINTER)

    assert settings.enabled is False
    assert settings.printer_name == "Q1"


def test_label_printer_settings_are_admin_only(helper_client):
    assert helper_client.get("/api/config/label-printer").status_code == 403
    assert helper_client.put("/api/config/label-printer", json={}).status_code == 403


def test_label_printer_settings_roundtrip(admin_client):
    resp = admin_client.put(
        "/api/config/label-printer", json={"enabled": True, "cups_server": "print.lan:631"}
    )

    assert resp.status_code == 200
    expected = {"enabled": True, "printer_name": "SLP650", "cups_server": "print.lan:631"}
    assert resp.get_json() == expected
    assert admin_client.get("/api/config/label-printer").get_json() == expected


@pytest.mark.parametrize("field", ["printer_name", "cups_server"])
def test_label_printer_rejects_values_that_are_not_names(admin_client, field):
    resp = admin_client.put("/api/config/label-printer", json={field: "-o x; rm"})

    assert resp.status_code == 400


def test_features_report_label_printer_only_when_configured(admin_client):
    def features():
        return admin_client.get("/api/config/features").get_json()["label_printer"]

    assert features() is False
    admin_client.put("/api/config/label-printer", json={"enabled": True, "printer_name": ""})
    assert features() is False
    admin_client.put("/api/config/label-printer", json={"printer_name": "SLP650"})
    assert features() is True


@pytest.fixture
def repair(app):
    category = Setting(category="repair_type", name="Elektro", sort_order=1)
    customer = Customer(vorname="Label", nachname="Kunde")
    db.session.add_all([category, customer])
    db.session.flush()
    repair = Repair(
        customer_id=customer.id,
        repair_type_id=category.id,
        datum=date.today(),
        geraet_art="Toaster",
        qr_token="l" * 32,
    )
    db.session.add(repair)
    db.session.commit()
    return repair


def test_print_label_is_refused_while_disabled(helper_client, repair):
    resp = helper_client.post(f"/api/repairs/{repair.id}/print-label", json={})

    assert resp.status_code == 503


def test_print_label_uses_current_settings_and_public_url(admin_client, repair, app, monkeypatch):
    calls = {}

    def fake_image(repair_data, app_url, org_name, org_website):
        calls["app_url"] = app_url
        return Image.new("1", (10, 10))

    class FakePopen:
        returncode = 0

        def __init__(self, command, env, **kwargs):
            calls["command"] = command
            calls["env"] = env

        def communicate(self):
            return b"", b""

    monkeypatch.setattr(label_service, "generate_label_image", fake_image)
    monkeypatch.setattr(label_service.subprocess, "Popen", FakePopen)
    monkeypatch.setenv("CUPS_SERVER", "stale-host")
    app.config["PUBLIC_URL"] = "https://rc.example"
    runtime_settings.save(
        LABEL_PRINTER,
        LABEL_PRINTER.model(enabled=True, printer_name="Q1", cups_server="print.lan:631"),
    )
    db.session.commit()

    resp = admin_client.post(f"/api/repairs/{repair.id}/print-label", json={})

    assert resp.status_code == 200, resp.get_json()
    assert calls["command"][:5] == ["lp", "-d", "Q1", "-h", "print.lan:631"]
    assert "CUPS_SERVER" not in calls["env"]
    assert calls["app_url"] == "https://rc.example"


# ── Security group ─────────────────────────────────────────────────────────


def test_security_settings_are_admin_only(helper_client):
    assert helper_client.get("/api/config/security").status_code == 403
    assert helper_client.put("/api/config/security", json={}).status_code == 403


def test_security_settings_roundtrip(admin_client):
    resp = admin_client.put(
        "/api/config/security",
        json={"pin_idle_timeout_seconds": 300, "login_max_failed_per_ip": 20},
    )

    assert resp.status_code == 200
    body = resp.get_json()
    assert body["pin_idle_timeout_seconds"] == 300
    assert body["login_max_failed_per_ip"] == 20
    assert body["pin_max_failed_per_session"] == 5
    assert admin_client.get("/api/config/security").get_json() == body


@pytest.mark.parametrize(
    "change",
    [
        {"pin_max_failed_per_session": 0},
        {"pin_max_failed_global": 10_000},
        {"pin_idle_timeout_seconds": 5},
        {"login_rate_window_minutes": 0},
    ],
)
def test_security_settings_reject_values_out_of_range(admin_client, change):
    assert admin_client.put("/api/config/security", json=change).status_code == 400


def test_former_limit_variables_seed_the_security_group(app, monkeypatch):
    _drop_group(runtime_settings.SECURITY)
    monkeypatch.setenv("PIN_MAX_FAILED_GLOBAL", "30")
    monkeypatch.setenv("LOGIN_RATE_WINDOW_MINUTES", "60")
    monkeypatch.setenv("PIN_MAX_FAILED_PER_SESSION", "1")  # below the minimum

    seed_from_environment()

    settings = load(runtime_settings.SECURITY)
    assert settings.pin_max_failed_global == 30
    assert settings.login_rate_window_minutes == 60
    assert settings.pin_max_failed_per_session == 5


def test_idle_timeout_follows_the_setting(admin_client):
    admin_client.put("/api/config/security", json={"pin_idle_timeout_seconds": 120})
    admin_client.put("/api/auth/pin-session/auto-lock", json={"enabled": True})

    status = admin_client.get("/api/auth/pin-session").get_json()
    assert status["idle_timeout_seconds"] == 120

    with admin_client.session_transaction() as browser_session:
        session_id = browser_session["pin_unlock_session_id"]
    grant = PinUnlockSession.query.filter_by(session_id=session_id).one()
    grant.last_activity_at = utc_now() - timedelta(seconds=90)
    db.session.commit()
    assert admin_client.get("/api/list").status_code == 200

    grant.last_activity_at = utc_now() - timedelta(seconds=121)
    db.session.commit()
    assert admin_client.get("/api/list").status_code == 423
