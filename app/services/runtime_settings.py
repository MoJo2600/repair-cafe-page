"""
Runtime settings: values an admin changes on the settings page while the app runs.

Each group is one Pydantic model (types, defaults, validation) stored in the
app_config table as one row per field, keyed "<group>.<field>". Values are read
from the database on every use, so a change applies to the next request without
a restart.

Environment variables only seed a group: at startup every field without a row
is written once, from its mapped environment variable when that is set, else
from the model default. From then on the database is the only source and the
variable is ignored (a warning in the log points this out).

Settings needed before the database is reachable (database URL, secret key,
PUBLIC_URL, ...) stay in app/config.py.
"""

import logging
import os
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Generic, Mapping, TypeVar

from pydantic import BaseModel, ValidationError

from app.extensions import db
from app.models import AppConfig
from app.schemas import GeneralSettings, LabelPrinterSettings, SecuritySettings

logger = logging.getLogger(__name__)

M = TypeVar("M", bound=BaseModel)


@dataclass(frozen=True)
class SettingsGroup(Generic[M]):
    name: str
    model: type[M]
    # field name -> environment variable that seeds it once
    env: Mapping[str, str] = field(default_factory=dict)

    def key(self, field_name: str) -> str:
        return f"{self.name}.{field_name}"


GENERAL = SettingsGroup("general", GeneralSettings)
LABEL_PRINTER = SettingsGroup(
    "label_printer",
    LabelPrinterSettings,
    env={
        "enabled": "LABEL_PRINTER_ENABLED",
        "printer_name": "LABEL_PRINTER_NAME",
        "cups_server": "CUPS_SERVER",
    },
)
SECURITY = SettingsGroup(
    "security",
    SecuritySettings,
    env={
        "pin_max_failed_per_session": "PIN_MAX_FAILED_PER_SESSION",
        "pin_max_failed_per_account": "PIN_MAX_FAILED_PER_ACCOUNT",
        "pin_max_failed_global": "PIN_MAX_FAILED_GLOBAL",
        "pin_rate_window_minutes": "PIN_RATE_WINDOW_MINUTES",
        "login_max_failed_per_ip": "LOGIN_MAX_FAILED_PER_IP",
        "login_max_failed_per_user": "LOGIN_MAX_FAILED_PER_USER",
        "login_rate_window_minutes": "LOGIN_RATE_WINDOW_MINUTES",
    },
)
GROUPS: tuple[SettingsGroup, ...] = (GENERAL, LABEL_PRINTER, SECURITY)


def load(group: SettingsGroup[M]) -> M:
    """Current values; missing or invalid rows fall back to the model defaults."""
    prefix = f"{group.name}."
    keys = [group.key(name) for name in group.model.model_fields]
    values = {
        row.key.removeprefix(prefix): row.value
        for row in AppConfig.query.filter(AppConfig.key.in_(keys))
    }
    try:
        return group.model.model_validate(values)
    except ValidationError as exc:
        invalid = {str(error["loc"][0]) for error in exc.errors() if error["loc"]}
        logger.warning("Invalid stored settings %s, using defaults", sorted(invalid))
        return group.model.model_validate({k: v for k, v in values.items() if k not in invalid})


def save(group: SettingsGroup, changes: BaseModel) -> None:
    """Store the fields that were sent (None = unchanged); the caller commits."""
    for name, value in changes.model_dump(exclude_none=True).items():
        if name not in group.model.model_fields:
            raise ValueError(f"{group.name} has no setting {name!r}")
        _store(group.key(name), value)


def seed_from_environment(groups: tuple[SettingsGroup, ...] = GROUPS) -> None:
    """Write every missing setting once (environment value or default) and commit."""
    existing = {key for (key,) in db.session.query(AppConfig.key).filter(AppConfig.key.like("%.%"))}
    for group in groups:
        stored = load(group) if any(group.key(n) in existing for n in group.env) else None
        for name, info in group.model.model_fields.items():
            env_name = group.env.get(name)
            env_value = _env_value(group, name, env_name) if env_name else None
            key = group.key(name)
            if key in existing:
                if (
                    env_value is not None
                    and stored is not None
                    and env_value != getattr(stored, name)
                ):
                    logger.warning(
                        "%s is ignored: %s is managed on the settings page", env_name, key
                    )
                continue
            if env_value is not None:
                logger.info("Setting %s imported from %s", key, env_name)
                _store(key, env_value)
            else:
                _store(key, info.get_default(call_default_factory=True))
    db.session.commit()


def _env_value(group: SettingsGroup, name: str, env_name: str):
    """Parsed value of the variable, or None when it is unset, empty or invalid."""
    raw = os.environ.get(env_name, "").strip()
    if not raw:
        return None
    try:
        return getattr(group.model.model_validate({name: raw}), name)
    except ValidationError:
        logger.warning("Invalid %s=%r, using the default for %s", env_name, raw, group.key(name))
        return None


def _store(key: str, value) -> None:
    text = ("true" if value else "false") if isinstance(value, bool) else str(value)
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    row = db.session.get(AppConfig, key)
    if row:
        row.value = text
        row.updated_at = now
    else:
        db.session.add(AppConfig(key=key, value=text, updated_at=now))
