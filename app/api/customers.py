"""
Customers API endpoints.
"""


from flask import Blueprint, request
from sqlalchemy import func, or_

from app.auth.decorators import admin_required
from app.extensions import db
from app.models import Customer, Repair
from app.schemas import (
    CustomerCreate,
    CustomerResponse,
    CustomerWithRepairCountResponse,
)
from app.validation import validate_request
from app.api.responses import json_response

customers_bp = Blueprint("customers", __name__)


@customers_bp.route("/customers", methods=["GET"])
def api_list_customers():
    """List all customers with their repair count.
    ---
    operationId: listCustomers
    tags:
      - Customers
    responses:
      200:
        description: List of customers with repair counts
        schema:
          type: object
          properties:
            reply:
              type: string
            data:
              type: array
              items:
                $ref: '#/definitions/CustomerWithRepairCountResponse'
            count:
              type: integer
      500:
        description: Internal Server Error
    """
    rows = (
        db.session.query(Customer, func.count(Repair.id).label("repair_count"))
        .outerjoin(Repair, Repair.customer_id == Customer.id)
        .group_by(Customer.id)
        .order_by(Customer.nachname, Customer.vorname)
        .all()
    )
    data = []
    for customer, repair_count in rows:
        d = CustomerWithRepairCountResponse(
            **CustomerResponse.model_validate(customer).model_dump(),
            repair_count=repair_count,
        ).model_dump(mode="json")
        data.append(d)
    return json_response({"reply": "done", "data": data, "count": len(data)})


@customers_bp.route("/customers/search", methods=["GET"])
def api_search_customers():
    """Search customers by name, phone or email.
    ---
    operationId: searchCustomers
    tags:
      - Customers
    parameters:
      - name: q
        in: query
        required: false
        type: string
        description: Search text (name, phone or email)
    responses:
      200:
        description: Success
        schema:
          $ref: '#/definitions/CustomerSearchResponse'
      500:
        description: Internal server error
    """
    q = request.args.get("q", "").strip()
    if not q:
        return json_response({"reply": "done", "data": []})

    like = f"%{q}%"
    customers = (
        Customer.query.filter(
            or_(
                Customer.vorname.ilike(like),
                Customer.nachname.ilike(like),
                (Customer.vorname + " " + Customer.nachname).ilike(
                    like
                ),
                Customer.telefon.ilike(like),
                Customer.email.ilike(like),
            )
        )
        .order_by(Customer.nachname, Customer.vorname)
        .limit(20)
        .all()
    )

    data = [
        CustomerResponse.model_validate(c).model_dump(mode="json")
        for c in customers
    ]
    return json_response({"reply": "done", "data": data})


@customers_bp.route("/customers", methods=["POST"])
@validate_request(CustomerCreate)
def api_create_customer(validated_data: CustomerCreate):
    """Create a new customer.
    ---
    operationId: createCustomer
    tags:
      - Customers
    parameters:
      - name: body
        in: body
        required: true
        schema:
          $ref: '#/definitions/CustomerCreate'
    responses:
      201:
        description: Success
        schema:
          $ref: '#/definitions/CustomerSingleResponse'
      400:
        description: Invalid input
    """
    customer = Customer(
        vorname=validated_data.vorname,
        nachname=validated_data.nachname,
        telefon=validated_data.telefon,
        email=str(validated_data.email) if validated_data.email else None,
    )
    db.session.add(customer)
    db.session.commit()
    data = CustomerResponse.model_validate(customer).model_dump(mode="json")
    return json_response({"reply": "done", "data": data}, 201)


@customers_bp.route("/customers/<int:customer_id>", methods=["GET"])
def api_get_customer(customer_id: int):
    """Get a single customer by ID.
    ---
    operationId: getCustomer
    tags:
      - Customers
    parameters:
      - name: customer_id
        in: path
        required: true
        type: integer
        description: Customer ID
    responses:
      200:
        description: Success
        schema:
          $ref: '#/definitions/CustomerSingleResponse'
      404:
        description: Customer not found
    """
    customer = Customer.query.get_or_404(customer_id)
    data = CustomerResponse.model_validate(customer).model_dump(mode="json")
    return json_response({"reply": "done", "data": data})


@customers_bp.route("/customers/<int:customer_id>", methods=["PUT"])
@validate_request(CustomerCreate)
def api_update_customer(validated_data: CustomerCreate, customer_id: int):
    """Update a customer.
    ---
    operationId: updateCustomer
    tags:
      - Customers
    parameters:
      - name: customer_id
        in: path
        required: true
        type: integer
        description: Customer ID
      - name: body
        in: body
        required: true
        schema:
          $ref: '#/definitions/CustomerCreate'
    responses:
      200:
        description: Success
        schema:
          $ref: '#/definitions/CustomerSingleResponse'
      404:
        description: Customer not found
    """
    customer = Customer.query.get_or_404(customer_id)
    customer.vorname = validated_data.vorname
    customer.nachname = validated_data.nachname
    customer.telefon = validated_data.telefon
    customer.email = str(validated_data.email) if validated_data.email else None
    db.session.commit()
    data = CustomerResponse.model_validate(customer).model_dump(mode="json")
    return json_response({"reply": "done", "data": data})


@customers_bp.route("/customers/<int:customer_id>", methods=["DELETE"])
@admin_required
def api_delete_customer(customer_id: int):
    """Delete a customer (sets customer_id to NULL on linked repairs).
    ---
    operationId: deleteCustomer
    tags:
      - Customers
    parameters:
      - name: customer_id
        in: path
        required: true
        type: integer
        description: Customer ID
    responses:
      200:
        description: Success
        schema:
          $ref: '#/definitions/IdResponse'
      403:
        description: Admin only
      404:
        description: Customer not found
    """
    customer = Customer.query.get_or_404(customer_id)
    # Detach repairs rather than cascading delete
    Repair.query.filter_by(customer_id=customer_id).update({"customer_id": None})
    db.session.delete(customer)
    db.session.commit()
    return json_response({"reply": "done", "id": customer_id})
