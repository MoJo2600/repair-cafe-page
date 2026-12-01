"""
Configuration API endpoint.
Reads dropdown data from the settings DB table (replaces dropdown_data.yaml).
"""

import io
from pathlib import Path
from typing import Any, Callable

from flask import Blueprint, current_app, request, send_file
from PIL import Image, UnidentifiedImageError
from pydantic import BaseModel, ValidationError

from app.api.responses import error_response, json_response
from app.auth.decorators import admin_required, public_endpoint
from app.auth.oidc import check_discovery, oidc_enabled, oidc_settings
from app.extensions import db
from app.models import SETTING_REPAIR_TYPE, SETTING_TEST_DEVICE, Setting
from app.schemas import (
    AppConfigResponse,
    AppConfigUpdate,
    FeaturesResponse,
    LabelPrinterSettingsUpdate,
    OidcSettings,
    OidcSettingsResponse,
    OidcSettingsUpdate,
    OidcTestRequest,
    PinModeChange,
    PinModeResponse,
    PruefgeraetResponse,
    SecuritySettingsUpdate,
    UploadSettings,
    UploadSettingsUpdate,
    WorkshopNetworkResponse,
    WorkshopNetworkSettingsUpdate,
)
from app.services import pin_service, runtime_settings
from app.services.label_service import label_printer_ready
from app.services.login_rate_limit import client_ip
from app.services.workshop_network import is_workshop_request
from app.validation import parse_request, validation_error_response

config_bp = Blueprint("config", __name__)

_LOGO_DEFAULT = Path(__file__).parent.parent / "static" / "logo.jpg"


def _get_logo_store() -> Path:
    return Path(current_app.config["DATA_DIR"]) / "logo.png"


_CELEBRATION_SOUND_DEFAULT = Path(__file__).parent.parent / "static" / "fanfare.mp3"


def _get_celebration_sound_store() -> Path:
    return Path(current_app.config["DATA_DIR"]) / "celebration.mp3"


def _is_mp3(head: bytes) -> bool:
    """MP3 with an ID3 tag, or starting directly with an MPEG audio frame header."""
    if head.startswith(b"ID3"):
        return True
    return len(head) >= 2 and head[0] == 0xFF and (head[1] & 0xE0) == 0xE0


@config_bp.route("/config/dropdowns", methods=["GET"])
def get_dropdown_config():
    """
    Get dropdown configuration data from DB.
    ---
    operationId: getDropdownConfig
    tags:
      - Configuration
    responses:
      200:
        description: Dropdown configuration data keyed by English category name
        schema:
          $ref: '#/definitions/DropdownConfigResponse'
    """
    repair_types = (
        Setting.query.filter_by(category=SETTING_REPAIR_TYPE, is_active=True)
        .order_by(Setting.sort_order, Setting.name)
        .all()
    )
    result = {
        "repair_type": [{"id": s.id, "name": s.name} for s in repair_types],
    }
    return json_response(result)


@config_bp.route("/config/pruefgeraete", methods=["GET"])
def get_pruefgeraete():
    """
    Get list of testing devices (Prüfgeräte) from DB.
    ---
    operationId: getPruefgeraete
    tags:
      - Configuration
    responses:
      200:
        description: List of testing devices with name and serial_number
        schema:
          type: array
          items:
            $ref: '#/definitions/PruefgeraetResponse'
    """
    devices = (
        Setting.query.filter_by(category=SETTING_TEST_DEVICE, is_active=True)
        .order_by(Setting.sort_order, Setting.name)
        .all()
    )
    result = [PruefgeraetResponse.model_validate(s).model_dump(mode="json") for s in devices]
    return json_response(result)


@config_bp.route("/config/logo", methods=["GET"])
@public_endpoint
def get_logo():
    """
    Serve the active logo image.
    Falls back to the bundled default when no custom logo has been uploaded.
    ---
    operationId: getLogo
    tags:
      - Configuration
    produces:
      - image/png
      - image/jpeg
    responses:
      200:
        description: Logo image
      404:
        description: No logo available
    """
    logo_store = _get_logo_store()
    if logo_store.exists():
        return send_file(str(logo_store), mimetype="image/png")
    if _LOGO_DEFAULT.exists():
        return send_file(str(_LOGO_DEFAULT), mimetype="image/jpeg")
    return error_response("No logo configured", 404)


@config_bp.route("/config/logo", methods=["POST"])
@admin_required
def upload_logo():
    """
    Upload and activate a new logo image (admin only).
    Accepts PNG or JPEG. The image is validated and stored as PNG.
    Takes effect immediately without a server restart.
    ---
    operationId: uploadLogo
    tags:
      - Configuration
    consumes:
      - multipart/form-data
    parameters:
      - name: file
        in: formData
        type: file
        required: true
        description: PNG or JPEG image file
    responses:
      200:
        description: Logo replaced successfully
        schema:
          $ref: '#/definitions/APIResponse'
      400:
        description: Invalid or missing file
    """
    if "file" not in request.files:
        return error_response("No file provided")

    uploaded_file = request.files["file"]
    if not uploaded_file.filename:
        return error_response("No filename provided")

    allowed_extensions = {".png", ".jpg", ".jpeg"}
    suffix = Path(uploaded_file.filename).suffix.lower()
    if suffix not in allowed_extensions:
        return error_response("Only PNG and JPEG images are accepted")

    image_bytes = uploaded_file.read()

    try:
        img = Image.open(io.BytesIO(image_bytes))
        img.verify()  # Raises on invalid/truncated image data
    except (UnidentifiedImageError, Exception):
        return error_response("Uploaded file is not a valid image")

    # Re-open after verify() (verify() exhausts the stream/resets internal state)
    img = Image.open(io.BytesIO(image_bytes)).convert("RGBA")
    # Convert to RGB before saving as PNG (RGBA is fine for PNG, but avoids
    # issues if someone later tries to use it in a JPEG context)
    out = io.BytesIO()
    img.save(out, format="PNG")

    logo_store = _get_logo_store()
    logo_store.parent.mkdir(parents=True, exist_ok=True)
    logo_store.write_bytes(out.getvalue())
    current_app.logger.info("Logo replaced via admin upload")

    return json_response({"reply": "done"})


# ── Celebration sound ──────────────────────────────────────────────────────


@config_bp.route("/config/celebration-sound", methods=["GET"])
@public_endpoint
def get_celebration_sound():
    """
    Serve the MP3 played when a repair succeeds.
    Public because the lock screen dashboard celebrates too.
    Falls back to the bundled fanfare when no custom sound has been uploaded.
    ---
    operationId: getCelebrationSound
    tags:
      - Configuration
    produces:
      - audio/mpeg
    responses:
      200:
        description: MP3 audio
    """
    store = _get_celebration_sound_store()
    path = store if store.exists() else _CELEBRATION_SOUND_DEFAULT
    response = send_file(str(path), mimetype="audio/mpeg")
    response.headers["X-Content-Type-Options"] = "nosniff"
    return response


@config_bp.route("/config/celebration-sound", methods=["POST"])
@admin_required
def upload_celebration_sound():
    """
    Upload and activate a custom celebration sound (admin only).
    Accepts an MP3 file of at most 2 MB. Takes effect on the next page load.
    ---
    operationId: uploadCelebrationSound
    tags:
      - Configuration
    consumes:
      - multipart/form-data
    parameters:
      - name: file
        in: formData
        type: file
        required: true
        description: MP3 file (max. 2 MB)
    responses:
      200:
        description: Sound replaced successfully
        schema:
          $ref: '#/definitions/APIResponse'
      400:
        description: Invalid or missing file
    """
    uploaded_file = request.files.get("file")
    if uploaded_file is None or not uploaded_file.filename:
        return error_response("No file provided")

    max_mb = runtime_settings.load(runtime_settings.UPLOADS).celebration_sound_max_mb
    data = uploaded_file.read(max_mb * 1024 * 1024 + 1)
    if len(data) > max_mb * 1024 * 1024:
        return error_response(f"The file is larger than {max_mb} MB")
    if not _is_mp3(data[:4]):
        return error_response("Only MP3 files are accepted")

    store = _get_celebration_sound_store()
    store.parent.mkdir(parents=True, exist_ok=True)
    store.write_bytes(data)
    current_app.logger.info("Celebration sound replaced via admin upload")
    return json_response({"reply": "done"})


@config_bp.route("/config/celebration-sound", methods=["DELETE"])
@admin_required
def reset_celebration_sound():
    """
    Remove the custom celebration sound and go back to the bundled fanfare (admin only).
    ---
    operationId: resetCelebrationSound
    tags:
      - Configuration
    responses:
      200:
        description: Default sound active again
        schema:
          $ref: '#/definitions/APIResponse'
    """
    _get_celebration_sound_store().unlink(missing_ok=True)
    current_app.logger.info("Celebration sound reset to the default")
    return json_response({"reply": "done"})


# ── Runtime settings (app_config table, see services/runtime_settings.py) ──


def _settings_response(group: runtime_settings.SettingsGroup):
    return json_response(runtime_settings.load(group).model_dump())


def _update_settings(
    group: runtime_settings.SettingsGroup,
    update_model: type[BaseModel],
    respond: Callable[[], dict] | None = None,
    check: Callable[[Any], str | None] | None = None,
):
    """
    PUT handler body: validate, store the sent fields, return the whole group.
    check(merged settings) may refuse the result with a message (400).
    """
    body, err = parse_request(update_model)
    if err:
        return err
    assert body is not None
    try:
        merged = runtime_settings.save(group, body)
    except ValidationError as error:
        db.session.rollback()
        return validation_error_response(error)
    problem = check(merged) if check else None
    if problem:
        db.session.rollback()
        return error_response(problem, 400)
    db.session.commit()
    return json_response(respond()) if respond else _settings_response(group)


def _app_config_response() -> dict:
    general = runtime_settings.load(runtime_settings.GENERAL)
    return AppConfigResponse(
        **general.model_dump(), public_url=current_app.config["PUBLIC_URL"]
    ).model_dump()


@config_bp.route("/config/app-config", methods=["GET"])
def get_app_config():
    """
    Get the general settings (organisation, optional features) and the public URL.
    ---
    operationId: getAppConfig
    tags:
      - Configuration
    responses:
      200:
        description: Current general settings
        schema:
          $ref: '#/definitions/AppConfigResponse'
    """
    return json_response(_app_config_response())


@config_bp.route("/config/app-config", methods=["PUT"])
@admin_required
def update_app_config():
    """
    Update the general settings (admin only); omitted fields stay unchanged.
    ---
    operationId: updateAppConfig
    tags:
      - Configuration
    parameters:
      - in: body
        name: body
        required: true
        schema:
          $ref: '#/definitions/AppConfigUpdate'
    responses:
      200:
        description: Updated general settings
        schema:
          $ref: '#/definitions/AppConfigResponse'
      400:
        description: Invalid request body
    """
    return _update_settings(runtime_settings.GENERAL, AppConfigUpdate, _app_config_response)


@config_bp.route("/config/label-printer", methods=["GET"])
@admin_required
def get_label_printer_settings():
    """
    Get the label printer settings (admin only).
    ---
    operationId: getLabelPrinterSettings
    tags:
      - Configuration
    responses:
      200:
        description: Current label printer settings
        schema:
          $ref: '#/definitions/LabelPrinterSettings'
    """
    return _settings_response(runtime_settings.LABEL_PRINTER)


@config_bp.route("/config/label-printer", methods=["PUT"])
@admin_required
def update_label_printer_settings():
    """
    Update the label printer settings (admin only); omitted fields stay unchanged.
    ---
    operationId: updateLabelPrinterSettings
    tags:
      - Configuration
    parameters:
      - in: body
        name: body
        required: true
        schema:
          $ref: '#/definitions/LabelPrinterSettingsUpdate'
    responses:
      200:
        description: Updated label printer settings
        schema:
          $ref: '#/definitions/LabelPrinterSettings'
      400:
        description: Invalid request body
    """
    return _update_settings(runtime_settings.LABEL_PRINTER, LabelPrinterSettingsUpdate)


@config_bp.route("/config/security", methods=["GET"])
@admin_required
def get_security_settings():
    """
    Get the limits for wrong PINs and failed password logins (admin only).
    ---
    operationId: getSecuritySettings
    tags:
      - Configuration
    responses:
      200:
        description: Current security settings
        schema:
          $ref: '#/definitions/SecuritySettings'
    """
    return _settings_response(runtime_settings.SECURITY)


@config_bp.route("/config/security", methods=["PUT"])
@admin_required
def update_security_settings():
    """
    Update the limits for wrong PINs and failed password logins (admin only).
    ---
    operationId: updateSecuritySettings
    tags:
      - Configuration
    parameters:
      - in: body
        name: body
        required: true
        schema:
          $ref: '#/definitions/SecuritySettingsUpdate'
    responses:
      200:
        description: Updated security settings
        schema:
          $ref: '#/definitions/SecuritySettings'
      400:
        description: Invalid request body or value out of range
    """
    return _update_settings(runtime_settings.SECURITY, SecuritySettingsUpdate)


def _oidc_response() -> dict:
    settings = oidc_settings()
    public_url = current_app.config["PUBLIC_URL"]
    return OidcSettingsResponse(
        **settings.model_dump(exclude={"client_secret"}),
        client_secret_set=bool(settings.client_secret),
        redirect_uri=f"{public_url}/api/auth/oidc/callback" if public_url else "",
        active=oidc_enabled(settings),
    ).model_dump()


def _oidc_problem(settings: OidcSettings) -> str | None:
    """SSO can only be switched on when the login would work."""
    if not settings.enabled:
        return None
    required = (
        ("Issuer", settings.issuer),
        ("Client-ID", settings.client_id),
        ("Client-Secret", settings.client_secret),
    )
    missing = [label for label, value in required if not value]
    if missing:
        return "Zum Aktivieren fehlt: " + ", ".join(missing)
    if not current_app.config["PUBLIC_URL"]:
        return "PUBLIC_URL ist nicht gesetzt; ohne sie ist keine SSO-Anmeldung möglich"
    return None


@config_bp.route("/config/oidc", methods=["GET"])
@admin_required
def get_oidc_settings():
    """
    Get the SSO (OIDC) settings without the client secret (admin only).
    ---
    operationId: getOidcSettings
    tags:
      - Configuration
    responses:
      200:
        description: Current SSO settings
        schema:
          $ref: '#/definitions/OidcSettingsResponse'
    """
    return json_response(_oidc_response())


@config_bp.route("/config/oidc", methods=["PUT"])
@admin_required
def update_oidc_settings():
    """
    Update the SSO (OIDC) settings (admin only); omitted fields stay unchanged.
    An omitted client_secret keeps the stored one.
    ---
    operationId: updateOidcSettings
    tags:
      - Configuration
    parameters:
      - in: body
        name: body
        required: true
        schema:
          $ref: '#/definitions/OidcSettingsUpdate'
    responses:
      200:
        description: Updated SSO settings
        schema:
          $ref: '#/definitions/OidcSettingsResponse'
      400:
        description: Invalid value, or SSO switched on while incomplete
    """
    return _update_settings(
        runtime_settings.OIDC, OidcSettingsUpdate, _oidc_response, _oidc_problem
    )


@config_bp.route("/config/oidc/test", methods=["POST"])
@admin_required
def test_oidc_provider():
    """
    Fetch the provider's discovery document for an issuer (admin only).
    ---
    operationId: testOidcProvider
    tags:
      - Configuration
    parameters:
      - in: body
        name: body
        required: true
        schema:
          $ref: '#/definitions/OidcTestRequest'
    responses:
      200:
        description: Check result (ok is false when the provider was not usable)
        schema:
          $ref: '#/definitions/OidcTestResponse'
      400:
        description: Invalid issuer URL
    """
    body, err = parse_request(OidcTestRequest)
    if err:
        return err
    assert body is not None
    return json_response(check_discovery(body.issuer.strip()).model_dump())


def _uploads_problem(settings: UploadSettings) -> str | None:
    if settings.request_max_mb < settings.attachment_max_mb:
        return "Eine Upload-Anfrage muss mindestens so groß sein dürfen wie ein Anhang"
    return None


@config_bp.route("/config/uploads", methods=["GET"])
@admin_required
def get_upload_settings():
    """
    Get the upload size limits (admin only).
    ---
    operationId: getUploadSettings
    tags:
      - Configuration
    responses:
      200:
        description: Current upload limits
        schema:
          $ref: '#/definitions/UploadSettings'
    """
    return _settings_response(runtime_settings.UPLOADS)


@config_bp.route("/config/uploads", methods=["PUT"])
@admin_required
def update_upload_settings():
    """
    Update the upload size limits (admin only); omitted fields stay unchanged.
    ---
    operationId: updateUploadSettings
    tags:
      - Configuration
    parameters:
      - in: body
        name: body
        required: true
        schema:
          $ref: '#/definitions/UploadSettingsUpdate'
    responses:
      200:
        description: Updated upload limits
        schema:
          $ref: '#/definitions/UploadSettings'
      400:
        description: Invalid value
    """
    return _update_settings(runtime_settings.UPLOADS, UploadSettingsUpdate, check=_uploads_problem)


def _workshop_network_response() -> dict:
    settings = runtime_settings.load(runtime_settings.WORKSHOP_NETWORK)
    return WorkshopNetworkResponse(
        **settings.model_dump(),
        current_ip=client_ip(),
        current_is_workshop=is_workshop_request(settings),
    ).model_dump()


@config_bp.route("/config/workshop-network", methods=["GET"])
@admin_required
def get_workshop_network_settings():
    """
    Get how requests from the workshop network are recognized (admin only).
    ---
    operationId: getWorkshopNetworkSettings
    tags:
      - Configuration
    responses:
      200:
        description: Current settings and the classification of this request
        schema:
          $ref: '#/definitions/WorkshopNetworkResponse'
    """
    return json_response(_workshop_network_response())


@config_bp.route("/config/workshop-network", methods=["PUT"])
@admin_required
def update_workshop_network_settings():
    """
    Update how requests from the workshop network are recognized (admin only).
    ---
    operationId: updateWorkshopNetworkSettings
    tags:
      - Configuration
    parameters:
      - in: body
        name: body
        required: true
        schema:
          $ref: '#/definitions/WorkshopNetworkSettingsUpdate'
    responses:
      200:
        description: Updated settings and the classification of this request
        schema:
          $ref: '#/definitions/WorkshopNetworkResponse'
      400:
        description: Invalid IP range
    """
    return _update_settings(
        runtime_settings.WORKSHOP_NETWORK,
        WorkshopNetworkSettingsUpdate,
        _workshop_network_response,
    )


def _pin_mode_response() -> dict:
    return PinModeResponse(
        mode=pin_service.pin_mode(),
        pin_count=pin_service.count_pins(),
        oidc_enabled=oidc_enabled(),
    ).model_dump()


@config_bp.route("/config/pin-mode", methods=["GET"])
@admin_required
def get_pin_mode():
    """
    Get the PIN mode and how many PINs a change would delete (admin only).
    ---
    operationId: getPinMode
    tags:
      - Configuration
    responses:
      200:
        description: Current PIN mode
        schema:
          $ref: '#/definitions/PinModeResponse'
    """
    return json_response(_pin_mode_response())


@config_bp.route("/config/pin-mode", methods=["PUT"])
@admin_required
def update_pin_mode():
    """
    Switch the PIN mode (admin only). Deletes ALL stored PINs.
    ---
    operationId: updatePinMode
    tags:
      - Configuration
    parameters:
      - in: body
        name: body
        required: true
        schema:
          $ref: '#/definitions/PinModeChange'
    responses:
      200:
        description: New PIN mode
        schema:
          $ref: '#/definitions/PinModeResponse'
      400:
        description: Invalid request or deletion not confirmed
      409:
        description: Mode changed meanwhile, or SSO is not configured for mode oidc
    """
    body, err = parse_request(PinModeChange)
    if err:
        return err
    assert body is not None
    if body.mode == "oidc" and body.current_mode != "oidc" and not oidc_enabled():
        return error_response(
            "SSO ist nicht eingerichtet; PINs können nicht vom Anbieter kommen", 409
        )
    try:
        deleted = pin_service.change_pin_mode(body.mode, body.current_mode)
    except pin_service.PinError as error:
        return error_response(str(error), error.status)
    current_app.logger.info("PIN mode set to %s by admin (%d PINs deleted)", body.mode, deleted)
    return json_response(_pin_mode_response())


@config_bp.route("/config/features", methods=["GET"])
def get_features():
    """
    Return which optional features are switched on and fully configured.
    ---
    operationId: getFeatures
    tags:
      - Configuration
    responses:
      200:
        description: Feature flags
        schema:
          $ref: '#/definitions/FeaturesResponse'
    """
    return json_response(
        FeaturesResponse(
            label_printer=label_printer_ready(
                runtime_settings.load(runtime_settings.LABEL_PRINTER)
            ),
            repair_handover=runtime_settings.load(runtime_settings.GENERAL).repair_handover_enabled,
        ).model_dump(),
    )
