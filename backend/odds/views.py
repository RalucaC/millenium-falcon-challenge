import logging
import sqlite3

from odds_core import InvalidInput, compute_odds, get_encounters, parse_empire
from rest_framework import status
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from .db import load_config, load_paths, load_routes

logger = logging.getLogger(__name__)


class OddsView(APIView):
    def post(self, request: Request) -> Response:
        """`{"odds": <0-100>}` for the posted Empire data."""
        try:
            empire = parse_empire(request.data)
        except InvalidInput as error:
            return Response({"errors": error.errors}, status=status.HTTP_400_BAD_REQUEST)

        # Read configs and the fastest path's days
        config, min_total_days = load_config()
        
        # Early exit when even the fastest path is too slow
        if min_total_days is None or empire.countdown < min_total_days:
            return Response({"odds": compute_odds(None)})

        # read the paths and routes for the given countdown
        paths = load_paths(empire.countdown)

        # Fewest bounty hunter encounters on any plan that arrives in time (None: none does).
        encounters = get_encounters(config, paths, load_routes, empire)
        return Response({"odds": compute_odds(encounters)})


class HealthView(APIView):
    def get(self, request: Request) -> Response:
        """`{"status": "ok"}` when this worker can serve `POST /api/odds`, else 503 (for container probes)."""
        try:
            load_config()
        except sqlite3.Error as error:
            logger.warning("Health check failed: %s", error)
            return Response({"errors": {"": "not ready"}}, status=status.HTTP_503_SERVICE_UNAVAILABLE)
        return Response({"status": "ok"})
