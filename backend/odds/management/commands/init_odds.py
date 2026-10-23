from typing import Any

from django.core.management.base import BaseCommand

from odds.loader import populate


class Command(BaseCommand):
    help = "Builds the app database (db.sqlite3) from the input config and its routes database."

    def handle(self, *args: Any, **options: Any) -> None:
        routes = populate()
        self.stdout.write(self.style.SUCCESS(f"App database built: {routes} routes"))
