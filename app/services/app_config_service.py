"""
Organisation settings stored in the app_config table (key/value), read with the
defaults of AppConfigResponse.
"""

from app.models import AppConfig
from app.schemas import AppConfigResponse


def get_app_config() -> AppConfigResponse:
    """All settings; missing keys use the schema defaults, booleans are parsed by Pydantic."""
    values = {
        row.key: row.value
        for row in AppConfig.query.filter(
            AppConfig.key.in_(AppConfigResponse.model_fields)
        )
    }
    return AppConfigResponse(**values)


def is_repair_handover_enabled() -> bool:
    return get_app_config().repair_handover_enabled
