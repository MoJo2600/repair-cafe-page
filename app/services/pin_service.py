"""Provider-neutral PIN ownership and deployment mode management."""

import hashlib
import hmac
import os
import re
import secrets
from functools import wraps

from flask import current_app
from sqlalchemy import update
from sqlalchemy.exc import IntegrityError, OperationalError

from app.extensions import db
from app.models import PinState, User

PIN_MODES = ("local", "oidc")
_PIN_RE = re.compile(r"[0-9]{6}")
_MAX_ATTEMPTS = 20


class PinError(Exception):
    def __init__(self, message: str, status: int = 409):
        super().__init__(message)
        self.status = status


def pin_transaction(operation):
    @wraps(operation)
    def run(*args, **kwargs):
        for attempt in range(3):
            db.session.rollback()
            try:
                return operation(*args, **kwargs)
            except OperationalError as error:
                db.session.rollback()
                code = error.orig.args[0] if error.orig.args else None
                if code not in (1020, 1205, 1213, 3572):
                    raise
                if attempt == 2:
                    raise PinError("PIN storage is busy; please try again", 503) from error

    return run


def hash_pin_code(code: str) -> str:
    """Keep the original HMAC domain so migrated hashes remain usable."""
    key = hashlib.sha256(
        b"repaircafe-door-code:" + current_app.config["SECRET_KEY"].encode()
    ).digest()
    return hmac.new(key, code.encode(), hashlib.sha256).hexdigest()


def normalize_pin(raw) -> str | None:
    code = str(raw).strip() if raw is not None else ""
    return code if _PIN_RE.fullmatch(code) else None


@pin_transaction
def ensure_pin_state() -> None:
    """
    Create the PIN mode row on the first start (startup task). The mode is then
    changed only on the settings page (change_pin_mode); PIN_MODE seeds it once.
    """
    requested = os.environ.get("PIN_MODE", "").strip()
    if requested and requested not in PIN_MODES:
        current_app.logger.warning("Invalid PIN_MODE=%r ignored", requested)
        requested = ""
    if os.environ.get("PIN_MODE_RESET_ACK", "").strip():
        current_app.logger.warning(
            "PIN_MODE_RESET_ACK is no longer used: switch the PIN mode on the settings page"
        )

    state = db.session.get(PinState, 1)
    if state is not None:
        if requested and requested != state.mode:
            current_app.logger.warning(
                "PIN_MODE=%s is ignored: the PIN mode is %s; switch it on the settings page",
                requested,
                state.mode,
            )
        db.session.rollback()
        return

    # PINs from before the mode existed came from the identity provider
    legacy = User.query.filter(User.pin_code_hash.is_not(None)).first() is not None
    if legacy:
        mode = "oidc"
    elif requested:
        mode = requested
    else:
        from app.auth.oidc import oidc_enabled

        mode = "oidc" if oidc_enabled() else "local"
    try:
        with db.session.begin_nested():
            db.session.add(PinState(id=1, mode=mode))
            db.session.flush()
        db.session.commit()
        current_app.logger.info("PIN mode set to %s", mode)
    except IntegrityError:
        # Another process created the row first
        db.session.rollback()


def pin_mode() -> str:
    """Current PIN mode without locking (for display)."""
    return db.session.get(PinState, 1).mode


def count_pins() -> int:
    return User.query.filter(User.pin_code_hash.is_not(None)).count()


@pin_transaction
def change_pin_mode(new_mode: str, current_mode: str) -> int:
    """
    Switch the PIN mode and delete ALL stored PINs; returns how many were deleted.
    current_mode is the mode the admin saw: a concurrent change is refused (409)
    instead of being switched back.
    """
    if new_mode not in PIN_MODES:
        raise PinError("Unknown PIN mode", 400)
    state = _lock_state()
    if state.mode != current_mode:
        db.session.rollback()
        raise PinError("The PIN mode was changed meanwhile; please reload", 409)
    if new_mode == state.mode:
        db.session.rollback()
        return 0
    count = User.query.filter(User.pin_code_hash.is_not(None)).update(
        {"pin_code_hash": None}, synchronize_session=False
    )
    state.mode = new_mode
    db.session.commit()
    current_app.logger.warning(
        "PIN MODE CHANGE %s-to-%s: invalidated %d PINs", current_mode, new_mode, count
    )
    return count


def require_pin_mode(expected: str | None = None) -> str:
    """Current mode, locked until the transaction ends so a mode change cannot
    interleave with PIN operations."""
    mode = _lock_state().mode
    if expected is not None and mode != expected:
        raise PinError("PINs are managed by your identity provider", 403)
    return mode


def _lock_state() -> PinState:
    db.session.execute(update(PinState).where(PinState.id == 1).values(mode=PinState.mode))
    return PinState.query.filter_by(id=1).populate_existing().with_for_update().one()


def sync_provider_pin(user: User, raw) -> None:
    mode = require_pin_mode()
    if mode != "oidc":
        return
    code = normalize_pin(raw)
    if code is None:
        user.pin_code_hash = None
        return
    digest = hash_pin_code(code)
    User.query.filter(User.pin_code_hash == digest, User.id != user.id).update(
        {"pin_code_hash": None}, synchronize_session="fetch"
    )
    db.session.flush()
    user.pin_code_hash = digest


@pin_transaction
def generate_pin(user_id: int, replace: bool = False) -> str:
    require_pin_mode("local")
    user = User.query.filter_by(id=user_id).with_for_update().populate_existing().one()
    if not user.is_active:
        raise PinError("Account is disabled", 403)
    previous = user.pin_code_hash
    if previous and not replace:
        raise PinError("A PIN already exists; confirm replacement")
    for _ in range(_MAX_ATTEMPTS):
        code = f"{secrets.randbelow(1_000_000):06d}"
        digest = hash_pin_code(code)
        if digest == previous:
            continue
        try:
            with db.session.begin_nested():
                user.pin_code_hash = digest
                db.session.flush()
            db.session.commit()
            return code
        except IntegrityError:
            continue
    raise PinError("Could not allocate a unique PIN; please try again", 503)
