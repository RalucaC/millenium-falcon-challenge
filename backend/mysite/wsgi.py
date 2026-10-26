import os

from django.core.wsgi import get_wsgi_application

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "mysite.settings.development")

application = get_wsgi_application()

# After Django is set up: a server entry point, so prepare the odds data (gunicorn: once per worker).
from odds.startup import start  # noqa: E402

start()
