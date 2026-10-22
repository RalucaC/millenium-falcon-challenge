import os

from .loader import populate
from .state import load_universe


def start() -> None:
    """Prepares this process to serve requests: builds the app database from input/
    (skipped with ODDS_SKIP_INIT=1, as in the image), then loads the startup constants.

    Called only by the server entry point, mysite/wsgi.py (gunicorn, and runserver through
    WSGI_APPLICATION), so management commands (init_odds, check, shell) and tests never run it.
    Raises `ImproperlyConfigured` on bad inputs: the server must not start half-configured.
    """
    if os.environ.get("ODDS_SKIP_INIT") != "1":
        populate()
    load_universe()
