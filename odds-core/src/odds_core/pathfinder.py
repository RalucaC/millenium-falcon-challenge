"""Minimal number of bounty hunter encounters.

The ship's location is tracked day by day: one encounter for every day on which it is on a
planet where bounty hunters are that day (arriving, refuelling or waiting; days in
hyperspace never count; day 0 on the departure counts). Moves from (planet, day, fuel):
- wait: one day, fuel unchanged;
- refuel (only if the tank is not full): one day, tank back to `autonomy`;
- jump over a route of `t` days (only if `t <= fuel`): `t` days, `t` fuel.
A move is dropped if it ends after the countdown.

Phase 1 counts the encounters of the stored simple paths' base schedules (no waits: fast, gives
an upper bound `k1`); phase 2 searches the whole graph (waits, early refuels, detours, loops, paths
dropped by the soft cap) for fewer than `k1` encounters.
"""

import heapq
import sys
from collections import defaultdict
from collections.abc import Callable, Iterable, Mapping, Sequence

from .models import Config, Empire, Path, Route

Neighbours = Mapping[str, Sequence[tuple[str, int]]]

_INFINITY = float("inf")


def build_neighbours(routes: Iterable[Route]) -> dict[str, list[tuple[str, int]]]:
    """Building graphs structure
    Input:
        routes = [Route('Tatooine', 'Dagobah', 6), Route('Dagobah', 'Endor', 4), Route('Dagobah', 'Hoth', 1),
                  Route('Endor', 'Hoth', 1), Route('Hoth', 'Tatooine', 6)]

    Output:
       Tatooine [('Dagobah', 6), ('Hoth', 6)]
       Dagobah  [('Tatooine', 6), ('Endor', 4), ('Hoth', 1)]
       Endor    [('Dagobah', 4), ('Hoth', 1)]
       Hoth     [('Dagobah', 1), ('Endor', 1), ('Tatooine', 6)]
    """
    neighbours: dict[str, list[tuple[str, int]]] = defaultdict(list)
    for route in routes:
        neighbours[route.origin].append((route.destination, route.travel_time))
        neighbours[route.destination].append((route.origin, route.travel_time))
    return dict(neighbours)


def get_encounters(
    config: Config,
    paths: Iterable[Path],
    load_routes: Callable[[], list[Route]],
    empire: Empire,
) -> int | None:
    """The minimal number of encounters `k` on any way to reach the arrival within the countdown.

    `paths` are the stored simple paths and must come cheapest first (by `base_days`). They may
    be streamed: reading stops at the first path slower than the countdown or with 0 encounters.
    `load_routes` is called only if phase 2 runs. Returns `None` when the arrival cannot be reached in time.
    """
    countdown = empire.countdown
    hunters, last_hunter_day, start_encounters = _hunters(config, empire)

    # Phase 1: stored paths.
    k1 = None
    for path in paths:
        if path.base_days > countdown:
            break  # cheapest first: every following path is too slow as well

        # Sums of all the days on which the ship is on a planet with bounty hunters, along the base schedule.
        encounters = sum((planet_day.planet, planet_day.day) in hunters for planet_day in path.days)

        # Store the best number of encounters found so far, and stop if it is 0 (the best possible).
        k1 = encounters if k1 is None else min(k1, encounters)
        if k1 == 0:
            return 0

    if k1 is None:
        # Any walk that arrives in time contains a simple path that is at least as fast,
        # and the cheapest path is always stored: the arrival is unreachable.
        return None

    # encounters on day 0 cannot be avoided
    if start_encounters >= k1:
        return k1

    # Phase 2: whole graph, only for fewer than k1 encounters.
    neighbours = build_neighbours(load_routes())
    k2 = _best_on_graph(config, neighbours, countdown, hunters, last_hunter_day, start_encounters, k1)
    return k1 if k2 is None else k2


def get_encounters_on_graph(config: Config, routes: Iterable[Route], empire: Empire) -> int | None:
    """Same result as `get_encounters`, from the whole-graph search alone.

    Used by the CLI when the paths are not stored.
    """
    countdown = empire.countdown
    hunters, last_hunter_day, start_encounters = _hunters(config, empire)
    neighbours = build_neighbours(routes)
    # No real bound: every reachable state is kept.
    return _best_on_graph(
        config, neighbours, countdown, hunters, last_hunter_day, start_encounters, sys.maxsize
    )


def _hunters(config: Config, empire: Empire) -> tuple[set[tuple[str, int]], int, int]:
    """`(hunters, last_hunter_day, start_encounters)` for the search."""
    # Filter out planets and days with bounty hunters that are after the countdown, since they cannot be encountered.
    hunters = {(hunter.planet, hunter.day) for hunter in empire.bounty_hunters if hunter.day <= empire.countdown}

    # After the last hunter day no encounter can happen any more.
    last_hunter_day = max((day for _, day in hunters), default=-1)

    # If the departure has hunters on day 0, it counts as an encounter.
    start_encounters = int((config.departure, 0) in hunters)
    return hunters, last_hunter_day, start_encounters


def _best_on_graph(
    config: Config,
    neighbours: Neighbours,
    countdown: int,
    hunters: set[tuple[str, int]],
    last_hunter_day: int,
    start_encounters: int,
    bound: int,
) -> int | None:
    """Dijkstra on the time-expanded graph (planet, day, fuel) ordered by (encounters, day).

    Only states with fewer than `bound` encounters that can still reach the arrival in time
    (`dist`, shortest travel days ignoring fuel: a lower bound) are pushed. After the last
    hunter day the day leaves the state key (earliest day kept per (planet, fuel, encounters))
    and waits are not generated, so the work does not grow with the countdown.
    """
    autonomy, arrival = config.autonomy, config.arrival

    # distances to the arrival ignoring fuel
    dist = distances_to(arrival, neighbours)

    # departure cannot reach the arrival in time even with the shortest travel days
    if dist.get(config.departure, _INFINITY) > countdown:
        return None

    best_before: dict[tuple[str, int, int], int] = {}  # (planet, day, fuel) -> encounters
    best_after: dict[tuple[str, int, int], int] = {}  # (planet, fuel, encounters) -> day
    queue: list[tuple[int, int, str, int]] = [] # min-heap ordered by encounters, day, planet, fuel 

    def push(planet: str, day: int, fuel: int, encounters: int) -> None:
        # do not push if new state is not valid: too many encounters, or cannot reach the arrival in time
        if day > countdown or encounters >= bound or day + dist.get(planet, _INFINITY) > countdown:
            return

        # save all previous best states (in terms of the number of encounters)
        if day < last_hunter_day:
            key = (planet, day, fuel)
            if best_before.get(key, bound) <= encounters:
                return
            best_before[key] = encounters
        else:
        # save all previus best states (in terms of the earliest day)
            key = (planet, fuel, encounters)
            if best_after.get(key, countdown + 1) <= day:
                return
            best_after[key] = day

        # push the new state in the queue
        heapq.heappush(queue, (encounters, day, planet, fuel))

    push(config.departure, 0, autonomy, start_encounters)
    while queue:
        encounters, day, planet, fuel = heapq.heappop(queue)
        if day < last_hunter_day:
            if best_before[(planet, day, fuel)] < encounters:
                continue
        elif best_after[(planet, fuel, encounters)] < day:
            continue
        if planet == arrival:
            return encounters

        # staying on a hunter planet increases the encounters 
        stay_hit = (planet, day + 1) in hunters
        if day < last_hunter_day:
            push(planet, day + 1, fuel, encounters + stay_hit)  # wait
        if fuel < autonomy:
            push(planet, day + 1, autonomy, encounters + stay_hit)  # refuel

        for next_planet, travel_time in neighbours.get(planet, ()): 
            # push in the queue all neighbors that can be reached with the current fuel
            if travel_time <= fuel:
                arrival_day = day + travel_time
                push(next_planet, arrival_day, fuel - travel_time, encounters + ((next_planet, arrival_day) in hunters))
    return None


def distances_to(target: str, neighbours: Neighbours) -> dict[str, int]:
    """
    Dijkstra giving the shortest travel days from every planet to `target`
    Input:
    neighbours = {
       'Tatooine': [('Dagobah', 6), ('Hoth', 6)],
       'Dagobah': [('Tatooine', 6), ('Endor', 4), ('Hoth', 1)],
       'Endor': [('Dagobah', 4), ('Hoth', 1)],
       'Hoth': [('Dagobah', 1), ('Endor', 1), ('Tatooine', 6)]}
    target = 'Endor'

    Output:
       {'Tatooine': 7, 'Dagobah': 2, 'Hoth': 1, 'Endor': 0}"""

    dist = {target: 0}
    queue = [(0, target)]
    while queue:
        days, planet = heapq.heappop(queue)
        if days > dist[planet]:
            continue
        for neighborPlanet, travel_time in neighbours.get(planet, ()):
            newDistance = days + travel_time
            if newDistance < dist.get(neighborPlanet, _INFINITY):
                dist[neighborPlanet] = newDistance
                heapq.heappush(queue, (newDistance, neighborPlanet))
    return dist
