from rest_framework import status
from rest_framework.views import exception_handler


class DomainError(Exception):
    """Raised by services for business-rule violations. Mapped to a stable API error body."""

    status_code = status.HTTP_400_BAD_REQUEST
    code = "domain_error"

    def __init__(self, message: str, code: str | None = None, details: dict | None = None):
        super().__init__(message)
        self.message = message
        if code:
            self.code = code
        self.details = details or {}


class PermissionDeniedError(DomainError):
    status_code = status.HTTP_403_FORBIDDEN
    code = "permission_denied"


class NotFoundError(DomainError):
    status_code = status.HTTP_404_NOT_FOUND
    code = "not_found"


class ConflictError(DomainError):
    status_code = status.HTTP_409_CONFLICT
    code = "conflict"


class InvalidTransitionError(DomainError):
    status_code = status.HTTP_409_CONFLICT
    code = "invalid_transition"


def domio_exception_handler(exc, context):
    """Return every error as {"error": {"code", "message", "details"}}."""
    if isinstance(exc, DomainError):
        return _error_response(exc.status_code, exc.code, exc.message, exc.details)

    response = exception_handler(exc, context)
    if response is None:
        return None

    details = response.data if isinstance(response.data, dict) else {"detail": response.data}
    code = getattr(exc, "default_code", "error")
    message = details.get("detail", "Ошибка запроса.") if isinstance(details, dict) else "Ошибка запроса."
    if response.status_code == 400:
        code = "validation_error"
        message = "Проверьте корректность введённых данных."
    response.data = {"error": {"code": str(code), "message": str(message), "details": details}}
    return response


def _error_response(status_code, code, message, details):
    from rest_framework.response import Response

    return Response({"error": {"code": code, "message": message, "details": details}}, status=status_code)
