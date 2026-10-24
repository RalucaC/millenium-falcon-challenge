from pathlib import Path

from ._json import check_integer, check_text, read_json
from .errors import InvalidInput
from .models import Config


def load_config(path: str | Path) -> tuple[Config, Path]:
    """Reads `millennium-falcon.json` and validates it with `parse_config`."""
    path = Path(path)
    return parse_config(read_json(path), path.parent)


def parse_config(data: object, folder: Path) -> tuple[Config, Path]:
    """Validates parsed config data (a JSON object): returns the `Config` and the routes database path.

    `routes_db` is resolved relative to `folder` (the JSON file's folder) unless absolute, and must exist.
    Raises `InvalidInput` with every problem found.
    """
    if not isinstance(data, dict):
        raise InvalidInput({"": "must be a JSON object"})

    errors: dict[str, str] = {}
    check_integer(data, "autonomy", "autonomy", 1, None, errors)
    check_text(data, "departure", "departure", errors)
    check_text(data, "arrival", "arrival", errors)
    check_text(data, "routes_db", "routes_db", errors)
    if "routes_db" not in errors:
        routes_db = (folder / data["routes_db"]).resolve()
        if not routes_db.is_file():
            errors["routes_db"] = f"file not found: {routes_db}"

    if errors:
        raise InvalidInput(errors)
    return Config(autonomy=data["autonomy"], departure=data["departure"], arrival=data["arrival"]), routes_db
