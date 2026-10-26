"""Production (k8s/production/): set by the backend image (DJANGO_SETTINGS_MODULE)."""

import os

from django.core.exceptions import ImproperlyConfigured

from .base import *  # noqa: F403
from .base import _env_list

# Always off; DJANGO_DEBUG is ignored.
DEBUG = False

# Required, from the backend-secrets Secret: every process and replica must share one key as soon as
# something signs data, and a missing secret must stop the deploy rather than go unnoticed.
SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY", "")
if not SECRET_KEY:
    raise ImproperlyConfigured("DJANGO_SECRET_KEY must be set in production")

# The SSR proxy forwards the browser's Host header unchanged: the public domain. 127.0.0.1 is the
# Host of the container HEALTHCHECK and of the Kubernetes probes (they send it as a header).
ALLOWED_HOSTS = _env_list("DJANGO_ALLOWED_HOSTS", "millenium-falcon.getwebstack.com,127.0.0.1")
