"""
VDE Tests API endpoints for electrical safety testing.
"""

from flask import Blueprint, Response
from sqlalchemy.orm import joinedload

from app.api.responses import error_response, json_response
from app.auth.decorators import login_required_api
from app.extensions import db
from app.models import Repair, User, VdeTest
from app.schemas import (
    VdeTestCreate,
    VdeTestCreateResponse,
    VdeTestResponse,
)
from app.services.vde_pdf_service import generate_vde_pdf
from app.validation import parse_request

vde_tests_bp = Blueprint("vde_tests", __name__)


@vde_tests_bp.route("/repairs/<int:repair_id>/vde-tests", methods=["GET"])
def api_list_vde_tests(repair_id):
    """
    Get all VDE test entries for a specific repair
    ---
    operationId: listVdeTests
    tags:
      - VDE Tests
    parameters:
      - name: repair_id
        in: path
        required: true
        type: integer
        description: The repair ID
    responses:
      200:
        description: List of VDE test entries
        schema:
          $ref: '#/definitions/VdeTestListResponse'
      404:
        description: Repair not found
      500:
        description: Internal Server Error
    """
    # Check if repair exists
    repair = Repair.query.get(repair_id)
    if not repair:
        return error_response("Repair not found", 404)

    # Get all VDE tests for this repair
    tests = (
        VdeTest.query.options(joinedload(VdeTest.prufer_user))
        .filter_by(repair_id=repair_id)
        .order_by(VdeTest.created_at.desc())
        .all()
    )

    # Serialize using Pydantic
    tests_list = [VdeTestResponse.model_validate(test).model_dump(mode="json") for test in tests]

    return json_response({"reply": "done", "data": tests_list, "total": len(tests_list)})


@vde_tests_bp.route("/repairs/<int:repair_id>/vde-tests", methods=["POST"])
def api_create_vde_test(repair_id):
    """
    Create a new VDE test entry
    ---
    operationId: createVdeTest
    tags:
      - VDE Tests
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
            $ref: '#/definitions/VdeTestCreate'
    responses:
      201:
        description: VDE test created successfully
        schema:
          $ref: '#/definitions/VdeTestCreateResponse'
      400:
        description: Invalid input
      404:
        description: Repair not found
      500:
        description: Internal Server Error
    """
    body, err = parse_request(VdeTestCreate)
    if err:
        return err
    assert body is not None

    # Check if repair exists
    repair = Repair.query.get(repair_id)
    if not repair:
        return error_response("Repair not found", 404)

    # Resolve prufer name from user FK (for backward compat with PDF/display)
    if body.prufer_user_id:
        user = User.query.get(body.prufer_user_id)
        if user:
            body.prufer = f"{user.vorname or ''} {user.nachname or ''}".strip()

    # Ensure repair_id matches the URL parameter
    body.repair_id = repair_id

    # Create the VDE test
    test_data = body.model_dump(exclude_unset=True)
    new_test = VdeTest(**test_data)

    db.session.add(new_test)

    # Update repair's din_pruef field based on test result
    repair.din_pruef = bool(body.gesamtergebnis)

    db.session.commit()

    return json_response(
        VdeTestCreateResponse(
            reply="done",
            message="VDE test created successfully",
            data=VdeTestResponse.model_validate(new_test),
            id=new_test.id,
        ),
        201,
    )


@vde_tests_bp.route("/repairs/<int:repair_id>/vde-tests/<int:test_id>", methods=["GET"])
def api_get_vde_test(repair_id, test_id):
    """
    Get a specific VDE test entry
    ---
    operationId: getVdeTest
    tags:
      - VDE Tests
    parameters:
      - name: repair_id
        in: path
        required: true
        type: integer
        description: The repair ID
      - name: test_id
        in: path
        required: true
        type: integer
        description: The VDE test ID
    responses:
      200:
        description: VDE test details
        schema:
          $ref: '#/definitions/VdeTestSingleResponse'
      404:
        description: VDE test not found
      500:
        description: Internal Server Error
    """
    test = (
        VdeTest.query.options(joinedload(VdeTest.prufer_user))
        .filter_by(id=test_id, repair_id=repair_id)
        .first()
    )

    if not test:
        return error_response("VDE test not found", 404)

    # Serialize using Pydantic
    test_response = VdeTestResponse.model_validate(test).model_dump(mode="json")

    return json_response({"reply": "done", "data": test_response})


@vde_tests_bp.route("/repairs/<int:repair_id>/vde-tests/<int:test_id>/pdf", methods=["GET"])
@login_required_api
def api_get_vde_test_pdf(repair_id, test_id):
    """Download a VDE Prüfprotokoll as PDF for the given test.
    ---
    operationId: getVdeTestPdf
    tags:
      - VDE Tests
    produces:
      - application/pdf
    parameters:
      - name: repair_id
        in: path
        required: true
        type: integer
      - name: test_id
        in: path
        required: true
        type: integer
    responses:
      200:
        description: Prüfprotokoll PDF
      404:
        description: Repair or VDE test not found
    """
    repair = Repair.query.get(repair_id)
    if not repair:
        return error_response("Repair not found", 404)

    test = VdeTest.query.filter_by(id=test_id, repair_id=repair_id).first()
    if not test:
        return error_response("VDE test not found", 404)

    pdf_bytes = generate_vde_pdf(test, repair)
    filename = f"vde_pruefprotokoll_{repair_id}_{test_id}.pdf"
    return Response(
        pdf_bytes,
        status=200,
        mimetype="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
