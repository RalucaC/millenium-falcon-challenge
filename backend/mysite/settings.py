import os
import secrets
from pathlib import Path
from typing import Any

from django.core.exceptions import ImproperlyConfigured

BASE_DIR = Path(__file__).resolve().parent.parent


def _env_bool(name: str, default: bool) -> bool:
    value = os.environ.get(name, "").strip().lower()
    if not value:
        return default
    if value in ("1", "true", "yes", "on"):
        return True
    if value in ("0", "false", "no", "off"):
        return False
    raise ImproperlyConfigured(f"{name} must be a boolean (1/0, true/false), got {value!r}")


def _env_list(name: str, default: str) -> list[str]:
    return [item.strip() for item in os.environ.get(name, default).split(",") if item.strip()]


# Off unless asked for: the debug pages list the URL patterns and settings.
DEBUG = _env_bool("DJANGO_DEBUG", False)

# Nothing signs data that must survive a restart or be shared between workers (no sessions, CSRF
# tokens, auth or messages), so without DJANGO_SECRET_KEY each process uses a random key.
# Set DJANGO_SECRET_KEY (from a secret store) as soon as something signs data.
SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY") or secrets.token_urlsafe(50)

# The SSR proxy forwards the browser's Host header unchanged, so this lists the public host names.
# Defaults: local runs, Docker Compose (Host "localhost:4000"; the port is ignored), the container
# HEALTHCHECK (127.0.0.1) and calls between containers (backend). A leading dot allows subdomains.
ALLOWED_HOSTS = _env_list("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1,backend")

# No django.contrib.auth / contenttypes: there is no Django database, and DRF needs neither
# (no authentication, UNAUTHENTICATED_USER = None).
INSTALLED_APPS = ["rest_framework", "odds"]

# CommonMiddleware is what enforces ALLOWED_HOSTS (it calls request.get_host()); a disallowed host
# gets the JSON 400 (handler400). SecurityMiddleware and XFrameOptionsMiddleware add the
# nosniff, Referrer-Policy, Cross-Origin-Opener-Policy and X-Frame-Options headers.
MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]
# `check --deploy` warnings that do not apply to this API:
# - W003 (no CsrfViewMiddleware): CSRF needs cookie-based auth, and the API has no cookies or auth.
# - W004 (HSTS), W008 (SSL redirect): TLS ends at the edge and the SSR proxy calls the backend over
#   plain HTTP inside the network; HSTS belongs on the responses the browser gets (frontend / ingress).
SILENCED_SYSTEM_CHECKS = ["security.W003", "security.W004", "security.W008"]

ROOT_URLCONF = "mysite.urls"
# Also used by runserver, so it starts the odds data through mysite/wsgi.py like gunicorn does.
WSGI_APPLICATION = "mysite.wsgi.application"
DATABASES: dict[str, dict[str, Any]] = {}
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# POST /api/odds only, never /api/odds/
APPEND_SLASH = False

REST_FRAMEWORK = {
    "DEFAULT_RENDERER_CLASSES": ["rest_framework.renderers.JSONRenderer"],
    "DEFAULT_PARSER_CLASSES": ["common.parsers.JSONParser"],
    "DEFAULT_AUTHENTICATION_CLASSES": [],
    "DEFAULT_PERMISSION_CLASSES": [],
    "UNAUTHENTICATED_USER": None,
    "EXCEPTION_HANDLER": "common.errors.exception_handler",
}

# Server inputs: the config and the routes database it points to (`routes_db`,
# resolved relative to the config file). MILLENNIUM_FALCON_CONFIG overrides it for tests/deploys.
INPUT_DIR = BASE_DIR / "input"
CONFIG_PATH = Path(os.environ.get("MILLENNIUM_FALCON_CONFIG", INPUT_DIR / "millennium-falcon.json"))

# App database, built by `populate()` (manage.py init_odds) and only read by requests.
# ODDS_APP_DB overrides it (the performance suite builds one per dataset, see fixtures/performance/).
APP_DB_PATH = Path(os.environ.get("ODDS_APP_DB", BASE_DIR / "db.sqlite3"))

# Soft cap on the number of stored paths.
ODDS_MAX_PATHS = int(os.environ.get("ODDS_MAX_PATHS", "10000"))

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {"plain": {"format": "%(asctime)s %(levelname)s %(name)s: %(message)s"}},
    "handlers": {"console": {"class": "logging.StreamHandler", "formatter": "plain"}},
    "loggers": {
        "odds": {"handlers": ["console"], "level": "INFO", "propagate": False},
        "odds_core": {"handlers": ["console"], "level": "INFO", "propagate": False},  # skipped ROUTES rows
        "common": {"handlers": ["console"], "level": "INFO", "propagate": False},
    },
}
