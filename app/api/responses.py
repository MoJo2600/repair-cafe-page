"""
JSON responses of the API.

Success bodies are `{"reply": "done", ...}`, errors `{"reply": "error", "error": "..."}`.
Unexpected exceptions and HTTP errors (e.g. from get_or_404) are turned into such
error bodies centrally in app/__init__.py (register_error_handlers), so views only
return the expected outcomes.
"""

import json
from typing import Any

from flask import Response
from pydantic import BaseModel


def json_response(payload: Any, status: int = 200) -> Response:
    """Serialize a dict/list with json.dumps, or a Pydantic model with model_dump_json."""
    if isinstance(payload, BaseModel):
        body = payload.model_dump_json()
    else:
        body = json.dumps(payload)
    return Response(body, status=status, mimetype="application/json")


def error_response(message: str, status: int = 400, **extra: Any) -> Response:
    """`{"reply": "error", "error": message}` with the given HTTP status."""
    return json_response({"reply": "error", "error": message, **extra}, status)
