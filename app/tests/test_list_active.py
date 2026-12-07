"""GET /api/list?active=true: what the overview polls."""

from datetime import datetime, timezone

from app.extensions import db
from app.models import AppConfig, Repair
from app.tests.test_repair_change_logs import _create_repair


def _repair_in(client, status: str, handed_over: bool = False) -> int:
    repair_id = _create_repair(client)
    repair = db.session.get(Repair, repair_id)
    repair.status = status
    if handed_over:
        repair.handed_over_at = datetime.now(timezone.utc)
    db.session.commit()
    return repair_id


def _ids(client, query: str = "") -> set[int]:
    resp = client.get(f"/api/list{query}")
    assert resp.status_code == 200
    body = resp.get_json()
    assert body["count"] == len(body["data"])
    return {item["id"] for item in body["data"]}


def _setup(client) -> dict[str, int]:
    return {
        "open": _repair_in(client, "Offen"),
        "in_progress": _repair_in(client, "In Bearbeitung"),
        "pickup": _repair_in(client, "Repariert"),
        "handed_over": _repair_in(client, "Nicht Repariert", handed_over=True),
    }


def test_without_filter_all_repairs_are_listed(helper_client):
    ids = _setup(helper_client)

    assert _ids(helper_client) == set(ids.values())


def test_active_lists_open_and_in_progress(helper_client):
    ids = _setup(helper_client)

    assert _ids(helper_client, "?active=true") == {ids["open"], ids["in_progress"]}


def test_user_filter_lists_only_repairs_assigned_to_that_user(helper_client, helper_user):
    ids = _setup(helper_client)
    assigned_id = ids["in_progress"]
    assigned_repair = db.session.get(Repair, assigned_id)
    assigned_repair.user_id = helper_user.id
    db.session.get(Repair, ids["pickup"]).user_id = helper_user.id
    db.session.commit()

    assert _ids(helper_client, f"?user_id={helper_user.id}") == {
        assigned_id,
        ids["pickup"],
    }
    assert _ids(helper_client, f"?active=true&user_id={helper_user.id}") == {assigned_id}
    assert _ids(
        helper_client,
        f"?customer_id={assigned_repair.customer_id}&user_id={helper_user.id}",
    ) == {assigned_id}


def test_active_includes_pickup_when_handover_is_enabled(helper_client):
    ids = _setup(helper_client)
    db.session.get(AppConfig, "general.repair_handover_enabled").value = "true"
    db.session.commit()

    assert _ids(helper_client, "?active=true") == {
        ids["open"],
        ids["in_progress"],
        ids["pickup"],
    }


def test_disposed_repair_is_not_active_until_disposal_is_reset(helper_client):
    ids = _setup(helper_client)
    db.session.get(AppConfig, "general.repair_handover_enabled").value = "true"
    db.session.commit()
    path = f"/api/repairs/{ids['pickup']}/disposal"
    assert helper_client.post(path).status_code == 200
    assert ids["pickup"] not in _ids(helper_client, "?active=true")
    dashboard = helper_client.get("/api/auth/pin-session/dashboard")
    assert dashboard.status_code == 200
    assert ids["pickup"] not in {
        item["id"] for item in dashboard.get_json()["ready_for_pickup_items"]
    }
    assert helper_client.delete(path).status_code == 200
    assert ids["pickup"] in _ids(helper_client, "?active=true")
    dashboard = helper_client.get("/api/auth/pin-session/dashboard")
    assert ids["pickup"] in {item["id"] for item in dashboard.get_json()["ready_for_pickup_items"]}


def test_list_items_carry_latest_log_and_photo_fields(helper_client):
    _setup(helper_client)

    item = helper_client.get("/api/list?active=true").get_json()["data"][0]

    assert "latest_log" in item and "device_photo_id" in item
    assert item["customer"]["nachname"] == "Mustermann"
