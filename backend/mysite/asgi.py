import os

from django.core.asgi import get_asgi_application

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "mysite.settings")
# Marks a server entry point, so the odds app initialises in ready()
os.environ["ODDS_SERVER"] = "1"

application = get_asgi_application()
