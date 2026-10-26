import sqlite3
from collections.abc import Iterator
from itertools import groupby
from pathlib import Path

from django.conf import settings
from odds_core import Config, PlanetDay, Route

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
    MIN_TOTAL_DAYS INTEGER,
    SOURCE_SHA256 TEXT NOT NULL,
    BUILT_AT TEXT NOT NULL
);
CREATE TABLE ROUTES (
    ORIGIN TEXT NOT NULL CHECK (ORIGIN <> ''),
    DESTINATION TEXT NOT NULL CHECK (DESTINATION <> ''),
    TRAVEL_TIME INTEGER NOT NULL CHECK (TRAVEL_TIME > 0)
);
CREATE TABLE PATH_DAYS (
    PATH_ID INTEGER NOT NULL,
    DAY INTEGER NOT NULL,
    PLANET TEXT NOT NULL,
    PRIMARY KEY (PATH_ID, DAY)
);
"""
# PATH_DAYS holds every stored path: PATH_IDs follow the order of cheapest_paths(), so they are
# cheapest first, and a path's base days are its last DAY (the arrival). MIN_TOTAL_DAYS is the
# fastest path's base days (NULL: no path).

# Dropped and recreated by populate(). PATHS: removed table, dropped from older databases.
TABLES = ("PATH_DAYS", "PATHS", "ROUTES", "META")

_META = "SELECT AUTONOMY, DEPARTURE, ARRIVAL, MIN_TOTAL_DAYS FROM META"
# The primary key index gives this order: no sort, rows come as they are read.
_DAYS = "SELECT PATH_ID, DAY, PLANET FROM PATH_DAYS ORDER BY PATH_ID, DAY"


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
    """Stored paths with base days `<= countdown`, cheapest first (`PATH_ID` order).

    Streamed: rows are grouped by path as they are read, so only one path is in memory at a
    time, and the caller can stop reading at any point. Reading ends at the first path slower
    than the countdown: every following one is at least as slow.
    """
    connection = connect_read(Path(settings.APP_DB_PATH))
    try:
        previous = 0
        for path_id, group in groupby(connection.execute(_DAYS), key=lambda row: row[0]):
            days = tuple(PlanetDay(day, planet) for _, day, planet in group)
            base_days = days[-1].day  # the arrival
            # The early end relies on this order: fail loudly instead of missing paths.
            if base_days < previous:
                raise RuntimeError(f"PATH_DAYS is not cheapest first at PATH_ID {path_id}")
            if base_days > countdown:
                return
            previous = base_days
            yield FlightPath(base_days=base_days, days=days)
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
