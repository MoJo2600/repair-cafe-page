"""Repair export: XLSX download (GET /api/export, admin only)."""

import io

from openpyxl import load_workbook

from app.tests.conftest import _make_user, login_as
from app.tests.test_repairs_and_cancellation import _create_sample_repair


def test_xlsx_export_requires_admin(helper_client):
    assert helper_client.get("/api/export").status_code == 403


def test_xlsx_export_download(helper_client):
    repair_id = _create_sample_repair(helper_client)
    _make_user("exportadmin", is_admin=True)
    login_as(helper_client, "exportadmin")

    resp = helper_client.get("/api/export")

    assert resp.status_code == 200
    assert resp.mimetype == (
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )
    sheet = load_workbook(io.BytesIO(resp.data)).active
    rows = list(sheet.iter_rows(values_only=True))
    header, first = rows[0], rows[1]
    assert len(rows) == 2
    assert first[header.index("id")] == repair_id
    assert first[header.index("status")] == "Offen"
