import json
import sqlite3
from pathlib import Path

import pytest

from odds_core import Config, Route, read_routes

FIXTURES = Path(__file__).resolve().parents[2] / "fixtures"
EXAMPLES = FIXTURES / "examples"
TRIANGLE = FIXTURES / "triangle_loop"


def write_db(path: Path, rows: list[tuple[object, object, object]]) -> Path:
    """A `universe.db` with the given `ROUTES` rows (values stored as given: SQLite does not check types)."""
    connection = sqlite3.connect(path)
    connection.execute("PRAGMA journal_mode = OFF")  # throwaway files: no fsync, `filtered` writes thousands
    connection.execute("PRAGMA synchronous = OFF")
    connection.execute("CREATE TABLE ROUTES (ORIGIN TEXT, DESTINATION TEXT, TRAVEL_TIME INTEGER)")
    connection.executemany("INSERT INTO ROUTES VALUES (?, ?, ?)", rows)
    connection.commit()
    connection.close()
    return path


def filtered(tmp_path: Path, routes: list[Route], autonomy: int) -> list[Route]:
    """`routes` as `read_routes` returns them: self-loops, duplicates and routes longer than `autonomy` skipped."""
    db_path = tmp_path / "filtered.db"
    db_path.unlink(missing_ok=True)
    return read_routes(write_db(db_path, [(r.origin, r.destination, r.travel_time) for r in routes]), autonomy)


def write_json(path: Path, data: object) -> Path:
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


def config(autonomy: int = 6, departure: str = "Tatooine", arrival: str = "Endor") -> Config:
    return Config(autonomy=autonomy, departure=departure, arrival=arrival, routes_db=Path("unused.db"))


# The challenge graph (fixtures/examples/universe.db), autonomy 6.
CHALLENGE_ROUTES = [
    Route("Tatooine", "Dagobah", 6),
    Route("Dagobah", "Endor", 4),
    Route("Dagobah", "Hoth", 1),
    Route("Hoth", "Endor", 1),
    Route("Tatooine", "Hoth", 6),
]


@pytest.fixture
def challenge_config() -> Config:
    return config()
