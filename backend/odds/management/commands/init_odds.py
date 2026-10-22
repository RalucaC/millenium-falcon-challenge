from typing import Any

from django.core.management.base import BaseCommand

from odds.loader import populate


class Command(BaseCommand):
    help = "Builds the app database (db.sqlite3) from the input config and its routes database."

    def handle(self, *args: Any, **options: Any) -> None:
        result = populate()
        self.stdout.write(
            self.style.SUCCESS(
                f"App database built: {result.routes} routes ({result.skipped} skipped), "
                f"{result.paths} paths{' (soft cap reached)' if result.truncated else ''}, "
                f"min_total_days={result.min_total_days}"
            )
        )
