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
