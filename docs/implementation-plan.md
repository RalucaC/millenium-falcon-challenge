# Implementation Plan: Shared Library, Backend, CLI & Frontend

Source: `docs/architecture.md` (rules in `docs/challenge.md`). Terms: a **route** is one row of `ROUTES` (a direct link between two planets); a **path** is a full trip from `departure` to `arrival`, a sequence of routes (`PATHS` / `PATH_STOPS`); a **leg** is one step of a path: the route between two consecutive stops, flown in one direction. The odds algorithm lives in one pure-Python library, `odds_core`, used by both the Django backend and the `give-me-the-odds` CLI, so the two can never disagree. The CLI is therefore written in Python (`architecture.md` section 3).

## Current state

- `backend/`: bare Django 4.2 skeleton (`mysite`, `DATABASES = {}`, only a "Hello World" route). `djangorestframework` is in `requirements.txt` but not installed in `INSTALLED_APPS`.
- `frontend/`: Angular 22 SSR scaffold with placeholder `crisis-list` / `heroes-list` routes (to be removed).
- `backend/input/` already holds `millennium-falcon.json` (autonomy 6, Tatooine → Endor, `routes_db: "universe.db"`) and `universe.db`. These are the server's inputs and the only copy of the database.
- `backend/.git` is a broken file (a gitlink to `../.git/modules/python-django`, which does not exist, and there is no `.gitmodules`). Delete it so `backend/` is part of the root repository. There is no root `.gitignore` yet; add one (`db.sqlite3`, `__pycache__/`, `.venv/`, `dist/`, `build/`).

## Decisions (defaults, flag if wrong)

| Topic | Decision |
|---|---|
| Config location | `backend/input/millennium-falcon.json` (default `INPUT_DIR = backend/input`); overridable via `MILLENNIUM_FALCON_CONFIG` env var (full path to the JSON) for tests/deploys. `routes_db` is resolved relative to the JSON file, so `universe.db` is read from the same `input/` folder. |
| DB | Architecture says "create an SQLite database and populate it". Startup copies `ROUTES` from the source `input/universe.db` (read-only, never modified) into the app's own SQLite file (`APP_DB_PATH = backend/db.sqlite3`, kept outside `input/`). All access uses stdlib `sqlite3`; there are no ORM models, so Django's `DATABASES` stays `{}` (no migrations). |
| Response shape | `{"odds": <number 0-100>}`. Architecture's `odds: x` is read as a percentage (`100 * 0.9^k`), matching the challenge. |
| Path model | The `max_paths` cheapest simple paths (no planet visited twice) from `departure` to `arrival` (soft cap, default 10,000, see B2) are enumerated **once at init** and stored in the app DB with their base duration (jumps + forced refuel days). Each request runs two phases (B4): phase 1 evaluates the stored paths with waits and refuels (fast, gives an upper bound); phase 2, only if phase 1 did not reach 100%, runs the full graph search for detours, loops and the simple paths dropped by the cap, bounded by phase 1's result. The answer is exact. |
| CORS | Not needed: the browser only talks to one origin. In dev the Angular dev proxy forwards `/odds` to Django; in production the Angular SSR server (`server.ts`) forwards `/odds` (see F1). No `django-cors-headers`. |

---

## Shared library: `odds_core`

### L1. Location and packaging
- Folder `odds-core/` at the repository root (next to `backend/` and `frontend/`), a normal Python package with `pyproject.toml`, no dependencies beyond the standard library (`sqlite3`, `json`, `heapq` for phase 2's priority queue and the soft-cap heap, `argparse`).
- Python version: same as the backend (one `requires-python` for both).
- Installed into the backend with `pip install -e ../odds-core` (listed in `backend/requirements.txt` as `-e ../odds-core`), and installed on its own for the CLI.
- Console script entry point in `pyproject.toml`: `give-me-the-odds = odds_core.cli:main`.

```
odds-core/
  pyproject.toml
  src/odds_core/
    __init__.py        # public API re-exports
    models.py          # dataclasses: Config, Route (origin, destination, travel_time), Path (base_days, stops, days: the base-schedule `(day, planet)` list), Empire, BountyHunter
    config.py          # load/validate millennium-falcon.json, resolve routes_db relative to the JSON file
    empire.py          # load/validate empire.json (or a dict from the API)
    universe.py        # read ROUTES from a SQLite file (read-only), validate rows, skip TRAVEL_TIME > autonomy
    routes_builder.py  # enumerate simple paths departure -> arrival, compute BASE_DAYS
    pathfinder.py      # phase 1 (per-path DP) and phase 2 (bounded full search for detours), B4
    odds.py            # compute_odds(k) -> int | float: odds formula and rounding rule (L3a)
    cli.py             # argparse wrapper; run(config_path, empire_path, max_paths) chains load_config -> read_routes -> cheapest_paths -> load_empire -> get_encounters -> compute_odds, in memory
  tests/
    (fixtures are shared: see `fixtures/` at the repository root)
```

### L2. What is in the library and what is not
- **In the library (pure, no Django, no app DB):** config and empire parsing/validation with the error messages, reading routes from a SQLite file, the autonomy skip rule, path enumeration and `BASE_DAYS`, the pathfinder (`get_encounters`), and the odds formula (`compute_odds`). Everything works on in-memory data types from `models.py`.
- **Not in the library:** the app database (`PATHS`, `PATH_STOPS`, `PATH_DAYS`, app `ROUTES`), Django settings, the HTTP layer. The backend persists what the library computes and reads it back into the same data types; the CLI keeps everything in memory.

### L3. Public API

| Function | Used by | Purpose |
|---|---|---|
| `load_config(path) -> Config` | backend, CLI | parse and validate `millennium-falcon.json`; `routes_db` resolved relative to the JSON file |
| `load_empire(path)` / `parse_empire(dict) -> Empire` | CLI / backend | validate `countdown` and `bounty_hunters` with the input limits below; raises `InvalidInput` carrying a dict `{field path: message}` with **all** problems found (e.g. `{"bounty_hunters[1].day": "must be an integer"}`); the API returns that dict as is, the CLI prints each entry on stderr |
| `read_routes(db_path, autonomy) -> (routes, skipped)` | backend `populate()`, CLI | read-only read of `ROUTES`; invalid rows raise; self-loop rows, duplicate rows (same planets in either order and same `TRAVEL_TIME` as an earlier row) and rows with `TRAVEL_TIME > autonomy` are returned in `skipped` with the reason, for the caller to log |
| `cheapest_paths(routes, config, max_paths) -> (list[Path], truncated)` | backend `populate()`, CLI | the `max_paths` simple paths with the lowest `BASE_DAYS` (soft cap, see B2), sorted in `PATH_ID` order, each with its stops and its base-schedule days (B3 `PATH_DAYS`); `truncated` is true when the cap cut at least one path (for `META.TRUNCATED` and the warning) |
| `get_encounters(config, paths, load_neighbours, empire) -> int \| None` | backend view, CLI | the B4 algorithm: returns the minimal encounter count `k`, or `None` when the arrival cannot be reached within the countdown |
| `compute_odds(k: int \| None) -> int \| float` | backend, CLI | the odds formula `100 * 0.9**k` with the one rounding rule (below): turns the minimal encounter count `k` from `get_encounters` (`None` = unreachable) into the reported number |

### L3a. Odds formula and rounding rule (`compute_odds`)
Applied once, in the library, to the exact value `100 * 0.9**k`:
- **Unreachable** (no path fits the countdown): exactly `0`. This is the only way to get `0`.
- **Whole values** are returned as an `int`: `100`, `90`, `81`. Floating point noise is removed first (`100 * 0.9**2` is `81.00000000000001`), by rounding to 4 significant digits before the whole-number check.
- **Everything else**: 4 significant digits, as a `float`: `72.9` (k = 3), `65.61` (k = 4), `0.004498` (k = 95, which `round(x, 2)` would wrongly show as `0`).
- **Never 0 when reachable:** for very large `k` (about 7,000 or more, possible with `countdown` up to 100,000) `0.9**k` underflows to `0.0` in floating point; then return the smallest positive float (`5e-324`) instead, so the result still reads as "reachable, almost certainly captured".

Tests: k = 0, 1, 2, 3, 4, 95, 7500, and unreachable → `100, 90, 81, 72.9, 65.61, 0.004498, 5e-324, 0`.

### L4. Tests
All algorithm tests live in `odds-core/tests` and run without Django (`pytest` in `odds-core/`):
- `routes_builder`: on the challenge graph exactly four paths with `BASE_DAYS` 8, 9, 11, 12 in that order; a row with `TRAVEL_TIME > autonomy` is skipped and paths that needed it disappear; no path to the arrival gives an empty result; `departure == arrival` gives one single-stop path with `BASE_DAYS = 0`, and odds 100 (no hunters on day 0) or 90 (hunters on day 0); a self-loop row is skipped with a warning and never appears in a path or in `neighbours`; a duplicate row (same planets and travel time, in the same or the reversed order) is skipped with a warning, the first row is kept, and it gives one path and one `neighbours` entry per direction, not two; parallel routes with different travel times are both kept; parallel routes give one path per route.
- `pathfinder`: the four challenge examples → `0, 81, 90, 100`; the challenge probability table (1 hunter planet = 90, refuel + hunter = 81, 3 planets = 72.9); departure hunter on day 0; waiting on a hunter planet counts once per day; `countdown < min_total_days` leaves no path after the `BASE_DAYS <= countdown` filter, so `get_encounters` returns `None` (odds 0).
- Last hunter day: `countdown = 100000` with hunters only on days below 10 returns quickly (time comparable to `countdown = 10`) and gives the same odds as the unclamped search on a small case.
- Phase 1: `rem` and the countdown check never drop a state that can still finish in time; `k1 = 0` returns 100 without running phase 2; no feasible path returns 0 without running phase 2.
- Base-schedule days: on the challenge graph the four paths give exactly the 18 `PATH_DAYS` rows of B3 (refuel days included). With Hoth hunters on days 6, 7, 8 the base-schedule counts are path 1 = 2, path 2 = 1, path 3 = 0, path 4 = 2; the starting `k1` is 2 for example 2, 1 for example 3 and 1 for example 4, and phase 1 then gives 2, 1 and 0 (example 4 needs a wait, so the count alone is not the answer); a path whose count is 0 returns 100 without running its DP; the count is never lower than the path's exact DP result.
- Phase 2: a hunted planet with a hunter-free neighbour and enough slack gives fewer encounters than phase 1; the triangle case `fixtures/triangle_loop/` returns 100 (phase 1 alone gives 90); the parallel-route case (out on a 2-day route, back on a parallel 1-day route) returns 100; the `k1` bound and `dist` never change the result (compare with phase 2 run unbounded). Route direction: a copy of the triangle case with the same routes but the loop rows stored with `ORIGIN` / `DESTINATION` swapped (`X→Z`, `Z→Y`, `Y→X`) must still return 100, with the same best plan P0 → X(1) → Y(2) → Z(3) → X(4) → P3(5), now flying every loop leg against its stored row (a one-way `neighbours` would only allow X → Z → Y, which meets hunters on Z day 2 and Y day 3, and would return 90); `dist` on the challenge graph is Endor 0, Hoth 1, Dagobah 2, Tatooine 7.
- Soft cap: with `max_paths = 1` on the challenge graph only path 1 (8 days) is kept, `min_total_days` is still 8, and the four examples still give 0, 81, 90, 100 (phase 2 covers the dropped paths); the DFS pruning keeps exactly the same paths as full enumeration followed by a sort, including when several paths tie on `BASE_DAYS` at the cutoff (e.g. `max_paths = 2` with paths of 8, 9 and 9 days: the 9-day path with the smaller planet sequence is kept, whatever order the DFS explores neighbours in; run the DFS with neighbour lists in forward and reversed order and compare).
- Generated larger databases and the reference full-search comparison (fixtures in `fixtures/generated/`).

## CLI: `give-me-the-odds`

### C1. Behaviour
```bash
$ give-me-the-odds fixtures/examples/millennium-falcon.json fixtures/examples/example2/empire.json
81
```
- Arguments: exactly two positional paths, `millennium-falcon.json` then `empire.json` (`argparse`, with `--help`). The two files may live in different folders; `routes_db` is resolved relative to the `millennium-falcon.json` file, never relative to `empire.json` or the current directory.
- Steps: `load_config` → `read_routes` from the resolved `routes_db` (read-only) → `cheapest_paths` → `load_empire` → `get_encounters` → print `compute_odds(k)` on stdout with Python's `str()` (e.g. `81`, `72.9`, `0.004498`), nothing else.
- No app database: the CLI never writes any file and keeps the paths in memory.
- Skipped routes (self-loops, duplicates and over-long routes) are reported on stderr as warnings, so stdout stays a single number.
- Exit codes: `0` success (including odds 0); `2` bad usage (argparse); `1` invalid or missing input files, with one stderr line per problem (`path: message`).

### C2. Executable
- Default: `pip install ./odds-core` puts `give-me-the-odds` on the `PATH` (console script).
- Optional single-file binary for users without Python: build with PyInstaller from a two-line entry script `odds-core/give_me_the_odds.py` (`from odds_core.cli import main; raise SystemExit(main())`), i.e. `pyinstaller --onefile -n give-me-the-odds give_me_the_odds.py`. Building from `src/odds_core/cli.py` directly would break its relative imports.

### C3. Tests
- `cli.main(["fixtures/examples/millennium-falcon.json", "fixtures/examples/exampleN/empire.json"])` for N = 1..4 prints `0`, `81`, `90`, `100`; also run once from another working directory to check the `routes_db` resolution.
- Missing file, invalid JSON, wrong argument count: right exit code and stderr message, nothing on stdout.
- Subprocess test of the installed `give-me-the-odds` command on one example.

## Backend (Django + DRF)

### B1. Project setup
1. Add `rest_framework` to `INSTALLED_APPS`; keep `DATABASES = {}`, add `APP_DB_PATH`; `ALLOWED_HOSTS`, JSON-only renderer/parsers. Because there is no Django database, nothing may touch auth or sessions: `REST_FRAMEWORK = {"DEFAULT_AUTHENTICATION_CLASSES": [], "DEFAULT_PERMISSION_CLASSES": [], "UNAUTHENTICATED_USER": None}`, and drop `django.contrib.auth` / `django.contrib.contenttypes` from `INSTALLED_APPS` if nothing else needs them (check when implementing).
2. Add `-e ../odds-core` to `requirements.txt`. Create app `odds` (`python manage.py startapp odds`) with modules (all algorithm code comes from `odds_core`):
   - `loader.py`: `populate()`, calls `odds_core.load_config`, `read_routes`, `cheapest_paths` and writes `ROUTES`, `PATHS`, `PATH_STOPS`, `PATH_DAYS`
   - `repository.py`: reads `PATHS` / `PATH_STOPS` / `PATH_DAYS` / `ROUTES` from the app DB back into `odds_core` data types
   - no DRF serializer for the payload: the view passes `request.data` to `odds_core.parse_empire` and turns `InvalidInput` into the 400 body below (same rules and messages as the CLI)
   - `views.py`, `urls.py`
   - `tests/`
3. Add `INPUT_DIR` / `CONFIG_PATH` settings pointing at `backend/input/millennium-falcon.json`. Keep `input/` as the real server inputs and the challenge examples are shared fixtures in `fixtures/examples/` (never mixed into `input/`). Add `db.sqlite3` to `.gitignore`.

### B2. Startup initialisation
- **Where the app DB is built.** In the Docker image: the Dockerfile runs `python manage.py init_odds` at build time, so `db.sqlite3` is baked into the image next to `input/`, and the image sets `ODDS_SKIP_INIT=1`. Every pod and every worker then only reads the same prebuilt file; no volume, no init container, no concurrent writers. Changing `input/` means rebuilding the image. (Target production layout with an init container and a shared volume: see `docs/prod_architecture.md`.)
- **When `ready()` does anything.** Only for server entry points: `runserver` (in the autoreloader's child process, i.e. `RUN_MAIN == 'true'`, or with `--noreload`) and the WSGI/ASGI application (`mysite/wsgi.py` / `asgi.py` set a flag such as `ODDS_SERVER=1` before Django starts, or call `odds.startup()` explicitly after `get_wsgi_application()`). Other `manage.py` commands (`init_odds`, `check`, `shell`, `test`) and pytest never trigger it; tests call `populate()` / `load_universe()` themselves with their own config.
- `populate()` (writes the app DB, one transaction):
  1. Parse `input/millennium-falcon.json` with `odds_core.load_config`; validate `autonomy` > 0 int, `departure`/`arrival` non-empty strings, `routes_db` resolves (relative to the JSON's folder, i.e. `input/universe.db`) to an existing file. Open it read-only (`file:...?mode=ro`).
  2. `DROP TABLE IF EXISTS` and recreate all app tables (`META`, `ROUTES`, `PATHS`, `PATH_STOPS`, `PATH_DAYS`), so a schema change always takes effect; then copy `ROUTES` into the app DB. Reject invalid source rows (NULL or empty planet; NULL, non-integer or `<= 0` `TRAVEL_TIME`, since SQLite does not enforce the declared `UNSIGNED INTEGER` type) with an error naming the row. **Skip** self-loop rows (`ORIGIN == DESTINATION`): a jump to the same planet is not a real route, so it is ignored and logged as a warning (origin, travel time). **Skip** duplicate rows: a row with the same planets (in either order, since routes are undirected: `X→Y` and `Y→X`) and the same `TRAVEL_TIME` as an earlier row is the same route; the first row in source order is kept, each later copy is ignored and logged as a warning (origin, destination, travel time). Parallel routes with **different** travel times are not duplicates and are all kept. **Skip** every source row with `TRAVEL_TIME > autonomy`: a single jump cannot be longer than a full tank, so the route can never be flown. Skipped rows are not copied and not used for path building; log a warning per skipped row (origin, destination, travel time) and the total.
  3. Build the undirected graph (keeping parallel routes separate) and enumerate the cheapest **simple paths** from `departure` to `arrival` (DFS with pruning, no planet twice; see the soft cap below). Because over-long routes were skipped in step 2, every leg in the graph fits in one tank; a planet reachable only through skipped rows simply has no path. For each path compute `BASE_DAYS` = sum of leg times + one day per forced refuel (see B4); the same simulation records every day the ship is on a planet on that base schedule (arrival days and refuel days), stored in `PATH_DAYS`. **Soft cap:** only the `max_paths` cheapest paths are kept (setting `ODDS_MAX_PATHS`, default 10,000; the CLI has the same default and a `--max-paths` option). The DFS keeps a max-heap of the best `max_paths` paths found so far, so memory is bounded by the cap. The heap orders complete paths by the full key `(BASE_DAYS, planet sequence, route row ids)`, the same order as `PATH_ID`; once the heap is full, a new complete path replaces the worst kept one only if its key is smaller, so ties at the cutoff are decided by the key and never by DFS order. Once the heap is full, the DFS also prunes any partial path (not yet at `arrival`) whose base days are `>=` the worst kept path's `BASE_DAYS`: any extension adds at least one day, so it would end strictly slower (pruning compares days only, never the full key). Huge graphs are therefore not fully explored. If the cap was hit, `populate()` logs a warning with the cap. The kept paths are written to `PATHS` / `PATH_STOPS` / `PATH_DAYS` in batches (`executemany`), with an index on `PATHS(BASE_DAYS, PATH_ID)` for the ordered read. `PATH_ID`s are assigned in order of `BASE_DAYS`, ties broken by the planet sequence (then by the route row order for parallel routes), so the ids are the same on every build and tests can rely on them (cleared and rewritten in the same transaction).

Why the cap is safe: the cheapest path is always kept, so `min_total_days` is still exact and the early exit (`countdown < min_total_days` → 0) still decides feasibility on its own. Dropping paths only makes phase 1's bound `k1` weaker; phase 2 then searches a bit more but still returns the exact answer. Parallel routes give separate paths (one per choice of parallel route), because they can differ in base days and in how they meet hunters.
  4. Write one `META` row: `AUTONOMY`, `DEPARTURE`, `ARRIVAL`, `SOURCE_SHA256` (hash of `universe.db`), `MAX_PATHS`, `TRUNCATED` (whether the soft cap was hit), `GENERATION` (a new UUID) and `BUILT_AT`.
- `load_universe()` (no writes): parse the config, read `META` and **fail with a clear error if `AUTONOMY`, `DEPARTURE` or `ARRIVAL` differ from the config** (the app DB was built from another config), then read `min_total_days = MIN_BASE_DAYS` (`SELECT MIN(BASE_DAYS) FROM PATHS`; `None` if there is no path). Store `autonomy`, `departure`, `arrival`, `min_total_days` in a singleton (`odds.state.Universe`). If there is no path, log a warning; every request returns `0`.
- `ready()` (server entry points only) runs `populate()` then `load_universe()`, or only `load_universe()` when `ODDS_SKIP_INIT=1` (the default in the image); `manage.py init_odds` runs only `populate()`, exactly once.
- **Local dev with several workers** (e.g. `gunicorn -w 4` without `ODDS_SKIP_INIT`): every connection sets `PRAGMA busy_timeout = 30000`, so concurrent `populate()` calls wait for each other instead of failing with "database is locked"; the last one wins and all produce the same content. The journal mode is the default `DELETE` (no WAL), so read-only `mode=ro` connections work without write access to `-shm` files. If the tables are missing when `load_universe()` runs, fail with a clear error.
- Fail fast with a clear error if config/DB is invalid (server should not start half-configured).

### B3. Databases: structure and access

Two SQLite files, both accessed through stdlib `sqlite3` (no ORM).

**1. Source database: `backend/input/universe.db`** (provided input, never modified)

| Table | Column | Type | Constraint |
|---|---|---|---|
| `ROUTES` | `ORIGIN` | TEXT | not null, not empty |
| | `DESTINATION` | TEXT | not null, not empty |
| | `TRAVEL_TIME` | INTEGER | strictly positive |

**2. App database: `backend/db.sqlite3`** (created and owned by the app; not committed)

| Table | Column | Type | Constraint |
|---|---|---|---|
| `ROUTES` | `ORIGIN`, `DESTINATION` | TEXT | `NOT NULL CHECK(<> '')` |
| | `TRAVEL_TIME` | INTEGER | `NOT NULL CHECK(> 0)` |
| `PATHS` | `PATH_ID` | INTEGER | `PRIMARY KEY`; ids follow ascending `BASE_DAYS` |
| | `BASE_DAYS` | INTEGER | `NOT NULL`, >= 0 (0 only when `departure == arrival`): jumps + forced refuel days, no waiting |
| `PATH_STOPS` | `PATH_ID` | INTEGER | part of `PRIMARY KEY (PATH_ID, POSITION)`, FK to `PATHS` |
| | `POSITION` | INTEGER | position of the stop in the path: 0 = `departure`, last = `arrival` |
| | `PLANET` | TEXT | `NOT NULL` |
| | `COST` | INTEGER | travel cost in days (not encounters) of the jump that arrives at this stop, from the stop at `POSITION - 1` (0 for `POSITION` 0) |
| `PATH_DAYS` | `PATH_ID` | INTEGER | part of `PRIMARY KEY (PATH_ID, DAY)`, FK to `PATHS` |
| | `DAY` | INTEGER | a day on which the ship is on a planet on the path's base schedule (full tank at `departure`, refuel only when the next leg does not fit, no waits): day 0 on `departure`, every arrival day and every refuel day; days in hyperspace have no row |
| | `PLANET` | TEXT | `NOT NULL`; where the ship is on that day |
| `META` (one row) | `AUTONOMY`, `DEPARTURE`, `ARRIVAL` | INTEGER, TEXT, TEXT | the config the DB was built from; checked by `load_universe()` |
| | `SOURCE_SHA256` | TEXT | hash of `input/universe.db` at build time |
| | `MAX_PATHS`, `TRUNCATED` | INTEGER, INTEGER (0/1) | soft cap used and whether it was hit |
| | `GENERATION`, `BUILT_AT` | TEXT | UUID of this build and its timestamp, for logs and diagnostics |

`ROUTES` keeps the source rows as is (one row per route; the order of `ORIGIN` / `DESTINATION` has no meaning, every route can be flown both ways; parallel routes with different travel times allowed, hence no primary key), except self-loops, duplicate rows (same planets in either order and same travel time) and rows with `TRAVEL_TIME > autonomy`, which are skipped at copy time with a warning. The limit depends on the config, so it is enforced by `populate()` and not by a `CHECK` constraint. Requests read it only to find the neighbours used for detours (B4).

**Access timeline**

| When | Who | `input/universe.db` | `ROUTES` (app) | `PATHS` / `PATH_STOPS` / `PATH_DAYS` (app) |
|---|---|---|---|---|
| Image build (`RUN python manage.py init_odds`), or a local dev server without `ODDS_SKIP_INIT` | `populate()` | **read** (`mode=ro`, all rows, then closed) | **write**: drop and recreate the table, insert | **write**: drop and recreate the tables, insert the kept paths |
| Server start (every pod / worker) | `load_universe()` | not accessed | not accessed | **read**: `META` (config check) and `SELECT MIN(BASE_DAYS) FROM PATHS`; also reads the config JSON |
| `POST /odds` with `countdown >= min_total_days` | view | not accessed | **read**: all rows, to build `neighbours` for phase 2, only when phase 1 gives `k1 > 0` (via `load_neighbours`; not read when phase 1 returns 100 or 0) | **read**: `PATHS` where `BASE_DAYS <= countdown`, with their `PATH_STOPS` and `PATH_DAYS` (same read transaction) |
| `POST /odds` with `countdown < min_total_days`, or invalid payload | view | not accessed | not accessed | not accessed |
| Tests | fixtures | read-only (`fixtures/`) | written into a temp file | same |

Rules:
- All writes happen only in `populate()`, in one transaction for all five tables, so a reader never sees a mix of old and new data. A failed populate rolls back and keeps the previous data.
- Request handlers open the app DB read-only (`file:...?mode=ro`), one short-lived connection per request, and never write.
- The source database is read in exactly one place (`populate()`) and never opened for writing.
- `PATHS` depends on `ROUTES`, `departure`, `arrival` and `autonomy`; if the config changes, `populate()` must be re-run.

**Contents for the provided database** (`input/millennium-falcon.json`: autonomy 6, Tatooine → Endor)

`input/universe.db`, table `routes` (declared in lowercase; SQLite table names are case-insensitive, so `ROUTES` queries work). Five rows, copied as is into the app `ROUTES`:

| ORIGIN | DESTINATION | TRAVEL_TIME |
|---|---|---|
| Tatooine | Dagobah | 6 |
| Dagobah | Endor | 4 |
| Dagobah | Hoth | 1 |
| Hoth | Endor | 1 |
| Tatooine | Hoth | 6 |

The graph has 4 planets and 5 routes, and exactly four simple paths from Tatooine to Endor. `PATHS` (4 rows, ordered by `BASE_DAYS`):

| PATH_ID | Path | Jump days | Forced refuels | BASE_DAYS |
|---|---|---|---|---|
| 1 | Tatooine → Hoth → Endor | 6 + 1 = 7 | 1 (at Hoth: 0 fuel left) | 8 |
| 2 | Tatooine → Dagobah → Hoth → Endor | 6 + 1 + 1 = 8 | 1 (at Dagobah) | 9 |
| 3 | Tatooine → Dagobah → Endor | 6 + 4 = 10 | 1 (at Dagobah) | 11 |
| 4 | Tatooine → Hoth → Dagobah → Endor | 6 + 1 + 4 = 11 | 1 (at Hoth) | 12 |

`PATH_STOPS` (14 rows):

| PATH_ID | POSITION | PLANET | COST |
|---|---|---|---|
| 1 | 0 | Tatooine | 0 |
| 1 | 1 | Hoth | 6 |
| 1 | 2 | Endor | 1 |
| 2 | 0 | Tatooine | 0 |
| 2 | 1 | Dagobah | 6 |
| 2 | 2 | Hoth | 1 |
| 2 | 3 | Endor | 1 |
| 3 | 0 | Tatooine | 0 |
| 3 | 1 | Dagobah | 6 |
| 3 | 2 | Endor | 4 |
| 4 | 0 | Tatooine | 0 |
| 4 | 1 | Hoth | 6 |
| 4 | 2 | Dagobah | 1 |
| 4 | 3 | Endor | 4 |

`PATH_DAYS` (18 rows): every day the ship is on a planet on the base schedule (arrival days and refuel days; days in hyperspace have no row):

| PATH_ID | DAY | PLANET | Why |
|---|---|---|---|
| 1 | 0 | Tatooine | departure |
| 1 | 6 | Hoth | arrival |
| 1 | 7 | Hoth | refuel |
| 1 | 8 | Endor | arrival |
| 2 | 0 | Tatooine | departure |
| 2 | 6 | Dagobah | arrival |
| 2 | 7 | Dagobah | refuel |
| 2 | 8 | Hoth | arrival |
| 2 | 9 | Endor | arrival |
| 3 | 0 | Tatooine | departure |
| 3 | 6 | Dagobah | arrival |
| 3 | 7 | Dagobah | refuel |
| 3 | 11 | Endor | arrival |
| 4 | 0 | Tatooine | departure |
| 4 | 6 | Hoth | arrival |
| 4 | 7 | Hoth | refuel |
| 4 | 8 | Dagobah | arrival |
| 4 | 12 | Endor | arrival |

The `Why` column is only for reading this table; it is not stored.

**How to read `POSITION` and `COST`.**
- `POSITION` is the order of the stops inside one path, counted from 0. A path is the rows of one `PATH_ID` read in `POSITION` order. Together `(PATH_ID, POSITION)` identify a stop, so the same planet can appear in several paths, each at its own position.
- `COST` belongs to the stop it arrives at: the row at `POSITION = n` stores the travel time of the leg `POSITION n-1 → POSITION n`. The first stop has no incoming leg, so its `COST` is 0. The leg times are what the pathfinder uses as the jump length `t`; the path's jump days are the sum of `COST`.
- Example, path 2 (Tatooine → Dagobah → Hoth → Endor): `POSITION 0` Tatooine (0); `POSITION 1` Dagobah (`COST` 6 = Tatooine → Dagobah); `POSITION 2` Hoth (`COST` 1 = Dagobah → Hoth); `POSITION 3` Endor (`COST` 1 = Hoth → Endor). Jump days = 0 + 6 + 1 + 1 = 8; `BASE_DAYS` = 9 because the 0 fuel left after the first leg forces one refuel day at Dagobah.
- In the DP, `position` is the ship's current stop. A jump moves it from `position` to `position + 1` and takes `COST` of the row at `position + 1`; wait and refuel keep `position`; the path is done when `position` is the last stop (`arrival`).
- Waits are not stored: they depend on the request (hunters, countdown). Only the base schedule is stored: the path geometry in `PATH_STOPS` and the days on planets, including the forced refuel days, in `PATH_DAYS`. A request may still refuel earlier or wait (phase 1 DP), so `PATH_DAYS` describes one possible schedule, not the best one.

Startup constant: `min_total_days = 8`, so any `countdown` below 8 returns 0 without touching the database. Note that path 2's 9 days are base days only; the extra wait day in challenge example 4 (countdown 10) is request-driven and is not stored.

### B4. Pathfinding (`odds_core.pathfinder`, shared with the CLI)
Signature (same as L3): `get_encounters(config, paths, load_neighbours, empire) -> int | None` (the minimal encounter count `k`, `None` = unreachable; the odds are then `compute_odds(k)`), using only `odds_core.models` types. `paths` are the stored paths (phase 1). `load_neighbours() -> dict` returns the two-way adjacency of the app `ROUTES` (phase 2); it is a callable so that it is called only when phase 2 runs (`k1 > 0`): when phase 1 gives 0 encounters (100%) or finds no feasible path (0%), `ROUTES` is never read. The backend passes a function that reads `ROUTES` from the app DB; the CLI passes one that returns its in-memory dict. The function itself applies the `BASE_DAYS <= countdown` filter (the backend may additionally pre-filter in SQL); if no path is left, the arrival cannot be reached in time and it returns `None`. It has no `min_total_days` input and never computes it (that would mean reading every streamed path first). The `min_total_days` early exit is done by the backend view, with `Universe.min_total_days`, before opening the app DB, so `get_encounters` is not called at all when `countdown < min_total_days`. The CLI needs no separate check: the cheapest path is always stored (B2), so the filter gives the same result.

#### At init: base duration of a path
Simulate the path with the tank full at `departure`: for each leg of `t` days, if `t > fuel` refuel first (+1 day, fuel back to `autonomy`), then jump (`+t` days, `fuel -= t`). Refuelling only when the next leg does not fit gives the fewest possible refuels, so `BASE_DAYS` is the fastest possible time for that path, with no waiting and ignoring hunters. For Tatooine → Hoth → Endor: leg 6 (fuel 6 → 0), leg 1 needs a refuel (+1), then 1 → `6 + 1 + 1 = 8`. The simulation also records each day the ship is on a planet (day 0 on `departure`, each arrival day, each refuel day): Tatooine 0, Hoth 6, Hoth 7 (refuel), Endor 8. These are the `PATH_DAYS` rows.

#### At request time: two phases
The request is answered in two phases. Phase 1 is fast and uses only the stored paths; it gives a good answer and an upper bound. Phase 2 searches the whole graph, including detours and loops, but only for something **better** than phase 1, so it is usually short. Together they always return the maximum probability (the exact minimum `k`).

**Common rules (both phases).** Hunters are indexed once per request as `hunters = {(planet, day)}`. The ship starts at `departure` on day 0 with a full tank, with `1` encounter if `(departure, 0)` is a hunter cell, else `0`. Moves:
- **wait**: stay one day, fuel unchanged;
- **refuel**, if `fuel < autonomy`: stay one day, fuel back to `autonomy` (e.g. 0 → 6 on Hoth). No encounter cost of its own;
- **jump** over a route of `t` days, if `t <= fuel`: `day + t`, `fuel - t`;
- a move is dropped if the new day is after `countdown`. It adds `+1` encounter if the ship ends the day on a hunter cell `(planet, day)`: arriving, refuelling or waiting all count, so waiting on Hoth on days 6 and 7 (both hunter days) is 2 encounters.

**Phase 1: stored paths (fast).** Paths are **streamed** from the database, not loaded: two cursors in the same read transaction, `PATHS JOIN PATH_STOPS WHERE BASE_DAYS <= countdown ORDER BY BASE_DAYS, PATH_ID, POSITION` and `PATHS JOIN PATH_DAYS WHERE BASE_DAYS <= countdown ORDER BY BASE_DAYS, PATH_ID, DAY`, advanced together and grouped by `PATH_ID`, so only one path is in memory at a time and reading stops as soon as `k1 = 0`. For each path (cheapest first), **first count the base-schedule encounters**: the number of its `PATH_DAYS` rows whose `(PLANET, DAY)` is a hunter cell. The base schedule fits the countdown (`BASE_DAYS <= countdown`), so it is a real plan and the count is an upper bound for this path: if it is 0, return `100` immediately (no DP); otherwise `k1 = min(k1, count)`. Then run a DP over `(position, day, fuel)` where the only jump allowed is to the next stop of that path (`COST` of the row at `position + 1`). Every move advances the day by at least 1, so the DP is a plain forward sweep over days. A state `(position, day, fuel)` is kept only if `day + rem[position][fuel] <= countdown`, where `rem[i][f]` is the fewest days from stop `i` with `f` fuel to the arrival along the rest of the path (same lazy-refuel simulation as `BASE_DAYS`, so `rem[0][autonomy] = BASE_DAYS`); this is the "does the countdown permit it?" check, so waits are only spent while slack exists. States with `encounters >= k1` are dropped (they cannot improve on what is already known), so the base-schedule counts make the DP smaller. The path's cost is the minimum over states at the last stop. `k1` = minimum over all paths of the counts and the DP results. The count alone is not the answer: the DP can find a better schedule with waits or an earlier refuel (example 4: the count on path 2 is 1, the DP finds 0 with one wait on Dagobah).
- If no path is feasible (`k1` undefined), return `0`. Phase 2 cannot help: any walk that reaches the arrival in time contains a simple path that is at least as fast (cutting out a loop removes days and never needs more refuels), so feasibility is fully decided by the stored paths.
- If `k1 = 0`, return `100` immediately; nothing can beat it.
- Stop looping over paths as soon as some path gives `k1 = 0`.

**Phase 2: full search for detours (only when `k1 > 0`; it can only improve the odds found by phase 1).** `neighbours` (and `dist`) are built here, by calling `load_neighbours()`. Run the architecture's time-expanded search over states `(planet, day, fuel)` on the whole graph: jumps may go to **any** neighbour, so detours, loops (e.g. X → Y → Z → X) and parallel routes are all covered. `neighbours[p]` is the list of `(q, t)` reachable from `p`; routes can be flown both ways, so each app `ROUTES` row adds **two** entries, `neighbours[ORIGIN] += (DESTINATION, t)` and `neighbours[DESTINATION] += (ORIGIN, t)` (the order of `ORIGIN` / `DESTINATION` in a row has no meaning); parallel routes are all kept, never collapsed to the shortest (a longer route can be better, because time in hyperspace meets no hunter).
- Priority queue ordered by `(encounters, day)`; skip a popped state if a better cost is already recorded for it; stop at the first popped state on `arrival`.
- **Bound from phase 1:** never push a state with `encounters >= k1`, because it cannot beat phase 1. With small `k1` this cuts the search to a thin band of states.
- **Countdown check:** never push a state with `day + dist[planet] > countdown`, where `dist[p]` = shortest travel days from `p` to the arrival ignoring fuel (one plain Dijkstra over the planets from `arrival`, computed per request from the same two-way `neighbours`; it never overestimates, so it never drops a state that could still finish in time).
- If the queue empties without reaching the arrival, phase 1 was already optimal.

**After the last hunter day (both phases).** Let `H` = the largest hunter day that is `<= countdown` (`-1` if there is none). After day `H` no encounter can happen any more, so the work after `H` is only "can the ship still arrive in time?":
- Phase 1: a state whose day is `>= H` is final. Its encounter count cannot change, and the countdown check (`day + rem <= countdown`) already guarantees it can finish, so its cost is recorded and it is not expanded further.
- Phase 2: after `H` the state key drops the day: for each `(planet, fuel, encounters)` only the earliest day is kept, and waits are not generated (they cannot help). This is a hunter-free shortest-time search on `planets × (autonomy + 1)` states, so it does not grow with `countdown`.
The work is therefore bounded by `H` (at most the largest hunter day), not by `countdown`: a request with `countdown = 100000` and hunters only in the first 10 days costs about the same as `countdown = 10`.

**Result:** `get_encounters` returns `k = min(k1, k2)`; `compute_odds(k)` turns it into the odds `100 * 0.9**k` (rounded, L3a).

**Why this is exact.** Phase 2 is the full search over every possible walk, restricted only by two rules that cannot remove the optimum: states that already have `k1` encounters or more cannot improve on the answer we already hold, and `dist` is a lower bound on the remaining time. Phase 1 only provides the starting answer and the bound.

**Example, the triangle case (from the review).** Routes P0–X, X–P3, X–Y, Y–Z, Z–X (1 day each), autonomy 10, countdown 5, hunters on P0 days 1–5, P3 days 1–4, X days 2 and 3, Y day 3, Z day 2. Phase 1 (path P0 → X → P3 with waits) finds `k1 = 1` (90%). Phase 2 then looks only for 0-encounter walks and finds P0 (day 0) → X (1) → Y (2) → Z (3) → X (4) → P3 (5), all clean: `k = 0`, 100%.

Sizes (`H` = last hunter day `<= countdown`, see above; with no hunters `H = -1` and phase 1 ends on day 0): phase 1 is `stops × (H + 1) × (autonomy + 1)` per path; phase 2 is at most `planets × (H + 1) × (autonomy + 1)` states up to day `H`, plus at most `planets × (autonomy + 1) × k1` after it (the day is dropped from the state key, the encounter count `< k1` is kept), in practice far fewer because of the `k1` bound. The cost depends on the last hunter day, not on `countdown`.

Checked by hand against the challenge examples (Hoth hunters on days 6, 7, 8):

| Example | countdown | Best path | Result |
|---|---|---|---|
| 1 | 7 | none (`min_total_days` is 8) | 0 |
| 2 | 8 | phase 1, path 1: Hoth day 6 (hunter), refuel day 7 (hunter), Endor day 8; `k1 = 2`. Phase 2 finds nothing with fewer than 2 encounters; k = 2 | 81 |
| 3 | 9 | phase 1, path 2: Dagobah day 6, refuel day 7, Hoth day 8 (hunter), Endor day 9; `k1 = 1`. Phase 2 finds no 0-encounter walk; k = 1 | 90 |
| 4 | 10 | phase 1, path 2 plus one wait: Dagobah day 6, refuel 7, wait 8, Hoth day 9, Endor day 10; `k1 = 0`, phase 2 skipped | 100 |

Other notes:
- Edge cases: `departure == arrival` (the single path has one stop and the ship has arrived on day 0: the result is `100` if `departure` has no hunters on day 0, else `90` (one encounter). With hunters on day 0, phase 1 gives `k1 = 1`, so phase 2 runs, but it cannot improve on the start state: the start already has 1 encounter (`>= k1`), so nothing is pushed and `k` stays 1), duplicate hunters (deduped by the set), hunter days beyond the countdown (ignored), a path that is never feasible within `countdown` (skipped).

### B5. API
- `POST /odds` → `OddsView(APIView)`:
  - Validation (in `odds_core.parse_empire`, shared with the CLI): `countdown` int, `0 <= countdown <= 100000`; `bounty_hunters` list of at most `10000` entries, each `{planet: non-empty str, day: int ≥ 0}` (empty list allowed, missing key → 400). "int" means a real JSON integer: booleans (`true` passes Python's `isinstance(x, int)`) and floats such as `7.0` are rejected. Hunter days greater than `countdown` are accepted and ignored. Limits are module constants (`MAX_COUNTDOWN`, `MAX_BOUNTY_HUNTERS`), so the backend, the CLI and the frontend use the same values.
  - Request body size capped by Django's `DATA_UPLOAD_MAX_MEMORY_SIZE` (default 2.5 MB is enough for 10,000 hunters).
  - 200 `{"odds": 81}`; 405 for other methods.
  - **400 body, one shape for every client error:** `{"errors": {"<field path>": "<message>", ...}}`, keyed by the paths `parse_empire` produces, all problems at once. Examples: `{"errors": {"bounty_hunters[1].day": "must be an integer", "countdown": "must be at most 100000"}}`; a body that is not valid JSON (DRF `ParseError`) or not a JSON object gives `{"errors": {"": "invalid JSON"}}` / `{"errors": {"": "must be a JSON object"}}` (empty path = the whole body). A small DRF exception handler maps `ParseError` and `UnsupportedMediaType` into this shape, so the frontend only ever parses one format.
  - **500** (unexpected): `{"errors": {"": "internal error"}}`, details only in the server log.
  - `odds` is the value of `odds_core.compute_odds(k)`, sent as a JSON number, so the API and the CLI always report the same value.
- Optional `GET /health` for deploy checks.
- URL: exactly `POST /odds`, no trailing slash (`path("odds", ...)`, `APPEND_SLASH = False`), so `/odds` and `/odds/` never behave differently; the frontend and the proxies use `/odds`.

### B6. Tests (Django `SimpleTestCase`, or pytest without the `django_db` marker)
There is no Django database (`DATABASES = {}`), so `TestCase` / `TransactionTestCase` cannot be used: they try to create a test database and fail. Tests that need the app DB point `APP_DB_PATH` at a temporary file and call `populate()` / `load_universe()` themselves.
The algorithm tests (paths, base days, both phases, examples, generated graphs, reference comparison) are in `odds-core/tests` (L4). The backend only tests its own layer:
- `populate()`: the challenge database gives the `ROUTES`, `PATHS` (4 rows), `PATH_STOPS` (14 rows) and `PATH_DAYS` (18 rows) listed in B3; a self-loop row, a duplicate row (same and reversed order) and a source row with `TRAVEL_TIME > autonomy` are each skipped, logged as warnings and absent from the app tables; running twice gives the same rows; `input/universe.db` is unchanged.
- `repository`: what `populate()` wrote reads back into the same `odds_core` objects `cheapest_paths` returned (round trip).
- API: every 400 has exactly the `{"errors": {...}}` shape (including invalid JSON and wrong content type); several problems in one payload are all reported; valid payload, missing fields, negative day, wrong types (`true`, `7.0`, strings), `countdown` above 100,000, more than 10,000 hunters, non-JSON body; `countdown < min_total_days` returns 0 without any DB access; the API and the CLI give the same odds on the four examples.
- Startup: `ODDS_SKIP_INIT`; `ready()` does nothing for `manage.py init_odds`, `check`, `shell` or under pytest; the autoreloader guard; failure on missing tables, a bad config, or a `META` mismatch (DB built with another autonomy/departure/arrival); `populate()` drops and recreates tables; two concurrent `populate()` calls both succeed thanks to `busy_timeout`.

### B7. Done criteria
`python manage.py test` green; server starts using `backend/input/` with no extra setup; `curl -X POST localhost:8000/odds -H 'Content-Type: application/json' -d @../fixtures/examples/example3/empire.json` (with `MILLENNIUM_FALCON_CONFIG` pointing at `../fixtures/examples/millennium-falcon.json`) returns `{"odds": 90}`; server refuses to start with a bad config.

---

## Frontend (Angular 22)

### F1. Cleanup & setup
1. Remove `crisis-list` and `heroes-list` components/specs and their routes.
2. Add `provideHttpClient(withFetch())` to `app.config.ts`.
3. The app always calls the relative URL `/odds`. Dev: `proxy.conf.json` (`/odds` → `http://localhost:8000`) wired in `angular.json` `serve.options.proxyConfig`.
4. Production: keep the Angular SSR server (`src/server.ts`, Express) and make it forward `/odds` to Django, registered **before** the Angular request handler: `app.use('/odds', createProxyMiddleware({ target: process.env['API_URL'] }))` (`http-proxy-middleware`; `API_URL` e.g. `http://backend:8000`). The SSR server never calls the API itself while rendering: the page only calls `/odds` from the browser after a file is chosen. File reading (`File.text()`) runs only in event handlers, so it never runs server-side. Test: a request to the SSR server's `/odds` reaches a stub backend unchanged (method, body, status, `errors` body on 400).

### F2. Structure
Route `/` → `OddsPageComponent` (standalone, lazy-loaded or eager, only one route). Keep it small:

```
src/app/
  odds/
    odds-page.ts|html|css|spec.ts     # container: upload + call + result
    empire.model.ts                    # Empire / BountyHunter interfaces + parse/validate fn
    odds.service.ts                    # POST /odds
```

### F3. Behaviour
- File input (`accept=".json"`) plus drag-and-drop zone; read with `File.text()`, `JSON.parse`.
- Client-side validation mirroring the backend (`countdown` integer between 0 and 100,000, at most 10,000 `bounty_hunters` of `{planet: non-empty string, day: integer ≥ 0}`; `true` and non-integer numbers rejected; note `JSON.parse` cannot tell `7` from `7.0`, so a `7.0` in the file is accepted by the client and rejected by the server, which is acceptable) in `empire.model.ts`; show a specific error ("`bounty_hunters[1].day` must be an integer").
- On valid file: show a short summary (countdown, number of hunters) and auto-submit (or a "Compute odds" button; recommend auto-submit for a single-purpose page).
- State via signals: `status: 'idle' | 'loading' | 'done' | 'error'`, `odds: number | null`, `error: string | null`.
- Result: large percentage ("81%") with a short label for the three bands from the challenge (0% unreachable, 0 < x < 100 risk, 100% safe). The number from the API is shown as is (already rounded by the backend); values below 0.01 are displayed as "< 0.01%" so a reachable path never looks like 0%. Show backend 400 messages and network failure separately: on a 400, read `errors` and list each `field path: message` (an empty path is shown without a prefix); any other status or a network error shows a generic "could not reach the server" message.
- Allow re-upload / replace the file; clear previous result on new selection.
- Accessibility: labelled input, `aria-live="polite"` on the result/error region, keyboard-operable drop zone.

### F4. Tests
- `empire.model` parsing/validation (valid, malformed JSON, wrong types, empty list).
- `OddsService` with `HttpTestingController` (correct URL/body; a 400 `{"errors": {...}}` is mapped to a list of messages; 500 and network errors map to the generic message).
- `OddsPage` component: uploading a valid file renders the percentage, invalid file renders error and makes no HTTP call, backend 400 shows message.
- Update `app.spec.ts` for the new shell.

### F5. Done criteria
`ng test` and `ng build` pass; manual run: with backend up, uploading each of the four example `empire.json` files shows 0%, 81%, 90%, 100%.

---

## Shared fixtures

All fixtures live in one folder at the repository root, `fixtures/`, shared by the library, CLI and backend tests (backend tests point `MILLENNIUM_FALCON_CONFIG` at them). Each case is a folder with `millennium-falcon.json`, `universe.db` (same `routes` schema as `backend/input/universe.db`), `empire.json`, `expected.json` and a short `README.md`:
- `fixtures/examples/`: the four challenge examples (one shared `millennium-falcon.json` and `universe.db`, plus `example1..4/empire.json` and their expected values). All four are **created** (expected 0, 81, 90, 100; each `expected.json` also lists the challenge's plan(s)) and verified with a throwaway reference search.
- `fixtures/triangle_loop/` (**created**): the multi-hop loop case from the review. Expected odds 100; phase 1 alone gives 90. Verified with a throwaway reference search.
- `fixtures/generated/`: generated larger databases (to be added).

## Suggested order & milestones

| # | Milestone | Deliverable |
|---|---|---|
| 1 | L1-L4 | `odds_core` with tests: algorithm correct on the 4 examples and the generated graphs |
| 2 | C1-C3 | `give-me-the-odds` prints the right odds for the 4 examples |
| 3 | B1-B6 | Startup init, app DB and `POST /odds` working with curl, same results as the CLI |
| 4 | F1-F3 | Upload page talking to the backend through the proxy |
| 5 | F4 | Frontend tests |
| 6 | Polish | README run instructions (library, CLI, backend, frontend), fixtures, `.gitignore` for `db.sqlite3` |

## Risks / open questions

- **Multiple startups / workers:** solved for now by building the app DB into the image (B2): pods and workers only read. The target production layout (init container + shared volume, needed to update data without rebuilding the image and to run on several nodes) is described in `docs/prod_architecture.md`.
- **Docker/deploy:** `backend/.gws/Dockerfile` currently copies only `backend/` and runs `runserver`. It must: use the repository root as build context (with a `.dockerignore` excluding `frontend/node_modules`, `.angular`, `.git`), install `odds-core`, copy `backend/input/`, run `python manage.py init_odds` at build time, set `ODDS_SKIP_INIT=1`, and start a production server (gunicorn) instead of `runserver`.
- **`backend/.git`:** it is a broken gitlink, not a real repository (see Current state). Delete it before adding `odds-core/` so the whole project is one repository and `backend/requirements.txt` can reference `-e ../odds-core`.
- **Route changes:** the app DB is built at image build time, so a change to `input/` (routes or config) needs a new image. `META` makes a mismatch between the image's DB and a runtime config override fail at startup instead of serving wrong odds.
- **Fuel/day interaction on arrival:** arrival on a hunter day counts as an encounter even on Endor; consistent with the challenge ("arriving on a planet on a day it has bounty hunters").
- **Number of paths:** simple paths grow exponentially with graph size (worst case, complete graph: 109,601 between two planets of 10, about 9.9 million for 12). Handled by the soft cap (B2): only the `ODDS_MAX_PATHS` cheapest paths are stored, the DFS is bounded by it, and phase 2 keeps the result exact. A very low cap moves work from phase 1 to phase 2; tune it with the performance check in L4.
