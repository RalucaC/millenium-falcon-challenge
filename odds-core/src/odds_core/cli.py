"""`give-me-the-odds` command line (plan C1).

Prints the odds for `millennium-falcon.json` + `empire.json` on stdout and nothing else.
Warnings (skipped routes, soft cap) and errors go to stderr. Exit codes: 0 success
(including odds 0), 1 invalid or missing input files, 2 bad usage (argparse).
Everything stays in memory: the CLI never writes any file.
"""

import argparse
import sys
from collections.abc import Sequence
from pathlib import Path

from .config import load_config
from .empire import load_empire
from .errors import InvalidInput
from .models import Config, Empire
from .odds import compute_odds
from .pathfinder import build_neighbours, get_encounters
from .routes_builder import DEFAULT_MAX_PATHS, cheapest_paths
from .universe import read_routes


def run(config_path: str | Path, empire_path: str | Path, max_paths: int = DEFAULT_MAX_PATHS) -> int | float:
    """The odds for the two input files. Raises `_InputErrors` naming the file of each problem."""
    problems: list[tuple[Path, InvalidInput]] = []
    config: Config | None = None
    empire: Empire | None = None
    try:
        config = load_config(config_path)
    except InvalidInput as error:
        problems.append((Path(config_path), error))
    # Both files are validated before any work, so every problem is reported at once.
    try:
        empire = load_empire(empire_path)
    except InvalidInput as error:
        problems.append((Path(empire_path), error))
    if config is None or empire is None:  # same as `if problems`, but mypy can follow it
        raise _InputErrors(problems)

    try:
        # routes_db is resolved relative to millennium-falcon.json, so its problems belong to that file.
        routes, skipped = read_routes(config.routes_db, config.autonomy)
    except InvalidInput as error:
        raise _InputErrors([(Path(config_path), error)]) from None
    for item in skipped:
        _warn(
            f"skipped ROUTES row {item.row} ({item.route.origin} -> {item.route.destination}, "
            f"{item.route.travel_time} days): {item.reason}"
        )

    paths, truncated = cheapest_paths(routes, config, max_paths)
    if truncated:
        _warn(f"soft cap reached: only the {max_paths} cheapest paths are used before the full search")

    k = get_encounters(config, paths, lambda: build_neighbours(routes), empire)
    return compute_odds(k)


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="give-me-the-odds",
        description="Print the probability (in %) that the Millennium Falcon reaches its arrival in time.",
    )
    parser.add_argument(
        "config", help="path to millennium-falcon.json (routes_db is either absolute or resolved relative to it)"
    )
    parser.add_argument("empire", help="path to empire.json")
    args = parser.parse_args(argv)

    try:
        odds = run(args.config, args.empire)
    except _InputErrors as error:
        for path, invalid in error.problems:
            for field, message in invalid.errors.items():
                print(f"{path}: {field}: {message}" if field else f"{path}: {message}", file=sys.stderr)
        return 1
    print(odds)
    return 0


class _InputErrors(Exception):
    """Invalid input, per file: `problems` pairs each file with its `InvalidInput`."""

    def __init__(self, problems: list[tuple[Path, InvalidInput]]):
        super().__init__("; ".join(f"{path}: {error}" for path, error in problems))
        self.problems = problems


def _warn(message: str) -> None:
    print(f"warning: {message}", file=sys.stderr)


if __name__ == "__main__":
    raise SystemExit(main())
