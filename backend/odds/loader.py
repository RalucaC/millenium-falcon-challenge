import hashlib
import logging
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from django.conf import settings
from odds_core import cheapest_paths, load_config, read_routes

from .db import SCHEMA, TABLES, connect_write
from .state import server_input_errors

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class PopulateResult:
    routes: int
    skipped: int
    paths: int
    truncated: bool
    min_total_days: int | None
    generation: str


def populate(
    config_path: Path | None = None, db_path: Path | None = None, max_paths: int | None = None
) -> PopulateResult:
    """Builds the app database from the config and its routes database

    Reads `millennium-falcon.json` and `routes_db` (read-only), then drops and recreates
    META, ROUTES, PATHS, PATH_STOPS and PATH_DAYS and writes them in one transaction:
    readers never see a mix of old and new data, and a failure keeps the previous data.
    Raises `ImproperlyConfigured` if the config or the routes database is invalid.
    """
    config_path = Path(config_path or settings.CONFIG_PATH)
    db_path = Path(db_path or settings.APP_DB_PATH)
    max_paths = max_paths or settings.ODDS_MAX_PATHS

    with server_input_errors(config_path):
        config = load_config(config_path)
        routes, skipped = read_routes(config.routes_db, config.autonomy)

    for item in skipped:
        route = item.route
        logger.warning(
            "Skipped ROUTES row %d (%s -> %s, %d days): %s",
            item.row,
            route.origin,
            route.destination,
            route.travel_time,
            item.reason,
        )
    if skipped:
        logger.warning("Skipped %d of %d ROUTES rows", len(skipped), len(routes) + len(skipped))

    paths, truncated = cheapest_paths(routes, config, max_paths)
    if truncated:
        logger.warning("Soft cap reached: only the %d cheapest paths are stored (ODDS_MAX_PATHS)", max_paths)
    if not paths:
        logger.warning("No path from %s to %s: every request will return 0", config.departure, config.arrival)

    generation = str(uuid.uuid4())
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
                "INSERT INTO META"
                " (AUTONOMY, DEPARTURE, ARRIVAL, SOURCE_SHA256, MAX_PATHS, TRUNCATED, GENERATION, BUILT_AT)"
                " VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    config.autonomy,
                    config.departure,
                    config.arrival,
                    _sha256(config.routes_db),
                    max_paths,
                    int(truncated),
                    generation,
                    datetime.now(UTC).isoformat(timespec="seconds"),
                ),
            )
            connection.execute("COMMIT")
        except BaseException:
            connection.execute("ROLLBACK")
            raise
    finally:
        connection.close()

    result = PopulateResult(
        routes=len(routes),
        skipped=len(skipped),
        paths=len(paths),
        truncated=truncated,
        min_total_days=paths[0].base_days if paths else None,
        generation=generation,
    )
    logger.info(
        "App database built at %s: %d routes, %d paths, min_total_days=%s (generation %s)",
        db_path,
        result.routes,
        result.paths,
        result.min_total_days,
        generation,
    )
    return result


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as file:
        for chunk in iter(lambda: file.read(1 << 16), b""):
            digest.update(chunk)
    return digest.hexdigest()
