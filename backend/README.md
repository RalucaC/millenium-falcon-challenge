# backend

The Django + DRF API: `POST /api/odds` returns the odds for the posted Empire data. 
The algorithm comes from the [`odds-core`](../odds-core/README.md) library.

## API

Every route is under `/api/`. Request and response bodies are JSON.

### `POST /api/odds`

The odds that the Millennium Falcon reaches the destination in time, for the posted Empire data. The universe (routes, autonomy, departure, arrival) is the server's, from [`input/`](input/).

```bash
curl -X POST http://localhost:8000/api/odds \
  -H "Content-Type: application/json" \
  -d '{"countdown": 8, "bounty_hunters": [{"planet": "Hoth", "day": 6}, {"planet": "Hoth", "day": 7}]}'
```

| Field | Type | |
|---|---|---|
| `countdown` | integer, 0 to 100000 | Days before the Death Star destroys the destination |
| `bounty_hunters` | list (at most 10000) of `{"planet": string, "day": integer ≥ 0}` | Where bounty hunters are, and on which day |

| Status | Body |
|---|---|
| 200 | `{"odds": 81}`: a percentage, 0 to 100 |
| 400 | `{"errors": {"countdown": "must be at least 0", "bounty_hunters[0].day": "is required"}}`: one message per invalid field. The key `""` is the whole request (e.g. invalid JSON) |
| 413 | `{"errors": {"": "request body too large (at most 2.5 MB)"}}` |
| 415 | `{"errors": {"": "must be sent as application/json"}}` |
| 500 | `{"errors": {"": "internal error"}}`: details in the server log only |

### `GET /api/healthz`

Readiness probe: `200 {"status": "ok"}` when the server can answer `POST /api/odds`, else `503 {"errors": {"": "not ready"}}`.

Any other URL gets `404 {"errors": {"": "not found"}}`, and a wrong method `405` with an `Allow` header. Errors are always JSON, never an HTML page.

## Run it locally

### With Python
```bash
python3.12 -m venv ../.venv
../.venv/bin/pip install -r requirements.txt       # app (hash-checked lock)
../.venv/bin/pip install -r requirements-dev.txt   # dev tools
../.venv/bin/pip install -e ../odds-core

../.venv/bin/python manage.py runserver
# builds db.sqlite3 from input/ on start, then serves http://localhost:8000/api/odds
```

### With Docker compose
`docker compose up --build backend` from the repository root (runserver; code changes reload).

## Startup: the app database

Requests never read the server inputs directly. They read the **app database** (`db.sqlite3`), which is built from them once, before the server serves anything.

**Inputs** ([`input/`](input/)):

- `millennium-falcon.json`: autonomy, departure, arrival, and `routes_db` (the path of the routes database, relative to this file).
- `universe.db`: the routes database (`ROUTES`: origin, destination, travel time). Opened read-only.

**When it is built:**

- **Local run** (`manage.py runserver`, Docker Compose): at every start, by [`mysite/wsgi.py`](mysite/wsgi.py) → `odds.startup.start()` → `odds.loader.populate()`.
- **Image** ([`Dockerfile`](Dockerfile)): once, at build time (`python manage.py init_odds`). The image sets `ODDS_SKIP_INIT=1`, so the server only reads the file. Changing [`input/`](input/) means rebuilding the image.
- **By hand:** `../.venv/bin/python manage.py init_odds`.

**What the setup does:**

1. Reads the config and the routes. It drops self-loops and routes longer than the autonomy, and skips duplicates with a warning. Invalid inputs raise `ImproperlyConfigured`, so the server does not start half-configured.
2. Computes the cheapest simple paths from departure to arrival (at most 10,000), ordered by `BASE_DAYS`: the travel days plus the forced refuel days, with no waiting.
3. Drops and recreates all the tables and writes them in one transaction.

**Tables:**

| Table | Role |
|---|---|
| `META` | One row: the config the database was built from (`AUTONOMY`, `DEPARTURE`, `ARRIVAL`), `MIN_TOTAL_DAYS` (the fastest path's days; `NULL`: no path), the SHA-256 of `universe.db` and the build time. Requests take the config from here, not from the JSON, so they always match the stored paths. `GET /api/healthz` reads it to decide whether the server is ready |
| `ROUTES` | The cleaned routes (`ORIGIN`, `DESTINATION`, `TRAVEL_TIME`). Read only by phase 2 (below) |
| `PATH_DAYS` | Every stored path, as its base schedule: the planet the ship is on (`PLANET`) on each `DAY` (departure, every arrival, every refuel day). `PATH_ID`s are cheapest first. A path's base days are its last `DAY` (the arrival), and a refuel day repeats the previous planet. Matched against the bounty hunters to count encounters |

**How a request uses it** (`POST /api/odds`):

1. `META`: if the countdown is below `MIN_TOTAL_DAYS`, the answer is 0.
2. **Phase 1:** streams `PATH_DAYS` in `PATH_ID` order (the primary key: no sort), one path at a time, and counts the encounters on each base schedule. It stops at the first path slower than the countdown, or at 0 encounters.
3. **Phase 2:** only when waiting or detours could avoid more bounty hunters. It searches the whole route graph (`ROUTES`), looking only for results better than phase 1's.

Requests open the database read-only (`mode=ro`), so any number of workers can share the file. `ODDS_APP_DB` changes its location (the Compose dev image puts it in `/tmp`).


## Configuration

Two settings modules, chosen with `DJANGO_SETTINGS_MODULE`, share [`mysite/settings/base.py`](mysite/settings/base.py):

- `mysite.settings.development`: for dev environments (local runs, Docker Compose).
- `mysite.settings.production`: for prod environments (see [`k8s/production/`](../k8s/production/README.md)).

## Tests and coverage

API tests in [`odds/tests/`](odds/tests/). They build the app database from the fixtures in a temporary folder, so they never
touch `db.sqlite3`:
- the four challenge examples, no hunters, countdown too short;
- [`fixtures/triangle_loop`](../fixtures/triangle_loop) (phase 2 needed);
- invalid requests: invalid Empire data, invalid JSON, wrong content type, body too large, wrong method, unknown URL;
- `GET /api/healthz` ready and not ready;
- `manage.py init_odds` and an invalid server config.

### Run the tests

Set up the virtualenv once, as in [Run it locally](#with-python) ([`requirements-dev.txt`](requirements-dev.txt) brings `coverage`).
Then, from [`backend/`](./):

```bash
../.venv/bin/python manage.py test                     # all tests
```

The suite runs in well under a second. The tests use Django's test runner (no pytest needed) and
`mysite.settings.development`, like [`manage.py`](manage.py).

### Line coverage

```bash
../.venv/bin/python -m coverage run manage.py test   # run the tests, record coverage in .coverage
../.venv/bin/python -m coverage report               # per-file table, with the missing lines
../.venv/bin/python -m coverage html                 # browsable report in htmlcov/index.html
```

Coverage is configured in [`pyproject.toml`](pyproject.toml). 
Current line coverage: **86%**.

## Lint, format and type check

The tools come from [`requirements-dev.txt`](requirements-dev.txt) and are configured in [`pyproject.toml`](pyproject.toml):

```bash
../.venv/bin/ruff check .            # lint (pycodestyle, pyflakes, imports, bugbear, Django, security, ...)
../.venv/bin/ruff format .           # format (use --check to only report)
../.venv/bin/mypy .                  # type check, strict, with the Django and DRF plugins
```

All three must pass before a commit. `ruff check --fix .` applies the safe fixes. mypy reads
[`odds-core`](../odds-core) from [`../odds-core/src`](../odds-core/src) and checks it too (it also has its own lint pass, see [`odds-core/README.md`](../odds-core/README.md)).

## Dependencies

- [`requirements.in`](requirements.in): the direct dependencies, with version ranges. **Edit this file.**
- [`requirements.txt`](requirements.txt): the lock file generated from it, with exact versions and hashes for every package (including indirect ones). **Never edit it by hand.** The Docker image installs it with `pip install --require-hashes`.
- [`requirements-dev.txt`](requirements-dev.txt): the dev tools (ruff, mypy and its stubs, pip-tools), edited by hand. Exact versions, so everyone gets the same lint and type-check results, but no hashes and no lock: they never reach the Docker image. To upgrade a tool, change its version there.

The lock is generated with [pip-tools](https://pip-tools.readthedocs.io/) (in [`requirements-dev.txt`](requirements-dev.txt)). Use Python 3.12, the version of the Docker image, so the lock matches what the image installs.

### Regenerate the lock after editing [`requirements.in`](requirements.in)

```bash
../.venv/bin/pip-compile --generate-hashes --strip-extras requirements.in
```

Versions already in [`requirements.txt`](requirements.txt) are kept as long as they still match the ranges in [`requirements.in`](requirements.in).

### Upgrade to the newest versions the ranges allow

```bash
# every package
../.venv/bin/pip-compile --generate-hashes --strip-extras --upgrade requirements.in
