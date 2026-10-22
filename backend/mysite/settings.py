import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent

SECRET_KEY = "hello-world-fixture-secret-key"
DEBUG = True
ALLOWED_HOSTS = ["*"]
INSTALLED_APPS = ["django.contrib.contenttypes", "django.contrib.auth", "rest_framework", "odds"]
ROOT_URLCONF = "mysite.urls"
DATABASES = {}
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# POST /api/odds only, never /api/odds/
APPEND_SLASH = False

REST_FRAMEWORK = {
    "DEFAULT_RENDERER_CLASSES": ["rest_framework.renderers.JSONRenderer"],
    "DEFAULT_PARSER_CLASSES": ["common.parsers.JSONParser"],
    "DEFAULT_AUTHENTICATION_CLASSES": [],
    "DEFAULT_PERMISSION_CLASSES": [],
    "UNAUTHENTICATED_USER": None,
    # Every error body is {"errors": {"<field path>": "<message>"}} (plan B5).
    "EXCEPTION_HANDLER": "common.errors.exception_handler",
}

# Server inputs (plan B1.3): the config and the routes database it points to (`routes_db`,
# resolved relative to the config file). MILLENNIUM_FALCON_CONFIG overrides it for tests/deploys.
INPUT_DIR = BASE_DIR / "input"
CONFIG_PATH = Path(os.environ.get("MILLENNIUM_FALCON_CONFIG", INPUT_DIR / "millennium-falcon.json"))

# App database, built by `populate()` (manage.py init_odds) and only read by requests.
APP_DB_PATH = BASE_DIR / "db.sqlite3"

# Soft cap on the number of stored paths (plan B2).
ODDS_MAX_PATHS = int(os.environ.get("ODDS_MAX_PATHS", "10000"))

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {"plain": {"format": "%(asctime)s %(levelname)s %(name)s: %(message)s"}},
    "handlers": {"console": {"class": "logging.StreamHandler", "formatter": "plain"}},
    "loggers": {
        "odds": {"handlers": ["console"], "level": "INFO", "propagate": False},
        "common": {"handlers": ["console"], "level": "INFO", "propagate": False},
    },
}
