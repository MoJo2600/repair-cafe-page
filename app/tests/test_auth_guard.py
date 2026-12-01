"""
Every /api endpoint must reject anonymous requests unless it is explicitly
marked @public_endpoint. A new endpoint without protection fails this test.
"""

import re

import pytest

# (endpoint name, method) pairs that are intentionally reachable without login.
PUBLIC = {
    ("health.healthcheck", "GET"),
    ("auth.api_login", "POST"),
    ("auth.api_register", "POST"),
    ("auth.api_pin_session_status", "GET"),
    ("config.get_logo", "GET"),
    ("config.get_celebration_sound", "GET"),
    ("oidc.auth_config", "GET"),
    ("oidc.oidc_login", "GET"),
    ("oidc.oidc_callback", "GET"),
}


def _api_routes(app):
    for rule in app.url_map.iter_rules():
        if not rule.rule.startswith("/api/"):
            continue
        for method in sorted(rule.methods - {"HEAD", "OPTIONS"}):
            # Fill URL parameters with a dummy value that satisfies int converters.
            url = re.sub(r"<(?:[^:>]+:)?[^>]+>", "1", rule.rule)
            yield rule.endpoint, method, url


def test_public_allowlist_matches_routes(app):
    routes = {(endpoint, method) for endpoint, method, _ in _api_routes(app)}
    assert PUBLIC <= routes, f"stale entries in PUBLIC: {PUBLIC - routes}"


def test_anonymous_requests_are_rejected(app, client):
    unprotected = []
    for endpoint, method, url in _api_routes(app):
        if (endpoint, method) in PUBLIC:
            continue
        try:
            resp = client.open(url, method=method, json={})
        except Exception as e:  # the handler ran, so it was reachable
            unprotected.append(f"{method} {url} -> raised {type(e).__name__}")
            continue
        if resp.status_code != 401:
            unprotected.append(f"{method} {url} -> {resp.status_code}")
    assert not unprotected, "endpoints reachable without login:\n" + "\n".join(unprotected)


@pytest.mark.parametrize(
    "url", ["/api/healthz", "/api/config/logo", "/api/config/celebration-sound"]
)
def test_public_endpoints_need_no_login(client, url):
    assert client.get(url).status_code != 401


# Endpoints that only administrators may use (helpers get 403).
ADMIN_ONLY = [
    ("GET", "/api/export"),
    ("POST", "/api/users"),
    ("DELETE", "/api/users/1/registration"),
    ("GET", "/api/config/label-printer"),
    ("PUT", "/api/config/label-printer"),
    ("GET", "/api/config/security"),
    ("PUT", "/api/config/security"),
    ("GET", "/api/config/uploads"),
    ("GET", "/api/config/workshop-network"),
    ("GET", "/api/config/oidc"),
    ("PUT", "/api/config/oidc"),
    ("POST", "/api/config/oidc/test"),
    ("GET", "/api/config/pin-mode"),
    ("PUT", "/api/config/pin-mode"),
    ("POST", "/api/config/celebration-sound"),
    ("DELETE", "/api/config/celebration-sound"),
]


@pytest.mark.parametrize("method,url", ADMIN_ONLY)
def test_admin_endpoints_reject_helpers(helper_client, method, url):
    assert helper_client.open(url, method=method, json={}).status_code == 403


def test_cors_disabled_by_default(client):
    resp = client.get("/api/healthz", headers={"Origin": "https://evil.example"})
    assert "Access-Control-Allow-Origin" not in resp.headers


@pytest.mark.parametrize(
    "headers",
    [
        {"Origin": "https://wiki.repaircafe-hemau.de"},
        {"Origin": "null"},
        {"Sec-Fetch-Site": "cross-site"},
    ],
)
@pytest.mark.parametrize(
    "method,url",
    [("POST", "/api/repairs"), ("PUT", "/api/repairs/1"), ("DELETE", "/api/repairs/1")],
)
def test_cross_site_writes_are_rejected(helper_client, method, url, headers):
    resp = helper_client.open(url, method=method, json={}, headers=headers)
    assert resp.status_code == 403
    assert resp.get_json()["error"] == "Cross-site requests are not allowed"


def test_cross_site_login_is_rejected(client, helper_user):
    resp = client.post(
        "/api/auth/login",
        json={"username": "helfer", "password": "secret"},
        headers={"Origin": "https://evil.example"},
    )
    assert resp.status_code == 403


def test_same_origin_write_and_cross_site_read_are_allowed(helper_client):
    origin = {"Origin": "http://localhost"}
    assert helper_client.post("/api/repairs", json={}, headers=origin).status_code == 400
    cross = {"Origin": "https://evil.example", "Sec-Fetch-Site": "cross-site"}
    assert helper_client.get("/api/list", headers=cross).status_code == 200
