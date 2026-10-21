import sqlite3
from pathlib import Path

# Concurrent populate() calls (local dev with several workers) wait for each other instead of
# failing with "database is locked" (plan B2).
BUSY_TIMEOUT_MS = 30_000

SCHEMA = """
CREATE TABLE META (
    AUTONOMY INTEGER NOT NULL,
    DEPARTURE TEXT NOT NULL,
    ARRIVAL TEXT NOT NULL,
    SOURCE_SHA256 TEXT NOT NULL,
    MAX_PATHS INTEGER NOT NULL,
    TRUNCATED INTEGER NOT NULL CHECK (TRUNCATED IN (0, 1)),
    GENERATION TEXT NOT NULL,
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
