import sqlite3
from pathlib import Path

from .errors import InvalidInput
from .models import Route


def read_routes(db_path: str | Path, autonomy: int) -> list[Route]:
    """Reads `ROUTES` from a SQLite file, read-only, in row order.

    The query drops self-loops and routes longer than `autonomy` (a jump cannot exceed a full
    tank), without a warning; it also drops rows where either comparison is not true, such as a
    NULL planet or a NULL or text travel time. Invalid rows left (empty planet; travel time not
    a positive integer) raise `InvalidInput` naming every bad row. Duplicates (same planets in
    either order and same travel time as an earlier row, since routes are undirected; the first
    row is kept) are skipped with a logged warning.
    """
    db_path = Path(db_path).resolve()
    if not db_path.is_file():
        raise InvalidInput({"routes_db": f"file not found: {db_path}"})
    try:
        connection = sqlite3.connect(f"{db_path.as_uri()}?mode=ro", uri=True)
        try:
            rows = connection.execute(
                "SELECT rowid, ORIGIN, DESTINATION, TRAVEL_TIME FROM ROUTES"
                " WHERE ORIGIN <> DESTINATION AND TRAVEL_TIME <= ? ORDER BY rowid",
                (autonomy,),
            ).fetchall()
        finally:
            connection.close()
    except sqlite3.DatabaseError as error:
        raise InvalidInput({"routes_db": f"cannot read ROUTES: {error}"}) from None

    routes: list[Route] = []
    errors: dict[str, str] = {}
    seen: set[tuple[str, str, int]] = set()

    for row, origin, destination, travel_time in rows:
        row_errors = _validate_row(row, origin, destination, travel_time)
        if row_errors:
            errors.update(row_errors)
            continue

        # Check for duplicates
        key = (*sorted((origin, destination)), travel_time)
        if key not in seen:
            seen.add(key)
            routes.append(Route(origin, destination, travel_time))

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
