"""
Central API error handling (register_error_handlers in app/__init__.py): every
error is a JSON body {"reply": "error", "error": ...}, missing records are 404
and unexpected exceptions roll back and answer 500.
"""

import pytest

from app.models import Repair
from app.tests.conftest import _make_user, login_as
from app.tests.test_repair_change_logs import _create_repair


@pytest.fixture
def admin_client(helper_client):
    _make_user("erroradmin", is_admin=True)
    login_as(helper_client, "erroradmin")
    return helper_client


@pytest.mark.parametrize(
    "method,url,body",
    [
        ("put", "/api/repairs/9999", {"geraet_art": "Toaster"}),
        ("delete", "/api/repairs/9999", None),
        ("get", "/api/repairs/9999/disclaimer", None),
        ("get", "/api/repairs/9999/cancellation", None),
        ("get", "/api/customers/9999", None),
    ],
)
def test_missing_record_is_404_json(admin_client, method, url, body):
    call = getattr(admin_client, method)
    resp = call(url, json=body) if body is not None else call(url)

    assert resp.status_code == 404
    assert resp.get_json() == {"reply": "error", "error": "Not Found"}


def test_unknown_api_path_is_404_json(helper_client):
    resp = helper_client.get("/api/does-not-exist")

    assert resp.status_code == 404
    assert resp.get_json()["reply"] == "error"


def test_wrong_method_is_405_json(helper_client):
    resp = helper_client.patch("/api/list")

    assert resp.status_code == 405
    assert resp.get_json()["reply"] == "error"


@pytest.mark.parametrize(
    "data,content_type",
    [
        ("{not json", "application/json"),
        ("", "application/json"),
        ("geraet_art=Toaster", "application/x-www-form-urlencoded"),
    ],
)
def test_body_that_is_not_json_is_400(helper_client, data, content_type):
    repair_id = _create_repair(helper_client)

    resp = helper_client.put(
        f"/api/repairs/{repair_id}", data=data, content_type=content_type
    )

    assert resp.status_code == 400
    assert resp.get_json() == {"reply": "error", "error": "Request body must be JSON"}


def test_json_that_is_not_an_object_is_a_validation_error(helper_client):
    repair_id = _create_repair(helper_client)

    resp = helper_client.put(f"/api/repairs/{repair_id}", json=["Toaster"])

    assert resp.status_code == 400
    assert resp.get_json()["error"] == "Validation failed"


def test_unexpected_error_rolls_back_and_is_500_json(helper_client, monkeypatch):
    repair_id = _create_repair(helper_client)

    def broken_log(*_args, **_kwargs):
        raise RuntimeError("boom")

    # Fails after the view changed the repair, before the commit
    monkeypatch.setattr("app.services.repair_service._log_change", broken_log)
    resp = helper_client.put(f"/api/repairs/{repair_id}", json={"geraet_art": "Wasserkocher"})

    assert resp.status_code == 500
    assert resp.get_json() == {"reply": "error", "error": "Internal Server Error"}
    assert Repair.query.get(repair_id).geraet_art == "Toaster"


def test_non_api_paths_keep_the_default_error_page(client):
    resp = client.get("/no-such-page")

    assert resp.status_code == 404
    assert resp.mimetype != "application/json"
