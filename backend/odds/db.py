import sqlite3
from collections.abc import Iterator
from itertools import groupby
from pathlib import Path

from django.conf import settings
from odds_core import Config, PlanetDay, Route, Stop

# odds_core.Path is a flight path; `Path` stays pathlib.Path in the backend.
from odds_core import Path as FlightPath

# Concurrent populate() calls (local dev with several workers) wait for each other instead of
# failing with "database is locked"
BUSY_TIMEOUT_MS = 30_000

SCHEMA = """
CREATE TABLE META (
    AUTONOMY INTEGER NOT NULL,
    DEPARTURE TEXT NOT NULL,
    ARRIVAL TEXT NOT NULL,
    SOURCE_SHA256 TEXT NOT NULL,
    BUILT_AT TEXT NOT NULL
);
CREATE TABLE ROUTES (
    ORIGIN TEXT NOT NULL CHECK (ORIGIN <> ''),
    DESTINATION TEXT NOT NULL CHECK (DESTINATION <> ''),
    TRAVEL_TIME INTEGER NOT NULL CHECK (TRAVEL_TIME > 0)
);
CREATE TABLE PATHS (
    PATH_ID INTEGER PRIMARY KEY,
    BASE_DAYS INTEGER NOT NULL CHECK (BASE_DAYS >= 0)
);
CREATE INDEX PATHS_BY_BASE_DAYS ON PATHS (BASE_DAYS, PATH_ID);
CREATE TABLE PATH_STOPS (
    PATH_ID INTEGER NOT NULL REFERENCES PATHS (PATH_ID),
    POSITION INTEGER NOT NULL,
    PLANET TEXT NOT NULL,
    COST INTEGER NOT NULL,
    PRIMARY KEY (PATH_ID, POSITION)
);
CREATE TABLE PATH_DAYS (
    PATH_ID INTEGER NOT NULL REFERENCES PATHS (PATH_ID),
    DAY INTEGER NOT NULL,
    PLANET TEXT NOT NULL,
    PRIMARY KEY (PATH_ID, DAY)
);
"""

# Children first, so the drop order never matters for foreign keys.
TABLES = ("PATH_DAYS", "PATH_STOPS", "PATHS", "ROUTES", "META")

_META = "SELECT AUTONOMY, DEPARTURE, ARRIVAL, (SELECT MIN(BASE_DAYS) FROM PATHS) FROM META"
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


def connect_write(path: Path) -> sqlite3.Connection:
    """Read-write connection in autocommit mode: transactions are opened explicitly (BEGIN IMMEDIATE)."""
    connection = sqlite3.connect(path, isolation_level=None)
    connection.execute(f"PRAGMA busy_timeout = {BUSY_TIMEOUT_MS}")
    return connection


def connect_read(path: Path) -> sqlite3.Connection:
    """Read-only connection (`mode=ro`); the default DELETE journal needs no write access for this."""
    connection = sqlite3.connect(f"{Path(path).resolve().as_uri()}?mode=ro", uri=True)
    connection.execute(f"PRAGMA busy_timeout = {BUSY_TIMEOUT_MS}")
    return connection


def load_paths(countdown: int) -> Iterator[FlightPath]:
    """Stored paths with `BASE_DAYS <= countdown`, cheapest first (`PATH_ID` order).

    Streamed: two cursors (stops and days) advance together, so only one path is in
    memory at a time, and the caller can stop reading at any point.
    """
    connection = connect_read(Path(settings.APP_DB_PATH))
    try:
        stops = groupby(connection.execute(_STOPS, (countdown,)), key=lambda row: row[0])
        days = groupby(connection.execute(_DAYS, (countdown,)), key=lambda row: row[0])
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
    finally:
        connection.close()


def load_routes() -> list[Route]:
    connection = connect_read(Path(settings.APP_DB_PATH))
    try:
        rows = connection.execute("SELECT ORIGIN, DESTINATION, TRAVEL_TIME FROM ROUTES ORDER BY rowid")
        return [Route(origin, destination, travel_time) for origin, destination, travel_time in rows]
    finally:
        connection.close()


def load_config() -> tuple[Config, int | None]:
    """The config the app database was built from, and the fastest path's days (`None`: no path)."""
    connection = connect_read(Path(settings.APP_DB_PATH))
    try:
        rows = connection.execute(_META).fetchall()
    finally:
        connection.close()
    if len(rows) != 1:
        raise sqlite3.DatabaseError(f"META has {len(rows)} rows instead of 1")
    autonomy, departure, arrival, min_total_days = rows[0]
    return Config(autonomy, departure, arrival), min_total_days
