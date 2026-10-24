import hashlib
import logging
from collections.abc import Generator
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path

from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
from odds_core import InvalidInput, cheapest_paths, load_config, read_routes

from .db import SCHEMA, TABLES, connect_write

logger = logging.getLogger(__name__)


def populate() -> int:
    """Builds the app database from the config and its routes database

    Reads `millennium-falcon.json` and `routes_db` (read-only), then drops and recreates
    META, ROUTES, PATHS, PATH_STOPS and PATH_DAYS and writes them in one transaction:
    readers never see a mix of old and new data, and a failure keeps the previous data.
    Raises `ImproperlyConfigured` if the config or the routes database is invalid.
    """
    config_path = Path(settings.CONFIG_PATH)
    db_path = Path(settings.APP_DB_PATH)

    with _server_input_errors(config_path):
        config, routes_db = load_config(config_path)
        routes = read_routes(routes_db, config.autonomy)  # logs the skipped rows

    paths = cheapest_paths(routes, config)
    if not paths:
        logger.warning("No path from %s to %s: every request will return 0", config.departure, config.arrival)

    connection = connect_write(db_path)
    try:
        connection.execute("BEGIN IMMEDIATE")
        try:
            for table in TABLES:
                connection.execute(f"DROP TABLE IF EXISTS {table}")
            # Not executescript(): it COMMITs the open BEGIN IMMEDIATE first, which would break the
            # single transaction. Splitting on ";" is enough: SCHEMA has no ";" inside a statement.
            for statement in SCHEMA.split(";"):
                if statement.strip():
                    connection.execute(statement)

            connection.executemany(
                "INSERT INTO ROUTES (ORIGIN, DESTINATION, TRAVEL_TIME) VALUES (?, ?, ?)",
                ((r.origin, r.destination, r.travel_time) for r in routes),
            )
            # PATH_IDs follow the order of `paths` (BASE_DAYS, planet sequence, route row order).
            connection.executemany(
                "INSERT INTO PATHS (PATH_ID, BASE_DAYS) VALUES (?, ?)",
                ((path_id, path.base_days) for path_id, path in enumerate(paths, start=1)),
            )
            connection.executemany(
                "INSERT INTO PATH_STOPS (PATH_ID, POSITION, PLANET, COST) VALUES (?, ?, ?, ?)",
                (
                    (path_id, position, stop.planet, stop.cost)
                    for path_id, path in enumerate(paths, start=1)
                    for position, stop in enumerate(path.stops)
                ),
            )
            connection.executemany(
                "INSERT INTO PATH_DAYS (PATH_ID, DAY, PLANET) VALUES (?, ?, ?)",
                (
                    (path_id, planet_day.day, planet_day.planet)
                    for path_id, path in enumerate(paths, start=1)
                    for planet_day in path.days
                ),
            )
            connection.execute(
                "INSERT INTO META (AUTONOMY, DEPARTURE, ARRIVAL, SOURCE_SHA256, BUILT_AT) VALUES (?, ?, ?, ?, ?)",
                (
                    config.autonomy,
                    config.departure,
                    config.arrival,
                    _sha256(routes_db),
                    datetime.now(UTC).isoformat(timespec="seconds"),
                ),
            )
            connection.execute("COMMIT")
        except BaseException:
            connection.execute("ROLLBACK")
            raise
    finally:
        connection.close()

    logger.info(
        "App database built at %s: %d routes, %d paths, min_total_days=%s",
        db_path,
        len(routes),
        len(paths),
        paths[0].base_days if paths else None,
    )
    return len(routes)


@contextmanager
def _server_input_errors(config_path: Path) -> Generator[None, None, None]:
    """Turns `InvalidInput` from the server inputs into `ImproperlyConfigured`: the server must not start."""
    try:
        yield
    except InvalidInput as error:
        raise ImproperlyConfigured(f"Invalid server input ({config_path}): {error}") from None


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as file:
        for chunk in iter(lambda: file.read(1 << 16), b""):
            digest.update(chunk)
    return digest.hexdigest()
