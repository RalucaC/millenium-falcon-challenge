import logging
import sqlite3
from pathlib import Path

from .errors import InvalidInput
from .models import Route

logger = logging.getLogger(__name__)


def read_routes(db_path: str | Path, autonomy: int) -> list[Route]:
    """Reads `ROUTES` from a SQLite file, read-only, in row order.

    Invalid rows (empty planet; travel time not a positive integer) raise `InvalidInput`
    naming every bad row. Valid rows that cannot be used are skipped with a logged warning:
    self-loops, routes longer than `autonomy` (a jump cannot exceed a full tank) and
    duplicates (same planets in either order and same travel time as an earlier row,
    since routes are undirected; the first row is kept).
    """
    db_path = Path(db_path).resolve()
    if not db_path.is_file():
        raise InvalidInput({"routes_db": f"file not found: {db_path}"})
    try:
        connection = sqlite3.connect(f"{db_path.as_uri()}?mode=ro", uri=True)
        try:
            rows = connection.execute("SELECT ORIGIN, DESTINATION, TRAVEL_TIME FROM ROUTES ORDER BY rowid").fetchall()
        finally:
            connection.close()
    except sqlite3.DatabaseError as error:
        raise InvalidInput({"routes_db": f"cannot read ROUTES: {error}"}) from None

    routes: list[Route] = []
    errors: dict[str, str] = {}
    seen: set[tuple[str, str, int]] = set()

    for row, (origin, destination, travel_time) in enumerate(rows, start=1):
        row_errors = _validate_row(row, origin, destination, travel_time)
        if row_errors:
            errors.update(row_errors)
            continue

        key = (*sorted((origin, destination)), travel_time)
        if origin == destination:
            reason = "self-loop"
        elif travel_time > autonomy:
            reason = f"travel time {travel_time} is greater than autonomy {autonomy}"
        elif key in seen:
            reason = "duplicate of an earlier route"
        else:
            seen.add(key)
            routes.append(Route(origin, destination, travel_time))
            continue
        logger.warning("skipped ROUTES row %d (%s -> %s, %d days): %s", row, origin, destination, travel_time, reason)

    if errors:
        raise InvalidInput(errors)
    return routes


def _validate_row(row: int, origin: object, destination: object, travel_time: object) -> dict[str, str]:
    # SQLite does not enforce the declared column types, so every value is checked.
    errors = {}
    for column, value in (("ORIGIN", origin), ("DESTINATION", destination)):
        if not isinstance(value, str) or not value.strip():
            errors[f"ROUTES row {row}.{column}"] = "must be a non-empty text"
    if not isinstance(travel_time, int) or travel_time <= 0:
        errors[f"ROUTES row {row}.TRAVEL_TIME"] = "must be a positive integer"
    return errors
