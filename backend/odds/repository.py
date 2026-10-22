import sqlite3
from collections.abc import Generator, Iterator
from contextlib import contextmanager
from itertools import groupby
from pathlib import Path

from django.conf import settings

# odds_core.Path is a flight path; `Path` stays pathlib.Path in the backend.
from odds_core import Path as FlightPath
from odds_core import PlanetDay, Route, Stop, build_neighbours

from .db import connect_read

_STOPS = """
    SELECT PATHS.PATH_ID, PATHS.BASE_DAYS, PATH_STOPS.PLANET, PATH_STOPS.COST
    FROM PATHS JOIN PATH_STOPS ON PATH_STOPS.PATH_ID = PATHS.PATH_ID
    WHERE PATHS.BASE_DAYS <= ?
    ORDER BY PATHS.BASE_DAYS, PATHS.PATH_ID, PATH_STOPS.POSITION
"""
_DAYS = """
    SELECT PATHS.PATH_ID, PATH_DAYS.DAY, PATH_DAYS.PLANET
    FROM PATHS JOIN PATH_DAYS ON PATH_DAYS.PATH_ID = PATHS.PATH_ID
    WHERE PATHS.BASE_DAYS <= ?
    ORDER BY PATHS.BASE_DAYS, PATHS.PATH_ID, PATH_DAYS.DAY
"""


class Reader:
    """Reads the app database for one request, inside one read transaction."""

    def __init__(self, connection: sqlite3.Connection) -> None:
        self._connection = connection

    def paths(self, countdown: int) -> Iterator[FlightPath]:
        """Stored paths with `BASE_DAYS <= countdown`, cheapest first (`PATH_ID` order).

        Streamed: two cursors (stops and days) advance together, so only one path is in
        memory at a time, and the caller can stop reading at any point.
        """
        stops = groupby(self._connection.execute(_STOPS, (countdown,)), key=lambda row: row[0])
        days = groupby(self._connection.execute(_DAYS, (countdown,)), key=lambda row: row[0])
        # strict: a path missing from one of the two tables raises instead of being dropped silently.
        for (path_id, stop_group), (days_path_id, day_rows) in zip(stops, days, strict=True):
            if path_id != days_path_id:
                raise RuntimeError(f"PATH_STOPS and PATH_DAYS disagree at PATH_ID {path_id}")
            stop_rows = list(stop_group)
            yield FlightPath(
                base_days=stop_rows[0][1],
                stops=tuple(Stop(planet, cost) for _, _, planet, cost in stop_rows),
                days=tuple(PlanetDay(day, planet) for _, day, planet in day_rows),
            )

    def routes(self) -> list[Route]:
        rows = self._connection.execute("SELECT ORIGIN, DESTINATION, TRAVEL_TIME FROM ROUTES ORDER BY rowid")
        return [Route(origin, destination, travel_time) for origin, destination, travel_time in rows]

    def load_neighbours(self) -> dict[str, list[tuple[str, int]]]:
        """Two-way adjacency of the app ROUTES, for phase 2 (only called when phase 2 runs)."""
        return build_neighbours(self.routes())


@contextmanager
def open_reader(db_path: Path | None = None) -> Generator[Reader, None, None]:
    """A short-lived read-only connection with one read transaction, so the paths and the
    routes of a request always come from the same build of the app database."""
    connection = connect_read(Path(db_path or settings.APP_DB_PATH))
    connection.isolation_level = None
    try:
        connection.execute("BEGIN")
        try:
            yield Reader(connection)
        finally:
            connection.execute("COMMIT")
    finally:
        connection.close()
