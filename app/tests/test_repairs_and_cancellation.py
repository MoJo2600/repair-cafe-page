"""
Integration tests for:
- VDE test din_pruef boolean update
- Unified RepairAttachment upload (with log_id) and deletion cleanup
"""

import io
from pathlib import Path

from PIL import Image

from app.extensions import db
from app.models import Repair, Setting
from app.tests.conftest import _make_user, login_as


def _create_sample_repair(helper_client) -> int:
    rt = Setting(category="repair_type", name="Elektro", is_active=True)
    db.session.add(rt)
    db.session.commit()

    resp = helper_client.post(
        "/api/repairs",
        json={
            "datum": "2026-10-29",
            "vorname": "Erika",
            "nachname": "Mustermann",
            "telefon": "0123456789",
            "email": "erika@example.org",
            "geraet_art": "Toaster",
            "defekt_besch": "Heizt nicht",
            "repair_type_id": rt.id,
        },
    )
    assert resp.status_code == 201
    return resp.get_json()["id"]


def test_vde_test_updates_repair_din_pruef_boolean(helper_client, helper_user):
    repair_id = _create_sample_repair(helper_client)

    resp = helper_client.post(
        f"/api/repairs/{repair_id}/vde-tests",
        json={
            "repair_id": repair_id,
            "prufer_user_id": helper_user.id,
            "gesamtergebnis": True,
        },
    )
    assert resp.status_code == 201

    repair = db.session.get(Repair, repair_id)
    assert repair is not None
    assert repair.din_pruef is True


def test_attachments_unified_log_link_and_delete_cleanup(helper_client, helper_user, app):
    repair_id = _create_sample_repair(helper_client)

    # Create a repair log entry
    log_resp = helper_client.post(
        f"/api/repairs/{repair_id}/logs",
        json={
            "repair_id": repair_id,
            "user_id": helper_user.id,
            "reparatur_dauer": 15,
            "reparatur_besch": "Gehäuse geöffnet",
        },
    )
    assert log_resp.status_code == 201
    log_id = log_resp.get_json()["id"]

    # Valid PNG upload linked to log_id succeeds and records current_user as uploaded_by_id
    img = Image.new("RGB", (32, 32), "blue")
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    buf.seek(0)

    upload_resp = helper_client.post(
        f"/api/repairs/{repair_id}/attachments",
        data={
            "files": (buf, "photo.png", "image/png"),
            "attachment_type": "log_entry",
            "log_id": str(log_id),
        },
        content_type="multipart/form-data",
    )
    assert upload_resp.status_code == 201
    att_data = upload_resp.get_json()["data"][0]
    assert att_data["log_id"] == log_id
    assert att_data["uploaded_by_id"] == helper_user.id

    attach_dir = Path(app.config["DATA_DIR"]) / "attachments" / str(repair_id)
    assert attach_dir.exists()

    # Deleting the repair (admins only) removes the attachment directory on disk
    _make_user("admin_user", is_admin=True)
    del_resp = login_as(helper_client, "admin_user").delete(f"/api/repairs/{repair_id}")
    assert del_resp.status_code == 200
    assert not attach_dir.exists()
