"""
OIDC login flow with a stubbed provider client (no network).
"""

import pytest
from werkzeug.security import generate_password_hash

from app.extensions import db
from app.models import AppConfig, PinUnlockSession, User
from app.schemas import OidcSettingsUpdate
from app.services import runtime_settings
from app.services.pin_service import hash_pin_code


class FakeOidcProvider:
    """Stands in for the Authlib client registered by init_oidc."""

    def __init__(self):
        self.claims = {}
        self.fail = False
        self.last_authorize_kwargs = None

    def authorize_redirect(self, redirect_uri, **kwargs):
        from flask import redirect

        self.last_authorize_kwargs = {"redirect_uri": redirect_uri, **kwargs}
        return redirect("https://auth.example/authorize")

    def authorize_access_token(self):
        if self.fail:
            raise RuntimeError("state mismatch")
        return {"userinfo": dict(self.claims)}


def _oidc_settings(**changes):
    runtime_settings.save(runtime_settings.OIDC, OidcSettingsUpdate(**changes))
    db.session.commit()


@pytest.fixture
def sso(app, monkeypatch):
    app.config["PUBLIC_URL"] = "https://reparaturen.example"
    _oidc_settings(
        enabled=True,
        issuer="https://auth.example/application/o/repaircafe-page/",
        client_id="repaircafe-page",
        client_secret="secret",
        denied_groups="Kind",
        pin_claim="door_code",
    )
    fake = FakeOidcProvider()
    monkeypatch.setattr("app.auth.oidc.oidc_client", lambda settings=None: fake)
    return fake


def _claims(**overrides):
    claims = {
        "sub": "hashed-sub-1",
        "email": "Anna@Example.org",
        "name": "Anna Beispiel",
        "preferred_username": "anna",
        "groups": ["Ordentliches Mitglied"],
        "repaircafe_admin": False,
        "door_code": "123456",
    }
    claims.update(overrides)
    return claims


def _sso_login(client, sso, **overrides):
    sso.claims = _claims(**overrides)
    return client.get("/api/auth/oidc/callback")


def test_auth_config_reports_sso(client, sso):
    assert client.get("/api/auth/config").get_json() == {
        "oidc_enabled": True,
        "registration_enabled": False,
    }


def test_auth_config_without_sso(client):
    assert client.get("/api/auth/config").get_json() == {
        "oidc_enabled": False,
        "registration_enabled": True,
    }


def test_login_redirects_with_prompt_login(client, sso):
    resp = client.get("/api/auth/oidc/login?next=/repairs")
    assert resp.status_code == 302
    assert sso.last_authorize_kwargs == {
        "redirect_uri": "https://reparaturen.example/api/auth/oidc/callback",
        "prompt": "login",
    }


def test_login_behind_cloudflare_access_skips_prompt(client, sso):
    resp = client.get("/api/auth/oidc/login", headers={"Cf-Access-Jwt-Assertion": "eyJ.x.y"})
    assert resp.status_code == 302
    assert sso.last_authorize_kwargs == {
        "redirect_uri": "https://reparaturen.example/api/auth/oidc/callback",
    }


def test_callback_keeps_pin_and_admin_when_claims_are_missing(client, sso):
    _sso_login(client, sso, repaircafe_admin=True)
    user = User.query.filter_by(oidc_sub="hashed-sub-1").one()
    assert user.is_admin is True and user.pin_code_hash == hash_pin_code("123456")
    client.post("/api/auth/logout")

    sso.claims = _claims()
    del sso.claims["door_code"], sso.claims["repaircafe_admin"]
    client.get("/api/auth/oidc/callback")
    db.session.refresh(user)
    assert user.is_admin is True
    assert user.pin_code_hash == hash_pin_code("123456")


def test_empty_claim_names_disable_admin_and_pin_mapping(app, client, sso):
    _oidc_settings(admin_claim="", pin_claim="")
    _sso_login(client, sso, repaircafe_admin=True)
    user = User.query.filter_by(oidc_sub="hashed-sub-1").one()
    assert user.is_admin is False
    assert user.is_approved is True
    assert user.is_oidc is True
    assert user.pin_code_hash is None


def test_callback_updates_and_clears_present_claims(client, sso):
    _sso_login(client, sso, repaircafe_admin=True)
    client.post("/api/auth/logout")
    _sso_login(client, sso, door_code="654321", repaircafe_admin=False)
    user = User.query.filter_by(oidc_sub="hashed-sub-1").one()
    assert user.is_admin is False
    assert user.pin_code_hash == hash_pin_code("654321")
    client.post("/api/auth/logout")
    _sso_login(client, sso, door_code=None)
    db.session.refresh(user)
    assert user.pin_code_hash is None


def test_callback_creates_user_and_logs_in(client, sso):
    client.get("/api/auth/oidc/login?next=/repairs")
    resp = _sso_login(client, sso)

    assert resp.status_code == 302
    assert resp.headers["Location"] == "/repairs"
    user = User.query.filter_by(oidc_sub="hashed-sub-1").one()
    assert (user.username, user.email, user.vorname, user.nachname) == (
        "anna",
        "anna@example.org",
        "Anna",
        "Beispiel",
    )
    assert user.is_admin is False
    assert user.pin_code_hash == hash_pin_code("123456")
    assert "123456" not in (user.pin_code_hash or "")
    assert client.get("/api/auth/me").status_code == 200
    with client.session_transaction() as browser_session:
        session_id = browser_session.get("pin_unlock_session_id")
    grant = PinUnlockSession.query.filter_by(session_id=session_id).one()
    assert grant.active_user_id == user.id
    assert grant.is_locked is False


@pytest.mark.parametrize("next_param", ["//evil.example", "https://evil.example", "/\\evil"])
def test_open_redirect_is_blocked(client, sso, next_param):
    client.get("/api/auth/oidc/login", query_string={"next": next_param})
    assert _sso_login(client, sso).headers["Location"] == "/"


def test_admin_role_follows_claim(client, sso):
    _sso_login(client, sso, repaircafe_admin=True)
    assert User.query.filter_by(oidc_sub="hashed-sub-1").one().is_admin is True
    _sso_login(client, sso, repaircafe_admin=False)
    assert User.query.filter_by(oidc_sub="hashed-sub-1").one().is_admin is False


def test_denied_group_is_refused(client, sso):
    resp = _sso_login(client, sso, groups=["Kind"])
    assert resp.headers["Location"] == "/login?error=forbidden"
    assert User.query.filter_by(oidc_sub="hashed-sub-1").first() is None
    assert client.get("/api/auth/me").status_code == 401


def test_failed_token_exchange(client, sso):
    sso.fail = True
    assert client.get("/api/auth/oidc/callback").headers["Location"] == "/login?error=sso_failed"


def test_existing_local_repairer_is_adopted_by_email(client, sso):
    db.session.add(
        User(
            username="anna_alt",
            email="anna@example.org",
            password_hash="x",
            is_approved=False,
        )
    )
    db.session.commit()
    _sso_login(client, sso)
    anna = User.query.filter_by(email="anna@example.org").all()
    assert [(u.username, u.oidc_sub) for u in anna] == [("anna_alt", "hashed-sub-1")]
    assert anna[0].is_approved is True
    # Nobody verified the e-mail of the self-registration: its password must die.
    assert anna[0].password_hash == "!"


def test_adopting_an_approved_local_account_keeps_its_password(client, sso):
    db.session.add(User(username="anna_alt", email="anna@example.org", password_hash="x"))
    db.session.commit()
    _sso_login(client, sso)
    assert User.query.filter_by(username="anna_alt").one().password_hash == "x"


def test_callback_prefers_standard_name_claims_and_keeps_surname(client, sso):
    _sso_login(
        client,
        sso,
        given_name="Anna Maria",
        family_name="von Musterhausen",
        name="Falscher Name",
    )
    user = User.query.filter_by(oidc_sub="hashed-sub-1").one()
    assert (user.vorname, user.nachname) == ("Anna Maria", "von Musterhausen")


def test_callback_parses_name_at_first_space(client, sso):
    _sso_login(client, sso, name="Anna Maria von Musterhausen")
    user = User.query.filter_by(oidc_sub="hashed-sub-1").one()
    assert (user.vorname, user.nachname) == ("Anna", "Maria von Musterhausen")


def test_callback_preserves_names_when_name_claims_are_absent(client, sso):
    sso.claims = _claims()
    del sso.claims["name"]
    client.get("/api/auth/oidc/callback")
    user = User.query.filter_by(oidc_sub="hashed-sub-1").one()
    user.vorname, user.nachname = "Gespeichert", "Nachname"
    db.session.commit()
    client.post("/api/auth/logout")

    sso.claims = _claims()
    del sso.claims["name"]
    client.get("/api/auth/oidc/callback")
    assert (user.vorname, user.nachname) == ("Gespeichert", "Nachname")


def test_callback_does_not_resync_username(client, sso):
    _sso_login(client, sso, preferred_username="anna")
    user = User.query.filter_by(oidc_sub="hashed-sub-1").one()
    client.post("/api/auth/logout")
    _sso_login(client, sso, preferred_username="anna_neu")
    assert user.username == "anna"


def test_local_admin_is_never_adopted(client, sso):
    # the startup tasks already created a local "admin"; give it the member's e-mail
    admin = User.query.filter_by(username="admin").one()
    admin.email = "anna@example.org"
    db.session.commit()

    resp = _sso_login(client, sso)
    assert resp.headers["Location"] == "/login?error=account_conflict"
    assert admin.oidc_sub is None


def test_invalid_provider_pin_is_not_stored(client, sso):
    _sso_login(client, sso, door_code="12ab")
    assert User.query.filter_by(oidc_sub="hashed-sub-1").one().pin_code_hash is None


def test_reassigned_provider_pin_moves_to_new_holder(client, sso):
    _sso_login(client, sso)
    client.post("/api/auth/logout")
    _sso_login(
        client, sso, sub="hashed-sub-2", email="bernd@example.org", preferred_username="bernd"
    )

    holders = User.query.filter(User.pin_code_hash == hash_pin_code("123456")).all()
    assert [u.oidc_sub for u in holders] == ["hashed-sub-2"]


def test_custom_claim_names(client, sso, app):
    _oidc_settings(pin_claim="member_pin", admin_claim="staff", groups_claim="roles")
    assert _sso_login(client, sso, member_pin="001234", staff=True).status_code == 302
    user = User.query.filter_by(oidc_sub="hashed-sub-1").one()
    assert user.pin_code_hash == hash_pin_code("001234")
    assert user.is_admin is True
    assert _sso_login(client, sso, roles=["Kind"]).headers["Location"] == "/login?error=forbidden"


@pytest.mark.parametrize("value", [False, "false", "0", None, [], {"role": "admin"}])
def test_admin_claim_is_not_truthiness_based(client, sso, value):
    _sso_login(client, sso, repaircafe_admin=value)
    assert User.query.filter_by(oidc_sub="hashed-sub-1").one().is_admin is False


def test_missing_optional_claims_allow_standard_provider(client, sso):
    sso.claims = {"sub": "standard-user", "email": "standard@example.org"}
    assert client.get("/api/auth/oidc/callback").headers["Location"] == "/"
    user = User.query.filter_by(oidc_sub="standard-user").one()
    assert user.is_admin is False
    assert user.pin_code_hash is None


@pytest.mark.parametrize("value", [None, "", "12345", "abcdef", "１２３４５６", "123456\n789"])
def test_invalid_or_removed_provider_pin_clears_old_value(client, sso, value):
    _sso_login(client, sso)
    _sso_login(client, sso, door_code=value)
    assert User.query.filter_by(oidc_sub="hashed-sub-1").one().pin_code_hash is None


def test_local_mode_does_not_sync_provider_pin(client, sso, app):
    from app.services.pin_service import change_pin_mode, generate_pin

    change_pin_mode("local", "oidc")
    _sso_login(client, sso)
    user = User.query.filter_by(oidc_sub="hashed-sub-1").one()
    assert user.pin_code_hash is None
    code = generate_pin(user.id)
    _sso_login(client, sso, door_code="999999")
    assert user.pin_code_hash == hash_pin_code(code)


def test_provider_client_follows_the_settings(app):
    from app.auth.oidc import oidc_client

    app.config["PUBLIC_URL"] = "https://app.example"
    _oidc_settings(
        enabled=True,
        issuer="https://provider.example",
        client_id="test",
        client_secret="test",
        scopes="openid profile email custom",
    )
    first = oidc_client()
    assert first.client_kwargs["scope"] == "openid profile email custom"
    assert oidc_client() is first

    _oidc_settings(scopes="openid email")

    second = oidc_client()
    assert second is not first
    assert second.client_kwargs["scope"] == "openid email"


def _local_user(username, is_admin, oidc_sub=None):
    db.session.add(
        User(
            username=username,
            email=f"{username}@example.org",
            password_hash=generate_password_hash("secret"),
            is_admin=is_admin,
            oidc_sub=oidc_sub,
        )
    )
    db.session.commit()


def test_password_login_only_for_local_admins_when_sso_enabled(client, sso):
    _local_user("chef", is_admin=True)
    _local_user("helfer", is_admin=False)
    _local_user("sso_admin", is_admin=True, oidc_sub="sub-x")

    def login(u):
        return client.post("/api/auth/login", json={"username": u, "password": "secret"})

    assert login("chef").status_code == 200
    client.post("/api/auth/logout")
    assert login("helfer").status_code == 403
    assert login("sso_admin").status_code == 403


def test_password_login_unrestricted_without_sso(client):
    _local_user("helfer", is_admin=False)
    resp = client.post("/api/auth/login", json={"username": "helfer", "password": "secret"})
    assert resp.status_code == 200


def test_sso_can_be_switched_off_at_runtime(client, sso):
    _oidc_settings(enabled=False)

    assert client.get("/api/auth/config").get_json() == {
        "oidc_enabled": False,
        "registration_enabled": True,
    }
    assert client.get("/api/auth/oidc/login").status_code == 404


# ── Settings page (/api/config/oidc) ──────────────────────────────────────────


@pytest.fixture
def admin_client(client, app):
    _local_user("ssoadmin", is_admin=True)
    client.post("/api/auth/login", json={"username": "ssoadmin", "password": "secret"})
    app.config["PUBLIC_URL"] = "https://reparaturen.example"
    return client


COMPLETE = {
    "enabled": True,
    "issuer": "https://auth.example/o/rc/",
    "client_id": "rc",
    "client_secret": "s3cret",
}


def test_oidc_settings_are_admin_only(client):
    _local_user("helfer", is_admin=False)
    client.post("/api/auth/login", json={"username": "helfer", "password": "secret"})

    assert client.get("/api/config/oidc").status_code == 403
    assert client.put("/api/config/oidc", json={}).status_code == 403
    assert client.post("/api/config/oidc/test", json={"issuer": "https://x"}).status_code == 403


def test_oidc_secret_is_stored_encrypted_and_never_returned(admin_client):
    resp = admin_client.put("/api/config/oidc", json=COMPLETE)

    assert resp.status_code == 200, resp.get_json()
    body = resp.get_json()
    assert "client_secret" not in body
    assert body["client_secret_set"] is True
    assert body["active"] is True
    assert body["redirect_uri"] == "https://reparaturen.example/api/auth/oidc/callback"
    stored = db.session.get(AppConfig, "oidc.client_secret").value
    assert stored and "s3cret" not in stored
    assert runtime_settings.load(runtime_settings.OIDC).client_secret == "s3cret"


def test_omitted_secret_is_kept(admin_client):
    admin_client.put("/api/config/oidc", json=COMPLETE)

    admin_client.put("/api/config/oidc", json={"client_id": "other"})

    assert runtime_settings.load(runtime_settings.OIDC).client_secret == "s3cret"


@pytest.mark.parametrize("missing", ["issuer", "client_id", "client_secret"])
def test_incomplete_sso_cannot_be_switched_on(admin_client, missing):
    resp = admin_client.put("/api/config/oidc", json={**COMPLETE, missing: ""})

    assert resp.status_code == 400
    assert runtime_settings.load(runtime_settings.OIDC).enabled is False


def test_sso_needs_public_url(admin_client, app):
    app.config["PUBLIC_URL"] = ""

    resp = admin_client.put("/api/config/oidc", json=COMPLETE)

    assert resp.status_code == 400
    assert "PUBLIC_URL" in resp.get_json()["error"]


@pytest.mark.parametrize(
    "change",
    [{"scopes": "email profile"}, {"issuer": "auth.example"}, {"admin_claim": "a b"}],
)
def test_invalid_oidc_values_are_rejected(admin_client, change):
    assert admin_client.put("/api/config/oidc", json=change).status_code == 400


def test_denied_groups_are_normalized(admin_client):
    resp = admin_client.put("/api/config/oidc", json={"denied_groups": " Kind,, Gast ,Kind"})

    assert resp.get_json()["denied_groups"] == "Kind, Gast"


def test_secret_is_lost_when_the_secret_key_changes(app):
    _oidc_settings(client_secret="s3cret")
    app.config["SECRET_KEY"] = "another-secret-key"

    assert runtime_settings.load(runtime_settings.OIDC).client_secret == ""


def test_environment_seeds_sso_once(app, monkeypatch):
    AppConfig.query.filter(AppConfig.key.like("oidc.%")).delete(synchronize_session=False)
    db.session.commit()
    monkeypatch.setenv("OIDC_ISSUER", "https://auth.example/o/rc/")
    monkeypatch.setenv("OIDC_CLIENT_ID", "rc")
    monkeypatch.setenv("OIDC_CLIENT_SECRET", "s3cret")
    monkeypatch.setenv("OIDC_ADMIN_CLAIM", "")
    monkeypatch.setenv("OIDC_SCOPES", "")
    monkeypatch.setenv("OIDC_DENIED_GROUPS", "Kind,Gast")

    runtime_settings.seed_from_environment()

    settings = runtime_settings.load(runtime_settings.OIDC)
    assert settings.enabled is True
    assert settings.client_secret == "s3cret"
    assert settings.admin_claim == ""  # an empty variable disabled the mapping
    assert settings.scopes == "openid email profile"  # empty scopes are invalid
    assert settings.denied_group_names() == {"Kind", "Gast"}


class _Response:
    def __init__(self, status, body):
        self.status_code = status
        self._body = body

    def json(self):
        if isinstance(self._body, Exception):
            raise self._body
        return self._body


DISCOVERY = {
    "issuer": "https://auth.example/o/rc/",
    "authorization_endpoint": "https://auth.example/authorize",
    "token_endpoint": "https://auth.example/token",
    "jwks_uri": "https://auth.example/jwks",
}


@pytest.mark.parametrize(
    "response, ok, text",
    [
        (_Response(200, DISCOVERY), True, "Anbieter gefunden"),
        (_Response(404, {}), False, "HTTP 404"),
        (_Response(200, ValueError("no json")), False, "kein Discovery-Dokument"),
        (_Response(200, {**DISCOVERY, "jwks_uri": ""}), False, "jwks_uri"),
        (_Response(200, {**DISCOVERY, "issuer": "https://other"}), False, "anderen Issuer"),
    ],
)
def test_provider_check(admin_client, monkeypatch, response, ok, text):
    calls = []

    def fake_get(url, **kwargs):
        calls.append(url)
        return response

    monkeypatch.setattr("app.auth.oidc.requests.get", fake_get)

    body = admin_client.post(
        "/api/config/oidc/test", json={"issuer": "https://auth.example/o/rc/"}
    ).get_json()

    assert calls == ["https://auth.example/o/rc/.well-known/openid-configuration"]
    assert body["ok"] is ok
    assert text in body["message"]


def test_provider_check_reports_unreachable_provider(admin_client, monkeypatch):
    import requests

    def fail(url, **kwargs):
        raise requests.ConnectionError("refused")

    monkeypatch.setattr("app.auth.oidc.requests.get", fail)

    body = admin_client.post(
        "/api/config/oidc/test", json={"issuer": "https://x.example"}
    ).get_json()

    assert body == {
        "ok": False,
        "message": "Anbieter nicht erreichbar: https://x.example/.well-known/openid-configuration",
    }


def test_login_outside_the_workshop_ranges_skips_prompt(client, sso):
    from app.schemas import WorkshopNetworkSettingsUpdate

    runtime_settings.save(
        runtime_settings.WORKSHOP_NETWORK,
        WorkshopNetworkSettingsUpdate(workshop_networks="192.168.178.0/24"),
    )
    db.session.commit()

    client.get("/api/auth/oidc/login", environ_base={"REMOTE_ADDR": "203.0.113.5"})
    assert "prompt" not in sso.last_authorize_kwargs
    client.get("/api/auth/oidc/login", environ_base={"REMOTE_ADDR": "192.168.178.20"})
    assert sso.last_authorize_kwargs["prompt"] == "login"
