"""
Request body validation with Pydantic schemas.

Only validation problems are answered here (400). Exceptions raised by the view
itself are left to the central error handlers in app/__init__.py.
"""

import logging
from functools import wraps

from flask import Response, request
from pydantic import ValidationError

from app.api.responses import error_response

logger = logging.getLogger(__name__)


def _validation_error_response(error: ValidationError) -> Response:
    details = [
        f"{' -> '.join(str(x) for x in err['loc'])}: {err['msg']}"
        for err in error.errors()
    ]
    return error_response("Validation failed", 400, details=details)


def parse_request(schema_class):
    """
    Parse and validate the request JSON against a Pydantic schema.

    Returns (model_instance, None) on success or (None, error_response) on failure.

    Usage:
        body, err = parse_request(MySchema)
        if err:
            return err
    """
    # silent: a missing or malformed body is reported like an empty one
    data = request.get_json(silent=True)
    if data is None:
        return None, error_response("Request body must be JSON", 400)
    try:
        return schema_class.model_validate(data), None
    except ValidationError as e:
        logger.warning("Validation error for %s: %s", schema_class.__name__, e)
        return None, _validation_error_response(e)


def validate_request(schema_class):
    """
    Decorator: validate the request JSON and pass the model to the view.

    Usage:
        @app.route('/api/endpoint', methods=['POST'])
        @validate_request(MySchema)
        def my_endpoint(validated_data):
            ...
    """

    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            validated_data, error = parse_request(schema_class)
            if error:
                return error
            # Called outside any try block: errors of the view reach the central handlers
            return f(validated_data, *args, **kwargs)

        return decorated_function

    return decorator
