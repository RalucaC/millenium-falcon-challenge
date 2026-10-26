import pathlib
import random
import time

import pytest

from odds_core import DEFAULT_MAX_PATHS, Config, Path, PlanetDay, Route, cheapest_paths

from .conftest import CHALLENGE_ROUTES, config, filtered

Schedule = tuple[tuple[int, str], ...]


def summary(paths: list[Path]) -> list[tuple[int, Schedule]]:
    """`(base_days, base schedule)`: the schedule also gives the planet sequence and the leg times."""
    return [(p.base_days, tuple((d.day, d.planet) for d in p.days)) for p in paths]


def planets(path: Path) -> list[str]:
    """The planet sequence: the schedule without the refuel days (they repeat the previous planet)."""
    return [d.planet for i, d in enumerate(path.days) if i == 0 or d.planet != path.days[i - 1].planet]


def reference(routes: list[Route], cfg: Config) -> list[tuple[int, Schedule]]:
    """Every simple path, sorted by the `PATH_ID` key: what the pruned DFS must return."""
    usable = [(i, r) for i, r in enumerate(routes) if r.origin != r.destination and r.travel_time <= cfg.autonomy]
    found = []

    def visit(planets: list[str], route_ids: list[int], days: list[tuple[int, str]], fuel: int) -> None:
        day = days[-1][0]
        if planets[-1] == cfg.arrival:
            found.append((day, tuple(planets), tuple(route_ids), tuple(days)))
            return
        for i, r in usable:
            for a, b in ((r.origin, r.destination), (r.destination, r.origin)):
                if a == planets[-1] and b not in planets:
                    refuel = [(day + 1, a)] if r.travel_time > fuel else []
                    f = cfg.autonomy if refuel else fuel
                    arrival_day = day + len(refuel) + r.travel_time
                    visit([*planets, b], [*route_ids, i], [*days, *refuel, (arrival_day, b)], f - r.travel_time)

    if cfg.departure == cfg.arrival:
        return [(0, ((0, cfg.departure),))]
    visit([cfg.departure], [], [(0, cfg.departure)], cfg.autonomy)
    # Sorted by the PATH_ID key: base days, planet sequence, route row order.
    found.sort(key=lambda f: f[:3])
    return [(d, days) for d, _, _, days in found]


def test_challenge_paths(challenge_config: Config) -> None:
    paths = cheapest_paths(CHALLENGE_ROUTES, challenge_config)
    assert [(p.base_days, planets(p)) for p in paths] == [
        (8, ["Tatooine", "Hoth", "Endor"]),
        (9, ["Tatooine", "Dagobah", "Hoth", "Endor"]),
        (11, ["Tatooine", "Dagobah", "Endor"]),
        (12, ["Tatooine", "Hoth", "Dagobah", "Endor"]),
    ]
    # Base schedule with the refuel day: 18 PATH_DAYS rows in total.
    assert paths[0].days == (
        PlanetDay(0, "Tatooine"),
        PlanetDay(6, "Hoth"),
        PlanetDay(7, "Hoth"),
        PlanetDay(8, "Endor"),
    )
    assert sum(len(p.days) for p in paths) == 18


def test_soft_cap_keeps_the_cheapest() -> None:
    # A complete graph of 9 planets has 13,700 simple paths from P0 to P8, one per number of legs
    # and order of the intermediate planets: all 8,660 with up to 7 legs, then 1,340 of the 8-leg ones.
    planets = [f"P{i}" for i in range(9)]
    routes = [Route(a, b, 1) for i, a in enumerate(planets) for b in planets[i + 1 :]]
    paths = cheapest_paths(routes, config(autonomy=10, departure="P0", arrival="P8"))
    assert len(paths) == DEFAULT_MAX_PATHS
    assert [p.base_days for p in paths] == sorted(p.base_days for p in paths)
    assert (paths[0].base_days, paths[-1].base_days) == (1, 8)
    assert sum(p.base_days == 8 for p in paths) == 1_340


def test_routes_longer_than_autonomy_are_unusable(tmp_path: pathlib.Path) -> None:
    paths = cheapest_paths(filtered(tmp_path, CHALLENGE_ROUTES, 5), config(autonomy=5))
    assert paths == []  # every path starts with a 6-day route


def test_departure_is_arrival() -> None:
    paths = cheapest_paths(CHALLENGE_ROUTES, config(arrival="Tatooine"))
    assert summary(paths) == [(0, ((0, "Tatooine"),))]


def test_parallel_routes_give_one_path_each() -> None:
    routes = [Route("A", "B", 2), Route("B", "A", 1)]
    assert summary(cheapest_paths(routes, config(departure="A", arrival="B"))) == [
        (1, ((0, "A"), (1, "B"))),
        (2, ((0, "A"), (2, "B"))),
    ]


def test_unreachable_arrival_is_fast() -> None:
    # Review C1: a complete graph of 13 planets with the arrival elsewhere used to enumerate
    # every simple path (hours); now no planet can reach the arrival, so nothing is explored.
    planets = [f"P{i}" for i in range(13)]
    routes = [Route(a, b, 1) for i, a in enumerate(planets) for b in planets[i + 1 :]] + [Route("X", "Y", 1)]
    start = time.perf_counter()
    assert cheapest_paths(routes, config(autonomy=10, departure="P0", arrival="Y")) == []
    assert time.perf_counter() - start < 2


@pytest.mark.parametrize("seed", range(5))
def test_matches_full_enumeration(seed: int, tmp_path: pathlib.Path) -> None:
    rng = random.Random(seed)
    for _ in range(300):
        planets = [f"P{i}" for i in range(rng.randint(2, 7))] + ["Z"]
        routes = []
        for _ in range(rng.randint(1, 14)):
            a, b = rng.sample(planets, 2)
            routes.append(Route(a, b, rng.randint(1, 6)))
        cfg = config(autonomy=rng.randint(1, 6), departure="P0", arrival=rng.choice(planets))
        routes = filtered(tmp_path, routes, cfg.autonomy)
        assert summary(cheapest_paths(routes, cfg)) == reference(routes, cfg)
