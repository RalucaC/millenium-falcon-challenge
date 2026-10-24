import heapq
from collections import defaultdict
from dataclasses import dataclass

from .models import Config, Path, PlanetDay, Route, Stop
from .pathfinder import build_neighbours, distances_to

DEFAULT_MAX_PATHS = 10_000


def cheapest_paths(routes: list[Route], config: Config) -> tuple[list[Path], bool]:
    """The `DEFAULT_MAX_PATHS` simple paths from departure to arrival with the lowest `base_days`.

    Paths are sorted by `(base_days, planet sequence, route row order)`: the `PATH_ID` order.
    Routes are undirected and parallel routes give separate paths. Returns the paths and
    `truncated`, true when the soft cap cut at least one path or partial path.

    The DFS keeps the best `DEFAULT_MAX_PATHS` complete paths in a max-heap ordered by the same key,
    so ties at the cutoff never depend on the exploration order. A partial path is dropped
    when its planet cannot reach the arrival at all, and, once the heap is full, when its base
    days plus the shortest travel time to the arrival (a lower bound) exceed the worst kept
    path's. Without the first rule a disconnected arrival makes the DFS enumerate every simple
    path of the departure's component.
    """
    autonomy, departure, arrival = config.autonomy, config.departure, config.arrival
    if departure == arrival:
        return [_build_path((departure,), (), routes, autonomy)], False

    neighbours: dict[str, list[tuple[str, int, int]]] = defaultdict(list)
    for index, route in enumerate(routes):
        # Already checked by `read_routes`: no self-loops, no parallel routes, travel_time <= autonomy.
        # if route.origin == route.destination or route.travel_time > autonomy:
        #     continue
        neighbours[route.origin].append((route.destination, route.travel_time, index))
        neighbours[route.destination].append((route.origin, route.travel_time, index))
    dist = distances_to(arrival, build_neighbours(routes))  # shortest travel days from every planet to arrival

    kept: list[_Kept] = []  # max-heap: the root is the worst kept path
    truncated = False

    planets = [departure]
    route_ids: list[int] = []
    on_path = {departure}
    days = [0]  # base days so far, per depth
    fuels = [autonomy]  # fuel left, per depth
    stack = [iter(neighbours[departure])]

    while stack:
        step = next(stack[-1], None)
        if step is None:
            stack.pop()
            on_path.discard(planets.pop())
            days.pop()
            fuels.pop()
            if route_ids:
                route_ids.pop()
            continue

        planet, travel_time, route_id = step
        if planet in on_path or planet not in dist:
            continue
        day, fuel = days[-1], fuels[-1]  # take the last elements for day and fuel
        if travel_time > fuel:  # refuel only when the next leg does not fit
            day += 1
            fuel = autonomy
        day += travel_time
        fuel -= travel_time

        if planet == arrival:
            key = (day, (*planets, planet), (*route_ids, route_id))
            if len(kept) < DEFAULT_MAX_PATHS:
                heapq.heappush(kept, _Kept(key))
            else:
                truncated = True
                if key < kept[0].key:
                    heapq.heapreplace(kept, _Kept(key))
            continue

        # `>` and not `>=`: a path ending on the worst kept day can still win the tie-break.
        if len(kept) == DEFAULT_MAX_PATHS and day + dist[planet] > kept[0].key[0]:
            truncated = True
            continue

        planets.append(planet)
        route_ids.append(route_id)
        on_path.add(planet)
        days.append(day)
        fuels.append(fuel)
        stack.append(iter(neighbours[planet]))

    keys = sorted(item.key for item in kept)
    return [
        _build_path(path_planets, path_routes, routes, autonomy) for _, path_planets, path_routes in keys
    ], truncated


@dataclass(frozen=True, slots=True)
class _Kept:
    """Heap entry with the comparison reversed, so `heapq` (a min-heap) keeps the worst path at the root."""

    key: tuple[int, tuple[str, ...], tuple[int, ...]]

    def __lt__(self, other: "_Kept") -> bool:
        return self.key > other.key


def _build_path(planets: tuple[str, ...], route_ids: tuple[int, ...], routes: list[Route], autonomy: int) -> Path:
    """Simulates the base schedule: full tank at departure, refuel only when the next leg does not fit, no waits."""
    stops = [Stop(planets[0], 0)]
    days = [PlanetDay(0, planets[0])]
    day, fuel = 0, autonomy
    for position, route_id in enumerate(route_ids, start=1):
        travel_time = routes[route_id].travel_time
        if travel_time > fuel:
            day += 1
            fuel = autonomy
            days.append(PlanetDay(day, planets[position - 1]))
        day += travel_time
        fuel -= travel_time
        stops.append(Stop(planets[position], travel_time))
        days.append(PlanetDay(day, planets[position]))
    return Path(base_days=day, stops=tuple(stops), days=tuple(days))
