"""
Repair Logs API endpoints for tracking work sessions.
"""


from flask import Blueprint

from app.auth.decorators import forbidden, may_delete
from app.extensions import db
from app.models import Repair, RepairLog
from app.schemas import (
    RepairLogCreate,
    RepairLogResponse,
    RepairLogUpdate,
)
from app.validation import validate_request
from app.api.responses import error_response, json_response


repair_logs_bp = Blueprint("repair_logs", __name__)


@repair_logs_bp.route("/repairs/<int:repair_id>/logs", methods=["GET"])
def api_list_repair_logs(repair_id):
    """
    Get all log entries for a specific repair
    ---
    operationId: listRepairLogs
    tags:
      - Repair Logs
    parameters:
      - name: repair_id
        in: path
        required: true
        type: integer
        description: The repair ID
    responses:
      200:
        description: List of repair log entries
        schema:
          $ref: '#/definitions/RepairLogListResponse'
      404:
        description: Repair not found
      500:
        description: Internal Server Error
    """
    # Check if repair exists
    repair = Repair.query.get(repair_id)
    if not repair:
        return error_response("Repair not found", 404)

    # Get all logs for this repair
    logs = (
        RepairLog.query.filter_by(repair_id=repair_id)
        .order_by(RepairLog.created_at.desc())
        .all()
    )

    # Serialize using Pydantic
    logs_list = [
        RepairLogResponse.model_validate(log).model_dump(mode="json")
        for log in logs
    ]

    return json_response({"reply": "done", "data": logs_list, "total": len(logs_list)})


@repair_logs_bp.route("/repairs/<int:repair_id>/logs", methods=["POST"])
@validate_request(RepairLogCreate)
def api_create_repair_log(validated_data, repair_id):
    """
    Create a new repair log entry
    ---
    operationId: createRepairLog
    tags:
      - Repair Logs
    parameters:
      - name: repair_id
        in: path
        required: true
        type: integer
        description: The repair ID
    requestBody:
      required: true
      content:
        application/json:
          schema:
            $ref: '#/definitions/RepairLogCreate'
    responses:
      201:
        description: Repair log created successfully
        schema:
          $ref: '#/definitions/RepairLogCreateResponse'
      400:
        description: Invalid input
      404:
        description: Repair not found
      500:
        description: Internal Server Error
    """
    # Check if repair exists
    repair = Repair.query.get(repair_id)
    if not repair:
        return error_response("Repair not found", 404)

    # Ensure repair_id matches the URL parameter
    validated_data.repair_id = repair_id

    # Create the repair log
    # Include schema defaults (e.g. reparatur_dauer=0): the columns are NOT NULL
    log_data = validated_data.model_dump()
    new_log = RepairLog(**log_data)

    # increment repair time in parent repair record
    increment_repair_duration(repair_id, repair, new_log)

    db.session.add(new_log)
    db.session.commit()

    # Serialize response
    log_response = RepairLogResponse.model_validate(new_log).model_dump(mode="json")

    return json_response(
        {
            "reply": "done",
            "message": "Repair log created successfully",
            "data": log_response,
            "id": new_log.id,
        },
        201,
    )


def increment_repair_duration(repair_id, repair, new_log):
    if new_log.reparatur_dauer:
        repair.reparatur_dauer = (repair.reparatur_dauer or 0) + new_log.reparatur_dauer
        Repair.query.filter_by(id=repair_id).update(
            {"reparatur_dauer": repair.reparatur_dauer}
        )


@repair_logs_bp.route("/repairs/<int:repair_id>/logs/<int:log_id>", methods=["GET"])
def api_get_repair_log(repair_id, log_id):
    """
    Get a specific repair log entry
    ---
    operationId: getRepairLog
    tags:
      - Repair Logs
    parameters:
      - name: repair_id
        in: path
        required: true
        type: integer
        description: The repair ID
      - name: log_id
        in: path
        required: true
        type: integer
        description: The repair log ID
    responses:
      200:
        description: Repair log details
        schema:
          $ref: '#/definitions/RepairLogSingleResponse'
      404:
        description: Repair log not found
      500:
        description: Internal Server Error
    """
    log = RepairLog.query.filter_by(id=log_id, repair_id=repair_id).first()

    if not log:
        return error_response("Repair log not found", 404)

    # Serialize using Pydantic
    log_response = RepairLogResponse.model_validate(log).model_dump(mode="json")

    return json_response({"reply": "done", "data": log_response})


@repair_logs_bp.route("/repairs/<int:repair_id>/logs/<int:log_id>", methods=["PUT"])
@validate_request(RepairLogUpdate)
def api_update_repair_log(validated_data, repair_id, log_id):
    """Update an existing repair log entry.
    ---
    operationId: updateRepairLog
    tags:
      - Repair Logs
    parameters:
      - name: repair_id
        in: path
        required: true
        type: integer
        description: Repair ID
      - name: log_id
        in: path
        required: true
        type: integer
        description: Repair log ID
      - name: body
        in: body
        required: true
        schema:
          $ref: '#/definitions/RepairLogUpdate'
    responses:
      200:
        description: Success
        schema:
          $ref: '#/definitions/RepairLogSingleResponse'
      404:
        description: Repair log not found
    """
    log = RepairLog.query.filter_by(id=log_id, repair_id=repair_id).first()
    if not log:
        return error_response("Repair log not found", 404)

    old_duration = log.reparatur_dauer or 0

    update_data = validated_data.model_dump(exclude_unset=True, exclude_none=True)
    for field, value in update_data.items():
        setattr(log, field, value)

    new_duration = validated_data.reparatur_dauer or old_duration
    if new_duration != old_duration:
        repair = Repair.query.get(repair_id)
        if repair:
            repair.reparatur_dauer = (
                (repair.reparatur_dauer or 0) - old_duration + new_duration
            )
            Repair.query.filter_by(id=repair_id).update(
                {"reparatur_dauer": repair.reparatur_dauer}
            )

    db.session.commit()

    log_response = RepairLogResponse.model_validate(log).model_dump(mode="json")
    return json_response({"reply": "done", "data": log_response})


@repair_logs_bp.route("/repairs/<int:repair_id>/logs/<int:log_id>", methods=["DELETE"])
def api_delete_repair_log(repair_id, log_id):
    """
    Delete a repair log entry
    ---
    operationId: deleteRepairLog
    tags:
      - Repair Logs
    parameters:
      - name: repair_id
        in: path
        required: true
        type: integer
      - name: log_id
        in: path
        required: true
        type: integer
    responses:
      200:
        description: Repair log deleted successfully
        schema:
          $ref: '#/definitions/APIResponse'
      403:
        description: Not an admin and not the creator
      404:
        description: Repair log not found
      500:
        description: Internal Server Error
    """
    log = RepairLog.query.filter_by(id=log_id, repair_id=repair_id).first()
    if not log:
        return error_response("Repair log not found", 404)
    if not may_delete(log.user_id):
        return forbidden("Only admins can delete other users' log entries")

    # Subtract this log's duration from the repair total
    if log.reparatur_dauer:
        repair = Repair.query.get(repair_id)
        if repair:
            repair.reparatur_dauer = max(
                0, (repair.reparatur_dauer or 0) - log.reparatur_dauer
            )

    db.session.delete(log)
    db.session.commit()

    return json_response({"reply": "done", "message": "Repair log deleted successfully"})

