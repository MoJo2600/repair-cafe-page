"""
Repair status rules enforced by PUT /api/repairs/<id> (docs/ARCHITECTURE.md,
"Repair status model"): the full transition table, required fields per target
status, allowed status details and the side effects of closing and reopening.
"""

from datetime import datetime, timezone

import pytest

from app.extensions import db
from app.models import Repair
from app.tests.test_repair_change_logs import _create_repair

STATUSES = ["Offen", "In Bearbeitung", "Repariert", "Nicht Repariert"]
CLOSED = {"Repariert", "Nicht Repariert"}

# Written down independently of the implementation on purpose.
ALLOWED = {
    ("Offen", "In Bearbeitung"),
    ("In Bearbeitung", "Offen"),
    ("In Bearbeitung", "Repariert"),
    ("In Bearbeitung", "Nicht Repariert"),
    ("Repariert", "Offen"),
    ("Repariert", "In Bearbeitung"),
    ("Nicht Repariert", "Offen"),
    ("Nicht Repariert", "In Bearbeitung"),
}


def _put_in_state(repair_id: int, status: str, user_id: int, handed_over: bool = False):
    """Put a repair directly into a status, with everything that status needs."""
    repair = db.session.get(Repair, repair_id)
    repair.status = status
    repair.user_id = None if status == "Offen" else user_id
    repair.reparatur_besch = "Sicherung getauscht"
    repair.status_detail = "Abbruch" if status == "Nicht Repariert" else None
    closed = status in CLOSED
    repair.closed_at = datetime(2026, 11, 1, tzinfo=timezone.utc) if closed else None
    if closed and handed_over:
        repair.handed_over_at = datetime(2026, 11, 2, tzinfo=timezone.utc)
        repair.handed_over_by_id = user_id
    db.session.commit()
    return repair


def _valid_payload(to_status: str, user_id: int) -> dict:
    """A request that satisfies every requirement of the target status."""
    payload = {"status": to_status, "user_id": user_id, "reparatur_besch": "Neu gemacht"}
    if to_status == "Nicht Repariert":
        payload["status_detail"] = "Nicht moeglich"
    return payload


@pytest.mark.parametrize(
    "from_status,to_status",
    [(a, b) for a in STATUSES for b in STATUSES if a != b],
)
def test_transition_table(helper_client, helper_user, from_status, to_status):
    repair_id = _create_repair(helper_client)
    _put_in_state(repair_id, from_status, helper_user.id)

    resp = helper_client.put(
        f"/api/repairs/{repair_id}", json=_valid_payload(to_status, helper_user.id)
    )

    if (from_status, to_status) in ALLOWED:
        assert resp.status_code == 200, resp.get_json()
        assert resp.get_json()["data"]["status"] == to_status
    else:
        assert resp.status_code == 409
        assert db.session.get(Repair, repair_id).status == from_status


@pytest.mark.parametrize("status", STATUSES)
def test_same_status_is_not_a_transition(helper_client, helper_user, status):
    repair_id = _create_repair(helper_client)
    _put_in_state(repair_id, status, helper_user.id)

    resp = helper_client.put(f"/api/repairs/{repair_id}", json={"geraet_art": "Wasserkocher"})

    assert resp.status_code == 200
    assert resp.get_json()["data"]["status"] == status


def test_in_progress_requires_a_repairer(helper_client):
    repair_id = _create_repair(helper_client)

    resp = helper_client.put(f"/api/repairs/{repair_id}", json={"status": "In Bearbeitung"})

    assert resp.status_code == 422
    assert db.session.get(Repair, repair_id).status == "Offen"


@pytest.mark.parametrize("to_status", sorted(CLOSED))
def test_closing_requires_a_repair_description(helper_client, helper_user, to_status):
    repair_id = _create_repair(helper_client)
    repair = _put_in_state(repair_id, "In Bearbeitung", helper_user.id)
    repair.reparatur_besch = None
    db.session.commit()
    payload = _valid_payload(to_status, helper_user.id)
    payload["reparatur_besch"] = "   "

    resp = helper_client.put(f"/api/repairs/{repair_id}", json=payload)

    assert resp.status_code == 422
    assert db.session.get(Repair, repair_id).status == "In Bearbeitung"


@pytest.mark.parametrize(
    "payload",
    [
        {"status": "Nicht Repariert"},  # detail missing
        {"status": "Nicht Repariert", "status_detail": "Keine Lust"},  # unknown detail
        {"status": "Repariert", "status_detail": "Abbruch"},  # detail not allowed here
        {"status_detail": "Abbruch"},  # detail without status
        {"status": "Kaputt"},  # unknown status
    ],
)
def test_invalid_status_or_detail_is_rejected(helper_client, helper_user, payload):
    repair_id = _create_repair(helper_client)
    _put_in_state(repair_id, "In Bearbeitung", helper_user.id)

    resp = helper_client.put(f"/api/repairs/{repair_id}", json={"reparatur_besch": "x", **payload})

    assert resp.status_code == 400
    assert db.session.get(Repair, repair_id).status == "In Bearbeitung"


@pytest.mark.parametrize("detail", ["Nicht moeglich", "Abbruch", "Wartezeit zu lang"])
def test_not_repaired_accepts_every_detail(helper_client, helper_user, detail):
    repair_id = _create_repair(helper_client)
    _put_in_state(repair_id, "In Bearbeitung", helper_user.id)
    payload = _valid_payload("Nicht Repariert", helper_user.id)
    payload["status_detail"] = detail

    resp = helper_client.put(f"/api/repairs/{repair_id}", json=payload)

    assert resp.status_code == 200
    assert resp.get_json()["data"]["status_detail"] == detail


@pytest.mark.parametrize("to_status", sorted(CLOSED))
def test_closing_sets_closed_at(helper_client, helper_user, to_status):
    repair_id = _create_repair(helper_client)
    _put_in_state(repair_id, "In Bearbeitung", helper_user.id)

    resp = helper_client.put(
        f"/api/repairs/{repair_id}", json=_valid_payload(to_status, helper_user.id)
    )

    assert resp.status_code == 200
    repair = db.session.get(Repair, repair_id)
    assert repair.closed_at is not None
    assert repair.user_id == helper_user.id
    assert repair.handed_over_at is None


@pytest.mark.parametrize("from_status", sorted(CLOSED))
def test_reopening_to_open_clears_closing_handover_and_repairer(
    helper_client, helper_user, from_status
):
    repair_id = _create_repair(helper_client)
    _put_in_state(repair_id, from_status, helper_user.id, handed_over=True)

    resp = helper_client.put(f"/api/repairs/{repair_id}", json={"status": "Offen"})

    assert resp.status_code == 200
    repair = db.session.get(Repair, repair_id)
    assert repair.closed_at is None
    assert repair.handed_over_at is None
    assert repair.handed_over_by_id is None
    assert repair.user_id is None
    assert repair.status_detail is None


@pytest.mark.parametrize("from_status", sorted(CLOSED))
def test_reopening_to_in_progress_keeps_repairer(helper_client, helper_user, from_status):
    repair_id = _create_repair(helper_client)
    _put_in_state(repair_id, from_status, helper_user.id, handed_over=True)

    resp = helper_client.put(f"/api/repairs/{repair_id}", json={"status": "In Bearbeitung"})

    assert resp.status_code == 200
    repair = db.session.get(Repair, repair_id)
    assert repair.closed_at is None
    assert repair.handed_over_at is None
    assert repair.handed_over_by_id is None
    assert repair.user_id == helper_user.id
    assert repair.status_detail is None


def test_back_to_open_from_in_progress_clears_repairer(helper_client, helper_user):
    repair_id = _create_repair(helper_client)
    _put_in_state(repair_id, "In Bearbeitung", helper_user.id)

    resp = helper_client.put(f"/api/repairs/{repair_id}", json={"status": "Offen"})

    assert resp.status_code == 200
    assert db.session.get(Repair, repair_id).user_id is None
