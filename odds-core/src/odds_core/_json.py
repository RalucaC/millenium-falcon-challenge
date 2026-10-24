"""Reading and checking the JSON input files (`millennium-falcon.json`, `empire.json`)."""

import json
from pathlib import Path
from typing import TypeGuard

from .errors import InvalidInput


def read_json(path: Path) -> object:
    """The parsed content of a JSON file. Raises `InvalidInput` (whole-file error) if it cannot be read or parsed."""
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise InvalidInput({"": "file not found"}) from None
    except OSError as error:
        raise InvalidInput({"": f"cannot read file: {error.strerror}"}) from None
    except (json.JSONDecodeError, UnicodeDecodeError, RecursionError):  # RecursionError: deeply nested JSON
        raise InvalidInput({"": "invalid JSON"}) from None


def is_json_int(value: object) -> TypeGuard[int]:
    """A real JSON integer: `True` is an `int` in Python, so booleans are excluded (and floats such as `7.0`)."""
    return isinstance(value, int) and not isinstance(value, bool)


def check_integer(
    obj: dict[str, object], key: str, path: str, minimum: int, maximum: int | None, errors: dict[str, str]
) -> None:
    """Records in `errors[path]` why `obj[key]` is not a JSON integer in `[minimum, maximum]`, if it is not."""
    if key not in obj:
        errors[path] = "is required"
        return
    value = obj[key]
    if not is_json_int(value):
        errors[path] = "must be an integer"
    elif value < minimum:
        errors[path] = f"must be at least {minimum}"
    elif maximum is not None and value > maximum:
        errors[path] = f"must be at most {maximum}"


def check_text(obj: dict[str, object], key: str, path: str, errors: dict[str, str]) -> None:
    """Records in `errors[path]` why `obj[key]` is not a non-blank string, if it is not."""
    if key not in obj:
        errors[path] = "is required"
        return
    value = obj[key]
    if not isinstance(value, str):
        errors[path] = "must be a string"
    elif not value.strip():
        errors[path] = "must not be empty"
