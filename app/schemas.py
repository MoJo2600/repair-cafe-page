"""
Pydantic schemas for request validation and response serialization
"""

import ipaddress
from datetime import date, datetime
from typing import Annotated, Literal, Optional

import email_validator
from pydantic import (
    BaseModel,
    ConfigDict,
    EmailStr,
    Field,
    create_model,
    field_validator,
    model_validator,
)
from pydantic.fields import FieldInfo
from pydantic.functional_serializers import PlainSerializer

# Workshop installations use local mail domains (the generated admin is
# admin@repaircafe.local). email-validator rejects ".local" as a special-use name,
# so every save of such a user or customer failed; its README suggests removing the
# name from this list to allow it.
if "local" in email_validator.SPECIAL_USE_DOMAIN_NAMES:
    email_validator.SPECIAL_USE_DOMAIN_NAMES.remove("local")

from app.domain.repair_status import (
    OPEN,
    STATUS_DETAILS,
    STATUSES_REQUIRING_DETAIL,
    RepairStatus,
)
from app.models import SettingCategory

# Datetime type that always serializes as UTC ISO-8601 with 'Z' suffix.
# Use for all created_at / updated_at fields in response schemas so the
# browser correctly interprets the value as UTC instead of local time.
UtcDatetime = Annotated[
    datetime,
    PlainSerializer(
        lambda v: v.strftime("%Y-%m-%dT%H:%M:%S") + "Z",
        return_type=str,
        when_used="json",
    ),
]


# ---------------------------------------------------------------------------
# Shared validator helpers (used by multiple schema classes)
# ---------------------------------------------------------------------------


def _parse_date_value(value, allow_none: bool = False):
    """Parse a date from string, date, or datetime.  Used as a field validator."""
    if value is None:
        return None if allow_none else value
    if isinstance(value, str):
        try:
            return datetime.fromisoformat(value.replace("Z", "+00:00")).date()
        except ValueError:
            pass
        for fmt in ["%Y-%m-%d", "%d.%m.%Y", "%d/%m/%Y"]:
            try:
                return datetime.strptime(value, fmt).date()
            except ValueError:
                continue
        raise ValueError(f"Unable to parse date: {value}")
    return value


def _empty_string_to_none(value):
    """Convert empty / blank strings to None for optional fields."""
    if value == "" or (isinstance(value, str) and not value.strip()):
        return None
    return value


# ---------------------------------------------------------------------------
# User (Reparateur) schemas
# ---------------------------------------------------------------------------


class UserCreate(BaseModel):
    """Schema for creating a new user."""

    username: str = Field(..., min_length=1, max_length=100)
    vorname: str = Field(..., min_length=1, max_length=100)
    nachname: str = Field(..., min_length=1, max_length=100)
    email: EmailStr = Field(..., max_length=100)
    password: str = Field(..., min_length=8)
    is_admin: bool = False
    is_active: bool = True
    is_approved: bool = True

    model_config = ConfigDict(from_attributes=True)


class UserUpdate(BaseModel):
    """Schema for updating an existing user (all fields optional)."""

    username: Optional[str] = Field(None, min_length=1, max_length=100)
    vorname: Optional[str] = Field(None, min_length=1, max_length=100)
    nachname: Optional[str] = Field(None, min_length=1, max_length=100)
    email: Optional[EmailStr] = Field(None, max_length=100)
    password: Optional[str] = Field(None, min_length=8)
    is_admin: Optional[bool] = None
    is_active: Optional[bool] = None
    is_approved: Optional[bool] = None

    model_config = ConfigDict(from_attributes=True)


class UserResponse(BaseModel):
    """Schema for user responses — never includes the password hash."""

    id: int
    username: str
    vorname: Optional[str] = None
    nachname: Optional[str] = None
    email: str
    is_admin: bool
    is_active: bool
    is_approved: bool
    is_oidc: bool
    created_at: UtcDatetime

    model_config = ConfigDict(from_attributes=True)


class LoginRequest(BaseModel):
    """Schema for login credentials."""

    username: str = Field(..., min_length=1, max_length=100)
    password: str = Field(..., min_length=1)

    model_config = ConfigDict(from_attributes=True)


class RegistrationRequest(BaseModel):
    """Public local-account registration request."""

    username: str = Field(..., min_length=1, max_length=100)
    vorname: str = Field(..., min_length=1, max_length=100)
    nachname: str = Field(..., min_length=1, max_length=100)
    email: EmailStr = Field(..., max_length=100)
    password: str = Field(..., min_length=8)

    @field_validator("username", "vorname", "nachname", mode="before")
    @classmethod
    def strip_name_fields(cls, value):
        return value.strip() if isinstance(value, str) else value

    @field_validator("email", mode="before")
    @classmethod
    def normalize_email(cls, value):
        return value.strip().lower() if isinstance(value, str) else value

    model_config = ConfigDict(extra="forbid")


class RegistrationResponse(BaseModel):
    """Response after registering an account awaiting approval."""

    reply: str = Field(..., description="Response status (done, error)")
    message: str
    pending_approval: bool = True


class ProfileUpdate(BaseModel):
    """Authenticated self-service profile changes."""

    username: Optional[str] = Field(None, min_length=1, max_length=100)
    vorname: Optional[str] = Field(None, min_length=1, max_length=100)
    nachname: Optional[str] = Field(None, min_length=1, max_length=100)
    email: Optional[EmailStr] = Field(None, max_length=100)

    @field_validator("username", "vorname", "nachname", mode="before")
    @classmethod
    def strip_name_fields(cls, value):
        return value.strip() if isinstance(value, str) else value

    @field_validator("email", mode="before")
    @classmethod
    def normalize_email(cls, value):
        return value.strip().lower() if isinstance(value, str) else value

    model_config = ConfigDict(extra="forbid")


class AuthConfigResponse(BaseModel):
    oidc_enabled: bool
    registration_enabled: bool


class PinStatusResponse(BaseModel):
    mode: Literal["local", "oidc"]
    has_pin: bool
    can_generate: bool


class PinGenerateRequest(BaseModel):
    replace: bool = False

    model_config = ConfigDict(extra="forbid", strict=True)


class PinGeneratedResponse(BaseModel):
    pin_code: str = Field(..., pattern=r"^[0-9]{6}$")


class PinSessionStatusResponse(BaseModel):
    eligible: bool
    locked: bool
    pin_unlock_available: bool = True
    auto_lock_enabled: bool = Field(False, description="Idle auto-lock active for this session")
    idle_timeout_seconds: int = Field(60, description="Seconds without activity until auto-lock")
    user: Optional[UserResponse] = None


class PinAutoLockRequest(BaseModel):
    enabled: bool


class PinUnlockRequest(BaseModel):
    pin_code: str = Field(..., pattern=r"^[0-9]{6}$")

    model_config = ConfigDict(extra="forbid", strict=True)


class PinSessionActionResponse(BaseModel):
    locked: bool


class AuthResponse(BaseModel):
    """Response for login and /me endpoints — wraps UserResponse."""

    reply: str = Field(..., description="Response status (done, error)")
    data: Optional[UserResponse] = Field(None, description="Authenticated user data")
    error: Optional[str] = Field(None, description="Error message if reply is error")

    model_config = ConfigDict(from_attributes=True)


# ---------------------------------------------------------------------------
# Customer schemas
# ---------------------------------------------------------------------------


class CustomerCreate(BaseModel):
    """Schema for creating a new customer"""

    vorname: str = Field(..., min_length=1, max_length=100)
    nachname: str = Field(..., min_length=1, max_length=100)
    telefon: Optional[str] = Field(None, max_length=40)
    email: Optional[EmailStr] = Field(None, max_length=100)

    model_config = ConfigDict(from_attributes=True)


class CustomerResponse(BaseModel):
    """Schema for customer responses"""

    id: int
    vorname: str
    nachname: str
    telefon: Optional[str] = None
    email: Optional[str] = None
    created_at: UtcDatetime

    model_config = ConfigDict(from_attributes=True)


class CustomerWithRepairCountResponse(CustomerResponse):
    """Customer response extended with repair count — used by the customer list endpoint."""

    repair_count: int = Field(0, description="Number of repairs for this customer")


class RepairBase(BaseModel):
    """Base repair schema with common fields"""

    datum: date = Field(..., description="Date of repair intake")
    geraet_art: str = Field(..., min_length=1, max_length=100, description="Device type")
    defekt_besch: Optional[str] = Field(None, max_length=400, description="Defect description")
    model_config = ConfigDict(from_attributes=True)

    @field_validator("datum", mode="before")
    @classmethod
    def parse_date(cls, value):
        return _parse_date_value(value)


class RepairCreate(RepairBase):
    """Schema for creating a new repair"""

    repair_type_id: int = Field(..., description="FK to repair type setting")
    vorname: str = Field(..., min_length=1, max_length=100, description="First name")
    nachname: str = Field(..., min_length=1, max_length=100, description="Last name")
    telefon: Optional[str] = Field(None, max_length=40, description="Phone number")
    email: Optional[EmailStr] = Field(None, max_length=100, description="Email address")
    customer_id: Optional[int] = Field(None, description="Link to existing customer")
    unterschrift: Optional[str] = Field(
        None,
        max_length=1_400_000,
        description="Transient signature PNG/JPEG data URL",
    )
    disclaimer_template_version_id: Optional[int] = Field(
        None,
        gt=0,
        description="Pinned disclaimer version; active system version is used when omitted",
    )

    @field_validator("email", mode="before")
    @classmethod
    def empty_string_to_none(cls, value):
        return _empty_string_to_none(value)


class RepairUpdate(BaseModel):
    """Schema for updating an existing repair"""

    repair_type_id: Optional[int] = Field(None, description="FK to repair type setting")
    datum: Optional[date] = Field(None, description="Date of repair intake")
    geraet_art: Optional[str] = Field(None, min_length=1, max_length=100, description="Device type")
    defekt_besch: Optional[str] = Field(None, max_length=400, description="Defect description")
    unterschrift_haft: Optional[bool] = Field(None, description="Liability disclaimer signed")
    din_pruef: Optional[bool] = Field(None, description="DIN test performed")
    status_detail: Optional[str] = Field(
        None, max_length=100, description="Additional detail for repair status"
    )
    reparatur_besch: Optional[str] = Field(None, max_length=400, description="Repair description")
    user_id: Optional[int] = Field(None, description="Assigned reparateur (user FK)")
    reparatur_dauer: Optional[int] = Field(None, ge=0, description="Repair duration in minutes")
    status: Optional[RepairStatus] = Field(None, description="Repair status")

    model_config = ConfigDict(from_attributes=True)

    @field_validator("datum", mode="before")
    @classmethod
    def parse_date(cls, value):
        return _parse_date_value(value, allow_none=True)

    @field_validator("status_detail")
    @classmethod
    def normalize_status_detail(cls, value):
        """Normalize empty status_detail values to None."""
        if value == "" or (isinstance(value, str) and not value.strip()):
            return None
        return value

    @model_validator(mode="after")
    def validate_status_detail_rules(self):
        """Ensure status_detail follows the status-specific rules."""
        if self.status is None:
            if self.status_detail is not None:
                raise ValueError("status must be provided when status_detail is set")
            return self

        allowed_details = STATUS_DETAILS[self.status]

        if self.status in STATUSES_REQUIRING_DETAIL and self.status_detail is None:
            raise ValueError(f"status_detail is required when status is '{self.status}'")

        if self.status_detail is not None and self.status_detail not in allowed_details:
            raise ValueError(
                f"Invalid status_detail '{self.status_detail}' for status '{self.status}'"
            )

        return self


class RepairResponse(RepairBase):
    """Schema for repair response"""

    id: int = Field(..., description="Repair ID")
    repair_type_id: Optional[int] = Field(None, description="FK to repair type setting")
    repair_type: Optional["SettingResponse"] = Field(None, description="Linked repair type setting")
    customer_id: Optional[int] = Field(None, description="Linked customer ID")
    customer: Optional["CustomerResponse"] = Field(None, description="Linked customer object")
    unterschrift_haft: Optional[bool] = Field(None, description="Liability disclaimer signed")
    din_pruef: Optional[bool] = Field(None, description="DIN test performed")
    status_detail: Optional[str] = Field(
        None, max_length=100, description="Additional detail for repair status"
    )
    reparatur_besch: Optional[str] = Field(None, max_length=400, description="Repair description")
    user_id: Optional[int] = Field(None, description="Assigned reparateur (user FK)")
    user: Optional["UserResponse"] = Field(None, description="Assigned reparateur user object")
    created_by_id: Optional[int] = Field(None, description="User who created the repair record")
    created_by: Optional["UserResponse"] = Field(
        None, description="User who created the repair record"
    )
    reparatur_dauer: Optional[int] = Field(None, ge=0, description="Repair duration in minutes")
    status: RepairStatus = Field(default=OPEN, description="Repair status")
    closed_at: Optional[datetime] = Field(None, description="Timestamp when the repair was closed")
    handed_over_at: Optional[datetime] = Field(
        None, description="Timestamp when the device was handed back to the customer"
    )
    handed_over_by_id: Optional[int] = Field(None, description="User who recorded the handover")
    handed_over_by: Optional["UserResponse"] = Field(
        None, description="User who recorded the handover"
    )
    qr_token: str = Field(..., max_length=32, description="QR code token")

    model_config = ConfigDict(from_attributes=True)

    @field_validator("datum", mode="before")
    @classmethod
    def parse_date(cls, value):
        return _parse_date_value(value)


class RepairListItem(RepairResponse):
    """Repair as returned by GET /api/list"""

    latest_log: Optional["RepairLogResponse"] = Field(
        None, description="Most recent log entry of any type, if any"
    )
    device_photo_id: Optional[int] = Field(
        None, description="Attachment ID of the newest device photo, if any"
    )


class RepairListResponse(BaseModel):
    """GET /api/list"""

    reply: str = Field(..., description="Response status (done, error)")
    data: list[RepairListItem]
    count: int = Field(..., description="Number of repairs returned")

    model_config = ConfigDict(from_attributes=True)


class APIResponse(BaseModel):
    """Generic API response"""

    reply: str = Field(..., description="Response status (done, error)")
    message: Optional[str] = Field(None, description="Response message")
    error: Optional[str] = Field(None, description="Error message if reply is error")

    model_config = ConfigDict(from_attributes=True)


class RepairCreateResponse(APIResponse):
    """Response for repair creation"""

    id: Optional[int] = Field(None, description="Created repair ID")
    data: Optional[RepairResponse] = Field(None, description="Created repair data")

    model_config = ConfigDict(from_attributes=True)


class RepairCancellationCreate(BaseModel):
    """Signature and explicitly pin-able version for cancellation generation."""

    signature: str = Field(..., min_length=1, description="Transient PNG/JPEG data URL")
    template_version_id: Optional[int] = Field(
        None,
        gt=0,
        description="Pinned cancellation version; active system version is used when omitted",
    )


class RepairLogBase(BaseModel):
    """Base repair log schema with common fields"""

    user_id: Optional[int] = Field(None, description="Assigned reparateur (user FK)")
    reparatur_dauer: int = Field(0, ge=0, description="Repair duration in minutes")
    reparatur_besch: str = Field("", max_length=400, description="Repair description")
    log_type: str = Field(
        "work",
        max_length=20,
        description=(
            "Entry type: 'work' for work sessions, 'status_change' for status "
            "transitions, or 'handover_change' for device handovers"
        ),
    )
    status_from: Optional[str] = Field(
        None, max_length=20, description="Status before the transition"
    )
    status_to: Optional[str] = Field(None, max_length=20, description="Status after the transition")

    model_config = ConfigDict(from_attributes=True)


class RepairLogCreate(RepairLogBase):
    """Schema for creating a new repair log entry"""

    repair_id: int = Field(..., description="Repair ID this log belongs to")


class RepairLogUpdate(BaseModel):
    """Schema for updating an existing repair log entry"""

    user_id: Optional[int] = Field(None, description="Assigned reparateur (user FK)")
    reparatur_dauer: Optional[int] = Field(None, ge=0)
    reparatur_besch: Optional[str] = Field(None, min_length=1, max_length=400)

    model_config = ConfigDict(from_attributes=True)


class RepairLogResponse(RepairLogBase):
    """Schema for repair log response"""

    id: int = Field(..., description="Repair log ID")
    repair_id: int = Field(..., description="Repair ID this log belongs to")
    created_at: UtcDatetime = Field(..., description="When this log entry was created")
    user: Optional["UserResponse"] = Field(None, description="Assigned reparateur user object")

    model_config = ConfigDict(from_attributes=True)


class RepairLogListResponse(BaseModel):
    """Schema for listing repair logs"""

    reply: str = Field(..., description="Response status (done, error)")
    data: list[RepairLogResponse]
    total: int = Field(..., description="Total number of repair logs")

    model_config = ConfigDict(from_attributes=True)


class VdeTestBase(BaseModel):
    """Base VDE test schema with common fields"""

    prufer: Optional[str] = Field(
        None,
        max_length=100,
        description="Tester name (legacy text, derived from prufer_user_id)",
    )
    prufer_user_id: Optional[int] = Field(
        None, description="FK to users table — who performed the test"
    )
    electrician: Optional[str] = Field(
        None, max_length=100, description="Electrician supervising EuP test"
    )
    pruefgeraet_name: Optional[str] = Field(None, max_length=100, description="Testing device name")
    pruefgeraet_serial: Optional[str] = Field(
        None, max_length=100, description="Testing device serial number"
    )

    # Visual inspection — True = i.O. (passed), False = n.i.O. (failed), None = not checked
    sichtpruefung_gehaeuse: Optional[bool] = Field(
        None, description="Housing inspection: True=passed, False=failed"
    )
    sichtpruefung_kabel: Optional[bool] = Field(
        None, description="Cable inspection: True=passed, False=failed"
    )
    sichtpruefung_stecker: Optional[bool] = Field(
        None, description="Plug inspection: True=passed, False=failed"
    )
    sichtpruefung_zugentlastung: Optional[bool] = Field(
        None, description="Strain relief inspection: True=passed, False=failed"
    )
    sichtpruefung_sicherheit: Optional[bool] = Field(
        None, description="Safety devices inspection: True=passed, False=failed"
    )

    # Electrical tests — True = bestanden, False = nicht bestanden, None = not tested
    schutzklasse: Optional[str] = Field(None, description="Protection class")
    schutzleiter_pruefung: Optional[bool] = Field(
        None, description="Protective conductor test: True=passed, False=failed"
    )
    isolationspruefung: Optional[bool] = Field(
        None, description="Insulation test: True=passed, False=failed"
    )
    ableitstrom_pruefung: Optional[bool] = Field(
        None, description="Leakage current test: True=passed, False=failed"
    )

    # Overall result
    gesamtergebnis: bool = Field(..., description="Overall result: True=passed, False=failed")
    bemerkungen: Optional[str] = Field(None, description="Comments/Defects")

    model_config = ConfigDict(from_attributes=True)


class VdeTestCreate(VdeTestBase):
    """Schema for creating a new VDE test"""

    repair_id: int = Field(..., description="Repair ID this test belongs to")
    created_at: Optional[datetime] = Field(
        None, description="When this test was performed (defaults to now)"
    )


class VdeTestResponse(VdeTestBase):
    """Schema for VDE test response"""

    id: int = Field(..., description="VDE test ID")
    repair_id: int = Field(..., description="Repair ID this test belongs to")
    created_at: UtcDatetime = Field(..., description="When this test was performed")

    model_config = ConfigDict(from_attributes=True)


class VdeTestListResponse(BaseModel):
    """Schema for listing VDE tests"""

    reply: str = Field(..., description="Response status (done, error)")
    data: list[VdeTestResponse]
    total: int = Field(..., description="Total number of VDE tests")

    model_config = ConfigDict(from_attributes=True)


class VdeTestCreateResponse(APIResponse):
    """Response for VDE test creation"""

    id: Optional[int] = Field(None, description="Created VDE test ID")
    data: Optional[VdeTestResponse] = Field(None, description="Created VDE test data")

    model_config = ConfigDict(from_attributes=True)


# ---------------------------------------------------------------------------
# Settings schemas (DB-backed configuration, replaces dropdown_data.yaml)
# ---------------------------------------------------------------------------


class PruefgeraetResponse(BaseModel):
    """Schema for a testing device (Prüfgerät) from the DB settings table."""

    id: int = Field(..., description="Setting ID")
    name: str = Field(..., description="Device name")
    serial_number: Optional[str] = Field(None, description="Device serial number")

    model_config = ConfigDict(from_attributes=True)


class SettingCreate(BaseModel):
    """Schema for creating a new setting entry."""

    category: SettingCategory = Field(..., description="Dropdown the value belongs to")
    name: str = Field(..., min_length=1, max_length=200)
    serial_number: Optional[str] = Field(None, max_length=100)
    sort_order: int = 0

    model_config = ConfigDict(from_attributes=True)


class SettingUpdate(BaseModel):
    """Schema for updating an existing setting entry."""

    name: Optional[str] = Field(None, min_length=1, max_length=200)
    serial_number: Optional[str] = None
    sort_order: Optional[int] = None
    is_active: Optional[bool] = None

    model_config = ConfigDict(from_attributes=True)


class SettingResponse(BaseModel):
    """Schema for setting responses."""

    id: int
    category: str
    name: str
    serial_number: Optional[str] = None
    sort_order: int
    is_active: bool
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


# ---------------------------------------------------------------------------
# Runtime settings (app_config table, see app/services/runtime_settings.py)
# ---------------------------------------------------------------------------


def settings_update_model(model: type[BaseModel], name: str) -> type[BaseModel]:
    """Update schema for a settings group: every field optional (None = unchanged),
    with the same limits and descriptions as the group model."""
    fields: dict = {
        field_name: (Optional[info.annotation], FieldInfo.merge_field_infos(info, default=None))
        for field_name, info in model.model_fields.items()
    }
    return create_model(
        name,
        __doc__=f"Changes to {model.__name__}; omitted fields stay unchanged.",
        **fields,
    )


class GeneralSettings(BaseModel):
    """Settings group "general": organisation and optional features."""

    org_name: str = Field("Repair Café", max_length=200, description="Organisation display name")
    org_website: str = Field(
        "", max_length=200, description="Organisation website URL printed on the label"
    )
    repair_handover_enabled: bool = Field(
        False,
        description="Whether completed devices can be tracked until customer pickup",
    )


class AppConfigResponse(GeneralSettings):
    """General settings plus read-only values from the deployment environment."""

    public_url: str = Field(
        "",
        description=(
            "Browser-facing application URL from the PUBLIC_URL environment variable "
            "(read-only); used for QR codes on labels and SSO redirects"
        ),
    )


AppConfigUpdate = settings_update_model(GeneralSettings, "AppConfigUpdate")


# Queue names and hosts are passed to `lp` as arguments; keep them free of
# whitespace and shell/option characters.
_CUPS_QUEUE_PATTERN = r"^[A-Za-z0-9_.-]*$"
_CUPS_SERVER_PATTERN = r"^[A-Za-z0-9_.:\[\]-]*$"


class LabelPrinterSettings(BaseModel):
    """Settings group "label_printer": QR label printing via CUPS (`lp`)."""

    enabled: bool = Field(False, description="Show the print button and allow printing labels")
    printer_name: str = Field(
        "SLP650",
        max_length=100,
        pattern=_CUPS_QUEUE_PATTERN,
        description="CUPS queue name (lpstat -p)",
    )
    cups_server: str = Field(
        "",
        max_length=200,
        pattern=_CUPS_SERVER_PATTERN,
        description="CUPS print server as host[:port]; empty uses the local CUPS socket",
    )


LabelPrinterSettingsUpdate = settings_update_model(
    LabelPrinterSettings, "LabelPrinterSettingsUpdate"
)


class SecuritySettings(BaseModel):
    """Settings group "security": limits for wrong PINs and failed password logins.

    The bounds keep an admin from switching the protection off or locking
    everyone out by accident."""

    pin_max_failed_per_session: int = Field(
        5,
        ge=3,
        le=20,
        description="Wrong PINs per browser session before it is logged out",
    )
    pin_max_failed_per_account: int = Field(
        5,
        ge=3,
        le=50,
        description="Wrong PINs per primary login account within the window",
    )
    pin_max_failed_global: int = Field(
        15,
        ge=5,
        le=200,
        description="Wrong PINs across all sessions within the window before PIN unlock pauses",
    )
    pin_rate_window_minutes: int = Field(
        15, ge=1, le=1440, description="Window for the account and global PIN limits (minutes)"
    )
    pin_idle_timeout_seconds: int = Field(
        60,
        ge=15,
        le=3600,
        description="Inactivity before a session with auto-lock switched on is locked (seconds)",
    )
    login_max_failed_per_ip: int = Field(
        10, ge=3, le=200, description="Failed password logins per client IP within the window"
    )
    login_max_failed_per_user: int = Field(
        5, ge=3, le=50, description="Failed password logins per username within the window"
    )
    login_rate_window_minutes: int = Field(
        15, ge=1, le=1440, description="Window for the password login limits (minutes)"
    )


SecuritySettingsUpdate = settings_update_model(SecuritySettings, "SecuritySettingsUpdate")


class UploadSettings(BaseModel):
    """Settings group "uploads": size limits in MB.

    nginx.frontend.conf caps request bodies at 100 MB (also Cloudflare's limit on
    the free plan), hence the upper bounds."""

    request_max_mb: int = Field(
        25, ge=1, le=100, description="Largest upload request (all files of one upload)"
    )
    attachment_max_mb: int = Field(
        20, ge=1, le=100, description="Largest single repair attachment (photo, video, PDF)"
    )
    celebration_sound_max_mb: int = Field(
        2, ge=1, le=20, description="Largest celebration sound (MP3)"
    )


UploadSettingsUpdate = settings_update_model(UploadSettings, "UploadSettingsUpdate")


class WorkshopNetworkSettings(BaseModel):
    """Settings group "workshop_network": which requests come from the workshop.

    Only there PIN lock/unlock and the idle lock are offered (the PIN may also be
    a door code) and SSO asks for a fresh login (shared PCs)."""

    cloudflare_is_external: bool = Field(
        True,
        description="Requests through Cloudflare (tunnel / Access) count as outside the workshop",
    )
    workshop_networks: str = Field(
        "",
        max_length=2000,
        description=(
            "Comma-separated IP ranges of the workshop (CIDR, e.g. 192.168.178.0/24); "
            "empty: every address counts as workshop"
        ),
    )

    @field_validator("workshop_networks")
    @classmethod
    def _normalize_networks(cls, value: str) -> str:
        networks = []
        for part in value.replace(";", ",").replace("\n", ",").split(","):
            part = part.strip()
            if not part:
                continue
            try:
                network = str(ipaddress.ip_network(part, strict=False))
            except ValueError:
                raise ValueError(f"invalid IP range: {part}") from None
            if network not in networks:
                networks.append(network)
        return ", ".join(networks)

    def networks(self) -> list[ipaddress.IPv4Network | ipaddress.IPv6Network]:
        return [ipaddress.ip_network(n) for n in self.workshop_networks.split(", ") if n]


WorkshopNetworkSettingsUpdate = settings_update_model(
    WorkshopNetworkSettings, "WorkshopNetworkSettingsUpdate"
)


class WorkshopNetworkResponse(WorkshopNetworkSettings):
    """Workshop network settings plus how the admin's own request is classified."""

    current_ip: str = Field(..., description="Client IP of this request as the backend sees it")
    current_is_workshop: bool = Field(
        ..., description="Whether this request counts as coming from the workshop"
    )


# Claim names are top-level keys of the ID token / userinfo; empty disables a mapping.
_CLAIM_PATTERN = r"^[A-Za-z0-9_.:-]*$"


class OidcSettings(BaseModel):
    """Settings group "oidc": SSO login via an OpenID Connect provider.

    client_secret is stored encrypted and never returned by the API."""

    enabled: bool = Field(False, description="Offer SSO login (requires issuer, client and secret)")
    issuer: str = Field(
        "",
        max_length=500,
        pattern=r"^(https?://\S+)?$",
        description="Issuer URL; discovery at <issuer>/.well-known/openid-configuration",
    )
    client_id: str = Field("", max_length=255, description="Client ID of the registered app")
    client_secret: str = Field(
        "", max_length=500, description="Client secret (write-only, stored encrypted)"
    )
    scopes: str = Field(
        "openid email profile",
        max_length=500,
        description="Space-separated scopes; must include openid",
    )
    pin_claim: str = Field(
        "pin_code",
        max_length=100,
        pattern=_CLAIM_PATTERN,
        description="Claim with the six-digit PIN (when PINs come from the provider)",
    )
    admin_claim: str = Field(
        "repaircafe_admin",
        max_length=100,
        pattern=_CLAIM_PATTERN,
        description="Boolean claim granting admin rights; empty disables the mapping",
    )
    groups_claim: str = Field(
        "groups",
        max_length=100,
        pattern=_CLAIM_PATTERN,
        description="Claim with the user's groups; empty disables group checks",
    )
    denied_groups: str = Field(
        "",
        max_length=1000,
        description="Comma-separated, case-sensitive groups whose SSO login is refused",
    )

    @field_validator("issuer", "client_id", "client_secret")
    @classmethod
    def _strip(cls, value: str) -> str:
        return value.strip()

    @field_validator("scopes")
    @classmethod
    def _require_openid(cls, value: str) -> str:
        scopes = value.split()
        if "openid" not in scopes:
            raise ValueError("scopes must include openid")
        return " ".join(scopes)

    @field_validator("denied_groups")
    @classmethod
    def _normalize_groups(cls, value: str) -> str:
        groups = dict.fromkeys(g.strip() for g in value.split(",") if g.strip())
        return ", ".join(groups)

    def denied_group_names(self) -> set[str]:
        return {g.strip() for g in self.denied_groups.split(",") if g.strip()}


OidcSettingsUpdate = settings_update_model(OidcSettings, "OidcSettingsUpdate")

OidcSettingsResponse = create_model(
    "OidcSettingsResponse",
    __doc__="OIDC settings without the secret, plus derived values.",
    **{
        name: (info.annotation, info)
        for name, info in OidcSettings.model_fields.items()
        if name != "client_secret"
    },
    client_secret_set=(bool, Field(..., description="Whether a client secret is stored")),
    redirect_uri=(
        str,
        Field(
            ..., description="Redirect URI to register at the provider; empty without PUBLIC_URL"
        ),
    ),
    active=(bool, Field(..., description="Whether SSO login is offered right now")),
)


class OidcTestRequest(BaseModel):
    """Issuer whose discovery document should be checked."""

    issuer: str = Field(..., min_length=1, max_length=500, pattern=r"^https?://\S+$")


class OidcTestResponse(BaseModel):
    """Result of fetching the provider's discovery document."""

    ok: bool
    message: str = Field(..., description="What was found or what went wrong")


PinMode = Literal["local", "oidc"]


class PinModeResponse(BaseModel):
    """Who owns the PINs: this app (local) or the identity provider (oidc)."""

    mode: PinMode = Field(..., description="Current PIN mode")
    pin_count: int = Field(..., description="Users with a stored PIN (deleted on a mode change)")
    oidc_enabled: bool = Field(..., description="Whether SSO is configured (required for oidc)")


class PinModeChange(BaseModel):
    """Switch the PIN mode. Deletes ALL stored PINs, so it must be confirmed."""

    mode: PinMode = Field(..., description="New PIN mode")
    current_mode: PinMode = Field(
        ..., description="Mode the admin saw; the change is refused if it differs"
    )
    confirm_delete_pins: Literal[True] = Field(
        ..., description="Must be true: all stored PINs are deleted"
    )


class FeaturesResponse(BaseModel):
    """Effective state of the optional features (switched on and fully configured)."""

    label_printer: bool = Field(False, description="Whether labels can be printed")
    repair_handover: bool = Field(
        False, description="Whether customer handover tracking is enabled"
    )


class RepairsTimelinePoint(BaseModel):
    """One weekly bucket in the repairs timeline."""

    week: str = Field(..., description="ISO year-week, e.g. '2026-20'")
    label: str = Field(..., description="Human-readable label, e.g. 'KW 20 2026'")
    offen: int = Field(0, description="Repairs with status 'Offen'")
    in_bearbeitung: int = Field(0, description="Repairs with status 'In Bearbeitung'")
    abgeschlossen: int = Field(0, description="Repairs with status 'Repariert'")
    nicht_repariert: int = Field(0, description="Repairs with status 'Nicht Repariert'")


class RepairsTimelineResponse(BaseModel):
    """Timeline of repair counts grouped by week."""

    data: list[RepairsTimelinePoint] = []


class PinDashboardRepairItem(BaseModel):
    """Non-sensitive summary of a single repair for wall projection."""

    id: int = Field(..., description="Repair ID")
    category: Optional[str] = Field(None, description="Predefined repair category name")


class PinDashboardCategoryCount(BaseModel):
    """Aggregated repair count for a predefined repair category."""

    name: str = Field(..., description="Predefined repair category name")
    count: int = Field(..., description="Total repairs in this category")


class PinDashboardSummaryResponse(BaseModel):
    total_repairs: int
    open_repairs: int
    next_repair_id: Optional[int] = None
    next_repair_category: Optional[str] = None
    in_progress_repairs: int
    in_progress_items: list[PinDashboardRepairItem] = Field(default_factory=list)
    repair_handover_enabled: bool = False
    ready_for_pickup_count: int = 0
    ready_for_pickup_items: list[PinDashboardRepairItem] = Field(default_factory=list)
    repaired_repairs: int
    not_repaired_repairs: int
    success_rate: Optional[int] = None
    top_categories: list[PinDashboardCategoryCount] = Field(default_factory=list)
    timeline: list[RepairsTimelinePoint] = Field(default_factory=list)


# ---------------------------------------------------------------------------
# Versioned document template schemas
# ---------------------------------------------------------------------------


class DocumentTemplateVersionCreate(BaseModel):
    html: str = Field(..., min_length=1, max_length=250_000)


class DocumentTemplateUpdate(BaseModel):
    title: Optional[str] = Field(None, min_length=1, max_length=200)


class DocumentRenderContext(BaseModel):
    datum: date
    vorname: str = Field(..., min_length=1, max_length=100)
    nachname: str = Field(..., min_length=1, max_length=100)
    telefon: Optional[str] = Field(None, max_length=40)
    email: Optional[EmailStr] = Field(None, max_length=100)
    repair_number: Optional[str] = Field(None, max_length=100)
    repair_type: Optional[str] = Field(None, max_length=200)
    geraet_art: str = Field(..., min_length=1, max_length=100)
    defekt_besch: Optional[str] = Field(None, max_length=400)


class DocumentRenderRequest(BaseModel):
    version_id: int = Field(..., gt=0)
    repair_id: Optional[int] = Field(None, gt=0)
    context: Optional[DocumentRenderContext] = None
    signature: Optional[str] = Field(
        None, max_length=1_400_000, description="Transient PNG/JPEG data URL"
    )

    @model_validator(mode="after")
    def validate_source(self):
        if self.repair_id is not None and self.context is not None:
            raise ValueError("repair_id and context are mutually exclusive")
        return self


class DocumentBlankPrintRequest(BaseModel):
    version_id: int = Field(..., gt=0)


class DocumentTemplateVersionResponse(BaseModel):
    id: int
    template_id: int
    version_number: int
    html: str
    published_at: Optional[UtcDatetime] = None
    created_at: UtcDatetime
    created_by_id: Optional[int] = None

    model_config = ConfigDict(from_attributes=True)


class DocumentTemplateResponse(BaseModel):
    id: int
    title: str
    role: Literal["disclaimer", "cancellation"]
    active_version_id: Optional[int] = None
    active_version: Optional[DocumentTemplateVersionResponse] = None
    versions: list[DocumentTemplateVersionResponse] = Field(default_factory=list)
    created_at: UtcDatetime
    updated_at: UtcDatetime

    model_config = ConfigDict(from_attributes=True)


class DocumentTemplateListResponse(BaseModel):
    reply: str
    data: list[DocumentTemplateResponse] = Field(default_factory=list)
    count: int


class DocumentTemplateSingleResponse(APIResponse):
    data: DocumentTemplateResponse


class DocumentTemplateVersionSingleResponse(APIResponse):
    data: DocumentTemplateVersionResponse


# ---------------------------------------------------------------------------
# Unified repair attachment schemas
# ---------------------------------------------------------------------------

ATTACHMENT_TYPES = (
    "log_entry",
    "device_photo",
    "disclaimer",
    "cancellation",
    "misc",
)


class RepairAttachmentResponse(BaseModel):
    """Schema for a single repair attachment record."""

    id: int
    repair_id: int
    log_id: Optional[int] = None
    attachment_type: str = Field(
        ...,
        description="One of: log_entry, device_photo, disclaimer, cancellation, misc",
    )
    original_filename: str
    stored_filename: str
    content_type: str
    size: int = Field(..., description="File size in bytes")
    uploaded_at: UtcDatetime
    uploaded_by_id: Optional[int] = None
    template_version_id: Optional[int] = None
    uploaded_by: Optional["UserResponse"] = Field(None, description="User who uploaded the file")

    model_config = ConfigDict(from_attributes=True)


class RepairAttachmentListResponse(BaseModel):
    """Schema for listing repair attachments."""

    reply: str = Field(..., description="Response status (done, error)")
    data: list[RepairAttachmentResponse] = []
    total: int = Field(..., description="Total number of attachments")

    model_config = ConfigDict(from_attributes=True)


# ── Response envelopes for single objects and lookups ─────────────────────────


class RepairSingleResponse(APIResponse):
    """A single repair (e.g. GET /api/repairs/by-token/{token})"""

    data: RepairResponse


class RepairLogSingleResponse(APIResponse):
    """A single repair log (GET/PUT /api/repairs/{id}/logs/{log_id})"""

    data: RepairLogResponse


class RepairLogCreateResponse(APIResponse):
    """POST /api/repairs/{id}/logs"""

    id: int = Field(..., description="Created repair log ID")
    data: RepairLogResponse


class VdeTestSingleResponse(APIResponse):
    """GET /api/repairs/{id}/vde-tests/{test_id}"""

    data: VdeTestResponse


class SettingOption(BaseModel):
    """Active setting as offered in dropdowns"""

    id: int
    name: str
    serial_number: Optional[str] = Field(None, description="Only set for testing devices")


class DropdownConfigResponse(BaseModel):
    """GET /api/config/dropdowns"""

    repair_type: list[SettingOption]


class IdResponse(APIResponse):
    """Deletes that echo the affected ID"""

    id: int


class UserListResponse(BaseModel):
    """GET /api/users"""

    reply: str = Field(..., description="Response status (done, error)")
    data: list[UserResponse]
    count: int


class UserSingleResponse(APIResponse):
    """A single user"""

    data: UserResponse


class CustomerSingleResponse(APIResponse):
    """A single customer"""

    data: CustomerResponse


class SettingSingleResponse(APIResponse):
    """A single setting (POST/PUT /api/settings)"""

    data: SettingResponse


class CustomerSearchResponse(BaseModel):
    """GET /api/customers/search"""

    reply: str = Field(..., description="Response status (done, error)")
    data: list[CustomerResponse]


RepairListItem.model_rebuild()
RepairListResponse.model_rebuild()
