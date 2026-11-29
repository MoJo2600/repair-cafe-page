"""
Repair exports: XLSX download (GET /api/export, admin only) and the CSV that the
e-mail export sends.
"""

import csv
import io

from openpyxl import load_workbook

from app.models import Repair
from app.services.export_service import ExportService
from app.tests.conftest import _make_user, login_as
from app.tests.test_repairs_and_cancellation import _create_sample_repair


def test_csv_export_has_header_and_one_row_per_repair(helper_client):
    repair_id = _create_sample_repair(helper_client)

    text = ExportService.repairs_to_csv(Repair.query.all())
    rows = list(csv.DictReader(io.StringIO(text)))

    assert len(rows) == 1
    assert rows[0]["id"] == str(repair_id)
    assert rows[0]["status"] == "Offen"
    # Customer columns are included
    assert "nachname" in rows[0]


def test_csv_export_without_repairs_is_empty():
    assert ExportService.repairs_to_csv([]) == ""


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
