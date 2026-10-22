import json
from pathlib import Path

from .errors import InvalidInput
from .models import Config


def load_config(path: str | Path) -> Config:
    """Reads and validates `millennium-falcon.json`.

    `routes_db` is resolved relative to the JSON file's folder (unless absolute) and must exist.
    Raises `InvalidInput` with every problem found.
    """
    path = Path(path)
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise InvalidInput({"": "file not found"}) from None
    except OSError as error:
        raise InvalidInput({"": f"cannot read file: {error.strerror}"}) from None
    except (json.JSONDecodeError, UnicodeDecodeError, RecursionError):  # RecursionError: deeply nested JSON
        raise InvalidInput({"": "invalid JSON"}) from None
    if not isinstance(data, dict):
        raise InvalidInput({"": "must be a JSON object"})

    errors: dict[str, str] = {}

    autonomy = data.get("autonomy")
    if "autonomy" not in data:
        errors["autonomy"] = "is required"
    elif not _is_int(autonomy):
        errors["autonomy"] = "must be an integer"
    elif autonomy <= 0:
        errors["autonomy"] = "must be greater than 0"

    for key in ("departure", "arrival"):
        value = data.get(key)
        if key not in data:
            errors[key] = "is required"
        elif not isinstance(value, str):
            errors[key] = "must be a string"
        elif not value.strip():
            errors[key] = "must not be empty"

    routes_db = data.get("routes_db")
    db_path = None
    if "routes_db" not in data:
        errors["routes_db"] = "is required"
    elif not isinstance(routes_db, str):
        errors["routes_db"] = "must be a string"
    elif not routes_db.strip():
        errors["routes_db"] = "must not be empty"
    else:
        db_path = (path.parent / routes_db).resolve()
        if not db_path.is_file():
            errors["routes_db"] = f"file not found: {db_path}"

    if errors:
        raise InvalidInput(errors)
    return Config(autonomy=autonomy, departure=data["departure"], arrival=data["arrival"], routes_db=db_path)


def _is_int(value: object) -> bool:
    """A real JSON integer (`True` is an `int` in Python, so booleans are excluded)."""
    return isinstance(value, int) and not isinstance(value, bool)
