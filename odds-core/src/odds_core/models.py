from dataclasses import dataclass
from pathlib import Path as FilePath


@dataclass(frozen=True, slots=True)
class Config:
    """`millennium-falcon.json`, with `routes_db` resolved to an absolute file path."""

    autonomy: int
    departure: str
    arrival: str
    routes_db: FilePath


@dataclass(frozen=True, slots=True)
class Route:
    """One row of `ROUTES`: a direct link between two planets, usable both ways."""

    origin: str
    destination: str
    travel_time: int


@dataclass(frozen=True, slots=True)
class SkippedRoute:
    """A `ROUTES` row that is valid but not used, with the reason (for the caller to log)."""

    row: int
    route: Route
    reason: str


@dataclass(frozen=True, slots=True)
class Stop:
    """One stop of a path. `cost` is the travel time of the leg arriving here (0 for the first stop)."""

    planet: str
    cost: int


@dataclass(frozen=True, slots=True)
class PlanetDay:
    """A day on which the ship is on a planet on the path's base schedule."""

    day: int
    planet: str


@dataclass(frozen=True, slots=True)
class Path:
    """A simple path from departure to arrival (`PATHS` / `PATH_STOPS` / `PATH_DAYS`).

    `base_days` is the fastest time along the path: jumps plus forced refuel days, no waits.
    `days` is that base schedule: day 0 on departure, every arrival day and every refuel day.
    """

    base_days: int
    stops: tuple[Stop, ...]
    days: tuple[PlanetDay, ...]


@dataclass(frozen=True, slots=True)
class BountyHunter:
    planet: str
    day: int


@dataclass(frozen=True, slots=True)
class Empire:
    """`empire.json`: the countdown and where the bounty hunters are on which day."""

    countdown: int
    bounty_hunters: tuple[BountyHunter, ...]
