import logging

from rest_framework import exceptions, status
from rest_framework.response import Response

logger = logging.getLogger(__name__)


def exception_handler(exc, context):
    """One error body for every failure: `{"errors": {"<field path>": "<message>"}}` (plan B5).

    The empty path means the whole request. Unexpected errors give a 500 with no details;
    the details go to the server log only.
    """
    if isinstance(exc, exceptions.ParseError):
        return Response({"errors": {"": "invalid JSON"}}, status=status.HTTP_400_BAD_REQUEST)
    if isinstance(exc, exceptions.UnsupportedMediaType):
        return Response({"errors": {"": "must be sent as application/json"}}, status=exc.status_code)
    if isinstance(exc, exceptions.APIException):
        headers = {"Allow": ", ".join(context["view"].allowed_methods)} if isinstance(exc, exceptions.MethodNotAllowed) else None
        return Response({"errors": {"": str(exc.detail)}}, status=exc.status_code, headers=headers)
    logger.exception("Unexpected error in %s", context["view"].__class__.__name__)
    return Response({"errors": {"": "internal error"}}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
