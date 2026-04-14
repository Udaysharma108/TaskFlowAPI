from rest_framework.views import exception_handler
from rest_framework.response import Response
from rest_framework import status


def custom_exception_handler(exc, context):
    """
    Returns consistent JSON error envelopes across all endpoints.

    Shape:
        {
            "success": false,
            "error": {
                "code": "validation_error",
                "message": "Human-readable summary",
                "details": { ... }   # field-level errors if any
            }
        }
    """
    response = exception_handler(exc, context)

    if response is not None:
        error_code = _derive_code(response.status_code)
        message = _derive_message(response.data, response.status_code)

        response.data = {
            "success": False,
            "error": {
                "code": error_code,
                "message": message,
                "details": response.data if isinstance(response.data, dict) else {},
            },
        }

    return response


def _derive_code(status_code):
    mapping = {
        400: "validation_error",
        401: "authentication_failed",
        403: "permission_denied",
        404: "not_found",
        405: "method_not_allowed",
        429: "throttled",
        500: "server_error",
    }
    return mapping.get(status_code, "error")


def _derive_message(data, status_code):
    if status_code == 400:
        return "Request validation failed. Check the details field for per-field errors."
    if status_code == 401:
        return "Authentication credentials were not provided or are invalid."
    if status_code == 403:
        return "You do not have permission to perform this action."
    if status_code == 404:
        return "The requested resource was not found."
    if isinstance(data, dict) and "detail" in data:
        return str(data["detail"])
    return "An error occurred."
