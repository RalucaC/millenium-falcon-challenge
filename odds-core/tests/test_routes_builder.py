import pathlib
import random
import time

import pytest

from odds_core import DEFAULT_MAX_PATHS, Config, Path, PlanetDay, Route, cheapest_paths

from .conftest import CHALLENGE_ROUTES, config, filtered


def summary(paths: list[Path]) -> list[tuple[int, tuple[str, ...], tuple[int, ...]]]:
    return [(p.base_days, tuple(s.planet for s in p.stops), tuple(s.cost for s in p.stops)) for p in paths]


def reference(routes: list[Route], cfg: Config) -> list[tuple[int, tuple[str, ...], tuple[int, ...]]]:
    """Every simple path, sorted by the `PATH_ID` key: what the pruned DFS must return."""
    usable = [(i, r) for i, r in enumerate(routes) if r.origin != r.destination and r.travel_time <= cfg.autonomy]
    found = []

    def visit(planets: list[str], route_ids: list[int], day: int, fuel: int) -> None:
        if planets[-1] == cfg.arrival:
            found.append((day, tuple(planets), tuple(route_ids)))
            return
        for i, r in usable:
            for a, b in ((r.origin, r.destination), (r.destination, r.origin)):
                if a == planets[-1] and b not in planets:
                    d, f = (day + 1, cfg.autonomy) if r.travel_time > fuel else (day, fuel)
                    visit([*planets, b], [*route_ids, i], d + r.travel_time, f - r.travel_time)

    if cfg.departure == cfg.arrival:
        return [(0, (cfg.departure,), (0,))]
    visit([cfg.departure], [], 0, cfg.autonomy)
    found.sort()
    return [(d, p, (0, *(routes[i].travel_time for i in ids))) for d, p, ids in found]


def test_challenge_paths(challenge_config: Config) -> None:
    paths, truncated = cheapest_paths(CHALLENGE_ROUTES, challenge_config)
    assert not truncated
    assert [(p.base_days, [s.planet for s in p.stops]) for p in paths] == [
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
    paths, truncated = cheapest_paths(routes, config(autonomy=10, departure="P0", arrival="P8"))
    assert truncated
    assert len(paths) == DEFAULT_MAX_PATHS
    assert [p.base_days for p in paths] == sorted(p.base_days for p in paths)
    assert (paths[0].base_days, paths[-1].base_days) == (1, 8)
    assert sum(p.base_days == 8 for p in paths) == 1_340


def test_routes_longer_than_autonomy_are_unusable(tmp_path: pathlib.Path) -> None:
    paths, _ = cheapest_paths(filtered(tmp_path, CHALLENGE_ROUTES, 5), config(autonomy=5))
    assert [[s.planet for s in p.stops] for p in paths] == []  # every path starts with a 6-day route


def test_departure_is_arrival() -> None:
    paths, truncated = cheapest_paths(CHALLENGE_ROUTES, config(arrival="Tatooine"))
    assert summary(paths) == [(0, ("Tatooine",), (0,))]
    assert not truncated


def test_parallel_routes_give_one_path_each() -> None:
    routes = [Route("A", "B", 2), Route("B", "A", 1)]
    assert summary(cheapest_paths(routes, config(departure="A", arrival="B"))[0]) == [
        (1, ("A", "B"), (0, 1)),
        (2, ("A", "B"), (0, 2)),
    ]


def test_unreachable_arrival_is_fast() -> None:
    # Review C1: a complete graph of 13 planets with the arrival elsewhere used to enumerate
    # every simple path (hours); now no planet can reach the arrival, so nothing is explored.
    planets = [f"P{i}" for i in range(13)]
    routes = [Route(a, b, 1) for i, a in enumerate(planets) for b in planets[i + 1 :]] + [Route("X", "Y", 1)]
    start = time.perf_counter()
    assert cheapest_paths(routes, config(autonomy=10, departure="P0", arrival="Y")) == ([], False)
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
        assert summary(cheapest_paths(routes, cfg)[0]) == reference(routes, cfg)
