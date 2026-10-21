import sqlite3
from pathlib import Path

from .errors import InvalidInput
from .models import Route, SkippedRoute


def read_routes(db_path: str | Path, autonomy: int) -> tuple[list[Route], list[SkippedRoute]]:
    """Reads `ROUTES` from a SQLite file, read-only, in row order.

    Invalid rows (empty planet; travel time not a positive integer) raise `InvalidInput`
    naming every bad row. Valid rows that cannot be used are returned in `skipped`:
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
    skipped: list[SkippedRoute] = []
    errors: dict[str, str] = {}
    seen: set[tuple[str, str, int]] = set()

    for row, (origin, destination, travel_time) in enumerate(rows, start=1):
        row_errors = _validate_row(row, origin, destination, travel_time)
        if row_errors:
            errors.update(row_errors)
            continue

        route = Route(origin, destination, travel_time)
        if origin == destination:
            skipped.append(SkippedRoute(row, route, "self-loop"))
            continue
        if travel_time > autonomy:
            skipped.append(SkippedRoute(row, route, f"travel time {travel_time} is greater than autonomy {autonomy}"))
            continue
        key = (*sorted((origin, destination)), travel_time)
        if key in seen:
            skipped.append(SkippedRoute(row, route, "duplicate of an earlier route"))
            continue
        seen.add(key)
        routes.append(route)

    if errors:
        raise InvalidInput(errors)
    return routes, skipped


def _validate_row(row: int, origin: object, destination: object, travel_time: object) -> dict[str, str]:
    # SQLite does not enforce the declared column types, so every value is checked.
    errors = {}
    for column, value in (("ORIGIN", origin), ("DESTINATION", destination)):
        if not isinstance(value, str) or not value.strip():
            errors[f"ROUTES row {row}.{column}"] = "must be a non-empty text"
    if not isinstance(travel_time, int) or travel_time <= 0:
        errors[f"ROUTES row {row}.TRAVEL_TIME"] = "must be a positive integer"
    return errors
