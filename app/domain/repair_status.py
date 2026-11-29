"""
Repair status rules: the statuses, which details each allows, which transitions
are allowed and which statuses count as closed.

This is the single place for these rules in the backend. The frontend copy lives in
frontend/src/domain/repairStatus.ts; app/tests/test_repair_status_rules.py and
frontend/src/domain/repairStatus.test.ts check both against the same table.
"""

from typing import Literal, get_args

OPEN = "Offen"
IN_PROGRESS = "In Bearbeitung"
REPAIRED = "Repariert"
NOT_REPAIRED = "Nicht Repariert"

# Used as a field type in the Pydantic schemas, so the OpenAPI spec and the
# generated frontend client carry the allowed values.
RepairStatus = Literal["Offen", "In Bearbeitung", "Repariert", "Nicht Repariert"]

REPAIR_STATUSES: tuple[str, ...] = get_args(RepairStatus)
assert REPAIR_STATUSES == (OPEN, IN_PROGRESS, REPAIRED, NOT_REPAIRED)

CLOSED_STATUSES = frozenset({REPAIRED, NOT_REPAIRED})

DETAIL_NOT_POSSIBLE = "Nicht moeglich"
DETAIL_CANCELLED = "Abbruch"
DETAIL_WAITED_TOO_LONG = "Wartezeit zu lang"

# Allowed status_detail values per status. Nicht Repariert requires one.
STATUS_DETAILS: dict[str, frozenset[str]] = {
    OPEN: frozenset(),
    IN_PROGRESS: frozenset(),
    REPAIRED: frozenset(),
    NOT_REPAIRED: frozenset({DETAIL_NOT_POSSIBLE, DETAIL_CANCELLED, DETAIL_WAITED_TOO_LONG}),
}
STATUSES_REQUIRING_DETAIL = frozenset({NOT_REPAIRED})

STATUS_TRANSITIONS: dict[str, frozenset[str]] = {
    OPEN: frozenset({IN_PROGRESS}),
    IN_PROGRESS: frozenset({OPEN, REPAIRED, NOT_REPAIRED}),
    REPAIRED: frozenset({OPEN, IN_PROGRESS}),
    NOT_REPAIRED: frozenset({OPEN, IN_PROGRESS}),
}


def is_closed(status: str | None) -> bool:
    """Repariert or Nicht Repariert."""
    return status in CLOSED_STATUSES


def can_transition(old_status: str, new_status: str) -> bool:
    """Whether a repair may change from old_status to new_status (keeping it is allowed)."""
    return new_status == old_status or new_status in STATUS_TRANSITIONS.get(old_status, ())


def requires_repairer(status: str) -> bool:
    """In Bearbeitung needs an assignee."""
    return status == IN_PROGRESS


def requires_description(status: str) -> bool:
    """Closing needs a repair description."""
    return is_closed(status)
