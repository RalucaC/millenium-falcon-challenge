import logging
import sqlite3

from odds_core import InvalidInput, compute_odds, get_encounters, parse_empire
from rest_framework import status
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from .repository import open_reader
from .state import check_health, get_universe

logger = logging.getLogger(__name__)


class OddsView(APIView):
    def post(self, request: Request) -> Response:
        """`{"odds": <0-100>}` for the posted Empire data."""
        try:
            empire = parse_empire(request.data)
        except InvalidInput as error:
            return Response({"errors": error.errors}, status=status.HTTP_400_BAD_REQUEST)

        universe = get_universe()
        # Early exit without touching the database: even the fastest path is too slow. Exact, because
        # the cheapest path is always stored (the soft cap only drops slower ones).
        if universe.min_total_days is None or empire.countdown < universe.min_total_days:
            return Response({"odds": compute_odds(None)})

        with open_reader() as reader:
            # Fewest bounty hunter encounters on any plan that arrives in time (None: none does).
            encounters = get_encounters(universe.config, reader.paths(empire.countdown), reader.load_neighbours, empire)
        return Response({"odds": compute_odds(encounters)})


class HealthView(APIView):
    def get(self, request: Request) -> Response:
        """`{"status": "ok"}` when this worker can serve `POST /api/odds`, else 503 (for container probes)."""
        try:
            check_health()
        except (RuntimeError, sqlite3.Error) as error:
            logger.warning("Health check failed: %s", error)
            return Response({"errors": {"": "not ready"}}, status=status.HTTP_503_SERVICE_UNAVAILABLE)
        return Response({"status": "ok"})
