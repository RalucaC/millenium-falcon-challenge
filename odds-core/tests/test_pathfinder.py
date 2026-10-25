import json
import random
import time
from collections import defaultdict
from collections.abc import Iterator
from pathlib import Path

import pytest

from odds_core import (
    BountyHunter,
    Config,
    Empire,
    Route,
    build_neighbours,
    cheapest_paths,
    compute_odds,
    get_encounters,
    get_encounters_on_graph,
    load_config,
    load_empire,
    read_routes,
)
from odds_core.models import Path as StoredPath

from .conftest import CHALLENGE_ROUTES, EXAMPLES, TRIANGLE, config, filtered, write_db, write_json


def encounters(routes: list[Route], cfg: Config, empire: Empire) -> int | None:
    paths = cheapest_paths(routes, cfg)
    return get_encounters(cfg, paths, lambda: routes, empire)


def reference(routes: list[Route], cfg: Config, empire: Empire) -> int | None:
    """Plain day-by-day search over (planet, fuel), no bounds and no stored paths."""
    hunters = {(h.planet, h.day) for h in empire.bounty_hunters}
    neighbours = build_neighbours(routes)
    buckets: dict[int, dict[tuple[str, int], int]] = defaultdict(dict)
    buckets[0][(cfg.departure, cfg.autonomy)] = int((cfg.departure, 0) in hunters)

    def push(day: int, planet: str, fuel: int, count: int) -> None:
        if day <= empire.countdown and buckets[day].get((planet, fuel), count + 1) > count:
            buckets[day][(planet, fuel)] = count

    best = None
    for day in range(empire.countdown + 1):
        for (planet, fuel), count in buckets.pop(day, {}).items():
            if planet == cfg.arrival:
                best = count if best is None else min(best, count)
                continue
            stay = count + ((planet, day + 1) in hunters)
            push(day + 1, planet, fuel, stay)
            push(day + 1, planet, cfg.autonomy, stay)
            for other, travel_time in neighbours.get(planet, ()):
                if travel_time <= fuel:
                    arrival = day + travel_time
                    push(arrival, other, fuel - travel_time, count + ((other, arrival) in hunters))
    return best


def empire(countdown: int, *hunters: tuple[str, int]) -> Empire:
    return Empire(countdown, tuple(BountyHunter(p, d) for p, d in hunters))


@pytest.mark.parametrize("example", ["example1", "example2", "example3", "example4"])
def test_challenge_examples(example: str) -> None:
    cfg, routes_db = load_config(EXAMPLES / "millennium-falcon.json")
    routes = read_routes(routes_db, cfg.autonomy)
    expected = json.loads((EXAMPLES / example / "expected.json").read_text())["odds"]
    assert compute_odds(encounters(routes, cfg, load_empire(EXAMPLES / example / "empire.json"))) == expected


def test_triangle_loop_needs_phase_2() -> None:
    cfg, routes_db = load_config(TRIANGLE / "millennium-falcon.json")
    routes = read_routes(routes_db, cfg.autonomy)
    hunters = load_empire(TRIANGLE / "empire.json")
    paths = cheapest_paths(routes, cfg)
    assert get_encounters(cfg, paths, list, hunters) == 1  # phase 1 only (no routes for phase 2)
    assert encounters(routes, cfg, hunters) == 0


def test_triangle_loop_with_reversed_rows(tmp_path: Path) -> None:
    # Same loop stored X->Z, Z->Y, Y->X: routes are two-way, so the answer is still 100.
    db = write_db(tmp_path / "u.db", [("P0", "X", 1), ("X", "P3", 1), ("X", "Z", 1), ("Z", "Y", 1), ("Y", "X", 1)])
    cfg_path = write_json(
        tmp_path / "mf.json", {"autonomy": 10, "departure": "P0", "arrival": "P3", "routes_db": db.name}
    )
    cfg, routes_db = load_config(cfg_path)
    routes = read_routes(routes_db, cfg.autonomy)
    assert encounters(routes, cfg, load_empire(TRIANGLE / "empire.json")) == 0


def test_hunter_on_departure_day_0() -> None:
    assert encounters(CHALLENGE_ROUTES, config(arrival="Tatooine"), empire(5, ("Tatooine", 0))) == 1
    assert encounters(CHALLENGE_ROUTES, config(arrival="Tatooine"), empire(5)) == 0


def test_waiting_on_a_hunter_planet_counts_every_day() -> None:
    # Autonomy 1 forces a refuel day on B: A (0) -> B (1) -> refuel (2) -> C (3).
    routes = [Route("A", "B", 1), Route("B", "C", 1)]
    cfg = config(autonomy=1, departure="A", arrival="C")
    assert encounters(routes, cfg, empire(3, ("B", 1), ("B", 2))) == 2  # arrival and refuel day both count
    assert encounters(routes, cfg, empire(4, ("B", 1), ("B", 2))) == 1  # wait on A: B (2) -> refuel (3) -> C (4)


def test_countdown_below_fastest_path_is_unreachable() -> None:
    assert encounters(CHALLENGE_ROUTES, config(), empire(7)) is None


def test_stops_at_the_first_path_slower_than_the_countdown() -> None:
    # Review C3: paths come cheapest first, so nothing after a too-slow path is read.
    paths = cheapest_paths(CHALLENGE_ROUTES, config())

    def stream() -> Iterator[StoredPath]:
        yield from paths[:2]
        raise AssertionError("read past the countdown")

    assert get_encounters(config(), stream(), lambda: CHALLENGE_ROUTES, empire(8, ("Hoth", 6))) == 1


def test_phase_2_skipped_when_phase_1_finds_zero() -> None:
    def no_graph() -> list[Route]:
        raise AssertionError("phase 2 ran")

    paths = cheapest_paths(CHALLENGE_ROUTES, config())
    assert get_encounters(config(), paths, no_graph, empire(10)) == 0
    assert get_encounters(config(), paths, no_graph, empire(7)) is None


def test_waits_are_found_by_phase_2() -> None:
    # Example 4: phase 1 counts only the base schedules (best: path 2, Hoth on day 8, 1 encounter).
    # Waiting one day on Tatooine avoids the hunters; only phase 2 tries waits.
    paths = cheapest_paths(CHALLENGE_ROUTES, config())
    hunters = empire(10, ("Hoth", 6), ("Hoth", 7), ("Hoth", 8))
    assert get_encounters(config(), paths, list, hunters) == 1  # phase 1 only (no routes for phase 2)
    assert get_encounters(config(), paths, lambda: CHALLENGE_ROUTES, hunters) == 0


def test_long_countdown_after_the_last_hunter_is_fast() -> None:
    start = time.perf_counter()
    assert encounters(CHALLENGE_ROUTES, config(), empire(100_000, ("Hoth", 6), ("Hoth", 7), ("Hoth", 8))) == 0
    assert time.perf_counter() - start < 2


@pytest.mark.parametrize("seed", range(5))
def test_matches_reference_search(seed: int, tmp_path: Path) -> None:
    rng = random.Random(seed)
    for _ in range(150):
        planets = [f"P{i}" for i in range(rng.randint(2, 6))]
        routes = []
        for _ in range(rng.randint(1, 10)):
            a, b = rng.sample(planets, 2)
            routes.append(Route(a, b, rng.randint(1, 4)))
        cfg = config(autonomy=rng.randint(1, 5), departure="P0", arrival=rng.choice(planets))
        routes = filtered(tmp_path, routes, cfg.autonomy)
        hunters = empire(
            rng.randint(0, 12), *((rng.choice(planets), rng.randint(0, 12)) for _ in range(rng.randint(0, 12)))
        )
        expected = reference(routes, cfg, hunters)
        assert encounters(routes, cfg, hunters) == expected, (routes, cfg, hunters)
        assert get_encounters_on_graph(cfg, routes, hunters) == expected, (routes, cfg, hunters)
