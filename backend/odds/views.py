from rest_framework.response import Response
from rest_framework.views import APIView


class OddsView(APIView):
    def post(self, request):
        # Placeholder until odds_core is implemented: confirm what was received.
        # Validation (odds_core.parse_empire) and the real {"odds": x} response come later (plan B4/B5).
        data = request.data if isinstance(request.data, dict) else {}
        hunters = data.get("bounty_hunters")
        return Response(
            {
                "message": "Hello World",
                "received": {
                    "countdown": data.get("countdown"),
                    "bounty_hunters": len(hunters) if isinstance(hunters, list) else None,
                },
            }
        )
