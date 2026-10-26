# Implementation Plan: Shared Library, Backend, CLI & Frontend

Source: `docs/architecture.md` (rules in `docs/challenge.md`). Terms: a **route** is one row of `ROUTES` (a direct link between two planets); a **path** is a full trip from `departure` to `arrival`, a sequence of routes (stored as its base-schedule days in `PATH_DAYS`); a **leg** is one step of a path: the route between two consecutive stops, flown in one direction. The odds algorithm lives in one pure-Python library, `odds_core`, used by both the Django backend and the `give-me-the-odds` CLI, so the two can never disagree. The CLI is therefore written in Python (`architecture.md` section 3).

## Status

Implemented. This plan was written before the implementation and has been updated to match the code. The main
changes from the original plan:
- The app database stores only `META`, `ROUTES` and `PATH_DAYS` (no `PATHS` / `PATH_STOPS`): a path's planet
  sequence and base days are read from its `PATH_DAYS` rows (B3).
- Phase 1 counts the encounters on the stored base schedules only, with no waits or early refuels (B4,
  `docs/phase-1-decision.md`).
- The CLI does not enumerate paths: it runs the whole-graph search (phase 2) alone, `get_encounters_on_graph`
  (C1). Enumerating paths costs far more than it saves and does not scale (see the README's Performance section).
- The API lives under `/api/`: `POST /api/odds` and `GET /api/healthz` (B5).

## Decisions (defaults, flag if wrong)

| Topic | Decision |
|---|---|
| Config location | `backend/input/millennium-falcon.json` (default `INPUT_DIR = backend/input`); overridable via `MILLENNIUM_FALCON_CONFIG` env var (full path to the JSON) for tests/deploys. `routes_db` is resolved relative to the JSON file, so `universe.db` is read from the same `input/` folder. |
| DB | Architecture says "create an SQLite database and populate it". Startup copies `ROUTES` from the source `input/universe.db` (read-only, never modified) into the app's own SQLite file (`APP_DB_PATH = backend/db.sqlite3`, kept outside `input/`). All access uses stdlib `sqlite3`; there are no ORM models, so Django's `DATABASES` stays `{}` (no migrations). |
| Response shape | `{"odds": <number 0-100>}`. Architecture's `odds: x` is read as a percentage (`100 * 0.9^k`), matching the challenge. |
| Path model | The `DEFAULT_MAX_PATHS` cheapest simple paths (no planet visited twice) from `departure` to `arrival` (soft cap, default 10,000, see B2) are enumerated **once at init** and stored in the app DB with their base duration (jumps + forced refuel days). Each request runs two phases (B4): phase 1 counts the encounters on the stored paths' base schedules (fast, gives an upper bound); phase 2, only if phase 1 did not reach 100%, runs the full graph search for detours, loops and the simple paths dropped by the cap, bounded by phase 1's result. The answer is exact. The CLI skips the stored paths and runs the full graph search alone (C1). |
| CORS | Not needed: the browser only talks to one origin. In dev the Angular dev proxy forwards `/api/` to Django; in production the Angular SSR server (`server.ts`) forwards `/api/` (see F1). No `django-cors-headers`. |

---

## Shared library: `odds_core`

### L1. Location and packaging
- Folder `odds-core/` at the repository root (next to `backend/` and `frontend/`), a normal Python package with `pyproject.toml`, no dependencies beyond the standard library (`sqlite3`, `json`, `heapq` for phase 2's priority queue and the soft-cap heap, `argparse`).
- Python version: same as the backend (one `requires-python` for both).
- Installed into the backend separately from `backend/requirements.txt` (`pip install -e ../odds-core`: pip's hash-checking mode accepts no local paths; the images copy `odds-core/` and install it, or put `src/` on `PYTHONPATH`), and installed on its own for the CLI.
- Console script entry point in `pyproject.toml`: `give-me-the-odds = odds_core.cli:main`.

```
odds-core/
  pyproject.toml
  src/odds_core/
    __init__.py        # public API re-exports
    models.py          # dataclasses: Config, Route (origin, destination, travel_time), PlanetDay (day, planet), Path (base_days, days: the base-schedule `PlanetDay` tuple), Empire, BountyHunter
    config.py          # load/validate millennium-falcon.json, resolve routes_db relative to the JSON file
    empire.py          # load/validate empire.json (or a dict from the API)
    universe.py        # read ROUTES from a SQLite file (read-only); the query drops self-loops and TRAVEL_TIME > autonomy
    routes_builder.py  # enumerate simple paths departure -> arrival, compute BASE_DAYS
    pathfinder.py      # get_encounters: phase 1 (base-schedule counts) + phase 2 (bounded full search), B4; get_encounters_on_graph: phase 2 alone (CLI)
    odds.py            # compute_odds(k) -> int | float: odds formula and rounding rule (L3a)
    cli.py             # argparse wrapper; _run(config_path, empire_path) chains load_config + load_empire -> read_routes -> get_encounters_on_graph -> compute_odds, in memory
  tests/             # test_inputs, test_routes_builder, test_pathfinder, test_odds, test_cli
    (fixtures are shared: see `fixtures/` at the repository root)
```

### L2. What is in the library and what is not
- **In the library (pure, no Django, no app DB):** config and empire parsing/validation with the error messages, reading routes from a SQLite file, the autonomy skip rule, path enumeration and `BASE_DAYS`, the pathfinder (`get_encounters`), and the odds formula (`compute_odds`). Everything works on in-memory data types from `models.py`.
- **Not in the library:** the app database (`META`, `PATH_DAYS`, app `ROUTES`), Django settings, the HTTP layer. The backend persists what the library computes and reads it back into the same data types; the CLI keeps the routes in memory and stores no paths.

### L3. Public API

| Function | Used by | Purpose |
|---|---|---|
| `load_config(path)` / `parse_config(dict, folder) -> (Config, Path)` | backend `populate()`, CLI | validate `autonomy`, `departure`, `arrival` and `routes_db` the same way as the Empire data (`InvalidInput` with all problems); returns the `Config` (autonomy, departure, arrival) and `routes_db` resolved relative to the JSON file's folder |
| `load_empire(path)` / `parse_empire(dict) -> Empire` | CLI / backend | validate `countdown` and `bounty_hunters` with the input limits below; raises `InvalidInput` carrying a dict `{field path: message}` with **all** problems found (e.g. `{"bounty_hunters[1].day": "must be an integer"}`); the API returns that dict as is, the CLI prints each entry on stderr |
| `read_routes(db_path, autonomy) -> routes` | backend `populate()`, CLI | read-only read of `ROUTES` with `WHERE ORIGIN <> DESTINATION AND TRAVEL_TIME <= autonomy` (self-loops, over-long rows and rows where a comparison is not true, e.g. NULL values, are dropped); invalid rows left raise; duplicate rows (same planets in either order and same `TRAVEL_TIME` as an earlier row) are skipped. Nothing is logged for dropped or skipped rows |
| `cheapest_paths(routes, config) -> list[Path]` | backend `populate()` | the `DEFAULT_MAX_PATHS` simple paths with the lowest `BASE_DAYS` (soft cap, see B2), sorted in `PATH_ID` order, each with its base-schedule days (B3 `PATH_DAYS`) |
| `get_encounters(config, paths, load_routes, empire) -> int \| None` | backend view | the B4 algorithm (phase 1 + phase 2): returns the minimal encounter count `k`, or `None` when the arrival cannot be reached within the countdown |
| `get_encounters_on_graph(config, routes, empire) -> int \| None` | CLI | the same result from the whole-graph search alone (phase 2 with no bound), with no stored paths |
| `build_neighbours(routes)` | `pathfinder` | the two-way neighbour list `planet -> [(neighbour, travel_time), ...]` |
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
- `routes_builder`: on the challenge graph exactly four paths with `BASE_DAYS` 8, 9, 11, 12 in that order; a row with `TRAVEL_TIME > autonomy` is skipped and paths that needed it disappear; no path to the arrival gives an empty result; `departure == arrival` gives one single-stop path with `BASE_DAYS = 0`, and odds 100 (no hunters on day 0) or 90 (hunters on day 0); a self-loop row is dropped by the query and never appears in a path or in `neighbours`; a duplicate row (same planets and travel time, in the same or the reversed order) is skipped, the first row is kept, and it gives one path and one `neighbours` entry per direction, not two; parallel routes with different travel times are both kept; parallel routes give one path per route.
- `pathfinder`: the four challenge examples → `0, 81, 90, 100`; the challenge probability table (1 hunter planet = 90, refuel + hunter = 81, 3 planets = 72.9); departure hunter on day 0; waiting on a hunter planet counts once per day; `countdown < min_total_days` leaves no path after the `BASE_DAYS <= countdown` filter, so `get_encounters` returns `None` (odds 0).
- Last hunter day: `countdown = 100000` with hunters only on days below 10 returns quickly (time comparable to `countdown = 10`) and gives the same odds as the unclamped search on a small case.
- Phase 1: `k1 = 0` returns 100 without running phase 2; no feasible path returns 0 without running phase 2.
- Base-schedule days: on the challenge graph the four paths give exactly the 18 `PATH_DAYS` rows of B3 (refuel days included). With Hoth hunters on days 6, 7, 8 the base-schedule counts are path 1 = 2, path 2 = 1, path 3 = 0, path 4 = 2; so phase 1 gives `k1` = 2 for example 2, 1 for example 3 and 1 for example 4 (example 4 needs a wait, which phase 2 finds); a path whose count is 0 returns 100 without running phase 2.
- Phase 2: a hunted planet with a hunter-free neighbour and enough slack gives fewer encounters than phase 1; the triangle case `fixtures/triangle_loop/` returns 100 (phase 1 alone gives 90); the parallel-route case (out on a 2-day route, back on a parallel 1-day route) returns 100; the `k1` bound and `dist` never change the result (compare with phase 2 run unbounded). Route direction: a copy of the triangle case with the same routes but the loop rows stored with `ORIGIN` / `DESTINATION` swapped (`X→Z`, `Z→Y`, `Y→X`) must still return 100, with the same best plan P0 → X(1) → Y(2) → Z(3) → X(4) → P3(5), now flying every loop leg against its stored row (a one-way `neighbours` would only allow X → Z → Y, which meets hunters on Z day 2 and Y day 3, and would return 90); `dist` on the challenge graph is Endor 0, Hoth 1, Dagobah 2, Tatooine 7.
- Soft cap: on a complete graph of 9 planets (13,700 simple paths between two of them) exactly the 10,000 cheapest are kept; on small random graphs the DFS keeps exactly the same paths as full enumeration followed by a sort.
- Reference comparisons on a few thousand random small graphs: `cheapest_paths` against full enumeration of simple paths, `get_encounters` against a plain day-by-day search.
- Performance datasets (corner cases, dense and large graphs up to 500,000 planets) live in `fixtures/performance/`, with `run.py` (CLI vs backend) and `odds-core/perf_cli.py` (CLI only); they are not part of the test suite.

## CLI: `give-me-the-odds`

### C1. Behaviour
```bash
$ give-me-the-odds fixtures/examples/millennium-falcon.json fixtures/examples/example2/empire.json
81
```
- Arguments: exactly two positional paths, `millennium-falcon.json` then `empire.json` (`argparse`, with `--help`). The two files may live in different folders; `routes_db` is resolved relative to the `millennium-falcon.json` file, never relative to `empire.json` or the current directory.
- Steps: `load_config` and `load_empire` (both validated before any work, so all problems are reported at once) → `read_routes` from the resolved `routes_db` (read-only) → `get_encounters_on_graph` → print `compute_odds(k)` on stdout with Python's `str()` (e.g. `81`, `72.9`, `0.004498`), nothing else.
- No app database and no path enumeration: the CLI never writes any file and runs the whole-graph search directly (enumerating the cheapest paths first costs far more than phase 1 saves).
- Skipped routes (self-loops, duplicates and over-long routes) are not reported; stdout stays a single number.
- Exit codes: `0` success (including odds 0); `2` bad usage (argparse); `1` invalid or missing input files, with one stderr line per problem (`path: message`).

### C2. Executable
- Default: `pip install ./odds-core` puts `give-me-the-odds` on the `PATH` (console script).
- Optional single-file binary for users without Python: build with PyInstaller from a two-line entry script `odds-core/give_me_the_odds.py` (`from odds_core.cli import main; raise SystemExit(main())`), i.e. `pyinstaller --onefile -n give-me-the-odds give_me_the_odds.py`. Building from `src/odds_core/cli.py` directly would break its relative imports. Built by `odds-core/build-binary.sh` and committed as `odds-core/bin/give-me-the-odds-linux-x86_64`.

### C3. Tests
- `cli.main(["fixtures/examples/millennium-falcon.json", "fixtures/examples/exampleN/empire.json"])` for N = 1..4 prints `0`, `81`, `90`, `100`; also run once from another working directory to check the `routes_db` resolution.
- Missing file, invalid JSON, wrong argument count: right exit code and stderr message, nothing on stdout.
- Subprocess test of the installed `give-me-the-odds` command on one example.

## Backend (Django + DRF)

### B1. Project setup
1. Add `rest_framework` to `INSTALLED_APPS`; keep `DATABASES = {}`, add `APP_DB_PATH`; `ALLOWED_HOSTS`, JSON-only renderer/parsers. Because there is no Django database, nothing may touch auth or sessions: `REST_FRAMEWORK = {"DEFAULT_AUTHENTICATION_CLASSES": [], "DEFAULT_PERMISSION_CLASSES": [], "UNAUTHENTICATED_USER": None}`, and drop `django.contrib.auth` / `django.contrib.contenttypes` from `INSTALLED_APPS` if nothing else needs them (check when implementing).
2. Install `odds-core` next to `requirements.txt` (`pip install -e ../odds-core`; not listed in it, since the hash-checked lock accepts no local paths). Create app `odds` (`python manage.py startapp odds`) with modules (all algorithm code comes from `odds_core`):
   - `loader.py`: `populate()`, calls `odds_core.load_config`, `read_routes`, `cheapest_paths` and writes `META`, `ROUTES`, `PATH_DAYS`
   - `startup.py`: `start()`, called by the server entry point to run `populate()` (B2)
   - `db.py` (`load_config`, `load_paths`, `load_routes`): reads `META` / `PATH_DAYS` / `ROUTES` from the app DB back into `odds_core` data types, one query per function and no read transaction (the app DB is built once, before the server starts)
   - no DRF serializer for the payload: the view passes `request.data` to `odds_core.parse_empire` and turns `InvalidInput` into the 400 body below (same rules and messages as the CLI)
   - `views.py`, `urls.py`
   - `tests/`
3. Add `INPUT_DIR` / `CONFIG_PATH` settings pointing at `backend/input/millennium-falcon.json`. Keep `input/` as the real server inputs and the challenge examples are shared fixtures in `fixtures/examples/` (never mixed into `input/`). Add `db.sqlite3` to `.gitignore`.

### B2. Startup initialisation
- **Where the app DB is built.** In the production image: `backend/Dockerfile.production` runs `python manage.py init_odds` at build time, so `db.sqlite3` is baked into the image next to `input/`, and the image sets `ODDS_SKIP_INIT=1`. Every pod and every worker then only reads the same prebuilt file; no volume, no init container, no concurrent writers. Changing `input/` means rebuilding the image. (Target production layout with an init container and a shared volume: see `docs/prod_architecture.md`.)
- **When the app DB is built at startup.** Only by server entry points: `mysite/wsgi.py` calls `odds.startup.start()` after `get_wsgi_application()`; gunicorn loads it, and so does `runserver` (through `WSGI_APPLICATION`). Other `manage.py` commands (`init_odds`, `check`, `shell`, `test`) never load `wsgi.py`, so they never trigger it; tests call `populate()` themselves with their own config. The dev image (`backend/Dockerfile`, used by Docker Compose) does not set `ODDS_SKIP_INIT`: `runserver` builds the app DB in `/tmp` on start.
- `populate()` (writes the app DB, one transaction):
  1. Parse `input/millennium-falcon.json` with `odds_core.load_config`; validate `autonomy` > 0 int, `departure`/`arrival` non-empty strings, `routes_db` resolves (relative to the JSON's folder, i.e. `input/universe.db`) to an existing file. Open it read-only (`file:...?mode=ro`).
  2. `DROP TABLE IF EXISTS` and recreate all app tables (`META`, `ROUTES`, `PATH_DAYS`; `PATHS` left by older databases is dropped too), so a schema change always takes effect; then copy `ROUTES` into the app DB. The source query (`WHERE ORIGIN <> DESTINATION AND TRAVEL_TIME <= autonomy`) drops self-loop rows (a jump to the same planet is not a real route), rows with `TRAVEL_TIME > autonomy`, and rows where either comparison is not true (NULL planet; NULL or text `TRAVEL_TIME`). Reject the invalid rows left (empty planet; non-integer or `<= 0` `TRAVEL_TIME`, since SQLite does not enforce the declared `UNSIGNED INTEGER` type) with an error naming the row. **Skip** duplicate rows: a row with the same planets (in either order, since routes are undirected: `X→Y` and `Y→X`) and the same `TRAVEL_TIME` as an earlier row is the same route; the first row in source order is kept, each later copy is ignored. Parallel routes with **different** travel times are not duplicates and are all kept. Dropped and skipped rows are not copied and not used for path building.
  3. Build the undirected graph (keeping parallel routes separate) and enumerate the cheapest **simple paths** from `departure` to `arrival` (DFS with pruning, no planet twice; see the soft cap below). Because over-long routes were skipped in step 2, every leg in the graph fits in one tank; a planet reachable only through skipped rows simply has no path. For each path compute `BASE_DAYS` = sum of leg times + one day per forced refuel (see B4); the same simulation records every day the ship is on a planet on that base schedule (arrival days and refuel days), stored in `PATH_DAYS`. **Soft cap:** only the `DEFAULT_MAX_PATHS` cheapest paths are kept (a constant in `routes_builder.py`, 10,000). The DFS keeps a max-heap of the best `DEFAULT_MAX_PATHS` paths found so far, so memory is bounded by the cap. The heap orders complete paths by the full key `(BASE_DAYS, planet sequence, route row ids)`, the same order as `PATH_ID`; once the heap is full, a new complete path replaces the worst kept one only if its key is smaller, so ties at the cutoff are decided by the key and never by DFS order. Once the heap is full, the DFS also prunes any partial path (not yet at `arrival`) whose base days are `>=` the worst kept path's `BASE_DAYS`: any extension adds at least one day, so it would end strictly slower (pruning compares days only, never the full key). Pruning only starts once the heap is full, so on large graphs the DFS can still explore a huge number of partial paths (see Risks). The kept paths are written to `PATH_DAYS` in batches (`executemany`); its primary key `(PATH_ID, DAY)` gives the ordered read. `PATH_ID`s are assigned in order of `BASE_DAYS`, ties broken by the planet sequence (then by the route row order for parallel routes), so the ids are the same on every build and tests can rely on them (cleared and rewritten in the same transaction).

Why the cap is safe: the cheapest path is always kept, so `min_total_days` is still exact and the early exit (`countdown < min_total_days` → 0) still decides feasibility on its own. Dropping paths only makes phase 1's bound `k1` weaker; phase 2 then searches a bit more but still returns the exact answer. Parallel routes give separate paths (one per choice of parallel route), because they can differ in base days and in how they meet hunters.
  4. Write one `META` row: `AUTONOMY`, `DEPARTURE`, `ARRIVAL`, `MIN_TOTAL_DAYS` (the first path's `BASE_DAYS`; `NULL` if there is no path), `SOURCE_SHA256` (hash of `universe.db`) and `BUILT_AT`.
- `db.load_config()` (no writes), called at **every request** (nothing is kept in memory, so a rebuilt app DB is picked up at once): one query reads the `META` row (`AUTONOMY`, `DEPARTURE`, `ARRIVAL`, `MIN_TOTAL_DAYS`) and returns a `Config` and `min_total_days` (`int | None`). It raises `sqlite3.DatabaseError` if `META` does not have exactly one row. The config JSON is not read by requests: they use the config the app DB was built from. If there is no path, every request returns `0` (`populate()` logs the warning when it builds the DB).
- `odds.startup.start()` (server entry points only) runs `populate()`, or nothing when `ODDS_SKIP_INIT=1` (set in the production image); `manage.py init_odds` runs only `populate()`, exactly once.
- **Local dev with several workers** (e.g. `gunicorn -w 4` without `ODDS_SKIP_INIT`): every connection sets `PRAGMA busy_timeout = 30000`, so concurrent `populate()` calls wait for each other instead of failing with "database is locked"; the last one wins and all produce the same content. The journal mode is the default `DELETE` (no WAL), so read-only `mode=ro` connections work without write access to `-shm` files. If the database or its tables are missing, `load_config()` raises `sqlite3.OperationalError`: `POST /api/odds` answers 500 and `GET /api/healthz` 503.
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
| `PATH_DAYS` | `PATH_ID` | INTEGER | part of `PRIMARY KEY (PATH_ID, DAY)`; ids follow ascending base days (cheapest first) |
| | `DAY` | INTEGER | a day on which the ship is on a planet on the path's base schedule (full tank at `departure`, refuel only when the next leg does not fit, no waits): day 0 on `departure`, every arrival day and every refuel day; days in hyperspace have no row |
| | `PLANET` | TEXT | `NOT NULL`; where the ship is on that day |
| `META` (one row) | `AUTONOMY`, `DEPARTURE`, `ARRIVAL` | INTEGER, TEXT, TEXT | the config the DB was built from; read by `load_config()` as the request config |
| | `MIN_TOTAL_DAYS` | INTEGER | the fastest path's base days; `NULL` if there is no path |
| | `SOURCE_SHA256`, `BUILT_AT` | TEXT | hash of `input/universe.db` and build time |

A path's planet sequence is its `PATH_DAYS` rows in `DAY` order, and its base days are its last `DAY` (the arrival), so neither is stored separately.

`ROUTES` keeps the source rows as is (one row per route; the order of `ORIGIN` / `DESTINATION` has no meaning, every route can be flown both ways; parallel routes with different travel times allowed, hence no primary key), except self-loops, duplicate rows (same planets in either order and same travel time) and rows with `TRAVEL_TIME > autonomy`, which are skipped at copy time. The limit depends on the config, so it is enforced by `populate()` and not by a `CHECK` constraint. Requests read it only to find the neighbours used for detours (B4).

**Access timeline**

| When | Who | `input/universe.db` | `ROUTES` (app) | `META` / `PATH_DAYS` (app) |
|---|---|---|---|---|
| Image build (`RUN python manage.py init_odds`), or a local dev server without `ODDS_SKIP_INIT` | `populate()` | **read** (`mode=ro`, all rows, then closed) | **write**: drop and recreate the table, insert | **write**: drop and recreate the tables, insert the kept paths and the `META` row |
| Every valid `POST /api/odds` and every `GET /api/healthz` | `load_config()` | not accessed | not accessed | **read**: the `META` row |
| `POST /api/odds` with `countdown >= min_total_days` | view | not accessed | **read**: all rows, to build `neighbours` for phase 2, only when phase 1 gives `k1 > 0` (via `load_routes`; not read when phase 1 returns 100 or 0) | **read**: `PATH_DAYS` streamed in `PATH_ID` order, until the first path with base days `> countdown` |
| `POST /api/odds` with `countdown < min_total_days` | view | not accessed | not accessed | `META` only |
| `POST /api/odds` with an invalid payload | view | not accessed | not accessed | not accessed |
| Tests | fixtures | read-only (`fixtures/`) | written into a temp file | same |

Rules:
- All writes happen only in `populate()`, in one transaction for all three tables, so a reader never sees a mix of old and new data. A failed populate rolls back and keeps the previous data.
- Request handlers open the app DB read-only (`file:...?mode=ro`), one short-lived connection per request, and never write.
- The source database is read in exactly one place (`populate()`) and never opened for writing.
- `PATH_DAYS` depends on `ROUTES`, `departure`, `arrival` and `autonomy`; if the config changes, `populate()` must be re-run.

**Contents for the provided database** (`input/millennium-falcon.json`: autonomy 6, Tatooine → Endor)

`input/universe.db`, table `routes` (declared in lowercase; SQLite table names are case-insensitive, so `ROUTES` queries work). Five rows, copied as is into the app `ROUTES`:

| ORIGIN | DESTINATION | TRAVEL_TIME |
|---|---|---|
| Tatooine | Dagobah | 6 |
| Dagobah | Endor | 4 |
| Dagobah | Hoth | 1 |
| Hoth | Endor | 1 |
| Tatooine | Hoth | 6 |

The graph has 4 planets and 5 routes, and exactly four simple paths from Tatooine to Endor (ordered by `BASE_DAYS`; not a table, derived from `PATH_DAYS`):

| PATH_ID | Path | Jump days | Forced refuels | BASE_DAYS |
|---|---|---|---|---|
| 1 | Tatooine → Hoth → Endor | 6 + 1 = 7 | 1 (at Hoth: 0 fuel left) | 8 |
| 2 | Tatooine → Dagobah → Hoth → Endor | 6 + 1 + 1 = 8 | 1 (at Dagobah) | 9 |
| 3 | Tatooine → Dagobah → Endor | 6 + 4 = 10 | 1 (at Dagobah) | 11 |
| 4 | Tatooine → Hoth → Dagobah → Endor | 6 + 1 + 4 = 11 | 1 (at Hoth) | 12 |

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

Waits are not stored: they depend on the request (hunters, countdown). Only the base schedule is stored, including the forced refuel days. A request may still refuel earlier or wait (found by phase 2), so `PATH_DAYS` describes one possible schedule, not the best one.

`META.MIN_TOTAL_DAYS = 8`, so any `countdown` below 8 returns 0 without reading the paths. Note that path 2's 9 days are base days only; the extra wait day in challenge example 4 (countdown 10) is request-driven and is not stored.

### B4. Pathfinding (`odds_core.pathfinder`, shared with the CLI)
Signature (same as L3): `get_encounters(config, paths, load_routes, empire) -> int | None` (the minimal encounter count `k`, `None` = unreachable; the odds are then `compute_odds(k)`), using only `odds_core.models` types. `paths` are the stored paths (phase 1). `load_routes() -> list[Route]` returns the app `ROUTES` (phase 2, which builds the two-way adjacency from them with `build_neighbours`); it is a callable so that it is called only when phase 2 runs (`k1 > 0`): when phase 1 gives 0 encounters (100%) or finds no feasible path (0%), `ROUTES` is never read. The backend passes `db.load_routes`, which reads `ROUTES` from the app DB; the CLI passes one that returns its in-memory routes. The function itself applies the `BASE_DAYS <= countdown` filter (the backend may additionally pre-filter in SQL); if no path is left, the arrival cannot be reached in time and it returns `None`. It has no `min_total_days` input and never computes it (that would mean reading every streamed path first). The `min_total_days` early exit is done by the backend view, with the `min_total_days` that `load_config()` reads before the paths, so `get_encounters` is not called at all when `countdown < min_total_days`. The CLI does not call `get_encounters`: `get_encounters_on_graph` checks `dist[departure] > countdown` (unreachable) before its search.

#### At init: base duration of a path
Simulate the path with the tank full at `departure`: for each leg of `t` days, if `t > fuel` refuel first (+1 day, fuel back to `autonomy`), then jump (`+t` days, `fuel -= t`). Refuelling only when the next leg does not fit gives the fewest possible refuels, so `BASE_DAYS` is the fastest possible time for that path, with no waiting and ignoring hunters. For Tatooine → Hoth → Endor: leg 6 (fuel 6 → 0), leg 1 needs a refuel (+1), then 1 → `6 + 1 + 1 = 8`. The simulation also records each day the ship is on a planet (day 0 on `departure`, each arrival day, each refuel day): Tatooine 0, Hoth 6, Hoth 7 (refuel), Endor 8. These are the `PATH_DAYS` rows.

#### At request time: two phases
The request is answered in two phases. Phase 1 is fast and uses only the stored paths; it gives a good answer and an upper bound. Phase 2 searches the whole graph, including detours and loops, but only for something **better** than phase 1, so it is usually short. Together they always return the maximum probability (the exact minimum `k`).

**Common rules (both phases).** Hunters are indexed once per request as `hunters = {(planet, day)}`. The ship starts at `departure` on day 0 with a full tank, with `1` encounter if `(departure, 0)` is a hunter cell, else `0`. Moves:
- **wait**: stay one day, fuel unchanged;
- **refuel**, if `fuel < autonomy`: stay one day, fuel back to `autonomy` (e.g. 0 → 6 on Hoth). No encounter cost of its own;
- **jump** over a route of `t` days, if `t <= fuel`: `day + t`, `fuel - t`;
- a move is dropped if the new day is after `countdown`. It adds `+1` encounter if the ship ends the day on a hunter cell `(planet, day)`: arriving, refuelling or waiting all count, so waiting on Hoth on days 6 and 7 (both hunter days) is 2 encounters.

**Phase 1: stored paths (fast).** Paths are **streamed** from the database, not loaded: one cursor on `PATH_DAYS ORDER BY PATH_ID, DAY`, grouped by `PATH_ID`, so only one path is in memory at a time; reading stops at the first path with base days `> countdown` (cheapest first, so every following one is slower) or as soon as `k1 = 0`. `load_paths` raises if the base days ever decrease, rather than silently miss paths. For each path (cheapest first), **first count the base-schedule encounters**: the number of its `PATH_DAYS` rows whose `(PLANET, DAY)` is a hunter cell. The base schedule fits the countdown (`BASE_DAYS <= countdown`), so it is a real plan and the count is an upper bound for this path: if it is 0, return `100` immediately; otherwise `k1 = min(k1, count)`. No waits or early refuels are tried on the stored paths: phase 2 covers them (see `docs/phase-1-decision.md` for the measurements behind this).
- If no path is feasible (`k1` undefined), return `0`. Phase 2 cannot help: any walk that reaches the arrival in time contains a simple path that is at least as fast (cutting out a loop removes days and never needs more refuels), so feasibility is fully decided by the stored paths.
- If `k1 = 0`, return `100` immediately; nothing can beat it.
- Stop looping over paths as soon as some path gives `k1 = 0`.
- If the start already costs `k1` encounters (hunters on `departure` on day 0), return `k1`: phase 2 cannot do better.

**Phase 2: full search for detours (only when `k1 > 0`; it can only improve the odds found by phase 1).** `neighbours` (and `dist`) are built here, from the routes returned by `load_routes()`. Run the architecture's time-expanded search over states `(planet, day, fuel)` on the whole graph: jumps may go to **any** neighbour, so detours, loops (e.g. X → Y → Z → X) and parallel routes are all covered. `neighbours[p]` is the list of `(q, t)` reachable from `p`; routes can be flown both ways, so each app `ROUTES` row adds **two** entries, `neighbours[ORIGIN] += (DESTINATION, t)` and `neighbours[DESTINATION] += (ORIGIN, t)` (the order of `ORIGIN` / `DESTINATION` in a row has no meaning); parallel routes are all kept, never collapsed to the shortest (a longer route can be better, because time in hyperspace meets no hunter).
- Priority queue ordered by `(encounters, day)`; skip a popped state if a better cost is already recorded for it; stop at the first popped state on `arrival`.
- **Bound from phase 1:** never push a state with `encounters >= k1`, because it cannot beat phase 1. With small `k1` this cuts the search to a thin band of states.
- **Countdown check:** never push a state with `day + dist[planet] > countdown`, where `dist[p]` = shortest travel days from `p` to the arrival ignoring fuel (one plain Dijkstra over the planets from `arrival`, computed per request from the same two-way `neighbours`; it never overestimates, so it never drops a state that could still finish in time).
- If the queue empties without reaching the arrival, phase 1 was already optimal.

**After the last hunter day (phase 2).** Let `H` = the largest hunter day that is `<= countdown` (`-1` if there is none). After day `H` no encounter can happen any more, so the work after `H` is only "can the ship still arrive in time?":
- Phase 2: after `H` the state key drops the day: for each `(planet, fuel, encounters)` only the earliest day is kept, and waits are not generated (they cannot help). This is a hunter-free shortest-time search on `planets × (autonomy + 1)` states, so it does not grow with `countdown`.
The work is therefore bounded by `H` (at most the largest hunter day), not by `countdown`: a request with `countdown = 100000` and hunters only in the first 10 days costs about the same as `countdown = 10`.

**Result:** `get_encounters` returns `k = min(k1, k2)`; `compute_odds(k)` turns it into the odds `100 * 0.9**k` (rounded, L3a).

**Why this is exact.** Phase 2 is the full search over every possible walk, restricted only by two rules that cannot remove the optimum: states that already have `k1` encounters or more cannot improve on the answer we already hold, and `dist` is a lower bound on the remaining time. Phase 1 only provides the starting answer and the bound.

**Example, the triangle case (from the review).** Routes P0–X, X–P3, X–Y, Y–Z, Z–X (1 day each), autonomy 10, countdown 5, hunters on P0 days 1–5, P3 days 1–4, X days 2 and 3, Y day 3, Z day 2. Phase 1 (the base schedule of path P0 → X → P3) finds `k1 = 1` (90%). Phase 2 then looks only for 0-encounter walks and finds P0 (day 0) → X (1) → Y (2) → Z (3) → X (4) → P3 (5), all clean: `k = 0`, 100%.

Sizes (`H` = last hunter day `<= countdown`, see above; with no hunters `H = -1`): phase 1 is one hunter lookup per `PATH_DAYS` row; phase 2 is at most `planets × (H + 1) × (autonomy + 1)` states up to day `H`, plus at most `planets × (autonomy + 1) × k1` after it (the day is dropped from the state key, the encounter count `< k1` is kept), in practice far fewer because of the `k1` bound. The cost depends on the last hunter day, not on `countdown`.

Checked by hand against the challenge examples (Hoth hunters on days 6, 7, 8):

| Example | countdown | Best path | Result |
|---|---|---|---|
| 1 | 7 | none (`min_total_days` is 8) | 0 |
| 2 | 8 | phase 1, path 1: Hoth day 6 (hunter), refuel day 7 (hunter), Endor day 8; `k1 = 2`. Phase 2 finds nothing with fewer than 2 encounters; k = 2 | 81 |
| 3 | 9 | phase 1, path 2: Dagobah day 6, refuel day 7, Hoth day 8 (hunter), Endor day 9; `k1 = 1`. Phase 2 finds no 0-encounter walk; k = 1 | 90 |
| 4 | 10 | phase 1, path 2: Hoth day 8 (hunter); `k1 = 1`. Phase 2 finds a 0-encounter plan with waits, e.g. wait on Tatooine day 1, Dagobah day 7, refuel 8, Hoth day 9, Endor day 10; k = 0 | 100 |

Other notes:
- Edge cases: `departure == arrival` (the single path has one stop and the ship has arrived on day 0: the result is `100` if `departure` has no hunters on day 0, else `90` (one encounter). With hunters on day 0, phase 1 gives `k1 = 1` and the start already has 1 encounter (`>= k1`), so `get_encounters` returns 1 without running phase 2), duplicate hunters (deduped by the set), hunter days beyond the countdown (ignored), a path that is never feasible within `countdown` (skipped).

### B5. API
- `POST /api/odds` → `OddsView(APIView)`:
  - Validation (in `odds_core.parse_empire`, shared with the CLI): `countdown` int, `0 <= countdown <= 100000`; `bounty_hunters` list of at most `10000` entries, each `{planet: non-empty str, day: int ≥ 0}` (empty list allowed, missing key → 400). "int" means a real JSON integer: booleans (`true` passes Python's `isinstance(x, int)`) and floats such as `7.0` are rejected. Hunter days greater than `countdown` are accepted and ignored. Limits are module constants (`MAX_COUNTDOWN`, `MAX_BOUNTY_HUNTERS`), so the backend, the CLI and the frontend use the same values.
  - Request body size capped by Django's `DATA_UPLOAD_MAX_MEMORY_SIZE` (default 2.5 MB is enough for 10,000 hunters); a larger body gets 413 `{"errors": {"": "request body too large (at most 2.5 MB)"}}`.
  - 200 `{"odds": 81}`; 405 for other methods (with `Allow`); 415 `must be sent as application/json` for another content type; JSON nested too deeply is invalid JSON (400), not a 500.
  - **400 body, one shape for every client error:** `{"errors": {"<field path>": "<message>", ...}}`, keyed by the paths `parse_empire` produces, all problems at once. Examples: `{"errors": {"bounty_hunters[1].day": "must be an integer", "countdown": "must be at most 100000"}}`; a body that is not valid JSON (DRF `ParseError`) or not a JSON object gives `{"errors": {"": "invalid JSON"}}` / `{"errors": {"": "must be a JSON object"}}` (empty path = the whole body). A small DRF exception handler maps `ParseError` and `UnsupportedMediaType` into this shape, so the frontend only ever parses one format.
  - **500** (unexpected): `{"errors": {"": "internal error"}}`, details only in the server log.
  - `odds` is the value of `odds_core.compute_odds(k)`, sent as a JSON number, so the API and the CLI always report the same value.
- `GET /api/healthz` → `HealthView`: 200 `{"status": "ok"}` when the app DB can be read, else 503 `{"errors": {"": "not ready"}}` (container probes).
- Every other URL: 404 `{"errors": {"": "not found"}}` (a catch-all route), so clients never get an HTML page.
- URL: exactly `POST /api/odds`, no trailing slash (`path("odds", ...)` under `api/`, `APPEND_SLASH = False`), so `/api/odds/` is a 404 and never behaves differently; every API route is under `/api/`, so the proxies forward exactly that prefix.

### B6. Tests (Django `SimpleTestCase`, or pytest without the `django_db` marker)
There is no Django database (`DATABASES = {}`), so `TestCase` / `TransactionTestCase` cannot be used: they try to create a test database and fail. Tests that need the app DB point `APP_DB_PATH` at a temporary file and call `populate()` themselves.
The algorithm tests (paths, base days, both phases, examples, random graphs, reference comparison) are in `odds-core/tests` (L4). The backend only tests its own layer:
- `populate()`: the challenge database gives the `ROUTES`, `PATH_DAYS` (18 rows) and `META` (`MIN_TOTAL_DAYS` 8) listed in B3; a self-loop row, a duplicate row (same and reversed order) and a source row with `TRAVEL_TIME > autonomy` are each skipped and absent from the app tables; running twice gives the same rows; `input/universe.db` is unchanged.
- `db` reads: what `populate()` wrote reads back into the same `odds_core` objects `cheapest_paths` returned (round trip).
- API: every 400 has exactly the `{"errors": {...}}` shape (including invalid JSON and wrong content type); several problems in one payload are all reported; valid payload, missing fields, negative day, wrong types (`true`, `7.0`, strings), `countdown` above 100,000, more than 10,000 hunters, non-JSON body; `countdown < min_total_days` returns 0 without any DB access; the API and the CLI give the same odds on the four examples.
- Startup: `ODDS_SKIP_INIT`; failure on missing tables or a bad config; `populate()` drops and recreates tables; two concurrent `populate()` calls both succeed thanks to `busy_timeout`.

**Implemented** (`backend/odds/tests/test_api.py`, `python manage.py test`, line coverage 86%): the four examples, no hunters, countdown below `min_total_days`, `fixtures/triangle_loop` (phase 2); invalid Empire data (all problems reported), not a JSON object, invalid JSON, JSON nested too deeply, wrong content type, body too large, wrong method, unknown URLs; `/api/healthz` ready and not ready; `manage.py init_odds` and a bad config. **Not implemented yet:** the `populate()` table contents and round trip, skipped source rows, `ODDS_SKIP_INIT`, concurrent `populate()`.

### B7. Done criteria
`python manage.py test` green; server starts using `backend/input/` with no extra setup; `curl -X POST localhost:8000/api/odds -H 'Content-Type: application/json' -d @../fixtures/examples/example3/empire.json` (with `MILLENNIUM_FALCON_CONFIG` pointing at `../fixtures/examples/millennium-falcon.json`) returns `{"odds": 90}`; server refuses to start with a bad config.

---

## Frontend (Angular 22)

### F1. Cleanup & setup
1. Remove `crisis-list` and `heroes-list` components/specs and their routes.
2. Add `provideHttpClient(withFetch())` to `app.config.ts`.
3. The app always calls the relative URL `/api/odds`. Dev: `proxy.conf.json` (`/api/` → `http://localhost:8000`) wired in `angular.json` `serve.options.proxyConfig`.
4. Production: keep the Angular SSR server (`src/server.ts`, Express) and make it forward `/api/` to Django, registered **before** the Angular request handler: `createProxyMiddleware({ target: process.env['API_URL'], pathFilter: '/api/' })` (`http-proxy-middleware`; `API_URL` e.g. `http://backend:8000`). The SSR server never calls the API itself while rendering: the page only calls `/api/odds` from the browser after a file is chosen. File reading (`File.text()`) runs only in event handlers, so it never runs server-side. Test: a request to the SSR server's `/api/odds` reaches a stub backend unchanged (method, body, status, `errors` body on 400).

### F2. Structure
Route `/` → `OddsPageComponent` (standalone, lazy-loaded or eager, only one route). Keep it small:

```
src/app/
  odds/
    odds-page.ts|html|css|spec.ts     # container: upload + call + result
    empire.model.ts                    # Empire / BountyHunter interfaces + parse/validate fn
    odds.service.ts                    # POST /api/odds
  core/
    api-error.ts                       # maps an HTTP error to the messages shown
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

All fixtures live in one folder at the repository root, `fixtures/`, shared by the library, CLI and backend tests (backend tests point the `CONFIG_PATH` setting at them). Each case is a folder with `millennium-falcon.json`, `universe.db` (same `routes` schema as `backend/input/universe.db`), `empire.json`, `expected.json` and a short `README.md`:
- `fixtures/examples/`: the four challenge examples (one shared `millennium-falcon.json` and `universe.db`, plus `example1..4/empire.json` and their expected values). All four are **created** (expected 0, 81, 90, 100; each `expected.json` also lists the challenge's plan(s)) and verified with a throwaway reference search.
- `fixtures/triangle_loop/` (**created**): the multi-hop loop case from the review. Expected odds 100; phase 1 alone gives 90. Verified with a throwaway reference search.
- `fixtures/performance/`: generated datasets for the performance suite (corner cases, dense graphs, large graphs up to 500,000 planets), described in `datasets.json` and produced by `generate.py`.

## Suggested order & milestones

All done.

| # | Milestone | Deliverable |
|---|---|---|
| 1 | L1-L4 | `odds_core` with tests: algorithm correct on the 4 examples and the random graphs |
| 2 | C1-C3 | `give-me-the-odds` prints the right odds for the 4 examples |
| 3 | B1-B6 | Startup init, app DB and `POST /api/odds` working with curl, same results as the CLI |
| 4 | F1-F3 | Upload page talking to the backend through the proxy |
| 5 | F4 | Frontend tests |
| 6 | Polish | README run instructions (library, CLI, backend, frontend), fixtures, `.gitignore` for `db.sqlite3` |

## Risks / open questions

- **Multiple startups / workers:** solved for now by building the app DB into the image (B2): pods and workers only read. The target production layout (init container + shared volume, needed to update data without rebuilding the image and to run on several nodes) is described in `docs/prod_architecture.md`.
- **Docker/deploy (done):** `backend/Dockerfile.production` uses the repository root as build context (with a `.dockerignore`), installs `odds-core`, runs `python manage.py init_odds` at build time, sets `ODDS_SKIP_INIT=1` and starts gunicorn. `backend/Dockerfile` is the dev image (`runserver`, used by Docker Compose).
- **`backend/.git` (done):** the broken gitlink was removed; the whole project is one repository.
- **Route changes:** the app DB is built at image build time, so a change to `input/` (routes or config) needs a new image. Requests take the config from `META`, not from the JSON, so they always match the stored paths; a runtime config override without a rebuild is not picked up (the image skips `populate()`).
- **Fuel/day interaction on arrival:** arrival on a hunter day counts as an encounter even on Endor; consistent with the challenge ("arriving on a planet on a day it has bounty hunters").
- **Number of paths:** simple paths grow exponentially with graph size (worst case, complete graph: 109,601 between two planets of 10, about 9.9 million for 12). The soft cap (B2) bounds what is stored and keeps the result exact (phase 2), but not the DFS time: it prunes only once the heap is full. Measured: `init_odds` takes 4.5 s on 60 planets but did not finish within 30 minutes on 10,000 planets, nor within 40 minutes on 100,000 (over 5 GB), while the CLI's whole-graph search answers in about 3.2 s on 500,000 planets. For large graphs the backend should skip the stored paths and run `get_encounters_on_graph`, as the CLI does.
