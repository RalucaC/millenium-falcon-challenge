from odds_core import InvalidInput, compute_odds, get_encounters, parse_empire
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from .repository import open_reader
from .state import get_universe


class OddsView(APIView):
    def post(self, request):
        """`{"odds": <0-100>}` for the posted Empire data (plan B5)."""
        try:
            empire = parse_empire(request.data)
        except InvalidInput as error:
            return Response({"errors": error.errors}, status=status.HTTP_400_BAD_REQUEST)

        universe = get_universe()
        # Early exit without touching the database: even the fastest path is too slow.
        if universe.min_total_days is None or empire.countdown < universe.min_total_days:
            return Response({"odds": compute_odds(None)})

        with open_reader() as reader:
            k = get_encounters(universe.config, reader.paths(empire.countdown), reader.load_neighbours, empire)
        return Response({"odds": compute_odds(k)})
