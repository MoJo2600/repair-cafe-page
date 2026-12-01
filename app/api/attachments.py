"""
Unified Repair Attachments API.

Storage layout: data/attachments/{repair_id}/{stored_filename}
where stored_filename is a UUID + original extension (guaranteed unique).
"""

import shutil
import uuid

import flask_login
from flask import Blueprint, current_app, request
from flask import send_file as flask_send_file
from werkzeug.utils import secure_filename

from app.api.responses import error_response, json_response
from app.auth.decorators import forbidden, may_delete
from app.extensions import db
from app.models import ATTACHMENT_TYPES, Repair, RepairAttachment, RepairLog
from app.schemas import RepairAttachmentResponse
from app.services import runtime_settings
from app.services.document_service import attachment_dir

attachments_bp = Blueprint("attachments", __name__)

# Allowed types with the extension used on disk. The type is detected from the
# file content; the client's Content-Type and file name are not trusted.
_ALLOWED_TYPES = {
    "image/jpeg": ".jpg",
    "image/png": ".png",
    "image/webp": ".webp",
    "image/heic": ".heic",
    "application/pdf": ".pdf",
    "video/mp4": ".mp4",
    "video/quicktime": ".mov",
    "video/webm": ".webm",
}
# Served inline; everything else is sent as a download.
_INLINE_TYPES = {"image/jpeg", "image/png", "image/webp"}
_HEIC_BRANDS = {b"heic", b"heix", b"heim", b"heis", b"hevc", b"hevx", b"mif1", b"msf1"}


def cleanup_repair_attachments(repair_id: int) -> None:
    """Remove all stored attachment files on disk for a repair."""
    attach_dir = attachment_dir(repair_id)
    if attach_dir.exists():
        try:
            shutil.rmtree(attach_dir)
        except OSError as oe:
            current_app.logger.warning(
                "Could not remove attachment directory %s: %s", attach_dir, oe
            )


def _make_stored_filename(content_type: str) -> str:
    """Return a UUID-based filename with the extension of the detected type."""
    return f"{uuid.uuid4().hex}{_ALLOWED_TYPES[content_type]}"


def _detect_type(head: bytes) -> str | None:
    """Return the allowed MIME type matching the file's magic bytes, or None."""
    if head.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if head.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if head[:4] == b"RIFF" and head[8:12] == b"WEBP":
        return "image/webp"
    if head.startswith(b"%PDF-"):
        return "application/pdf"
    if head.startswith(b"\x1a\x45\xdf\xa3"):
        return "video/webm"
    if head[4:8] == b"ftyp":
        brand = head[8:12]
        if brand in _HEIC_BRANDS:
            return "image/heic"
        if brand == b"qt  ":
            return "video/quicktime"
        if not brand.startswith(b"M4A") and not brand.startswith(b"M4B"):
            return "video/mp4"
    return None


# ---------------------------------------------------------------------------
# List attachments  GET /api/repairs/{repair_id}/attachments
# ---------------------------------------------------------------------------


@attachments_bp.route("/repairs/<int:repair_id>/attachments", methods=["GET"])
def api_list_repair_attachments(repair_id):
    """
    List all attachments for a repair
    ---
    operationId: listRepairAttachments
    tags:
      - Attachments
    parameters:
      - name: repair_id
        in: path
        required: true
        type: integer
      - name: attachment_type
        in: query
        required: false
        schema:
          type: string
          enum: [log_entry, device_photo, disclaimer, cancellation, misc]
      - name: log_id
        in: query
        required: false
        schema:
          type: integer
    responses:
      200:
        description: List of attachments
        schema:
          $ref: '#/definitions/RepairAttachmentListResponse'
      404:
        description: Repair not found
      500:
        description: Internal Server Error
    """
    repair = Repair.query.get(repair_id)
    if not repair:
        return error_response("Repair not found", 404)

    query = RepairAttachment.query.filter_by(repair_id=repair_id)

    attachment_type = request.args.get("attachment_type")
    if attachment_type:
        if attachment_type not in ATTACHMENT_TYPES:
            return error_response(
                f"Invalid attachment_type. Must be one of: {', '.join(ATTACHMENT_TYPES)}"
            )
        query = query.filter_by(attachment_type=attachment_type)

    log_id = request.args.get("log_id", type=int)
    if log_id is not None:
        query = query.filter_by(log_id=log_id)

    attachments = query.order_by(RepairAttachment.uploaded_at.asc()).all()

    data = [RepairAttachmentResponse.model_validate(a).model_dump(mode="json") for a in attachments]
    return json_response({"reply": "done", "data": data, "total": len(data)})


# ---------------------------------------------------------------------------
# Upload attachments  POST /api/repairs/{repair_id}/attachments
# ---------------------------------------------------------------------------


@attachments_bp.route("/repairs/<int:repair_id>/attachments", methods=["POST"])
def api_upload_repair_attachments(repair_id):
    """
    Upload one or more files to a repair
    ---
    operationId: uploadRepairAttachments
    tags:
      - Attachments
    consumes:
      - multipart/form-data
    parameters:
      - name: repair_id
        in: path
        required: true
        type: integer
      - name: files
        in: formData
        type: array
        items:
          type: file
        required: true
        description: One or more files to upload
      - name: attachment_type
        in: formData
        type: string
        required: false
        description: "Attachment type: log_entry, device_photo, disclaimer, cancellation, misc (default: misc). device_photo takes exactly one image and replaces the previous device photo."
      - name: log_id
        in: formData
        type: integer
        required: false
        description: Link to a repair log entry
      - name: uploaded_by_id
        in: formData
        type: integer
        required: false
        description: User ID of the uploader
    responses:
      201:
        description: Attachments uploaded successfully
        schema:
          $ref: '#/definitions/RepairAttachmentListResponse'
      400:
        description: Validation error
      404:
        description: Repair not found
      500:
        description: Internal Server Error
    """
    repair = Repair.query.get(repair_id)
    if not repair:
        return error_response("Repair not found", 404)

    files = request.files.getlist("files")
    if not files or all(f.filename == "" for f in files):
        return error_response("No files provided")

    attachment_type = request.form.get("attachment_type", "misc")
    if attachment_type not in ATTACHMENT_TYPES:
        return error_response(
            f"Invalid attachment_type. Must be one of: {', '.join(ATTACHMENT_TYPES)}"
        )

    log_id_raw = request.form.get("log_id")
    log_id: int | None = None
    if log_id_raw:
        log_id = int(log_id_raw)
        log = RepairLog.query.get(log_id)
        if not log or log.repair_id != repair_id:
            return error_response("Log entry not found for this repair", 404)

    uploaded_by_id: int | None = None
    if flask_login.current_user.is_authenticated:
        uploaded_by_id = flask_login.current_user.id
    else:
        uploaded_by_id_raw = request.form.get("uploaded_by_id")
        if uploaded_by_id_raw:
            uploaded_by_id = int(uploaded_by_id_raw)

    dest_dir = attachment_dir(repair_id)
    dest_dir.mkdir(parents=True, exist_ok=True)

    # Check every file before saving any, so a rejected upload stores nothing.
    uploads = []
    for f in files:
        if f.filename == "":
            continue
        ct = _detect_type(f.stream.read(16))
        f.stream.seek(0)
        if ct is None:
            return error_response(
                "File type not allowed (JPEG, PNG, WebP, HEIC, PDF, MP4, MOV, WebM)"
            )
        uploads.append((f, ct))

    # A device has exactly one photo; more photos belong to log entries
    if attachment_type == "device_photo" and (
        len(uploads) != 1 or not uploads[0][1].startswith("image/")
    ):
        return error_response("Exactly one image is allowed as device photo")
    replaced = (
        RepairAttachment.query.filter_by(repair_id=repair_id, attachment_type="device_photo").all()
        if attachment_type == "device_photo"
        else []
    )
    for old in replaced:
        db.session.delete(old)

    max_mb = runtime_settings.load(runtime_settings.UPLOADS).attachment_max_mb
    created = []
    saved_paths = []
    for f, ct in uploads:
        original = secure_filename(f.filename)
        stored = _make_stored_filename(ct)
        dest_path = dest_dir / stored

        f.save(str(dest_path))
        saved_paths.append(dest_path)
        size = dest_path.stat().st_size

        if size > max_mb * 1024 * 1024:
            db.session.rollback()
            for path in saved_paths:
                path.unlink(missing_ok=True)
            return error_response(f"File too large (max {max_mb} MB)")

        attachment = RepairAttachment(
            repair_id=repair_id,
            log_id=log_id,
            attachment_type=attachment_type,
            original_filename=original,
            stored_filename=stored,
            content_type=ct,
            size=size,
            uploaded_by_id=uploaded_by_id,
        )
        db.session.add(attachment)
        created.append(attachment)

    db.session.commit()
    # Remove replaced files only once the database change is committed
    for old in replaced:
        (dest_dir / old.stored_filename).unlink(missing_ok=True)

    data = [RepairAttachmentResponse.model_validate(a).model_dump(mode="json") for a in created]
    return json_response({"reply": "done", "data": data, "total": len(data)}, 201)


# ---------------------------------------------------------------------------
# Serve attachment  GET /api/repairs/{repair_id}/attachments/{attachment_id}
# ---------------------------------------------------------------------------


@attachments_bp.route("/repairs/<int:repair_id>/attachments/<int:attachment_id>", methods=["GET"])
def api_get_repair_attachment(repair_id, attachment_id):
    """
    Download / serve a single attachment file
    ---
    operationId: getRepairAttachment
    tags:
      - Attachments
    parameters:
      - name: repair_id
        in: path
        required: true
        type: integer
      - name: attachment_id
        in: path
        required: true
        type: integer
    responses:
      200:
        description: File contents
      404:
        description: Attachment not found
      500:
        description: Internal Server Error
    """
    attachment = RepairAttachment.query.filter_by(id=attachment_id, repair_id=repair_id).first()
    if not attachment:
        return error_response("Attachment not found", 404)

    file_path = attachment_dir(repair_id) / attachment.stored_filename
    if not file_path.exists():
        return error_response("File not found on disk", 404)

    # Older rows hold the client-supplied type; serve anything unexpected
    # as an opaque download.
    content_type = attachment.content_type
    if content_type not in _ALLOWED_TYPES:
        content_type = "application/octet-stream"
    response = flask_send_file(
        str(file_path),
        mimetype=content_type,
        as_attachment=content_type not in _INLINE_TYPES,
        download_name=attachment.original_filename,
    )
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Content-Security-Policy"] = "sandbox"
    return response


# ---------------------------------------------------------------------------
# Delete attachment  DELETE /api/repairs/{repair_id}/attachments/{attachment_id}
# ---------------------------------------------------------------------------


@attachments_bp.route(
    "/repairs/<int:repair_id>/attachments/<int:attachment_id>", methods=["DELETE"]
)
def api_delete_repair_attachment(repair_id, attachment_id):
    """
    Delete a repair attachment (record + file on disk)
    ---
    operationId: deleteRepairAttachment
    tags:
      - Attachments
    parameters:
      - name: repair_id
        in: path
        required: true
        type: integer
      - name: attachment_id
        in: path
        required: true
        type: integer
    responses:
      200:
        description: Attachment deleted
        schema:
          $ref: '#/definitions/APIResponse'
      403:
        description: Not an admin and not the creator
      404:
        description: Attachment not found
      500:
        description: Internal Server Error
    """
    attachment = RepairAttachment.query.filter_by(id=attachment_id, repair_id=repair_id).first()
    if not attachment:
        return error_response("Attachment not found", 404)
    if attachment.attachment_type in {"disclaimer", "cancellation"}:
        if not flask_login.current_user.is_admin:
            return forbidden("Only admins can delete customer documents")
    elif not may_delete(attachment.uploaded_by_id):
        return forbidden("Only admins can delete other users' attachments")

    file_path = attachment_dir(repair_id) / attachment.stored_filename
    try:
        file_path.unlink(missing_ok=True)
    except OSError as oe:
        current_app.logger.warning(f"Could not delete file {file_path}: {oe}")

    db.session.delete(attachment)
    db.session.commit()

    return json_response({"reply": "done", "message": "Attachment deleted"})
