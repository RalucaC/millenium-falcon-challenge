import os
import subprocess
import sys
from pathlib import Path

import pytest

import odds_core
from odds_core.cli import main

from .conftest import EXAMPLES, write_db, write_json


@pytest.mark.parametrize(
    ("example", "odds"), [("example1", "0"), ("example2", "81"), ("example3", "90"), ("example4", "100")]
)
def test_examples(capsys: pytest.CaptureFixture[str], example: str, odds: str) -> None:
    assert main([str(EXAMPLES / "millennium-falcon.json"), str(EXAMPLES / example / "empire.json")]) == 0
    out, err = capsys.readouterr()
    assert (out, err) == (f"{odds}\n", "")


def test_invalid_inputs_are_all_reported(capsys: pytest.CaptureFixture[str], tmp_path: Path) -> None:
    config = write_json(tmp_path / "mf.json", {"autonomy": 0})
    empire = tmp_path / "empire.json"
    empire.write_text("[" * 100_000, encoding="utf-8")
    assert main([str(config), str(empire)]) == 1
    out, err = capsys.readouterr()
    assert out == ""
    assert f"{config}: autonomy: must be greater than 0" in err
    assert f"{empire}: invalid JSON" in err
    assert "Traceback" not in err


def test_routes_db_problems_belong_to_the_config(capsys: pytest.CaptureFixture[str], tmp_path: Path) -> None:
    write_db(tmp_path / "u.db", [("A", "B", "x")])
    config = write_json(tmp_path / "mf.json", {"autonomy": 1, "departure": "A", "arrival": "B", "routes_db": "u.db"})
    assert main([str(config), str(EXAMPLES / "example1" / "empire.json")]) == 1
    assert f"{config}: ROUTES row 1.TRAVEL_TIME: must be a positive integer" in capsys.readouterr().err


def test_warnings_go_to_stderr(tmp_path: Path) -> None:
    # A real process: pytest's own logging handlers would otherwise keep the warning off stderr.
    write_db(tmp_path / "u.db", [("A", "B", 1), ("A", "A", 1)])
    config = write_json(tmp_path / "mf.json", {"autonomy": 1, "departure": "A", "arrival": "B", "routes_db": "u.db"})
    empire = write_json(tmp_path / "empire.json", {"countdown": 1, "bounty_hunters": []})
    env = {**os.environ, "PYTHONPATH": str(Path(odds_core.__file__).parents[1])}
    result = subprocess.run(  # noqa: S603
        [sys.executable, "-m", "odds_core.cli", str(config), str(empire)], capture_output=True, text=True, env=env
    )
    assert (result.returncode, result.stdout) == (0, "100\n")
    assert result.stderr == "skipped ROUTES row 2 (A -> A, 1 days): self-loop\n"


def test_bad_usage_exits_2() -> None:
    with pytest.raises(SystemExit) as error:
        main([])
    assert error.value.code == 2
