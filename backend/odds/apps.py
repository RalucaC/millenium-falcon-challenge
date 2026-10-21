import os
import sys

from django.apps import AppConfig


class OddsConfig(AppConfig):
    name = "odds"

    def ready(self):
        # Only server entry points initialise; init_odds, check, shell, test and pytest never do (plan B2).
        if not _is_server():
            return
        from .loader import populate
        from .state import load_universe

        if os.environ.get("ODDS_SKIP_INIT") != "1":
            populate()
        load_universe()


def _is_server() -> bool:
    # mysite/wsgi.py and mysite/asgi.py set ODDS_SERVER=1 before Django starts.
    if os.environ.get("ODDS_SERVER") == "1":
        return True
    # runserver: only in the autoreloader's child process, or when there is no autoreloader.
    if len(sys.argv) > 1 and sys.argv[1] == "runserver":
        return os.environ.get("RUN_MAIN") == "true" or "--noreload" in sys.argv
    return False
