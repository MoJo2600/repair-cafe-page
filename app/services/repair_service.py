"""
Repair business logic: creating repairs, status and field updates with their side
effects, handover, and the change log entries that go with them.

The functions change the session but never commit; the view commits on success
and rolls back when a RepairRuleError is raised.
"""

import secrets
from datetime import datetime, timezone

from sqlalchemy import and_, or_

from app.domain import repair_status
from app.extensions import db
from app.models import Customer, Repair, RepairLog, Setting, User
from app.schemas import RepairCreate, RepairUpdate
from app.services import runtime_settings


class RepairRuleError(Exception):
    """A request breaks a repair rule; `status` is the HTTP status to answer with."""

    def __init__(self, message: str, status: int = 400):
        super().__init__(message)
        self.message = message
        self.status = status


# ---------------------------------------------------------------------------
# Queries
# ---------------------------------------------------------------------------


def active_repairs_filter():
    """
    SQL condition for repairs the workshop still deals with: Offen and In
    Bearbeitung, plus closed repairs waiting for pickup when handover tracking is on.
    """
    condition = Repair.status.in_([repair_status.OPEN, repair_status.IN_PROGRESS])
    if runtime_settings.load(runtime_settings.GENERAL).repair_handover_enabled:
        condition = or_(
            condition,
            and_(
                Repair.status.in_(repair_status.CLOSED_STATUSES),
                Repair.handed_over_at.is_(None),
                Repair.disposed_at.is_(None),
            ),
        )
    return condition


# ---------------------------------------------------------------------------
# Create
# ---------------------------------------------------------------------------


def create_repair(data: RepairCreate, actor_id: int | None) -> Repair:
    """
    Add a repair (and, without customer_id, a new customer from the contact fields).
    The raw signature is not stored; it only marks the disclaimer as signed.
    """
    if not data.repair_type_id:
        raise RepairRuleError("repair_type_id is required")
    if db.session.get(Setting, data.repair_type_id) is None:
        raise RepairRuleError(f"repair_type_id {data.repair_type_id} not found")

    if data.customer_id is not None:
        customer = db.session.get(Customer, data.customer_id)
        if customer is None:
            raise RepairRuleError("Kunde wurde nicht gefunden")
    else:
        customer = Customer(
            vorname=data.vorname,
            nachname=data.nachname,
            telefon=data.telefon,
            email=data.email,
        )
        db.session.add(customer)
        db.session.flush()

    fields = data.model_dump(
        exclude={
            "unterschrift",
            "disclaimer_template_version_id",
            "customer_id",
            "vorname",
            "nachname",
            "telefon",
            "email",
        }
    )
    repair = Repair(
        **fields,
        customer_id=customer.id,
        qr_token=secrets.token_hex(16),
        created_by_id=actor_id,
    )
    if data.unterschrift:
        repair.unterschrift_haft = True
    db.session.add(repair)
    db.session.flush()
    return repair


# ---------------------------------------------------------------------------
# Update
# ---------------------------------------------------------------------------


def update_repair(repair: Repair, changes: RepairUpdate, actor_id: int | None) -> None:
    """
    Apply the fields that were sent. A status change must be allowed and meet the
    requirements of the target status; closing sets closed_at, reopening clears
    closed_at and the handover, back to Offen also clears the repairer. Status and
    assignee changes are logged.
    """
    update_data = changes.model_dump(exclude_unset=True)
    old_status = repair.status
    old_user_id = repair.user_id
    new_status = update_data.get("status")
    status_changes = bool(new_status) and new_status != old_status

    if new_status and not repair_status.can_transition(old_status, new_status):
        raise RepairRuleError(f"Invalid status transition: '{old_status}' → '{new_status}'", 409)

    if (
        status_changes
        and not repair_status.is_closed(new_status)
        and repair.disposed_at is not None
    ):
        raise RepairRuleError(
            "Entsorgung zuerst zurücksetzen, bevor die Reparatur geöffnet wird", 409
        )

    for field, value in update_data.items():
        # None means "not sent" for every field except the assignee
        if value is None and field != "user_id":
            continue
        setattr(repair, field, value)

    if not status_changes:
        _log_change(repair, old_status, old_user_id, actor_id)
        return

    if "status_detail" not in update_data:
        repair.status_detail = None

    if repair_status.requires_repairer(new_status) and not repair.user_id:
        raise RepairRuleError("Reparateur ist für diesen Statuswechsel erforderlich", 422)
    if (
        repair_status.requires_description(new_status)
        and not (repair.reparatur_besch or "").strip()
    ):
        raise RepairRuleError("Reparaturbeschreibung ist erforderlich", 422)

    if repair_status.is_closed(new_status):
        if repair.closed_at is None:
            repair.closed_at = datetime.now(timezone.utc)
    else:
        repair.closed_at = None
        repair.handed_over_at = None
        repair.handed_over_by_id = None
        if new_status == repair_status.OPEN:
            repair.user_id = None

    _log_change(repair, old_status, old_user_id, actor_id)


def _log_change(
    repair: Repair, old_status: str, old_user_id: int | None, actor_id: int | None
) -> None:
    """Record a status or assignee change as a log entry."""
    if repair.status != old_status:
        closed = repair_status.is_closed(repair.status)
        db.session.add(
            RepairLog(
                repair_id=repair.id,
                # Attributed to the repairer, as before when the client wrote this entry
                user_id=repair.user_id or old_user_id or actor_id,
                reparatur_dauer=0,
                reparatur_besch=(repair.reparatur_besch or "") if closed else "",
                log_type="status_change",
                status_from=old_status,
                status_to=repair.status,
            )
        )
    elif repair.user_id != old_user_id:
        assignee = db.session.get(User, repair.user_id) if repair.user_id else None
        db.session.add(
            RepairLog(
                repair_id=repair.id,
                user_id=actor_id,
                reparatur_dauer=0,
                reparatur_besch=(
                    f"Zugewiesen an: {assignee.vorname} {assignee.nachname}"
                    if assignee
                    else "Zuweisung entfernt"
                ),
                log_type="assignee_change",
            )
        )


# ---------------------------------------------------------------------------
# Handover
# ---------------------------------------------------------------------------


def record_handover(repair: Repair, actor_id: int | None) -> None:
    """Mark a closed repair as handed back to the customer (no-op if it already is)."""
    if not repair_status.is_closed(repair.status):
        raise RepairRuleError("Nur abgeschlossene Reparaturen können ausgehändigt werden", 409)
    if repair.disposed_at is not None:
        raise RepairRuleError("Entsorgung zuerst zurücksetzen", 409)
    if repair.handed_over_at is not None:
        return
    repair.handed_over_at = datetime.now(timezone.utc)
    repair.handed_over_by_id = actor_id
    db.session.add(
        RepairLog(
            repair_id=repair.id,
            user_id=actor_id,
            reparatur_dauer=0,
            reparatur_besch="Gerät an den Kunden ausgehändigt",
            log_type="handover_change",
        )
    )


def reset_handover(repair: Repair, actor_id: int | None) -> None:
    """Make a handed-over repair ready for pickup again (no-op if it is not handed over)."""
    if repair.handed_over_at is None:
        return
    repair.handed_over_at = None
    repair.handed_over_by_id = None
    db.session.add(
        RepairLog(
            repair_id=repair.id,
            user_id=actor_id,
            reparatur_dauer=0,
            reparatur_besch="Ausgabe zurückgesetzt; Gerät zur Abholung bereit",
            log_type="handover_change",
        )
    )


def record_disposal(repair: Repair, actor_id: int | None) -> None:
    if not repair_status.is_closed(repair.status):
        raise RepairRuleError("Nur abgeschlossene Geräte können als entsorgt markiert werden", 409)
    if repair.handed_over_at is not None:
        raise RepairRuleError("Ausgabe zuerst zurücksetzen", 409)
    if repair.disposed_at is not None:
        return
    repair.disposed_at = datetime.now(timezone.utc)
    repair.disposed_by_id = actor_id
    db.session.add(
        RepairLog(
            repair_id=repair.id,
            user_id=actor_id,
            reparatur_dauer=0,
            reparatur_besch="Gerät als entsorgt protokolliert",
            log_type="disposal_change",
        )
    )


def reset_disposal(repair: Repair, actor_id: int | None) -> None:
    if repair.disposed_at is None:
        return
    repair.disposed_at = None
    repair.disposed_by_id = None
    db.session.add(
        RepairLog(
            repair_id=repair.id,
            user_id=actor_id,
            reparatur_dauer=0,
            reparatur_besch="Entsorgung zurückgesetzt; Gerät zur Abholung bereit",
            log_type="disposal_change",
        )
    )
