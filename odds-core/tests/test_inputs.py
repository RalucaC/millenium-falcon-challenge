from pathlib import Path

import pytest

from odds_core import (
    MAX_BOUNTY_HUNTERS,
    MAX_COUNTDOWN,
    BountyHunter,
    InvalidInput,
    Route,
    load_config,
    load_empire,
    parse_empire,
    read_routes,
)

from .conftest import EXAMPLES, write_db, write_json

# load_config


def test_config_resolves_routes_db_relative_to_the_json() -> None:
    config = load_config(EXAMPLES / "millennium-falcon.json")
    assert (config.autonomy, config.departure, config.arrival) == (6, "Tatooine", "Endor")
    assert config.routes_db == (EXAMPLES / "universe.db").resolve()


def test_config_reports_every_problem(tmp_path: Path) -> None:
    path = write_json(tmp_path / "mf.json", {"autonomy": True, "departure": " ", "routes_db": "missing.db"})
    with pytest.raises(InvalidInput) as error:
        load_config(path)
    assert error.value.errors == {
        "autonomy": "must be an integer",
        "departure": "must not be empty",
        "arrival": "is required",
        "routes_db": f"file not found: {(tmp_path / 'missing.db').resolve()}",
    }


@pytest.mark.parametrize(
    ("content", "message"),
    [(None, "file not found"), ("{", "invalid JSON"), ("[" * 100_000, "invalid JSON"), ("[]", "must be a JSON object")],
)
def test_config_file_errors(tmp_path: Path, content: str | None, message: str) -> None:
    path = tmp_path / "mf.json"
    if content is not None:
        path.write_text(content, encoding="utf-8")
    with pytest.raises(InvalidInput) as error:
        load_config(path)
    assert error.value.errors == {"": message}


# load_empire / parse_empire


def test_empire_valid() -> None:
    empire = load_empire(EXAMPLES / "example2" / "empire.json")
    assert empire.countdown == 8
    assert BountyHunter("Hoth", 6) in empire.bounty_hunters


def test_empire_deeply_nested_json(tmp_path: Path) -> None:
    path = tmp_path / "empire.json"
    path.write_text("[" * 100_000, encoding="utf-8")
    with pytest.raises(InvalidInput) as error:
        load_empire(path)
    assert error.value.errors == {"": "invalid JSON"}


def test_empire_reports_every_problem() -> None:
    data = {
        "countdown": 7.0,
        "bounty_hunters": [{"planet": "Hoth", "day": -1}, "x", {"day": True}, {"planet": 3, "day": 1}],
    }
    with pytest.raises(InvalidInput) as error:
        parse_empire(data)
    assert error.value.errors == {
        "countdown": "must be an integer",
        "bounty_hunters[0].day": "must be at least 0",
        "bounty_hunters[1]": "must be an object",
        "bounty_hunters[2].planet": "is required",
        "bounty_hunters[2].day": "must be an integer",
        "bounty_hunters[3].planet": "must be a string",
    }


def test_empire_limits() -> None:
    with pytest.raises(InvalidInput) as error:
        parse_empire({"countdown": MAX_COUNTDOWN + 1, "bounty_hunters": [{}] * (MAX_BOUNTY_HUNTERS + 1)})
    assert error.value.errors == {
        "countdown": f"must be at most {MAX_COUNTDOWN}",
        "bounty_hunters": f"must have at most {MAX_BOUNTY_HUNTERS} entries",
    }


def test_empire_accepts_hunters_after_the_countdown() -> None:
    assert parse_empire({"countdown": 1, "bounty_hunters": [{"planet": "Hoth", "day": 50}]}).countdown == 1


# read_routes


def test_routes_skipped_rows(tmp_path: Path, caplog: pytest.LogCaptureFixture) -> None:
    db = write_db(
        tmp_path / "u.db",
        [("A", "B", 1), ("A", "A", 1), ("A", "C", 7), ("B", "A", 1), ("A", "B", 1), ("A", "B", 2)],
    )
    routes = read_routes(db, autonomy=6)
    assert routes == [Route("A", "B", 1), Route("A", "B", 2)]  # parallel routes with different times are kept
    assert [(record.levelname, record.getMessage()) for record in caplog.records] == [
        ("WARNING", "skipped ROUTES row 2 (A -> A, 1 days): self-loop"),
        ("WARNING", "skipped ROUTES row 3 (A -> C, 7 days): travel time 7 is greater than autonomy 6"),
        ("WARNING", "skipped ROUTES row 4 (B -> A, 1 days): duplicate of an earlier route"),
        ("WARNING", "skipped ROUTES row 5 (A -> B, 1 days): duplicate of an earlier route"),
    ]


def test_routes_invalid_rows(tmp_path: Path) -> None:
    db = write_db(tmp_path / "u.db", [("A", "B", 1), ("", "B", 1), ("A", None, "two"), ("A", "B", 0)])
    with pytest.raises(InvalidInput) as error:
        read_routes(db, autonomy=6)
    assert error.value.errors == {
        "ROUTES row 2.ORIGIN": "must be a non-empty text",
        "ROUTES row 3.DESTINATION": "must be a non-empty text",
        "ROUTES row 3.TRAVEL_TIME": "must be a positive integer",
        "ROUTES row 4.TRAVEL_TIME": "must be a positive integer",
    }


def test_routes_not_a_database(tmp_path: Path) -> None:
    path = tmp_path / "u.db"
    path.write_text("not sqlite", encoding="utf-8")
    with pytest.raises(InvalidInput) as error:
        read_routes(path, autonomy=6)
    assert list(error.value.errors) == ["routes_db"]


def test_routes_are_read_only(tmp_path: Path) -> None:
    db = write_db(tmp_path / "u.db", [("A", "B", 1)])
    before = db.read_bytes()
    read_routes(db, autonomy=6)
    assert db.read_bytes() == before
