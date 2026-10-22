import logging
from typing import Any

from django.conf import settings
from django.core.exceptions import RequestDataTooBig
from django.http import HttpRequest, JsonResponse
from rest_framework import exceptions, status
from rest_framework.response import Response

logger = logging.getLogger(__name__)


def exception_handler(exc: Exception, context: dict[str, Any]) -> Response:
    """One error body for every failure: `{"errors": {"<field path>": "<message>"}}`

    The empty path means the whole request. Unexpected errors give a 500 with no details;
    the details go to the server log only.
    """
    if isinstance(exc, exceptions.ParseError):
        return Response({"errors": {"": "invalid JSON"}}, status=status.HTTP_400_BAD_REQUEST)
    if isinstance(exc, exceptions.UnsupportedMediaType):
        return Response({"errors": {"": "must be sent as application/json"}}, status=exc.status_code)
    if isinstance(exc, RequestDataTooBig):
        # A client error, not a server failure: one line in the log, no traceback.
        logger.warning("Request body too large: %s bytes", context["request"].META.get("CONTENT_LENGTH"))
        return Response({"errors": {"": _too_large_message()}}, status=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE)
    if isinstance(exc, exceptions.APIException):
        headers = (
            {"Allow": ", ".join(context["view"].allowed_methods)}
            if isinstance(exc, exceptions.MethodNotAllowed)
            else None
        )
        return Response({"errors": {"": str(exc.detail)}}, status=exc.status_code, headers=headers)
    logger.exception("Unexpected error in %s", context["view"].__class__.__name__)
    return Response({"errors": {"": "internal error"}}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


def _too_large_message() -> str:
    limit = settings.DATA_UPLOAD_MAX_MEMORY_SIZE  # Default: 2621440 (i.e. 2.5 MB).
    return f"request body too large (at most {limit / 2**20:g} MB)" if limit else "request body too large"


# Same body for errors outside the DRF views (mysite/urls.py), so clients never get an HTML page.


def _error(message: str, status_code: int) -> JsonResponse:
    # Compact separators, like DRF's JSONRenderer.
    return JsonResponse({"errors": {"": message}}, status=status_code, json_dumps_params={"separators": (",", ":")})


def not_found(request: HttpRequest, exception: Exception | None = None) -> JsonResponse:
    """Any URL without a route, in DEBUG too (a catch-all route, not only `handler404`)."""
    return _error("not found", status.HTTP_404_NOT_FOUND)


def bad_request(request: HttpRequest, exception: Exception | None = None) -> JsonResponse:
    return _error("bad request", status.HTTP_400_BAD_REQUEST)


def server_error(request: HttpRequest) -> JsonResponse:
    return _error("internal error", status.HTTP_500_INTERNAL_SERVER_ERROR)
