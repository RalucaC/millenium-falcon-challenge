"""Local runs: runserver, Docker Compose, the GetWebStack dev environment and the tools (mypy)."""

import os
import secrets

from .base import *  # noqa: F403
from .base import _env_bool, _env_list

# Off unless asked for: the debug pages list the URL patterns and settings.
DEBUG = _env_bool("DJANGO_DEBUG", False)

# Nothing signs data that must survive a restart or be shared between workers (no sessions, CSRF
# tokens, auth or messages), so without DJANGO_SECRET_KEY each process uses a random key.
SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY") or secrets.token_urlsafe(50)

# The SSR proxy forwards the browser's Host header unchanged, so this lists the host names the
# browser uses. Defaults: local runs, Docker Compose (Host "localhost:4000"; the port is ignored),
# the container HEALTHCHECK (127.0.0.1) and calls between containers (backend).
# A leading dot allows subdomains.
ALLOWED_HOSTS = _env_list("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1,backend")
