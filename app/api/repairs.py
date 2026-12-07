"""
Repairs API endpoints.
"""

from datetime import datetime, timezone

from flask import Blueprint, current_app, request, send_file
from sqlalchemy import func
from sqlalchemy.orm import joinedload
from werkzeug.utils import secure_filename

from app.api.attachments import cleanup_repair_attachments
from app.api.responses import error_response, json_response
from app.auth.decorators import admin_required, current_user_id
from app.extensions import db
from app.models import Repair, RepairAttachment, RepairLog
from app.schemas import (
    RepairCancellationCreate,
    RepairCreate,
    RepairCreateResponse,
    RepairListItem,
    RepairLogResponse,
    RepairResponse,
    RepairSingleResponse,
    RepairsTimelineResponse,
    RepairUpdate,
)
from app.services import repair_service, runtime_settings
from app.services.document_service import (
    DocumentValidationError,
    attachment_path,
    cleanup_replaced_document_files,
    latest_document_attachment,
    pinned_version_for_role,
    read_pdf_upload,
    render_document_pdf,
    store_document_attachment,
)
from app.services.label_service import label_printer_ready, print_label
from app.services.repair_service import RepairRuleError
from app.services.stats_service import weekly_status_timeline
from app.validation import parse_request, validate_request

repairs_bp = Blueprint("repairs", __name__)


def _latest_logs_by_repair(repair_ids: list[int]) -> dict[int, RepairLogResponse]:
    """Most recent log entry per repair, in one query (used by list polling)."""
    if not repair_ids:
        return {}
    latest_ids = (
        db.session.query(func.max(RepairLog.id))
        .filter(RepairLog.repair_id.in_(repair_ids))
        .group_by(RepairLog.repair_id)
    )
    logs = (
        RepairLog.query.options(joinedload(RepairLog.user))
        .filter(RepairLog.id.in_(latest_ids))
        .all()
    )
    return {log.repair_id: RepairLogResponse.model_validate(log) for log in logs}


def _device_photo_ids_by_repair(repair_ids: list[int]) -> dict[int, int]:
    """Newest device photo (attachment ID) per repair, in one query."""
    if not repair_ids:
        return {}
    rows = (
        db.session.query(RepairAttachment.repair_id, func.max(RepairAttachment.id))
        .filter(
            RepairAttachment.repair_id.in_(repair_ids),
            RepairAttachment.attachment_type == "device_photo",
            RepairAttachment.content_type.like("image/%"),
        )
        .group_by(RepairAttachment.repair_id)
        .all()
    )
    return {repair_id: attachment_id for repair_id, attachment_id in rows}


@repairs_bp.route("/list", methods=["GET"])
def api_list_repairs():
    """
    Get all repairs as JSON
    ---
    operationId: listRepairs
    tags:
      - Repairs
    parameters:
      - name: customer_id
        in: query
        required: false
        type: integer
        description: Filter repairs by customer ID
      - name: active
        in: query
        required: false
        type: boolean
        description: >-
          Only repairs the workshop still deals with: Offen, In Bearbeitung and,
          with handover tracking enabled, closed repairs awaiting pickup
      - name: user_id
        in: query
        required: false
        type: integer
        description: Filter repairs by assigned user ID
    responses:
      200:
        description: List of all repairs
        schema:
          $ref: '#/definitions/RepairListResponse'
      500:
        description: Internal Server Error - database query failed
    """
    customer_id = request.args.get("customer_id", type=int)
    user_id = request.args.get("user_id", type=int)
    query = Repair.query.options(
        joinedload(Repair.customer),
        joinedload(Repair.repair_type),
        joinedload(Repair.user),
        joinedload(Repair.created_by),
        joinedload(Repair.handed_over_by),
        joinedload(Repair.disposed_by),
    )
    if customer_id is not None:
        query = query.filter(Repair.customer_id == customer_id)
    if user_id is not None:
        query = query.filter(Repair.user_id == user_id)
    if request.args.get("active", "").lower() in ("1", "true"):
        query = query.filter(repair_service.active_repairs_filter())
    repairs = query.all()
    repair_ids = [repair.id for repair in repairs]
    latest_logs = _latest_logs_by_repair(repair_ids)
    device_photos = _device_photo_ids_by_repair(repair_ids)
    # Serialize using Pydantic (omit raw base64 signature payload from list polling)
    repairs_list = []
    for repair in repairs:
        item = RepairListItem.model_validate(repair)
        item.latest_log = latest_logs.get(repair.id)
        item.device_photo_id = device_photos.get(repair.id)
        repairs_list.append(item.model_dump(mode="json"))
    return json_response({"reply": "done", "data": repairs_list, "count": len(repairs_list)})


@repairs_bp.route("/repairs/by-token/<token>", methods=["GET"])
def api_get_repair_by_token(token):
    """
    Get a repair record by QR token
    ---
    operationId: getRepairByQrToken
    tags:
      - Repairs
    parameters:
      - name: token
        in: path
        required: true
        type: string
        description: QR token of the repair
    responses:
      200:
        description: Repair record found
        schema:
          $ref: '#/definitions/RepairSingleResponse'
      404:
        description: Repair not found
      500:
        description: Internal server error
    """
    repair = Repair.query.filter_by(qr_token=token).first()

    if not repair:
        return error_response("Repair not found", 404)

    return json_response(
        {
            "reply": "done",
            "data": RepairResponse.model_validate(repair).model_dump(mode="json"),
        },
    )


@repairs_bp.route("/repairs/<int:id>", methods=["PUT"])
@validate_request(RepairUpdate)
def api_update_repair(validated_data: RepairUpdate, id: int):
    """
    Update an existing repair record
    ---
    operationId: updateRepair
    tags:
      - Repairs
    parameters:
      - name: id
        in: path
        required: true
        type: integer
        description: ID of the repair to update
      - name: body
        in: body
        required: true
        schema:
          $ref: '#/definitions/RepairUpdate'
    responses:
      200:
        description: Repair record updated successfully
        schema:
          type: object
          properties:
            reply:
              type: string
              example: "done"
            data:
              $ref: '#/definitions/RepairResponse'
      404:
        description: Repair not found
      500:
        description: Internal server error
    """
    repair = Repair.query.filter_by(id=id).with_for_update().first_or_404()
    try:
        repair_service.update_repair(repair, validated_data, current_user_id())
    except RepairRuleError as error:
        db.session.rollback()  # discard the field updates applied so far
        return error_response(error.message, error.status)
    db.session.commit()

    return json_response(
        {
            "reply": "done",
            "data": RepairResponse.model_validate(repair).model_dump(mode="json"),
        }
    )


@repairs_bp.route("/repairs/<int:id>/handover", methods=["POST"])
def api_record_repair_handover(id: int):
    """
    Record that a completed repair was handed back to its customer
    ---
    operationId: recordRepairHandover
    tags:
      - Repairs
    parameters:
      - name: id
        in: path
        required: true
        type: integer
    responses:
      200:
        description: Handover recorded
        schema:
          $ref: '#/definitions/RepairSingleResponse'
      409:
        description: Repair is not completed
      404:
        description: Repair not found
    """
    if not runtime_settings.load(runtime_settings.GENERAL).repair_handover_enabled:
        return error_response("Übergabeverfolgung ist deaktiviert", 409)
    repair = Repair.query.filter_by(id=id).with_for_update().first_or_404()
    try:
        repair_service.record_handover(repair, current_user_id())
    except RepairRuleError as error:
        return error_response(error.message, error.status)
    db.session.commit()

    return json_response(
        RepairSingleResponse(
            reply="done",
            data=RepairResponse.model_validate(repair),
        ),
    )


@repairs_bp.route("/repairs/<int:id>/handover", methods=["DELETE"])
def api_reset_repair_handover(id: int):
    """
    Reset a repair handover so the device is ready for pickup again
    ---
    operationId: resetRepairHandover
    tags:
      - Repairs
    parameters:
      - name: id
        in: path
        required: true
        type: integer
    responses:
      200:
        description: Handover reset
        schema:
          $ref: '#/definitions/RepairSingleResponse'
      404:
        description: Repair not found
    """
    if not runtime_settings.load(runtime_settings.GENERAL).repair_handover_enabled:
        return error_response("Übergabeverfolgung ist deaktiviert", 409)
    repair = Repair.query.filter_by(id=id).with_for_update().first_or_404()
    repair_service.reset_handover(repair, current_user_id())
    db.session.commit()

    return json_response(
        RepairSingleResponse(
            reply="done",
            data=RepairResponse.model_validate(repair),
        ),
    )


@repairs_bp.route("/repairs/<int:id>/disposal", methods=["POST"])
def api_record_repair_disposal(id: int):
    """
    Record disposal of a completed device
    ---
    operationId: recordRepairDisposal
    tags:
      - Repairs
    parameters:
      - name: id
        in: path
        required: true
        type: integer
    responses:
      200:
        description: Disposal recorded
        schema:
          $ref: '#/definitions/RepairSingleResponse'
      404:
        description: Repair not found
      409:
        description: Tracking disabled, repair not completed, or device already handed over
    """
    if not runtime_settings.load(runtime_settings.GENERAL).repair_handover_enabled:
        return error_response("Übergabeverfolgung ist deaktiviert", 409)
    repair = Repair.query.filter_by(id=id).with_for_update().first_or_404()
    try:
        repair_service.record_disposal(repair, current_user_id())
    except RepairRuleError as error:
        return error_response(error.message, error.status)
    db.session.commit()
    return json_response(
        RepairSingleResponse(reply="done", data=RepairResponse.model_validate(repair))
    )


@repairs_bp.route("/repairs/<int:id>/disposal", methods=["DELETE"])
def api_reset_repair_disposal(id: int):
    """
    Reset a disposal record so the device is ready for pickup again
    ---
    operationId: resetRepairDisposal
    tags:
      - Repairs
    parameters:
      - name: id
        in: path
        required: true
        type: integer
    responses:
      200:
        description: Disposal reset
        schema:
          $ref: '#/definitions/RepairSingleResponse'
      404:
        description: Repair not found
    """
    # Deliberately not gated on repair_handover_enabled (unlike the handover
    # reset): a disposal blocks reopening, so it must stay undoable after
    # tracking was switched off.
    repair = Repair.query.filter_by(id=id).with_for_update().first_or_404()
    repair_service.reset_disposal(repair, current_user_id())
    db.session.commit()
    return json_response(
        RepairSingleResponse(reply="done", data=RepairResponse.model_validate(repair))
    )


@repairs_bp.route("/repairs/<int:id>", methods=["DELETE"])
@admin_required
def api_delete_repair(id: int):
    """Delete a repair record and its associated files on disk.
    ---
    operationId: deleteRepair
    tags:
      - Repairs
    parameters:
      - name: id
        in: path
        required: true
        type: integer
        description: Repair ID
    responses:
      200:
        description: Success
        schema:
          $ref: '#/definitions/IdResponse'
      403:
        description: Admin only
      404:
        description: Repair not found
    """
    repair = Repair.query.get_or_404(id)
    db.session.delete(repair)
    db.session.commit()

    # Clean up unified stored files on disk.
    cleanup_repair_attachments(id)

    return json_response({"reply": "done", "id": id})


@repairs_bp.route("/repairs", methods=["POST"])
@validate_request(RepairCreate)
def api_create_repair(validated_data: RepairCreate):
    """
    Create a new repair record
    ---
    operationId: createRepair
    tags:
      - Repairs
    parameters:
      - name: body
        in: body
        required: true
        schema:
          $ref: '#/definitions/RepairCreate'
    responses:
      201:
        description: Repair record created successfully
        schema:
          $ref: '#/definitions/RepairCreateResponse'
      400:
        description: Bad request - missing required fields
      500:
        description: Internal server error
    """
    actor_id = current_user_id()
    try:
        repair = repair_service.create_repair(validated_data, actor_id)
    except RepairRuleError as error:
        db.session.rollback()
        return error_response(error.message, error.status)

    staged_path = None
    replaced_files = []
    try:
        if validated_data.unterschrift:
            try:
                version = pinned_version_for_role(
                    "disclaimer", validated_data.disclaimer_template_version_id
                )
                pdf_bytes = render_document_pdf(
                    version,
                    repair=repair,
                    signature=validated_data.unterschrift,
                    document_date=repair.datum,
                )
                _, staged_path, replaced_files = store_document_attachment(
                    repair=repair,
                    attachment_type="disclaimer",
                    pdf_bytes=pdf_bytes,
                    version=version,
                    uploaded_by_id=actor_id,
                )
            except (DocumentValidationError, LookupError) as exc:
                db.session.rollback()
                if staged_path:
                    staged_path.unlink(missing_ok=True)
                return error_response(str(exc))

        # Database rows and the generated attachment are one success boundary.
        db.session.commit()
    except Exception:
        # Remove the file written before the failure; the central error handler
        # rolls back, logs and answers 500.
        if staged_path:
            staged_path.unlink(missing_ok=True)
        raise
    cleanup_replaced_document_files(replaced_files)
    current_app.logger.info("Created repair record with ID: %s", repair.id)

    return json_response(
        RepairCreateResponse(
            reply="done",
            message=None,
            error=None,
            id=repair.id,
            data=RepairResponse.model_validate(repair),
        ),
        201,
    )


@repairs_bp.route("/repairs/<int:id>/disclaimer", methods=["POST"])
def api_upload_disclaimer(id: int):
    """Upload a pre-signed disclaimer PDF for a repair.
    ---
    operationId: uploadRepairDisclaimer
    tags:
      - Repairs
    consumes:
      - multipart/form-data
    parameters:
      - name: id
        in: path
        required: true
        type: integer
        description: Repair ID
      - name: file
        in: formData
        type: file
        required: true
        description: Signed disclaimer PDF
    responses:
      200:
        description: Disclaimer stored
        schema:
          $ref: '#/definitions/APIResponse'
      400:
        description: Missing or invalid PDF
    """
    staged_path = None
    try:
        repair = Repair.query.get_or_404(id)

        if "file" not in request.files:
            return error_response("No file provided")

        uploaded_file = request.files["file"]
        try:
            pdf_bytes = read_pdf_upload(uploaded_file)
        except DocumentValidationError as exc:
            return error_response(str(exc))

        _, staged_path, replaced_files = store_document_attachment(
            repair=repair,
            attachment_type="disclaimer",
            pdf_bytes=pdf_bytes,
            version=None,
            uploaded_by_id=current_user_id(),
            original_filename=secure_filename(uploaded_file.filename),
        )
        repair.unterschrift_haft = True
        db.session.commit()
        cleanup_replaced_document_files(replaced_files)
        current_app.logger.info("Uploaded disclaimer PDF stored for repair %s", id)
        return json_response({"reply": "done"})

    except Exception:
        # Remove the file written before the failure; the central error handler
        # rolls back, logs and answers 500.
        if staged_path:
            staged_path.unlink(missing_ok=True)
        raise


@repairs_bp.route("/repairs/<int:id>/disclaimer", methods=["GET"])
def api_get_disclaimer(id: int):
    """
    Download the signed disclaimer PDF for a repair
    ---
    operationId: getRepairDisclaimer
    tags:
      - Repairs
    parameters:
      - name: id
        in: path
        required: true
        type: integer
        description: Repair ID
    responses:
      200:
        description: Signed disclaimer PDF
      404:
        description: Repair or disclaimer not found
      500:
        description: Internal server error
    """
    Repair.query.get_or_404(id)
    attachment = latest_document_attachment(id, "disclaimer")
    pdf_path = attachment_path(id, attachment) if attachment else None
    if pdf_path and pdf_path.exists():
        return send_file(
            str(pdf_path),
            mimetype="application/pdf",
            as_attachment=True,
            download_name=f"disclaimer_{id}.pdf",
        )

    return error_response("No disclaimer available for this repair", 404)


@repairs_bp.route("/repairs/<int:id>/cancellation", methods=["POST"])
def api_create_or_upload_cancellation(id: int):
    """
    Generate a signed cancellation PDF from a base64 signature or upload a pre-signed PDF.
    ---
    operationId: createOrUploadRepairCancellation
    tags:
      - Repairs
    parameters:
      - name: id
        in: path
        required: true
        type: integer
        description: Repair ID
      - name: body
        in: body
        required: false
        description: Signature as PNG data URL (alternatively a multipart "file" with a signed PDF)
        schema:
          $ref: '#/definitions/RepairCancellationCreate'
    responses:
      201:
        description: Signed cancellation PDF stored
        schema:
          $ref: '#/definitions/APIResponse'
      400:
        description: Missing or invalid signature / file
      404:
        description: Repair not found
      500:
        description: Internal server error
    """
    staged_path = None
    try:
        repair = Repair.query.get_or_404(id)

        # Case 1: Multipart PDF upload
        if "file" in request.files:
            uploaded_file = request.files["file"]
            try:
                pdf_bytes = read_pdf_upload(uploaded_file)
            except DocumentValidationError as exc:
                return error_response(str(exc))
            _, staged_path, replaced_files = store_document_attachment(
                repair=repair,
                attachment_type="cancellation",
                pdf_bytes=pdf_bytes,
                version=None,
                uploaded_by_id=current_user_id(),
                original_filename=secure_filename(uploaded_file.filename),
            )
            db.session.commit()
            cleanup_replaced_document_files(replaced_files)
            current_app.logger.info("Uploaded cancellation PDF stored for repair %s", id)
            return json_response({"reply": "done"}, 201)

        # Case 2: JSON payload with base64 signature string
        payload, validation_error = parse_request(RepairCancellationCreate)
        if validation_error:
            return validation_error
        assert payload is not None
        try:
            version = pinned_version_for_role("cancellation", payload.template_version_id)
            pdf_bytes = render_document_pdf(
                version,
                repair=repair,
                signature=payload.signature,
                document_date=datetime.now(timezone.utc).date(),
            )
        except (DocumentValidationError, LookupError) as exc:
            return error_response(str(exc))
        _, staged_path, replaced_files = store_document_attachment(
            repair=repair,
            attachment_type="cancellation",
            pdf_bytes=pdf_bytes,
            version=version,
            uploaded_by_id=current_user_id(),
        )
        db.session.commit()
        cleanup_replaced_document_files(replaced_files)
        current_app.logger.info("Signed cancellation PDF stored for repair %s", id)
        return json_response({"reply": "done"}, 201)
    except Exception:
        # Remove the file written before the failure; the central error handler
        # rolls back, logs and answers 500.
        if staged_path:
            staged_path.unlink(missing_ok=True)
        raise


@repairs_bp.route("/repairs/<int:id>/cancellation", methods=["GET"])
def api_get_cancellation(id: int):
    """
    Download the signed cancellation PDF for a repair
    ---
    operationId: getRepairCancellation
    tags:
      - Repairs
    parameters:
      - name: id
        in: path
        required: true
        type: integer
        description: Repair ID
    responses:
      200:
        description: Signed cancellation PDF
      404:
        description: Repair or cancellation PDF not found
      500:
        description: Internal server error
    """
    Repair.query.get_or_404(id)
    attachment = latest_document_attachment(id, "cancellation")
    pdf_path = attachment_path(id, attachment) if attachment else None
    if pdf_path and pdf_path.exists():
        return send_file(
            str(pdf_path),
            mimetype="application/pdf",
            as_attachment=True,
            download_name=f"cancellation_{id}.pdf",
        )

    return error_response("No cancellation PDF available for this repair", 404)


@repairs_bp.route("/repairs/<int:id>/print-label", methods=["POST"])
def api_print_label(id: int):
    """
    Print a QR code label for a repair on a label printer.
    ---
    operationId: printRepairLabel
    tags:
      - Repairs
    parameters:
      - name: id
        in: path
        required: true
        type: integer
        description: ID of the repair to print a label for
      - name: body
        in: body
        required: false
        schema:
          type: object
          properties: {}
    responses:
      200:
        description: Label printed successfully
        schema:
          $ref: '#/definitions/APIResponse'
      404:
        description: Repair not found
      503:
        description: Label printer not enabled
      500:
        description: Print error
    """
    printer = runtime_settings.load(runtime_settings.LABEL_PRINTER)
    if not label_printer_ready(printer):
        return error_response("Label printer is not enabled", 503)
    repair = Repair.query.get_or_404(id)
    general = runtime_settings.load(runtime_settings.GENERAL)

    result = print_label(
        printer,
        repair_data=repair.to_dict(),
        # QR codes link to the public URL; without one, to the host of this request
        app_url=current_app.config["PUBLIC_URL"] or request.host_url.rstrip("/"),
        org_name=general.org_name,
        org_website=general.org_website,
    )

    status_code = 200 if result.get("reply") == "done" else 500
    return json_response(result, status_code)


@repairs_bp.route("/repairs/stats/timeline", methods=["GET"])
def api_repairs_timeline():
    """
    Get repair counts grouped by week and status for the last 12 months.
    ---
    operationId: getRepairsTimeline
    tags:
      - Repairs
    responses:
      200:
        description: Weekly repair counts per status
        schema:
          $ref: '#/definitions/RepairsTimelineResponse'
    """
    return json_response(RepairsTimelineResponse(data=weekly_status_timeline()))
