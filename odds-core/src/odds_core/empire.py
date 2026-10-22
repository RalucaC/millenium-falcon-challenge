import json
from pathlib import Path

from .errors import InvalidInput
from .models import BountyHunter, Empire

# Input limits, shared by the backend, the CLI and the frontend (frontend/src/app/odds/empire.model.ts).
MAX_COUNTDOWN = 100_000
MAX_BOUNTY_HUNTERS = 10_000


def load_empire(path: str | Path) -> Empire:
    """Reads `empire.json` and validates it with `parse_empire`."""
    path = Path(path)
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise InvalidInput({"": "file not found"}) from None
    except OSError as error:
        raise InvalidInput({"": f"cannot read file: {error.strerror}"}) from None
    except (json.JSONDecodeError, UnicodeDecodeError, RecursionError):  # RecursionError: deeply nested JSON
        raise InvalidInput({"": "invalid JSON"}) from None
    return parse_empire(data)


def parse_empire(data: object) -> Empire:
    """Validates parsed Empire data (a JSON object) and returns it as an `Empire`.

    Raises `InvalidInput` with every problem found, keyed by field path
    (e.g. ``"bounty_hunters[1].day"``). "Integer" means a real JSON integer:
    booleans and floats such as ``7.0`` are rejected. Hunter days after the
    countdown are accepted (they are ignored by the algorithm).
    """
    if not isinstance(data, dict):
        raise InvalidInput({"": "must be a JSON object"})

    errors: dict[str, str] = {}
    _check_integer(data, "countdown", "countdown", 0, MAX_COUNTDOWN, errors)

    hunters = data.get("bounty_hunters")
    if "bounty_hunters" not in data:
        errors["bounty_hunters"] = "is required"
    elif not isinstance(hunters, list):
        errors["bounty_hunters"] = "must be a list"
    elif len(hunters) > MAX_BOUNTY_HUNTERS:
        errors["bounty_hunters"] = f"must have at most {MAX_BOUNTY_HUNTERS} entries"
    else:
        for i, hunter in enumerate(hunters):
            path = f"bounty_hunters[{i}]"
            if not isinstance(hunter, dict):
                errors[path] = "must be an object"
                continue
            planet = hunter.get("planet")
            if "planet" not in hunter:
                errors[f"{path}.planet"] = "is required"
            elif not isinstance(planet, str):
                errors[f"{path}.planet"] = "must be a string"
            elif not planet.strip():
                errors[f"{path}.planet"] = "must not be empty"
            _check_integer(hunter, "day", f"{path}.day", 0, None, errors)

    if errors:
        raise InvalidInput(errors)
    return Empire(
        countdown=data["countdown"],
        bounty_hunters=tuple(BountyHunter(h["planet"], h["day"]) for h in data["bounty_hunters"]),
    )


def _check_integer(
    obj: dict[str, object], key: str, path: str, minimum: int, maximum: int | None, errors: dict[str, str]
) -> None:
    if key not in obj:
        errors[path] = "is required"
        return
    value = obj[key]
    if not isinstance(value, int) or isinstance(value, bool):
        errors[path] = "must be an integer"
    elif value < minimum:
        errors[path] = f"must be at least {minimum}"
    elif maximum is not None and value > maximum:
        errors[path] = f"must be at most {maximum}"
