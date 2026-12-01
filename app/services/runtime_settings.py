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

import base64
import hashlib
import logging
import os
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Callable, Generic, Mapping, TypeVar

from cryptography.fernet import Fernet, InvalidToken
from flask import current_app
from pydantic import BaseModel, ValidationError

from app.extensions import db
from app.models import AppConfig
from app.schemas import (
    GeneralSettings,
    LabelPrinterSettings,
    OidcSettings,
    SecuritySettings,
    UploadSettings,
    WorkshopNetworkSettings,
)

logger = logging.getLogger(__name__)

M = TypeVar("M", bound=BaseModel)


@dataclass(frozen=True)
class EnvSeed:
    """Where a setting's one-time start value comes from."""

    names: tuple[str, ...]  # variables involved (for log messages and tests)
    read: Callable[[], str | None]  # raw value, None = not set


def env_var(name: str, empty_is_value: bool = False) -> EnvSeed:
    """One variable. Empty counts as unset unless empty_is_value (then only an
    absent variable is unset, e.g. an empty claim name disables a mapping)."""

    def read() -> str | None:
        raw = os.environ.get(name)
        if raw is None:
            return None
        raw = raw.strip()
        return raw if raw or empty_is_value else None

    return EnvSeed((name,), read)


def env_all_set(*names: str) -> EnvSeed:
    """ "true" when all variables are set, else unset (e.g. SSO switched on)."""
    return EnvSeed(
        names, lambda: "true" if all(os.environ.get(n, "").strip() for n in names) else None
    )


@dataclass(frozen=True)
class SettingsGroup(Generic[M]):
    name: str
    model: type[M]
    # field name -> source of its one-time start value
    env: Mapping[str, EnvSeed] = field(default_factory=dict)
    # fields stored encrypted (never return them from the API)
    secret_fields: frozenset[str] = frozenset()

    def key(self, field_name: str) -> str:
        return f"{self.name}.{field_name}"


GENERAL = SettingsGroup("general", GeneralSettings)
LABEL_PRINTER = SettingsGroup(
    "label_printer",
    LabelPrinterSettings,
    env={
        "enabled": env_var("LABEL_PRINTER_ENABLED"),
        "printer_name": env_var("LABEL_PRINTER_NAME"),
        "cups_server": env_var("CUPS_SERVER"),
    },
)
SECURITY = SettingsGroup(
    "security",
    SecuritySettings,
    env={
        "pin_max_failed_per_session": env_var("PIN_MAX_FAILED_PER_SESSION"),
        "pin_max_failed_per_account": env_var("PIN_MAX_FAILED_PER_ACCOUNT"),
        "pin_max_failed_global": env_var("PIN_MAX_FAILED_GLOBAL"),
        "pin_rate_window_minutes": env_var("PIN_RATE_WINDOW_MINUTES"),
        "login_max_failed_per_ip": env_var("LOGIN_MAX_FAILED_PER_IP"),
        "login_max_failed_per_user": env_var("LOGIN_MAX_FAILED_PER_USER"),
        "login_rate_window_minutes": env_var("LOGIN_RATE_WINDOW_MINUTES"),
    },
)
OIDC = SettingsGroup(
    "oidc",
    OidcSettings,
    env={
        "enabled": env_all_set("OIDC_ISSUER", "OIDC_CLIENT_ID", "OIDC_CLIENT_SECRET"),
        "issuer": env_var("OIDC_ISSUER"),
        "client_id": env_var("OIDC_CLIENT_ID"),
        "client_secret": env_var("OIDC_CLIENT_SECRET"),
        "scopes": env_var("OIDC_SCOPES", empty_is_value=True),
        "pin_claim": env_var("OIDC_PIN_CLAIM", empty_is_value=True),
        "admin_claim": env_var("OIDC_ADMIN_CLAIM", empty_is_value=True),
        "groups_claim": env_var("OIDC_GROUPS_CLAIM", empty_is_value=True),
        "denied_groups": env_var("OIDC_DENIED_GROUPS"),
    },
    secret_fields=frozenset({"client_secret"}),
)
UPLOADS = SettingsGroup("uploads", UploadSettings)
WORKSHOP_NETWORK = SettingsGroup("workshop_network", WorkshopNetworkSettings)
GROUPS: tuple[SettingsGroup, ...] = (
    GENERAL,
    LABEL_PRINTER,
    SECURITY,
    OIDC,
    UPLOADS,
    WORKSHOP_NETWORK,
)


def load(group: SettingsGroup[M]) -> M:
    """Current values (secrets decrypted); missing or invalid rows fall back to
    the model defaults."""
    prefix = f"{group.name}."
    keys = [group.key(name) for name in group.model.model_fields]
    values = {
        row.key.removeprefix(prefix): row.value
        for row in AppConfig.query.filter(AppConfig.key.in_(keys))
    }
    for name in group.secret_fields & values.keys():
        values[name] = _decrypt(group.key(name), values[name])
    try:
        return group.model.model_validate(values)
    except ValidationError as exc:
        invalid = {str(error["loc"][0]) for error in exc.errors() if error["loc"]}
        logger.warning("Invalid stored settings %s, using defaults", sorted(invalid))
        return group.model.model_validate({k: v for k, v in values.items() if k not in invalid})


def save(group: SettingsGroup[M], changes: BaseModel) -> M:
    """
    Store the fields that were sent (None = unchanged); the caller commits.
    The whole group is validated again, so validators that only run on the group
    model apply too; raises ValidationError.
    """
    sent = changes.model_dump(exclude_none=True)
    unknown = sent.keys() - group.model.model_fields.keys()
    if unknown:
        raise ValueError(f"{group.name} has no setting {sorted(unknown)}")
    merged = group.model.model_validate({**load(group).model_dump(), **sent})
    for name in sent:
        _store(group, name, getattr(merged, name))
    return merged


def seed_from_environment(groups: tuple[SettingsGroup, ...] = GROUPS) -> None:
    """Write every missing setting once (environment value or default) and commit."""
    existing = {key for (key,) in db.session.query(AppConfig.key).filter(AppConfig.key.like("%.%"))}
    for group in groups:
        stored = load(group) if any(group.key(n) in existing for n in group.env) else None
        for name, info in group.model.model_fields.items():
            seed = group.env.get(name)
            env_value = _env_value(group, name, seed) if seed else None
            key = group.key(name)
            if key in existing:
                if (
                    seed is not None
                    and env_value is not None
                    and stored is not None
                    and env_value != getattr(stored, name)
                ):
                    logger.warning(
                        "%s is ignored: %s is managed on the settings page",
                        "/".join(seed.names),
                        key,
                    )
                continue
            if seed is not None and env_value is not None:
                logger.info("Setting %s imported from %s", key, "/".join(seed.names))
                _store(group, name, env_value)
            else:
                _store(group, name, info.get_default(call_default_factory=True))
    db.session.commit()


def _env_value(group: SettingsGroup, name: str, seed: EnvSeed):
    """Parsed start value, or None when it is unset or invalid."""
    raw = seed.read()
    if raw is None:
        return None
    try:
        return getattr(group.model.model_validate({name: raw}), name)
    except ValidationError:
        shown = "***" if name in group.secret_fields else repr(raw)
        logger.warning(
            "Invalid %s=%s, using the default for %s", "/".join(seed.names), shown, group.key(name)
        )
        return None


def _store(group: SettingsGroup, name: str, value) -> None:
    key = group.key(name)
    text = ("true" if value else "false") if isinstance(value, bool) else str(value)
    if name in group.secret_fields and text:
        text = _fernet().encrypt(text.encode()).decode()
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    row = db.session.get(AppConfig, key)
    if row:
        row.value = text
        row.updated_at = now
    else:
        db.session.add(AppConfig(key=key, value=text, updated_at=now))


def _fernet() -> Fernet:
    # Own key derivation domain, so the key is not the one signing sessions
    digest = hashlib.sha256(
        b"repaircafe-settings-secret:" + current_app.config["SECRET_KEY"].encode()
    ).digest()
    return Fernet(base64.urlsafe_b64encode(digest))


def _decrypt(key: str, text: str) -> str:
    if not text:
        return ""
    try:
        return _fernet().decrypt(text.encode()).decode()
    except InvalidToken:
        # FLASK_SECRET_KEY changed (or the row was edited): the secret is lost
        logger.warning("Cannot decrypt %s (secret key changed?); enter it again", key)
        return ""
