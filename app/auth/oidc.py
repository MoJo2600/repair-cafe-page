"""Provider-neutral OIDC authorization code flow via Authlib."""

import hashlib
import re
from typing import Optional

import flask_login
import requests
from authlib.integrations.flask_client import OAuth
from flask import Blueprint, current_app, redirect, request, session

from app.api.responses import error_response, json_response
from app.auth.decorators import public_endpoint
from app.extensions import db
from app.models import User
from app.schemas import AuthConfigResponse, OidcSettings, OidcTestResponse
from app.services import runtime_settings
from app.services.pin_service import PinError, pin_transaction, require_pin_mode, sync_provider_pin
from app.services.pin_unlock_service import arm_pin_unlock_session
from app.services.workshop_network import is_workshop_request

oidc_bp = Blueprint("oidc", __name__)

# not a valid werkzeug hash, so check_password_hash always fails
_UNUSABLE_PASSWORD = "!"


def oidc_settings() -> OidcSettings:
    return runtime_settings.load(runtime_settings.OIDC)


def oidc_enabled(settings: OidcSettings | None = None) -> bool:
    """SSO is offered when switched on, fully configured and PUBLIC_URL is set."""
    s = settings or oidc_settings()
    return bool(
        s.enabled
        and s.issuer
        and s.client_id
        and s.client_secret
        and current_app.config.get("PUBLIC_URL")
    )


def init_oidc(app):
    """Provider clients are created on demand from the current settings."""
    app.extensions["oauth"] = OAuth(app)


def oidc_client(settings: OidcSettings | None = None):
    """Authlib client for the current settings. A changed configuration gets a
    client of its own (new name), so the next login uses it without a restart;
    Authlib loads the discovery document once per client."""
    s = settings or oidc_settings()
    fingerprint = hashlib.sha256(
        "\0".join((s.issuer, s.client_id, s.client_secret, s.scopes)).encode()
    ).hexdigest()[:16]
    name = f"oidc_{fingerprint}"
    oauth = current_app.extensions["oauth"]
    return oauth.create_client(name) or oauth.register(
        name,
        client_id=s.client_id,
        client_secret=s.client_secret,
        server_metadata_url=discovery_url(s.issuer),
        client_kwargs={"scope": s.scopes},
    )


def discovery_url(issuer: str) -> str:
    return issuer.rstrip("/") + "/.well-known/openid-configuration"


_REQUIRED_METADATA = ("authorization_endpoint", "token_endpoint", "jwks_uri")


def check_discovery(issuer: str) -> OidcTestResponse:
    """Fetch the discovery document like Authlib does at the first login and
    report problems in words an admin can act on."""
    url = discovery_url(issuer)
    try:
        response = requests.get(url, timeout=5, headers={"Accept": "application/json"})
    except requests.RequestException as error:
        current_app.logger.info("OIDC discovery %s failed: %s", url, error)
        return OidcTestResponse(ok=False, message=f"Anbieter nicht erreichbar: {url}")
    if response.status_code != 200:
        return OidcTestResponse(
            ok=False,
            message=f"{url} antwortet mit HTTP {response.status_code}; ist die Issuer-URL richtig?",
        )
    try:
        metadata = response.json()
    except ValueError:
        metadata = None
    if not isinstance(metadata, dict):
        return OidcTestResponse(ok=False, message=f"{url} liefert kein Discovery-Dokument")
    missing = [key for key in _REQUIRED_METADATA if not metadata.get(key)]
    if missing:
        return OidcTestResponse(
            ok=False, message="Discovery-Dokument unvollständig, es fehlt: " + ", ".join(missing)
        )
    reported = str(metadata.get("issuer", "")).rstrip("/")
    if reported != issuer.rstrip("/"):
        return OidcTestResponse(
            ok=False,
            message=f"Der Anbieter meldet einen anderen Issuer: {metadata.get('issuer')!r}",
        )
    return OidcTestResponse(ok=True, message=f"Anbieter gefunden: {metadata['issuer']}")


def _redirect_uri() -> str:
    return current_app.config["PUBLIC_URL"] + "/api/auth/oidc/callback"


def _safe_next(target: Optional[str]) -> str:
    """Only allow same-site relative paths as post-login redirect targets."""
    if target and target.startswith("/") and not target.startswith("//") and "\\" not in target:
        return target
    return "/"


def _login_error(code: str):
    return redirect(f"/login?error={code}")


@oidc_bp.route("/auth/config", methods=["GET"])
@public_endpoint
def auth_config():
    """
    Login options for the login page.
    ---
    tags:
      - Auth
    operationId: authConfig
    responses:
            200: {description: Login methods, schema: {$ref: '#/definitions/AuthConfigResponse'}}
    """
    enabled = oidc_enabled()
    return json_response(AuthConfigResponse(oidc_enabled=enabled, registration_enabled=not enabled))


@oidc_bp.route("/auth/oidc/login", methods=["GET"])
@public_endpoint
def oidc_login():
    """
    Start the SSO login (redirects to the identity provider).
    ---
    tags:
      - Auth
    operationId: oidcLogin
    parameters:
      - in: query
        name: next
        type: string
        required: false
        description: Relative path to return to after login
    responses:
      302:
        description: Redirect to the identity provider
      404:
        description: OIDC not configured
    """
    settings = oidc_settings()
    if not oidc_enabled(settings):
        return error_response("SSO is not configured", 404)
    session["oidc_next"] = _safe_next(request.args.get("next"))
    # Shared workshop PCs must re-authenticate (prompt=login). Outside the
    # workshop (personal devices, Cloudflare Access that just logged in at the
    # provider) reuse the provider session instead of asking twice. Faking an
    # outside request only skips the prompt in the faker's own browser.
    kwargs = {"prompt": "login"} if is_workshop_request() else {}
    return oidc_client(settings).authorize_redirect(_redirect_uri(), **kwargs)


@oidc_bp.route("/auth/oidc/callback", methods=["GET"])
@public_endpoint
def oidc_callback():
    """
    SSO callback; logs the user in and redirects into the app.
    ---
    tags:
      - Auth
    operationId: oidcCallback
    responses:
      302:
        description: Redirect into the app, or to /login?error=... on failure
    """
    settings = oidc_settings()
    if not oidc_enabled(settings):
        return _login_error("sso_unavailable")
    try:
        token = oidc_client(settings).authorize_access_token()
    except Exception as e:
        current_app.logger.warning(f"OIDC callback failed: {e}")
        return _login_error("sso_failed")

    claims = token.get("userinfo") or {}
    if not claims.get("sub"):
        current_app.logger.warning("OIDC callback without sub claim")
        return _login_error("sso_failed")

    groups = (claims.get(settings.groups_claim) if settings.groups_claim else None) or []
    if isinstance(groups, str):
        groups = [groups]
    if not isinstance(groups, list):
        groups = []
    denied = settings.denied_group_names() & {group for group in groups if isinstance(group, str)}
    if denied:
        current_app.logger.info(f"OIDC login refused for groups {sorted(denied)}")
        return _login_error("forbidden")

    try:
        user = _upsert_user(claims, settings)
    except PinError:
        db.session.rollback()
        return _login_error("sso_unavailable")
    if user is None:
        return _login_error("account_conflict")
    if not user.is_active:
        return _login_error("disabled")

    flask_login.login_user(user, remember=False)
    try:
        arm_pin_unlock_session(user.id)
    except Exception:
        db.session.rollback()
        flask_login.logout_user()
        current_app.logger.exception("Could not establish PIN session after SSO login")
        return _login_error("sso_unavailable")
    current_app.logger.info(f"User '{user.username}' logged in via SSO")
    return redirect(_safe_next(session.pop("oidc_next", None)))


@pin_transaction
def _upsert_user(claims: dict, settings: OidcSettings) -> Optional[User]:
    """Find or create the local user for these claims and sync profile data."""
    require_pin_mode()
    sub = claims["sub"]
    email = (claims.get("email") or "").strip().lower() or None

    user = User.query.filter_by(oidc_sub=sub).first()
    if user is None and email:
        # Adopt a pre-existing local repairer account with the same e-mail.
        # Local admins are never adopted — they stay the break-glass login.
        user = User.query.filter(
            db.func.lower(User.email) == email,
            User.oidc_sub.is_(None),
            User.is_admin.is_(False),
        ).first()

    if user is None:
        if email and User.query.filter(db.func.lower(User.email) == email).first():
            current_app.logger.warning("OIDC login: e-mail already used by a local admin account")
            return None
        user = User(
            username=_unique_username(claims.get("preferred_username") or email or sub),
            email=email or f"{sub[:40]}@sso.invalid",
            password_hash=_UNUSABLE_PASSWORD,
        )
        db.session.add(user)

    if not user.is_approved:
        # Self-registered accounts never had a verified e-mail: whoever registered
        # it must not keep a working password once the real owner signs in via SSO.
        user.password_hash = _UNUSABLE_PASSWORD
    user.oidc_sub = sub
    user.is_approved = True
    _sync_names(user, claims)
    if email and email != (user.email or "").lower():
        if not User.query.filter(db.func.lower(User.email) == email, User.id != user.id).first():
            user.email = email
    # A configured but missing claim means the scope was not granted (e.g. wrong
    # scopes): keep the stored values instead of wiping admin rights and PINs.
    # An empty claim name disables the mapping.
    admin_claim = settings.admin_claim
    if not admin_claim or admin_claim in claims:
        admin = claims.get(admin_claim)
        user.is_admin = admin is True or (isinstance(admin, str) and admin.lower() == "true")
    else:
        current_app.logger.warning(
            "OIDC claim '%s' missing; admin role unchanged (check the scopes)",
            admin_claim,
        )
    pin_claim = settings.pin_claim
    if not pin_claim or pin_claim in claims:
        sync_provider_pin(user, claims.get(pin_claim))
    else:
        current_app.logger.warning(
            "OIDC claim '%s' missing; PIN unchanged (check the scopes)", pin_claim
        )

    db.session.commit()
    return user


def _sync_names(user: User, claims: dict) -> None:
    """Sync provider-managed names without splitting multi-word surnames."""
    given_name = str(claims.get("given_name") or "").strip()
    family_name = str(claims.get("family_name") or "").strip()
    full_name = str(claims.get("name") or "").strip()
    parsed_names = re.split(r"\s+", full_name, maxsplit=1) if full_name else []

    if given_name:
        user.vorname = given_name
    elif parsed_names:
        user.vorname = parsed_names[0]

    if family_name:
        user.nachname = family_name
    elif parsed_names:
        user.nachname = parsed_names[1] if len(parsed_names) == 2 else None


def _unique_username(base: str) -> str:
    base = re.sub(r"[^\w.@-]", "", base)[:90] or "user"
    candidate, n = base, 1
    while User.query.filter_by(username=candidate).first():
        n += 1
        candidate = f"{base}{n}"
    return candidate
