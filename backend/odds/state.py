import logging
import sqlite3
from collections.abc import Generator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
from odds_core import Config, InvalidInput, load_config

from .db import TABLES, connect_read

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class Universe:
    """Startup constants, read once per process by `load_universe()`."""

    config: Config
    min_total_days: int | None  # None when there is no path: every request returns 0
    generation: str


_universe: Universe | None = None


@contextmanager
def server_input_errors(config_path: Path) -> Generator[None, None, None]:
    """Turns `InvalidInput` from the server inputs into `ImproperlyConfigured`: the server must not start."""
    try:
        yield
    except InvalidInput as error:
        raise ImproperlyConfigured(f"Invalid server input ({config_path}): {error}") from None


def get_universe() -> Universe:
    if _universe is None:
        raise RuntimeError("The universe is not loaded: load_universe() runs at server start")
    return _universe


def check_health(db_path: Path | None = None) -> None:
    """Raises `RuntimeError` or `sqlite3.Error` if this process cannot serve requests:
    the universe is not loaded, or the app database cannot be opened and read."""
    get_universe()
    connection = connect_read(Path(db_path or settings.APP_DB_PATH))
    try:
        connection.execute("SELECT 1 FROM META").fetchone()
    finally:
        connection.close()


def load_universe(config_path: Path | None = None, db_path: Path | None = None) -> Universe:
    """Reads the startup constants from the app database, without writing.

    Fails with `ImproperlyConfigured` if the config is invalid, the app database is missing or
    incomplete, or it was built from another autonomy/departure/arrival than the current config.
    """
    global _universe
    config_path = Path(config_path or settings.CONFIG_PATH)
    db_path = Path(db_path or settings.APP_DB_PATH)

    with server_input_errors(config_path):
        config = load_config(config_path)
    if not db_path.is_file():
        raise ImproperlyConfigured(f"App database not found: {db_path}. Run `python manage.py init_odds`.")

    connection = connect_read(db_path)
    try:
        existing = {name for (name,) in connection.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
        missing = [table for table in TABLES if table not in existing]
        if missing:
            raise ImproperlyConfigured(
                f"App database {db_path} is missing tables {', '.join(missing)}. Run `python manage.py init_odds`."
            )
        meta = connection.execute("SELECT AUTONOMY, DEPARTURE, ARRIVAL, GENERATION FROM META").fetchall()
        if len(meta) != 1:
            raise ImproperlyConfigured(f"App database {db_path} has {len(meta)} META rows instead of 1.")
        autonomy, departure, arrival, generation = meta[0]
        built = {"autonomy": autonomy, "departure": departure, "arrival": arrival}
        current = {"autonomy": config.autonomy, "departure": config.departure, "arrival": config.arrival}
        if built != current:
            raise ImproperlyConfigured(
                f"App database {db_path} was built from another config ({built}) than {config_path} ({current}). "
                "Run `python manage.py init_odds` again."
            )
        (min_total_days,) = connection.execute("SELECT MIN(BASE_DAYS) FROM PATHS").fetchone()
    except sqlite3.DatabaseError as error:
        raise ImproperlyConfigured(f"Cannot read app database {db_path}: {error}") from None
    finally:
        connection.close()

    _universe = Universe(config, min_total_days, generation)
    if min_total_days is None:
        logger.warning("No path from %s to %s: every request will return 0", departure, arrival)
    logger.info(
        "Universe loaded: %s -> %s, autonomy %d, min_total_days=%s (generation %s)",
        departure,
        arrival,
        autonomy,
        min_total_days,
        generation,
    )
    return _universe
