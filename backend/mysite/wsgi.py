import os

from django.core.wsgi import get_wsgi_application

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "mysite.settings")
# Marks a server entry point, so the odds app initialises in ready() (plan B2).
os.environ["ODDS_SERVER"] = "1"

application = get_wsgi_application()
