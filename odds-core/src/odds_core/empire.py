from pathlib import Path

from ._json import check_integer, check_text, read_json
from .errors import InvalidInput
from .models import BountyHunter, Empire

# Input limits, shared by the backend, the CLI and the frontend (frontend/src/app/odds/empire.model.ts).
MAX_COUNTDOWN = 100_000
MAX_BOUNTY_HUNTERS = 10_000


def load_empire(path: str | Path) -> Empire:
    """Reads `empire.json` and validates it with `parse_empire`."""
    return parse_empire(read_json(Path(path)))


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
    check_integer(data, "countdown", "countdown", 0, MAX_COUNTDOWN, errors)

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
            check_text(hunter, "planet", f"{path}.planet", errors)
            check_integer(hunter, "day", f"{path}.day", 0, None, errors)

    if errors:
        raise InvalidInput(errors)
    return Empire(
        countdown=data["countdown"],
        bounty_hunters=tuple(BountyHunter(h["planet"], h["day"]) for h in data["bounty_hunters"]),
    )
