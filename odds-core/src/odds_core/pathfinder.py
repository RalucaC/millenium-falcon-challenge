"""Minimal number of bounty hunter encounters.

The ship's location is tracked day by day: one encounter for every day on which it is on a
planet where bounty hunters are that day (arriving, refuelling or waiting; days in
hyperspace never count; day 0 on the departure counts). Moves from (planet, day, fuel):
- wait: one day, fuel unchanged;
- refuel (only if the tank is not full): one day, tank back to `autonomy`;
- jump over a route of `t` days (only if `t <= fuel`): `t` days, `t` fuel.
A move is dropped if it ends after the countdown.

Phase 1 evaluates the stored simple paths (fast, gives an upper bound `k1`); phase 2 searches
the whole graph (detours, loops, paths dropped by the soft cap) for fewer than `k1` encounters.
"""

import heapq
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
    hunters = {(hunter.planet, hunter.day) for hunter in empire.bounty_hunters if hunter.day <= countdown}
    # After the last hunter day no encounter can happen any more.
    last_hunter_day = max((day for _, day in hunters), default=-1)
    # If the departure has hunters on day 0, it counts as an encounter.
    start_encounters = int((config.departure, 0) in hunters)

    # Phase 1: stored paths.
    k1 = None
    for path in paths:
        if path.base_days > countdown:
            break  # cheapest first: every following path is too slow as well
        # The base schedule is a real plan that fits the countdown: its count is an upper bound.
        base_count = sum((planet_day.planet, planet_day.day) in hunters for planet_day in path.days)
        k1 = base_count if k1 is None else min(k1, base_count)
        if k1 == 0:
            return 0
        better = _best_on_path(path, config.autonomy, countdown, hunters, last_hunter_day, start_encounters, k1)
        if better is not None:
            k1 = better
            if k1 == 0:
                return 0

    if k1 is None:
        # Any walk that arrives in time contains a simple path that is at least as fast,
        # and the cheapest path is always stored: the arrival is unreachable.
        return None
    if start_encounters >= k1:
        return k1  # nothing can do better than the start itself

    # Phase 2: whole graph, only for fewer than k1 encounters.
    neighbours = build_neighbours(load_routes())
    k2 = _best_on_graph(config, neighbours, countdown, hunters, last_hunter_day, start_encounters, k1)
    return k1 if k2 is None else k2


def _best_on_path(
    path: Path,
    autonomy: int,
    countdown: int,
    hunters: set[tuple[str, int]],
    last_hunter_day: int,
    start_encounters: int,
    bound: int,
) -> int | None:
    """Fewest encounters along one path with waits and refuels, if fewer than `bound`.

    Forward sweep over days with states (position, fuel) -> encounters; the only jump is to the
    next stop. A state is kept only if it can still reach the arrival in time (`remaining`) and
    has fewer encounters than the best known. States on or after the last hunter day are final.
    """
    stops = path.stops
    last = len(stops) - 1
    if start_encounters >= bound:
        return None
    if last == 0 or last_hunter_day <= 0:
        return start_encounters

    remaining_cache: dict[tuple[int, int], int] = {}

    def remaining(position: int, fuel: int) -> int:
        """Fewest days from this stop with this fuel to the arrival (refuel only when needed)."""
        key = (position, fuel)
        if key not in remaining_cache:
            days = 0
            for next_position in range(position + 1, last + 1):
                travel_time = stops[next_position].cost
                if travel_time > fuel:
                    days += 1
                    fuel = autonomy
                days += travel_time
                fuel -= travel_time
            remaining_cache[key] = days
        return remaining_cache[key]

    best: int | None = None
    buckets: dict[int, dict[tuple[int, int], int]] = defaultdict(dict)
    buckets[0][(0, autonomy)] = start_encounters

    def push(position: int, fuel: int, day: int, encounters: int) -> None:
        if encounters >= bound or day + remaining(position, fuel) > countdown:
            return
        bucket = buckets[day]
        if bucket.get((position, fuel), bound) > encounters:
            bucket[(position, fuel)] = encounters

    for day in range(last_hunter_day):
        bucket = buckets.pop(day, None)
        if not bucket:
            continue
        for (position, fuel), encounters in bucket.items():
            if encounters >= bound:
                continue
            if position == last:
                best = encounters
                bound = encounters  # only look for strictly better from now on
                continue
            planet = stops[position].planet
            stay_hit = (planet, day + 1) in hunters
            push(position, fuel, day + 1, encounters + stay_hit)  # wait
            if fuel < autonomy:
                push(position, autonomy, day + 1, encounters + stay_hit)  # refuel
            travel_time = stops[position + 1].cost
            if travel_time <= fuel:
                arrival_day = day + travel_time
                hit = (stops[position + 1].planet, arrival_day) in hunters
                push(position + 1, fuel - travel_time, arrival_day, encounters + hit)  # jump

    # From the last hunter day on, encounters cannot change and every kept state can finish in time.
    for bucket in buckets.values():
        for encounters in bucket.values():
            if encounters < bound:
                best = encounters
                bound = encounters
    return best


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
    dist = distances_to(arrival, neighbours)
    if dist.get(config.departure, _INFINITY) > countdown:
        return None

    best_before: dict[tuple[str, int, int], int] = {}  # (planet, day, fuel) -> encounters
    best_after: dict[tuple[str, int, int], int] = {}  # (planet, fuel, encounters) -> day
    queue: list[tuple[int, int, str, int]] = []

    def push(planet: str, day: int, fuel: int, encounters: int) -> None:
        if day > countdown or encounters >= bound or day + dist.get(planet, _INFINITY) > countdown:
            return
        if day < last_hunter_day:
            key = (planet, day, fuel)
            if best_before.get(key, bound) <= encounters:
                return
            best_before[key] = encounters
        else:
            key = (planet, fuel, encounters)
            if best_after.get(key, countdown + 1) <= day:
                return
            best_after[key] = day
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

        stay_hit = (planet, day + 1) in hunters
        if day < last_hunter_day:
            push(planet, day + 1, fuel, encounters + stay_hit)  # wait
        if fuel < autonomy:
            push(planet, day + 1, autonomy, encounters + stay_hit)  # refuel
        for next_planet, travel_time in neighbours.get(planet, ()):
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
