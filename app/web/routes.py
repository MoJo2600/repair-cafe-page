"""
Data API routes — XLSX export and e-mail delivery of the CSV export.
Registered with the /api prefix in the application factory.
"""

import json

from flask import Blueprint, Response, current_app, send_file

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


def execute_mail_export(cron: bool = False) -> dict:
    """Execute the CSV export email delivery (usable from both HTTP route and cron job)."""
    from app.services.email_service import EmailService
    from app.services.export_service import ExportService

    if not current_app.config.get("EMAIL_ENABLED"):
        return {"reply": "error", "error": "E-Mail versandt ist deaktiviert."}

    email_service = EmailService(current_app.config)
    export_service = ExportService()
    repairs = Repair.query.all()
    csv_data = export_service.repairs_to_csv(repairs)
    return email_service.send_export_email(csv_data, filename_prefix="repairs_export")


@web_bp.route("/mailexport", methods=["GET"])
@admin_required
def send_mail_export():
    """Trigger a CSV export e-mail to the configured recipient."""
    if not current_app.config.get("EMAIL_ENABLED"):
        return Response(
            json.dumps({"reply": "error", "error": "E-Mail versandt ist deaktiviert."}),
            status=400,
            mimetype="application/json",
        )

    result = execute_mail_export(cron=False)
    return Response(json.dumps(result), status=200, mimetype="application/json")
