"""Consistent API error shape: {code, message, fields?} (AGENTS.md §8)."""

import logging

from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import status
from rest_framework.exceptions import NotAuthenticated
from rest_framework.response import Response
from rest_framework.views import exception_handler as drf_exception_handler

logger = logging.getLogger(__name__)

_CODE_BY_STATUS = {
    status.HTTP_400_BAD_REQUEST: "bad_request",
    status.HTTP_401_UNAUTHORIZED: "unauthenticated",
    status.HTTP_403_FORBIDDEN: "permission_denied",
    status.HTTP_404_NOT_FOUND: "not_found",
    status.HTTP_405_METHOD_NOT_ALLOWED: "method_not_allowed",
    status.HTTP_406_NOT_ACCEPTABLE: "not_acceptable",
    status.HTTP_415_UNSUPPORTED_MEDIA_TYPE: "unsupported_media_type",
    status.HTTP_429_TOO_MANY_REQUESTS: "throttled",
}


def _code_for(exc, response_status):
    detail = getattr(exc, "detail", None) or getattr(exc, "args", [None])[0]
    if isinstance(detail, dict) and "code" in detail:
        return detail["code"]
    if response_status == status.HTTP_400_BAD_REQUEST and hasattr(exc, "get_codes"):
        codes = exc.get_codes()
        if isinstance(codes, dict):
            first = next(iter(codes.values()), None)
            if isinstance(first, list) and first:
                return str(first[0])
        elif isinstance(codes, list) and codes:
            return str(codes[0])
    return _CODE_BY_STATUS.get(response_status, "error")


def exception_handler(exc, context):
    if isinstance(exc, DjangoValidationError):
        return Response(
            {
                "code": "validation_error",
                "message": "Invalid input.",
                "fields": exc.message_dict if hasattr(exc, "message_dict") else None,
            },
            status=status.HTTP_400_BAD_REQUEST,
        )

    response = drf_exception_handler(exc, context)
    if response is None:
        logger.exception("Unhandled exception", exc_info=exc)
        return Response(
            {"code": "internal_error", "message": "Something went wrong."},
            status=status.HTTP_500_INTERNAL_SERVER_ERROR,
        )

    # SessionAuthentication can't signal 401 via WWW-Authenticate, so DRF
    # returns 403 for anonymous requests. Normalize to 401 for API clients.
    if isinstance(exc, NotAuthenticated):
        response.status_code = status.HTTP_401_UNAUTHORIZED

    response.data = {
        "code": _code_for(exc, response.status_code),
        "message": _message_for(response.data),
        "fields": response.data if response.status_code == status.HTTP_400_BAD_REQUEST else None,
    }
    # Remove null fields key for non-400 responses
    if response.data["fields"] is None:
        del response.data["fields"]
    return response


def _message_for(data):
    if isinstance(data, dict):
        first = next(iter(data.values()), "Error")
        if isinstance(first, list):
            first = first[0] if first else "Error"
        if isinstance(first, dict):
            first = next(iter(first.values()), "Error")
        return str(first)
    if isinstance(data, list) and data:
        return str(data[0])
    return str(data)
