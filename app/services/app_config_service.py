"""
Organisation settings stored in the app_config table (key/value), read with the
defaults of AppConfigResponse.
"""

from datetime import datetime, timezone

from app.extensions import db
from app.models import AppConfig
from app.schemas import AppConfigResponse, AppConfigUpdate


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


def update_app_config(changes: AppConfigUpdate) -> None:
    """Store the settings that were sent (None = unchanged); the caller commits."""
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    for key, value in changes.model_dump(exclude_none=True).items():
        stored = ("true" if value else "false") if isinstance(value, bool) else value
        row = db.session.get(AppConfig, key)
        if row:
            row.value = stored
            row.updated_at = now
        else:
            db.session.add(AppConfig(key=key, value=stored, updated_at=now))
