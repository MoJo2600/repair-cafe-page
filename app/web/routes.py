"""
Data API routes — XLSX export of all repairs.
Registered with the /api prefix in the application factory.
"""

from flask import Blueprint, send_file

from app.auth.decorators import admin_required
from app.models import Repair

web_bp = Blueprint("web", __name__)


@web_bp.route("/export", methods=["GET"])
@admin_required
def export():
    """Export all repairs to an Excel file (XLSX download)."""
    from app.services.export_service import ExportService

    buffer = ExportService.repairs_to_xlsx(Repair.query.all())
    return send_file(
        buffer,
        as_attachment=True,
        download_name="export.xlsx",
        mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )
