"""Generates the performance datasets into data/ and writes the manifest datasets.json.

Run once from the repository root, then commit data/ and datasets.json (the suite always reads the
committed files, so the CLI and the API get exactly the same input on every machine):

    PYTHONPATH=odds-core/src .venv/bin/python fixtures/performance/generate.py

Generation is seeded. The expected odds stored in the manifest are computed with odds_core exactly as the
CLI does, and checked against `reference_k`, an independent day-by-day search over the raw route rows
(skipped for countdowns above REFERENCE_MAX_COUNTDOWN), and against the hand-computed `k` of the corner
cases. Any disagreement stops the generation. About a minute in all, mostly the full-tier graphs.
"""

import json
import random
import sqlite3
import sys
import time
from collections import defaultdict
from pathlib import Path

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
    read_routes,
)
from odds_core.pathfinder import distances_to

HERE = Path(__file__).resolve().parent
DATA = HERE / "data"

# Hand-made fixtures, used as they are.
FIXED = [
    {
        "name": "challenge",
        "tier": "quick",
        "description": "The four challenge examples: 5 routes, 4 planets.",
        "config": "../examples/millennium-falcon.json",
        "empires": [
            {"name": f"example{i}", "file": f"../examples/example{i}/empire.json", "expected": odds, "about": about}
            for i, odds, about in (
                (1, 0, "Hoth days 6-8; countdown shorter than the fastest path"),
                (2, 81, "Hoth days 6-8, no spare day: arrival and refuel on Hoth are both hunted"),
                (3, 90, "Hoth days 6-8, 1 spare day: a detour avoids one"),
                (4, 100, "Hoth days 6-8, 2 spare days: waiting avoids them all"),
            )
        ],
    },
    {
        "name": "triangle_loop",
        "tier": "quick",
        "description": "Best plan loops through off-path planets: needs the full-graph search (phase 2).",
        "config": "../triangle_loop/millennium-falcon.json",
        "empires": [
            {
                "name": "loop",
                "file": "../triangle_loop/empire.json",
                "expected": 100,
                "about": "On the departure, the arrival and the loop planets on chosen days: only the loop avoids them",
            }
        ],
    },
]

# Generated graphs: (name, tier, planets, extra routes beyond the spanning tree, autonomy, description).
# `extra=None` means a complete graph. Building the paths grows fast with size (the CLI pays it on every
# run): on a laptop graph60 takes ~4 s, graph150 ~22 s, and a 300-planet graph did not finish in 10 minutes.
GRAPHS = [
    ("dense12", "quick", 12, None, 6, "Complete graph of 12 planets: millions of simple paths, soft cap reached."),
    ("graph30", "quick", 30, 30, 10, "Sparse random graph, 30 planets, 59 routes."),
    ("graph60", "quick", 60, 60, 10, "Sparse random graph, 60 planets, 119 routes."),
    ("graph100", "full", 100, 100, 10, "Sparse random graph, 100 planets, 199 routes."),
    ("graph150", "full", 150, 150, 10, "Sparse random graph, 150 planets, 299 routes."),
    # Scaling tier: planets doubled from 500 until a run takes 10 s or more. With `extra=planets` as above
    # 500 planets does not finish, so these are sparser (average degree 2.4); a CLI run on graph500 already
    # takes ~27 s.
    ("graph500", "scale", 500, 100, 10, "Very sparse random graph, 500 planets, 599 routes."),
]
# Graphs whose empires hit chosen encounter counts: (name, tier, planets, extra routes, autonomy, spare days,
# target k values or a count of random ones, description). Too big for `cheapest_paths`: k comes from the
# whole-graph search.
# Extra routes for an average degree of 2.2: graph1000 has a 59-day fastest path (up to 23 encounters can be
# forced), graph10000 a 99-day one (up to 35), graph100000 an 89-day one (up to 37), graph500000 a 109-day
# one (up to 41).
K_GRAPHS = [
    (
        "graph1000",
        "scale",
        1000,
        100,
        10,
        10,
        (1, 2, 4, 5, 10),
        "Very sparse random graph, 1000 planets, 1099 routes; hunters placed for exactly 1, 2, 4, 5 and 10 encounters.",
    ),
    (
        "graph10000",
        "scale",
        10000,
        1000,
        10,
        10,
        (1, 2, 4, 5, 10),
        "Very sparse random graph, 10000 planets, 10999 routes; hunters placed for exactly 1, 2, 4, 5 and 10 encounters.",
    ),
    (
        "graph100000",
        "scale",
        100000,
        10000,
        10,
        10,
        10,
        "Very sparse random graph, 100000 planets, 109999 routes; 10 Empire files, each with a random number of "
        "unavoidable encounters.",
    ),
    (
        "graph500000",
        "scale",
        500000,
        50000,
        10,
        10,
        (1, 3, 5, 6, 7, 13, 18, 25, 27, 32),  # the k drawn for graph100000
        "Very sparse random graph, 500000 planets, 549999 routes; 10 Empire files with the k of graph100000.",
    ),
]
MAX_TRAVEL_TIME = 6
REFERENCE_MAX_COUNTDOWN = 5_000

Row = tuple[str, str, int]
Hunters = list[tuple[str, int]]


def chain(planets: int) -> list[Row]:
    return [(f"C{i:02d}", f"C{i + 1:02d}", 1) for i in range(planets - 1)]


def chain_forced_cells(planets: int) -> Hunters:
    """With autonomy 1 and 1-day routes every stop is arrival day + refuel day: these are all the planet-days
    of the only plan that fits a countdown of exactly 2 * (planets - 1) - 1 days."""
    last = planets - 1
    cells = [("C00", 0)] + [(f"C{i:02d}", day) for i in range(1, last) for day in (2 * i - 1, 2 * i)]
    return [*cells, (f"C{last:02d}", 2 * last - 1)]


def grid(rng: random.Random, size: int, walls: int) -> list[Row]:
    """A size x size maze: routes between neighbouring cells (1 to 3 days), minus `walls` random ones."""
    rows = [
        (f"R{r}C{c}", f"R{r + dr}C{c + dc}", rng.randint(1, 3))
        for r in range(size)
        for c in range(size)
        for dr, dc in ((0, 1), (1, 0))
        if r + dr < size and c + dc < size
    ]
    for _ in range(walls):
        rows.pop(rng.randrange(len(rows)))
    return rows


def random_cells(rng: random.Random, planets: list[str], last_day: int, share: float) -> Hunters:
    return [(p, d) for p in planets for d in range(last_day + 1) if rng.random() < share]


ISLANDS = ("X1", "X2", "X3", "Y1", "Y2", "Lonely", "Far")


def corner_cases() -> list[dict[str, object]]:
    """Small graphs, each built around one corner case. Empires: name -> (countdown, hunters, k).

    `k` is the hand-computed number of encounters (None: unreachable) or "ref" when only the reference search
    decides. Planet names that are not in ROUTES (hunters on them) are valid input and simply never met.
    """
    rng = random.Random("corners")  # noqa: S311 (test data)
    k_ladder = chain_forced_cells(12)  # 22 forced cells, countdown 21
    k_tiny = chain_forced_cells(50)  # 98 forced cells, countdown 97
    complex_rows = [
        (f"S{a:02d}", f"S{b:02d}", rng.randint(1, 9)) for a in range(15) for b in range(a + 1, 15) if rng.random() < 0.3
    ]
    complex_planets = sorted({p for row in complex_rows for p in row[:2]})
    maze_rows = grid(rng, 5, 8)
    maze_planets = sorted({p for row in maze_rows for p in row[:2]})
    return [
        {
            "name": "corner_islands",
            "description": "Departure and arrival in one component; other islands, a planet with only a self-loop, "
            "and one only reachable by a route longer than the autonomy. Hunters on the islands never matter.",
            "autonomy": 6,
            "departure": "Dep",
            "arrival": "Arr",
            "rows": [
                ("Dep", "A1", 2), ("A1", "A2", 2), ("A2", "Arr", 2), ("Dep", "B1", 3), ("B1", "Arr", 3),
                ("X1", "X2", 1), ("X2", "X3", 1), ("Y1", "Y2", 4),  # islands
                ("Lonely", "Lonely", 1),  # self-loop only: skipped, so Lonely is isolated
                ("Arr", "Far", 50),  # longer than the autonomy: skipped
            ],
            "empires": {
                "island_hunters": (6, [(p, d) for p in ISLANDS for d in range(7)], 0),
                "main_hunted": (6, [("A1", 2), ("B1", 3)], 1),  # both 6-day paths meet one hunter, no slack
                "main_hunted_slack": (7, [("A1", 2), ("B1", 3)], 0),  # wait one day on Dep first
                "everything_hunted": (8, [(p, d) for p in ("Dep", "A1", "A2", "B1", "Arr") for d in range(9)], 3),
            },
        },
        {
            "name": "corner_split",
            "description": "Departure and arrival on two different islands: never reachable, whatever the countdown.",
            "autonomy": 10,
            "departure": "Dep",
            "arrival": "Arr",
            "rows": [("Dep", "A", 1), ("A", "B", 2), ("B", "Dep", 3), ("C", "Arr", 1), ("Arr", "D", 2)],
            "empires": {
                "no_hunters": (100_000, [], None),
                "hunters": (50, [("A", d) for d in range(50)], None),
            },
        },
        {
            "name": "corner_unusable_arrival",
            "description": "The arrival's only routes are longer than the autonomy or a self-loop: unreachable.",
            "autonomy": 6,
            "departure": "Dep",
            "arrival": "Arr",
            "rows": [("Dep", "Mid", 3), ("Mid", "Arr", 7), ("Arr", "Arr", 1), ("Dep", "Other", 6)],
            "empires": {"no_hunters": (100_000, [], None)},
        },
        {
            "name": "corner_same_planet",
            "description": "Departure is the arrival: done on day 0, so only a hunter there on day 0 counts.",
            "autonomy": 3,
            "departure": "Home",
            "arrival": "Home",
            "rows": [("Home", "Away", 1), ("Away", "Elsewhere", 2)],
            "empires": {
                "no_hunters": (0, [], 0),
                "hunter_day0": (10, [("Home", 0)], 1),
                "hunter_day1": (10, [("Home", 1), ("Away", 1)], 0),
            },
        },
        {
            "name": "corner_long_routes",
            "description": "Travel times in the thousands; one route exactly equal to the autonomy, one a day "
            "longer (skipped); a refuel forced by one missing day of fuel.",
            "autonomy": 5000,
            "departure": "Dep",
            "arrival": "Arr",
            "rows": [
                ("Dep", "M", 5000),  # exactly the autonomy: usable, then an empty tank
                ("M", "Arr", 5000),
                ("Dep", "N", 2500),
                ("N", "Arr", 2501),  # 1 day more than the fuel left on N: forced refuel, fastest 5002 days
                ("Dep", "X", 5001),  # longer than the autonomy: skipped
                ("X", "Arr", 1),
            ],
            "empires": {
                "exact": (5002, [], 0),
                "refuel_hunted": (5002, [("N", 2500), ("N", 2501)], 2),  # arrival and refuel day on N
                "one_day_short": (5001, [], None),
                "long_countdown": (100_000, [("Dep", d) for d in range(30)] + [("N", d) for d in range(2500, 2600)], 1),
            },
        },
        {
            "name": "corner_route_rows",
            "description": "Duplicate rows (same and reversed order), parallel routes with different times, "
            "self-loops and a route longer than the autonomy: every skipped row is left out of the graph.",
            "autonomy": 5,
            "departure": "A",
            "arrival": "C",
            "rows": [
                ("A", "B", 3), ("B", "A", 3), ("A", "B", 3),  # duplicates (reversed and same order): skipped
                ("A", "B", 1),  # parallel route, faster: kept
                ("A", "A", 2), ("C", "C", 1),  # self-loops: skipped
                ("B", "C", 2), ("B", "C", 9),  # the 9-day one is longer than the autonomy: skipped
                ("A", "C", 4),
            ],
            "empires": {
                "fast": (3, [], 0),  # A -(1)- B -(2)- C
                "fast_hunted": (3, [("B", 1)], 1),
                "slow_parallel_route": (5, [("B", 1), ("B", 2), ("C", 3), ("C", 4)], 0),  # A -(3)- B -(2)- C
            },
        },
        {
            "name": "corner_hunter_inputs",
            "description": "Unusual Empire data: duplicate hunters, unknown planets, days after the countdown, "
            "hunters on the departure on day 0 and on the arrival on the arrival day.",
            "autonomy": 2,
            "departure": "Dep",
            "arrival": "Arr",
            "rows": [("Dep", "Mid", 1), ("Mid", "Arr", 1)],
            "empires": {
                "duplicates": (2, [("Mid", 1)] * 3, 1),  # the same hunter three times counts once
                "unknown_planets": (2, [("Coruscant", 1), ("Naboo", 2)], 0),
                "after_countdown": (2, [("Mid", 50), ("Arr", 3)], 0),
                "departure_day0": (5, [("Dep", 0)], 1),  # cannot be avoided
                "arrival_hunted": (2, [("Arr", 2)], 1),
                "arrival_hunted_slack": (3, [("Arr", 2)], 0),  # wait one day, arrive on day 3
            },
        },
        {
            "name": "corner_k_ladder",
            "description": "Chain of 12 planets, autonomy 1: with no slack every day is spent on a planet, "
            "so the hunters fix k exactly (0 to 22): odds 100, 90, 81, 72.9, 59.05, 43.05, 25.42, 9.848.",
            "autonomy": 1,
            "departure": "C00",
            "arrival": "C11",
            "rows": chain(12),
            "empires": {
                **{f"k{k:02d}": (21, k_ladder[:k], k) for k in (0, 1, 2, 3, 5, 8, 13, 22)},
                "k22_slack1": (22, k_ladder, "ref"),  # one spare day
                "k22_slack5": (26, k_ladder, "ref"),
            },
        },
        {
            "name": "corner_k_tiny",
            "description": "Chain of 50 planets, autonomy 1, no slack: up to 98 forced encounters, odds below 0.01%.",
            "autonomy": 1,
            "departure": "C00",
            "arrival": "C49",
            "rows": chain(50),
            "empires": {"k60": (97, k_tiny[:60], 60), "k95": (97, k_tiny[:95], 95), "k98": (97, k_tiny, 98)},
        },
        {
            "name": "corner_complex",
            "description": "15 planets, ~30% of all pairs linked, travel times 1-9 with autonomy 8 (some routes "
            "unusable); hunters on a growing share of all planet-days.",
            "autonomy": 8,
            "departure": "S00",
            "arrival": "S14",
            "rows": complex_rows,
            "slack": True,  # countdowns below are days on top of the fastest path
            "empires": {
                f"share{int(share * 100):02d}_slack{slack}": (
                    slack,
                    random_cells(rng, complex_planets, 60, share),
                    "ref",
                )
                for share, slack in ((0.1, 0), (0.3, 0), (0.5, 2), (0.7, 0), (0.85, 4), (1.0, 3))
            },
        },
        {
            "name": "corner_maze",
            "description": "5x5 grid with 8 walls, autonomy 4: patrols that force waits, detours and loops.",
            "autonomy": 4,
            "departure": "R0C0",
            "arrival": "R4C4",
            "rows": maze_rows,
            "slack": True,  # countdowns below are days on top of the fastest path
            "empires": {
                "patrol_column2_even_days": (
                    6,
                    [(f"R{r}C2", d) for r in range(5) for d in range(0, 61, 2)],
                    "ref",
                ),
                "blockade_column2": (6, [(f"R{r}C2", d) for r in range(5) for d in range(61)], "ref"),
                "random_half": (4, random_cells(rng, maze_planets, 60, 0.5), "ref"),
                "random_most": (8, random_cells(rng, maze_planets, 60, 0.8), "ref"),
            },
        },
    ]  # fmt: skip


CORNER_ABOUT = {
    ("corner_islands", "island_hunters"): "Every day on every planet outside the departure's component",
    ("corner_islands", "main_hunted"): "One on each of the two fastest paths, no spare day",
    ("corner_islands", "main_hunted_slack"): "Same, with 1 spare day to wait them out",
    ("corner_islands", "everything_hunted"): "Every planet of the departure's component, every day",
    ("corner_split", "no_hunters"): "None; countdown 100,000",
    ("corner_split", "hunters"): "Every day on a planet of the departure's island",
    ("corner_unusable_arrival", "no_hunters"): "None; countdown 100,000",
    ("corner_same_planet", "no_hunters"): "None; countdown 0",
    ("corner_same_planet", "hunter_day0"): "On the departure (= arrival) on day 0",
    ("corner_same_planet", "hunter_day1"): "On the departure and a neighbour on day 1 only",
    ("corner_long_routes", "exact"): "None; countdown equal to the fastest path (5,002 days)",
    ("corner_long_routes", "refuel_hunted"): "On the refuel planet, on its arrival and refuel days",
    ("corner_long_routes", "one_day_short"): "None; countdown one day shorter than the fastest path",
    ("corner_long_routes", "long_countdown"): "Departure days 0-29 and the refuel planet days 2,500-2,599",
    ("corner_route_rows", "fast"): "None",
    ("corner_route_rows", "fast_hunted"): "On the fastest path's middle planet",
    ("corner_route_rows", "slow_parallel_route"): "On the fast schedule's planet-days: the slower parallel route wins",
    ("corner_hunter_inputs", "duplicates"): "The same hunter listed 3 times",
    ("corner_hunter_inputs", "unknown_planets"): "On planets that are not in the routes",
    ("corner_hunter_inputs", "after_countdown"): "On days after the countdown",
    ("corner_hunter_inputs", "departure_day0"): "On the departure on day 0",
    ("corner_hunter_inputs", "arrival_hunted"): "On the arrival on the arrival day, no spare day",
    ("corner_hunter_inputs", "arrival_hunted_slack"): "Same, with 1 spare day",
    ("corner_maze", "patrol_column2_even_days"): "Middle column on even days; 6 spare days",
    ("corner_maze", "blockade_column2"): "Middle column every day: it has to be crossed; 6 spare days",
    ("corner_maze", "random_half"): "50% of all planet-days; 4 spare days",
    ("corner_maze", "random_most"): "80% of all planet-days; 8 spare days",
}


def corner_about(dataset: str, empire: str) -> str:
    if (dataset, empire) in CORNER_ABOUT:
        return CORNER_ABOUT[(dataset, empire)]
    if dataset in ("corner_k_ladder", "corner_k_tiny"):
        forced = 22 if dataset == "corner_k_ladder" else 98
        if "_slack" in empire:
            spare = int(empire.split("_slack")[1])
            return f"All {forced} forced planet-days, {spare} spare day{'s' if spare > 1 else ''}"
        k = int(empire[1:])
        return "None" if k == 0 else f"On the first {k} of the {forced} forced planet-days, no spare day"
    share, slack = empire.removeprefix("share").split("_slack")  # corner_complex
    return f"On {int(share)}% of all planet-days (days 0-60); {slack} spare days"


def reference_k(rows: list[Row], autonomy: int, departure: str, arrival: str, empire: Empire) -> int | None:
    """Fewest encounters, by a plain day-by-day search over (planet, fuel): no stored paths, no bounds, no
    pruning, and the raw rows (self-loops, duplicates and too-long routes included: none of them can help)."""
    hunters = {(h.planet, h.day) for h in empire.bounty_hunters}
    neighbours: dict[str, list[tuple[str, int]]] = defaultdict(list)
    for origin, destination, travel_time in rows:
        neighbours[origin].append((destination, travel_time))
        neighbours[destination].append((origin, travel_time))
    days: dict[int, dict[tuple[str, int], int]] = defaultdict(dict)
    days[0][(departure, autonomy)] = int((departure, 0) in hunters)

    def push(day: int, planet: str, fuel: int, count: int) -> None:
        if day <= empire.countdown and days[day].get((planet, fuel), count + 1) > count:
            days[day][(planet, fuel)] = count

    best = None
    for day in range(empire.countdown + 1):
        for (planet, fuel), count in days.pop(day, {}).items():
            if planet == arrival:
                best = count if best is None else min(best, count)
                continue
            stay = count + ((planet, day + 1) in hunters)
            push(day + 1, planet, fuel, stay)  # wait
            push(day + 1, planet, autonomy, stay)  # refuel
            for other, travel_time in neighbours[planet]:
                if travel_time <= fuel:
                    push(day + travel_time, other, fuel - travel_time, count + ((other, day + travel_time) in hunters))
    return best


def library_k(db: Path, config: Config, empire: Empire) -> tuple[int | None, int]:
    """k exactly as the CLI computes it (read_routes, cheapest_paths, get_encounters), and the fastest path."""
    routes = read_routes(db, config.autonomy)
    paths = cheapest_paths(routes, config)
    k = get_encounters(config, paths, lambda: build_neighbours(routes), empire)
    return k, paths[0].base_days if paths else -1


def write_empire(path: Path, countdown: int, hunters: Hunters) -> Empire:
    data = {"countdown": countdown, "bounty_hunters": [{"planet": p, "day": d} for p, d in hunters]}
    path.write_text(json.dumps(data, separators=(",", ":")) + "\n", encoding="utf-8")
    return Empire(countdown, tuple(BountyHunter(p, d) for p, d in hunters))


def check(dataset: str, empire: str, library: int | None, reference: int | str | None, hand: int | str | None) -> None:
    if reference != "skipped" and library != reference:
        raise SystemExit(f"{dataset}/{empire}: odds_core gives k={library}, the reference search k={reference}")
    if hand != "ref" and library != hand:
        raise SystemExit(f"{dataset}/{empire}: odds_core gives k={library}, the hand-computed value is k={hand}")


def generate_corner(case: dict) -> dict[str, object]:
    name = case["name"]
    folder = DATA / name
    folder.mkdir(parents=True, exist_ok=True)
    write_db(folder / "universe.db", case["rows"])
    config_data = {
        "autonomy": case["autonomy"],
        "departure": case["departure"],
        "arrival": case["arrival"],
        "routes_db": "universe.db",
    }
    (folder / "millennium-falcon.json").write_text(json.dumps(config_data, indent=2) + "\n", encoding="utf-8")
    config = Config(case["autonomy"], case["departure"], case["arrival"])
    _, fastest = library_k(folder / "universe.db", config, Empire(0, ()))

    empires = []
    for empire_name, (countdown, hunters, hand) in case["empires"].items():
        if case.get("slack"):
            countdown += fastest  # the countdown given is the slack on top of the fastest path
        empire = write_empire(folder / f"{empire_name}.json", countdown, hunters)
        k, _ = library_k(folder / "universe.db", config, empire)
        ref = reference_k(case["rows"], case["autonomy"], case["departure"], case["arrival"], empire)
        check(name, empire_name, k, ref, hand)
        empires.append(
            {
                "name": empire_name,
                "file": f"data/{name}/{empire_name}.json",
                "expected": compute_odds(k),
                "about": corner_about(name, empire_name),
            }
        )
    odds = ", ".join(f"{e['expected']:g}" for e in empires)
    print(f"  {name}: {len(case['rows'])} rows, odds {odds}", flush=True)
    return {
        "name": name,
        "tier": "quick",
        "description": case["description"],
        "config": f"data/{name}/millennium-falcon.json",
        "empires": empires,
    }


def make_routes(rng: random.Random, names: list[str], extra: int | None) -> list[Route]:
    if extra is None:
        return [Route(a, b, rng.randint(1, MAX_TRAVEL_TIME)) for i, a in enumerate(names) for b in names[i + 1 :]]
    # Spanning tree linking each planet to one of the 5 before it (so the last planet is far from the first),
    # then random extra routes between distinct, not yet linked planets.
    routes = [
        Route(names[i], names[rng.randrange(max(0, i - 5), i)], rng.randint(1, MAX_TRAVEL_TIME))
        for i in range(1, len(names))
    ]
    linked = {frozenset((r.origin, r.destination)) for r in routes}
    while len(routes) < len(names) - 1 + extra:
        a, b = rng.sample(names, 2)
        if frozenset((a, b)) not in linked:
            linked.add(frozenset((a, b)))
            routes.append(Route(a, b, rng.randint(1, MAX_TRAVEL_TIME)))
    return routes


# Extra "Structure" section of a dataset's README, for graphs whose shape needs explaining.
STRUCTURE = {
    "dense12": (
        "Complete graph: every pair of the 12 planets is linked by one route (12 \u00d7 11 / 2 = 66 routes). Travel "
        "times are random, 1-6 days (12 routes of 1 day, 9 of 2, 15 of 3, 17 of 4, 8 of 5, 5 of 6), so with "
        "autonomy 6 every route is usable. The departure and the arrival are linked directly: 3 days, the "
        "fastest path.\n\n"
        "A simple path (no planet visited twice) can go through any k of the 10 other planets, in any order: "
        "10!/(10-k)! paths for each k from 0 to 10, **9,864,101** in all (3,628,800 of them visit every planet). "
        "Only the 10,000 cheapest are stored (soft cap reached); the full-graph search covers the rest."
    ),
}

GENERATED_ABOUT = {
    "no_hunters": "None, 20 spare days",
    "hunters_2000": "2,000 on random planets and days, 20 spare days",
    "max_limits": "10,000 (the maximum) on random planets, days 0-200; countdown 100,000 (the maximum)",
    "unreachable": "100 random; countdown one day shorter than the fastest path",
}


def make_empires(rng: random.Random, names: list[str], fastest: int) -> dict[str, dict[str, object]]:
    def hunters(count: int, last_day: int) -> list[dict[str, object]]:
        return [{"planet": rng.choice(names), "day": rng.randint(0, last_day)} for _ in range(count)]

    slack = fastest + 20
    return {
        "no_hunters": {"countdown": slack, "bounty_hunters": []},
        "hunters_2000": {"countdown": slack, "bounty_hunters": hunters(2000, slack)},
        # The input limits (MAX_COUNTDOWN, MAX_BOUNTY_HUNTERS).
        "max_limits": {"countdown": 100_000, "bounty_hunters": hunters(10_000, 200)},
        # One day short of the fastest path: the backend answers without reading its paths.
        "unreachable": {"countdown": fastest - 1, "bounty_hunters": hunters(100, fastest)},
    }


def write_db(path: Path, rows: list[Row]) -> None:
    path.unlink(missing_ok=True)
    connection = sqlite3.connect(path)
    # Same schema as the challenge's universe.db.
    connection.execute("CREATE TABLE routes (origin TEXT, destination TEXT, travel_time UNSIGNED INTEGER)")
    connection.executemany("INSERT INTO routes VALUES (?, ?, ?)", rows)
    connection.commit()
    connection.close()


def generate(
    name: str, tier: str, planets: int, extra: int | None, autonomy: int, description: str
) -> dict[str, object]:
    rng = random.Random(name)  # noqa: S311 (test data) - seeded by name: adding a dataset does not change the others
    names = [f"Planet-{i:04d}" for i in range(planets)]
    routes = make_routes(rng, names, extra)
    folder = DATA / name
    folder.mkdir(parents=True, exist_ok=True)
    rows = [(r.origin, r.destination, r.travel_time) for r in routes]
    write_db(folder / "universe.db", rows)
    config_data = {"autonomy": autonomy, "departure": names[0], "arrival": names[-1], "routes_db": "universe.db"}
    (folder / "millennium-falcon.json").write_text(json.dumps(config_data, indent=2) + "\n", encoding="utf-8")

    config = Config(autonomy, names[0], names[-1])
    start = time.perf_counter()
    paths = cheapest_paths(routes, config)
    print(f"  {name}: {len(routes)} routes, {len(paths)} paths in {time.perf_counter() - start:.1f} s", flush=True)

    empires = []
    for empire_name, data in make_empires(rng, names, paths[0].base_days).items():
        (folder / f"{empire_name}.json").write_text(json.dumps(data, separators=(",", ":")) + "\n", encoding="utf-8")
        empire = Empire(data["countdown"], tuple(BountyHunter(h["planet"], h["day"]) for h in data["bounty_hunters"]))  # type: ignore[union-attr, index]
        k = get_encounters(config, paths, lambda: build_neighbours(routes), empire)
        if empire.countdown <= REFERENCE_MAX_COUNTDOWN:
            check(name, empire_name, k, reference_k(rows, autonomy, names[0], names[-1], empire), "ref")
        empires.append(
            {
                "name": empire_name,
                "file": f"data/{name}/{empire_name}.json",
                "expected": compute_odds(k),
                "about": GENERATED_ABOUT[empire_name],
            }
        )
    return {
        "name": name,
        "tier": tier,
        "description": description,
        **({"structure": STRUCTURE[name]} if name in STRUCTURE else {}),
        "config": f"data/{name}/millennium-falcon.json",
        "empires": empires,
    }


def generate_k_targets(
    name: str,
    tier: str,
    planets: int,
    extra: int,
    autonomy: int,
    slack: int,
    targets: tuple[int, ...] | int,
    description: str,
) -> dict[str, object]:
    """A random sparse graph with one Empire file per target k, `slack` spare days each. An int `targets`
    draws that many distinct k at random, from 1 to the most encounters the candidate cells can force.

    The candidate hunter cells are the (planet, day) an on-time walk can pass through (shortest travel days
    from the departure and to the arrival, fuel ignored), shuffled. Adding one hunter raises k by at most 1
    (a walk is on a given planet-day at most once), so the shortest prefix of the cells with k >= target
    has k == target: found by binary search.
    """
    rng = random.Random(name)  # noqa: S311 (test data)
    width = max(4, len(str(planets - 1)))
    names = [f"Planet-{i:0{width}d}" for i in range(planets)]
    routes = make_routes(rng, names, extra)
    folder = DATA / name
    folder.mkdir(parents=True, exist_ok=True)
    rows = [(r.origin, r.destination, r.travel_time) for r in routes]
    write_db(folder / "universe.db", rows)
    config_data = {"autonomy": autonomy, "departure": names[0], "arrival": names[-1], "routes_db": "universe.db"}
    (folder / "millennium-falcon.json").write_text(json.dumps(config_data, indent=2) + "\n", encoding="utf-8")
    config = Config(autonomy, names[0], names[-1])
    routes = read_routes(folder / "universe.db", autonomy)

    neighbours = build_neighbours(routes)
    to_arrival, from_departure = distances_to(names[-1], neighbours), distances_to(names[0], neighbours)
    fastest = to_arrival[names[0]]  # fuel ignored: a lower bound, raised until the arrival is reachable
    while get_encounters_on_graph(config, routes, Empire(fastest, ())) is None:
        fastest += 1
    countdown = fastest + slack

    cells = [
        (planet, day)
        for planet in sorted(from_departure.keys() & to_arrival.keys())
        for day in range(from_departure[planet], countdown - to_arrival[planet] + 1)
    ]
    rng.shuffle(cells)

    def k_of(count: int) -> int | None:
        return get_encounters_on_graph(config, routes, Empire(countdown, tuple(BountyHunter(*c) for c in cells[:count])))

    print(f"  {name}: {len(routes)} routes, fastest {fastest} days, {len(cells)} candidate cells", flush=True)
    most = k_of(len(cells)) or 0
    if isinstance(targets, int):
        targets = tuple(sorted(rng.sample(range(1, most + 1), targets)))
    empires = []
    for target in targets:
        low, high = 0, len(cells)  # k_of(low) < target <= k_of(high)
        if most < target:
            raise SystemExit(f"{name}: every candidate cell hunted gives fewer than {target} encounters")
        while high - low > 1:
            middle = (low + high) // 2
            low, high = (middle, high) if (k_of(middle) or 0) < target else (low, middle)
        empire_name = f"k{target:02d}"
        empire = write_empire(folder / f"{empire_name}.json", countdown, cells[:high])
        k = get_encounters_on_graph(config, routes, empire)
        check(name, empire_name, k, reference_k(rows, autonomy, names[0], names[-1], empire), target)
        print(f"    {empire_name}: {high} hunters, k={k}", flush=True)
        empires.append(
            {
                "name": empire_name,
                "file": f"data/{name}/{empire_name}.json",
                "expected": compute_odds(k),
                "about": f"{high:,} on random reachable planet-days, {slack} spare days: exactly {target} unavoidable",
            }
        )
    return {
        "name": name,
        "tier": tier,
        "description": description,
        "config": f"data/{name}/millennium-falcon.json",
        "empires": empires,
    }


def kib(size: int) -> str:
    return f"{size / 1024:,.1f} KiB" if size < 1024 * 1024 else f"{size / 1024 / 1024:,.1f} MiB"


def describe(dataset: dict) -> None:
    """Writes data/<name>/README.md: sizes, planets, routes and the hunters of each Empire file, from the files."""
    config_path = (HERE / dataset["config"]).resolve()
    config = json.loads(config_path.read_text())
    db = (config_path.parent / config["routes_db"]).resolve()
    connection = sqlite3.connect(f"{db.as_uri()}?mode=ro", uri=True)
    rows = connection.execute("SELECT * FROM routes").fetchall()
    connection.close()
    routes = read_routes(db, config["autonomy"])
    planets = {p for row in rows for p in row[:2]}
    connected = {p for r in routes for p in (r.origin, r.destination)}
    skipped = len(rows) - len(routes)
    skipped_text = f" ({skipped} skipped)" if skipped else ""
    times = [r.travel_time for r in routes]

    files = [(HERE / e["file"]).resolve() for e in dataset["empires"]]
    lines = [
        f"# {dataset['name']}",
        "",
        dataset["description"],
        "",
        f"- Data size: {kib(db.stat().st_size + config_path.stat().st_size + sum(f.stat().st_size for f in files))} "
        f"(routes database {kib(db.stat().st_size)}, {len(files)} Empire file{'s' if len(files) > 1 else ''})",
        f"- Planets: {len(planets)}"
        + (
            f", {len(planets) - len(connected)} of them without a usable route" if len(planets) > len(connected) else ""
        ),
        f"- Routes: {len(rows)} rows, {len(routes)} usable{skipped_text}"
        + (f"; travel times {min(times)}-{max(times)} days" if times else ""),
        f"- Autonomy {config['autonomy']}; {config['departure']} → {config['arrival']}",
    ]
    if not dataset["config"].startswith("data/"):
        lines.append(f"- Files: `fixtures/{config_path.parent.relative_to(HERE.parent)}/`")
    if "structure" in dataset:
        lines += ["", "## Structure", "", dataset["structure"]]
    lines += ["", "| Empire file | Countdown | Hunters | Tested | Odds |", "|---|---:|---:|---|---:|"]
    for empire, path in zip(dataset["empires"], files, strict=True):
        data = json.loads(path.read_text())
        lines.append(
            f"| {path.name if path.parent.name == dataset['name'] else path.parent.name + '/' + path.name} "
            f"| {data['countdown']:,} | {len(data['bounty_hunters']):,} | {empire['about']} | {empire['expected']:g} |"
        )
    folder = DATA / dataset["name"]
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "README.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> int:
    only = set(sys.argv[1:])  # optional dataset names: regenerate only these, keep the others
    manifest_path = HERE / "datasets.json"
    previous = (
        {d["name"]: d for d in json.loads(manifest_path.read_text())["datasets"]} if manifest_path.exists() else {}
    )
    datasets = list(FIXED)
    for case in corner_cases():
        if only and case["name"] not in only and case["name"] in previous:
            datasets.append(previous[case["name"]])
        else:
            datasets.append(generate_corner(case))
    for graph in GRAPHS:
        if only and graph[0] not in only and graph[0] in previous:
            datasets.append(previous[graph[0]])
        else:
            datasets.append(generate(*graph))
    for graph in K_GRAPHS:
        if only and graph[0] not in only and graph[0] in previous:
            datasets.append(previous[graph[0]])
        else:
            datasets.append(generate_k_targets(*graph))
    manifest_path.write_text(json.dumps({"datasets": datasets}, indent=2) + "\n", encoding="utf-8")
    for dataset in datasets:
        describe(dataset)
    print(
        f"wrote {manifest_path.relative_to(Path.cwd()) if manifest_path.is_relative_to(Path.cwd()) else manifest_path}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
