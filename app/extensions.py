"""
Flask extensions initialization.
Extensions are initialized here and imported by other modules.
"""

import os

import flask_login
from flasgger import Swagger
from flask_cors import CORS
from flask_migrate import Migrate
from flask_sqlalchemy import SQLAlchemy

# Initialize extensions without app binding
db = SQLAlchemy()
migrate = Migrate()
login_manager = flask_login.LoginManager()


def init_cors(app):
    """Enable CORS only for origins listed in CORS_ORIGINS (comma-separated).

    The frontend reaches the API through the Vite dev proxy or nginx (same
    origin), so CORS is off by default. A wildcard combined with credentials
    would let any website make authenticated requests on a user's behalf.
    """
    origins = [o.strip() for o in os.environ.get("CORS_ORIGINS", "").split(",") if o.strip()]
    if not origins:
        return
    CORS(
        app,
        resources={
            r"/*": {
                "origins": origins,
                "methods": ["GET", "POST", "PUT", "DELETE", "OPTIONS"],
                "allow_headers": ["Content-Type", "Authorization"],
                "supports_credentials": True,
            }
        },
    )


def init_swagger(app):
    """Initialize Swagger documentation with Pydantic models."""
    from app.schemas import (
        APIResponse,
        AppConfigResponse,
        AppConfigUpdate,
        AuthConfigResponse,
        AuthResponse,
        CustomerCreate,
        CustomerResponse,
        CustomerSearchResponse,
        CustomerSingleResponse,
        CustomerWithRepairCountResponse,
        DocumentBlankPrintRequest,
        DocumentRenderContext,
        DocumentRenderRequest,
        DocumentTemplateListResponse,
        DocumentTemplateResponse,
        DocumentTemplateSingleResponse,
        DocumentTemplateUpdate,
        DocumentTemplateVersionCreate,
        DocumentTemplateVersionResponse,
        DocumentTemplateVersionSingleResponse,
        DropdownConfigResponse,
        FeaturesResponse,
        IdResponse,
        LabelPrinterSettings,
        LabelPrinterSettingsUpdate,
        LoginRequest,
        OidcSettingsResponse,
        OidcSettingsUpdate,
        OidcTestRequest,
        OidcTestResponse,
        PinAutoLockRequest,
        PinDashboardCategoryCount,
        PinDashboardRepairItem,
        PinDashboardSummaryResponse,
        PinGeneratedResponse,
        PinGenerateRequest,
        PinModeChange,
        PinModeResponse,
        PinSessionActionResponse,
        PinSessionStatusResponse,
        PinStatusResponse,
        PinUnlockRequest,
        ProfileUpdate,
        PruefgeraetResponse,
        RegistrationRequest,
        RegistrationResponse,
        RepairAttachmentListResponse,
        RepairAttachmentResponse,
        RepairCancellationCreate,
        RepairCreate,
        RepairCreateResponse,
        RepairListItem,
        RepairListResponse,
        RepairLogCreate,
        RepairLogCreateResponse,
        RepairLogListResponse,
        RepairLogResponse,
        RepairLogSingleResponse,
        RepairLogUpdate,
        RepairResponse,
        RepairSingleResponse,
        RepairsTimelinePoint,
        RepairsTimelineResponse,
        RepairUpdate,
        SecuritySettings,
        SecuritySettingsUpdate,
        SettingCreate,
        SettingOption,
        SettingResponse,
        SettingSingleResponse,
        SettingUpdate,
        UploadSettings,
        UploadSettingsUpdate,
        UserCreate,
        UserListResponse,
        UserResponse,
        UserSingleResponse,
        UserUpdate,
        VdeTestCreate,
        VdeTestCreateResponse,
        VdeTestListResponse,
        VdeTestResponse,
        VdeTestSingleResponse,
        WorkshopNetworkResponse,
        WorkshopNetworkSettingsUpdate,
    )
    from app.utils import pydantic_to_swagger

    swagger = Swagger(
        app,
        template={
            "info": {
                "title": "RepairCafe API",
                "description": "API for managing repair records",
                "version": app.config["VERSION"],
            },
            "host": "localhost:" + str(app.config.get("PORT", "5000")),
            "basePath": "/",
            "consumes": ["application/json"],
            "produces": ["application/json"],
            "definitions": {
                "APIResponse": pydantic_to_swagger(APIResponse),
                "AppConfigResponse": pydantic_to_swagger(AppConfigResponse),
                "AppConfigUpdate": pydantic_to_swagger(AppConfigUpdate),
                "LabelPrinterSettings": pydantic_to_swagger(LabelPrinterSettings),
                "LabelPrinterSettingsUpdate": pydantic_to_swagger(LabelPrinterSettingsUpdate),
                "SecuritySettings": pydantic_to_swagger(SecuritySettings),
                "SecuritySettingsUpdate": pydantic_to_swagger(SecuritySettingsUpdate),
                "AuthResponse": pydantic_to_swagger(AuthResponse),
                "AuthConfigResponse": pydantic_to_swagger(AuthConfigResponse),
                "OidcSettingsResponse": pydantic_to_swagger(OidcSettingsResponse),
                "UploadSettings": pydantic_to_swagger(UploadSettings),
                "UploadSettingsUpdate": pydantic_to_swagger(UploadSettingsUpdate),
                "WorkshopNetworkResponse": pydantic_to_swagger(WorkshopNetworkResponse),
                "WorkshopNetworkSettingsUpdate": pydantic_to_swagger(WorkshopNetworkSettingsUpdate),
                "OidcSettingsUpdate": pydantic_to_swagger(OidcSettingsUpdate),
                "OidcTestRequest": pydantic_to_swagger(OidcTestRequest),
                "OidcTestResponse": pydantic_to_swagger(OidcTestResponse),
                "PinStatusResponse": pydantic_to_swagger(PinStatusResponse),
                "PinGenerateRequest": pydantic_to_swagger(PinGenerateRequest),
                "PinGeneratedResponse": pydantic_to_swagger(PinGeneratedResponse),
                "PinModeResponse": pydantic_to_swagger(PinModeResponse),
                "PinModeChange": pydantic_to_swagger(PinModeChange),
                "PinSessionStatusResponse": pydantic_to_swagger(PinSessionStatusResponse),
                "PinUnlockRequest": pydantic_to_swagger(PinUnlockRequest),
                "PinAutoLockRequest": pydantic_to_swagger(PinAutoLockRequest),
                "PinSessionActionResponse": pydantic_to_swagger(PinSessionActionResponse),
                "PinDashboardCategoryCount": pydantic_to_swagger(PinDashboardCategoryCount),
                "PinDashboardRepairItem": pydantic_to_swagger(PinDashboardRepairItem),
                "PinDashboardSummaryResponse": pydantic_to_swagger(PinDashboardSummaryResponse),
                "FeaturesResponse": pydantic_to_swagger(FeaturesResponse),
                "LoginRequest": pydantic_to_swagger(LoginRequest),
                "RegistrationRequest": pydantic_to_swagger(RegistrationRequest),
                "RegistrationResponse": pydantic_to_swagger(RegistrationResponse),
                "ProfileUpdate": pydantic_to_swagger(ProfileUpdate),
                "CustomerResponse": pydantic_to_swagger(CustomerResponse),
                "CustomerWithRepairCountResponse": pydantic_to_swagger(
                    CustomerWithRepairCountResponse
                ),
                "PruefgeraetResponse": pydantic_to_swagger(PruefgeraetResponse),
                "RepairCreate": pydantic_to_swagger(RepairCreate),
                "RepairUpdate": pydantic_to_swagger(RepairUpdate),
                "RepairResponse": pydantic_to_swagger(RepairResponse),
                "RepairCreateResponse": pydantic_to_swagger(RepairCreateResponse),
                "RepairCancellationCreate": pydantic_to_swagger(RepairCancellationCreate),
                "DocumentBlankPrintRequest": pydantic_to_swagger(DocumentBlankPrintRequest),
                "DocumentRenderRequest": pydantic_to_swagger(DocumentRenderRequest),
                "DocumentTemplateUpdate": pydantic_to_swagger(DocumentTemplateUpdate),
                "DocumentTemplateVersionCreate": pydantic_to_swagger(DocumentTemplateVersionCreate),
                "DocumentTemplateResponse": pydantic_to_swagger(DocumentTemplateResponse),
                "DocumentTemplateVersionResponse": pydantic_to_swagger(
                    DocumentTemplateVersionResponse
                ),
                "DocumentTemplateListResponse": pydantic_to_swagger(DocumentTemplateListResponse),
                "DocumentTemplateSingleResponse": pydantic_to_swagger(
                    DocumentTemplateSingleResponse
                ),
                "DocumentTemplateVersionSingleResponse": pydantic_to_swagger(
                    DocumentTemplateVersionSingleResponse
                ),
                "RepairAttachmentResponse": pydantic_to_swagger(RepairAttachmentResponse),
                "RepairAttachmentListResponse": pydantic_to_swagger(RepairAttachmentListResponse),
                "RepairsTimelinePoint": pydantic_to_swagger(RepairsTimelinePoint),
                "RepairsTimelineResponse": pydantic_to_swagger(RepairsTimelineResponse),
                "SettingResponse": pydantic_to_swagger(SettingResponse),
                "RepairLogCreate": pydantic_to_swagger(RepairLogCreate),
                "RepairLogResponse": pydantic_to_swagger(RepairLogResponse),
                "RepairLogListResponse": pydantic_to_swagger(RepairLogListResponse),
                "UserResponse": pydantic_to_swagger(UserResponse),
                "VdeTestCreate": pydantic_to_swagger(VdeTestCreate),
                "VdeTestResponse": pydantic_to_swagger(VdeTestResponse),
                "VdeTestListResponse": pydantic_to_swagger(VdeTestListResponse),
                "VdeTestCreateResponse": pydantic_to_swagger(VdeTestCreateResponse),
                "VdeTestSingleResponse": pydantic_to_swagger(VdeTestSingleResponse),
                "IdResponse": pydantic_to_swagger(IdResponse),
                "UserListResponse": pydantic_to_swagger(UserListResponse),
                "UserSingleResponse": pydantic_to_swagger(UserSingleResponse),
                "CustomerSingleResponse": pydantic_to_swagger(CustomerSingleResponse),
                "CustomerSearchResponse": pydantic_to_swagger(CustomerSearchResponse),
                "UserCreate": pydantic_to_swagger(UserCreate),
                "UserUpdate": pydantic_to_swagger(UserUpdate),
                "CustomerCreate": pydantic_to_swagger(CustomerCreate),
                "RepairLogUpdate": pydantic_to_swagger(RepairLogUpdate),
                "SettingSingleResponse": pydantic_to_swagger(SettingSingleResponse),
                "SettingCreate": pydantic_to_swagger(SettingCreate),
                "SettingUpdate": pydantic_to_swagger(SettingUpdate),
                "RepairListItem": pydantic_to_swagger(RepairListItem),
                "RepairListResponse": pydantic_to_swagger(RepairListResponse),
                "RepairSingleResponse": pydantic_to_swagger(RepairSingleResponse),
                "RepairLogSingleResponse": pydantic_to_swagger(RepairLogSingleResponse),
                "RepairLogCreateResponse": pydantic_to_swagger(RepairLogCreateResponse),
                "SettingOption": pydantic_to_swagger(SettingOption),
                "DropdownConfigResponse": pydantic_to_swagger(DropdownConfigResponse),
                "DocumentRenderContext": pydantic_to_swagger(DocumentRenderContext),
                # GET /api/settings: {category: [SettingOption, ...]}
                "SettingsGroupedResponse": {
                    "type": "object",
                    "additionalProperties": {
                        "type": "array",
                        "items": {"$ref": "#/definitions/SettingOption"},
                    },
                },
            },
        },
    )
    return swagger
