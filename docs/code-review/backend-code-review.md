# Backend Code Review

Review of the Django backend (`backend/`) for correctness, production readiness and code
quality / readability. Reviewed at commit `4546b73` (2026-10-22). No fixes applied yet: every item
below is open unless marked otherwise.

**Fixed since the review:** P1 (production settings); P2 (Django 5.2 LTS); B2, B3, B4 (every error is JSON); P5 (health check); P6, P10 (pinned, hash-checked dependencies and base image); P13 (one Dockerfile content); B6, Q3–Q7, Q9, Q10 (lint, format, strict typing, code quality). Follow-up work is tracked in [`docs/todo.md`](../todo.md).

**Scope.** `backend/` in full (settings, URLs, WSGI/ASGI, the `odds` app, the Dockerfile,
`requirements.txt`). The algorithm in `odds-core` is reviewed in
[`docs/algorithm-review.md`](../algorithm-review.md). Here it is read only where the Django layer
relies on it (`parse_empire`, `get_encounters`, `cheapest_paths`, `compute_odds`).

## Summary

The backend serves one endpoint, `POST /api/odds`. At build time `manage.py init_odds` turns
`input/millennium-falcon.json` and `input/universe.db` into a read-only app database
(`db.sqlite3`) holding the cheapest simple paths. At startup each worker loads a few constants
(`load_universe`). Each request validates the Empire data, streams the stored paths and computes
the odds.

**The core design is sound and the results are correct.** The four challenge examples return
0 / 81 / 90 / 100 through the real server, the rebuild is atomic, and each request reads one
consistent snapshot (see [Already right](#6-already-right)). The weak points are around the
edges:

- **No tests.** `backend/` has none and `odds-core/tests/` is an empty folder. The plan
  (B6, L4) lists them, but none are committed.
- **Not production-ready yet.** `DEBUG = True`, a hard-coded `SECRET_KEY`,
  `ALLOWED_HOSTS = ["*"]`. (Django 4.2, end of life since April 2026, is now upgraded to 5.2 LTS: P2.)
- **Error contract gaps** (B2–B4 now fixed). The API promises one JSON error shape, but oversized bodies and
  deeply nested JSON give a 500 "internal error" with a full traceback logged at ERROR, and
  unknown URLs return Django's HTML debug page.
- **A stale app database goes undetected.** `SOURCE_SHA256` is stored but never checked, so the
  server can serve paths built from an older `universe.db`.

| Area | Status |
|---|---|
| Correctness of results | ✅ 4/4 challenge examples correct through the HTTP API |
| Bugs | 9 found: 2 medium, 7 low (all in edge or error paths) |
| Tests | ❌ none (backend and `odds-core`) |
| Production settings | ✅ env-based `DEBUG` / `ALLOWED_HOSTS` / `SECRET_KEY`, Django 5.2 LTS |
| Operations | 🟡 non-root image, prebuilt DB; no health check, fixed gunicorn config, unpinned deps |
| Code quality | ✅ ruff (lint + format) and strict mypy pass; 🟡 Q1 rename in `odds-core`, Q2 (with B1) |

Legend: ✅ good · ⬜ open · 🟡 partly done or accepted · ❌ missing

## How this was checked

- Read every file in `backend/` and the parts of `odds-core` it calls.
- Ran the production server locally:
  `ODDS_SKIP_INIT=1 gunicorn mysite.wsgi:application --workers 2 --no-control-socket`.
  Then sent the four challenge examples and a set of edge cases with `curl` (results quoted
  below).
- `python manage.py check --deploy`: 5 warnings (W001, W002, W003, W009, W018).
- Installed versions: Python 3.12.3, Django 4.2.30, DRF 3.17.2, gunicorn 26.2.0.

---

## 1. Bugs found

Severity: **High** = wrong result or broken flow a client can hit · **Medium** = real defect with
limited impact · **Low** = edge case, latent issue or misleading error.

| # | Severity | Problem | Suggested fix | |
|---|---|---|---|---|
| B1 | Medium | A stale app DB is not detected: `load_universe` compares only autonomy/departure/arrival, not `SOURCE_SHA256` or `MAX_PATHS`, so wrong odds are possible ([details](#b1-stale-app-database)) | Compare `SOURCE_SHA256` with the hash of the current `routes_db`, and `MAX_PATHS` with the setting; fail with `ImproperlyConfigured` on a mismatch | ⬜ |
| B2 | Medium | A body over `DATA_UPLOAD_MAX_MEMORY_SIZE` (2.5 MB) returns **500** `internal error` and logs a full traceback at ERROR. Verified with 2.6 MB and 30 MB bodies | **Done:** `common/errors.py` maps `RequestDataTooBig` to **413** `{"errors": {"": "request body too large (at most 2.5 MB)"}}` and logs one WARNING line (the size), no traceback | ✅ |
| B3 | Low | Deeply nested JSON (`[[[[…]]]]`) raises `RecursionError` in the parser, so the client gets **500** plus a logged traceback instead of 400 "invalid JSON". Verified | **Done:** `common/parsers.py` subclasses DRF's `JSONParser` and turns `RecursionError` into `ParseError`, so 400 "invalid JSON". Done in the parser, not the handler, so a `RecursionError` from a real bug elsewhere is still a 500 | ✅ |
| B4 | Low | Errors outside DRF views are HTML, not the `{"errors": …}` shape. `GET /api/nope` and `POST /api/odds/` return Django's debug 404 page today (it lists the URL patterns), and a plain HTML 404/500 once `DEBUG = False` | **Done:** a last catch-all route in `mysite/urls.py` returns the JSON 404 for every unknown URL, with `DEBUG` on or off (`handler404` alone only works with `DEBUG` off); `handler400` / `handler500` return the JSON body too | ✅ |
| B5 | Low | `common.errors.exception_handler` replaces DRF's default handler completely, so Django's `Http404` / `PermissionDenied` are no longer turned into 404/403. They would become 500 "internal error". Nothing raises them today, so this is latent | Call `rest_framework.views.exception_handler` first and reshape its response, or convert `Http404` / `PermissionDenied` explicitly | ⬜ |
| B6 | Low | `Reader.paths` uses a plain `zip(stops, days)`: if one stream is shorter, the remaining paths are dropped silently. The `PATH_ID` check only catches misaligned IDs | **Done (found again by ruff B905):** `zip(stops, days, strict=True)` | ✅ |
| B7 | Low | `open_reader` runs `COMMIT` in a `finally`, and `populate` runs `ROLLBACK` in an `except`. If that statement fails (e.g. SQLite already rolled back after `SQLITE_FULL`), its error replaces the original one | Wrap the cleanup statement in its own `try`, or check `connection.in_transaction` first | ⬜ |
| B8 | Low | `populate(max_paths=0)` silently uses the default (`max_paths or settings.ODDS_MAX_PATHS`). A non-numeric `ODDS_MAX_PATHS` crashes at settings import with a bare `ValueError`, and `0` or negative only fails later inside `cheapest_paths` | `if max_paths is None`; validate `ODDS_MAX_PATHS >= 1` in settings with a clear `ImproperlyConfigured` | ⬜ |
| B9 | Low | `load_universe` calls `load_config`, which requires `routes_db` to exist at **runtime**, but the server never reads it at runtime. The source DB must ship with every server, which conflicts with the target layout in `prod_architecture.md` | Validate only the JSON at runtime (e.g. a `check_routes_db=False` flag); keep the full check in `init_odds` | ⬜ |

### B1. Stale app database

`META` records `SOURCE_SHA256`, `MAX_PATHS`, `TRUNCATED`, `GENERATION` and `BUILT_AT`, but
`load_universe` checks only three config fields. Two ways to end up serving wrong odds:

1. `universe.db` changes (new or edited routes) while `db.sqlite3` is not rebuilt. This happens
   with `ODDS_SKIP_INIT=1` locally, or with the init-job/volume layout in `prod_architecture.md`.
   The server starts with no warning and answers from the old paths.
2. `ODDS_MAX_PATHS` changes. Results stay correct (phase 2 compensates for missing paths), but
   performance no longer matches the configuration.

In the Docker image the DB is rebuilt on every image build, so the current deployment is not
affected. The risk appears as soon as the DB and the inputs are deployed separately, which is the
documented target. Hashing a small `universe.db` at startup costs very little.

---

## 2. Production readiness

| # | Priority | Problem | Suggested fix | |
|---|---|---|---|---|
| P1 | High | `DEBUG = True`, hard-coded `SECRET_KEY`, `ALLOWED_HOSTS = ["*"]` (`check --deploy` W009, W018). **Also: `ALLOWED_HOSTS` is never enforced**, whatever its value: only `CommonMiddleware`, `CsrfViewMiddleware` or `SecurityMiddleware` call `request.get_host()`, and there is no middleware (verified: `Host: evil.example` is answered with `DEBUG = False` and `ALLOWED_HOSTS = ["localhost"]`) | **Done:** `DJANGO_DEBUG` (default **off**), `DJANGO_ALLOWED_HOSTS` (default `localhost,127.0.0.1,backend`; GWS sets `.getwebstack.dev` in `gws.json`) and `DJANGO_SECRET_KEY` (random per process when unset: nothing signs data today). `CommonMiddleware` now enforces `ALLOWED_HOSTS`: a foreign `Host` gets the JSON 400. `check --deploy` is clean; W003/W004/W008 are silenced with the reason in `settings.py` (no cookie auth; TLS ends at the edge). Left: the production value of `DJANGO_ALLOWED_HOSTS` and the k8s probe `Host` header, in `todo.md` | ✅ |
| P2 | High | **Django 4.2 is end of life** (LTS support ended April 2026), and `requirements.txt` pins `Django>=4.2,<5.0`, so it can never get security fixes | **Done:** `Django>=5.2,<5.3` and `djangorestframework>=3.16` (the first DRF release that supports 5.2) in `requirements.txt`. Verified on Django 5.2.18: `manage.py check` with deprecation warnings as errors, `init_odds`, the 4 examples and the error responses through gunicorn, and the Docker image build (DRF 3.18.3) | ✅ |
| P3 | High | No tests. The backend and `odds-core` have none, even though plan B6/L4 specifies them and the frontend has 90 unit + 7 e2e tests | See [§4 Tests](#4-tests) | ⬜ |
| P4 | High | Long requests: computation runs inside the request on 2 sync workers with gunicorn's default 30 s timeout. Two slow requests block the whole service, and a timed-out worker returns a non-JSON error | Already planned in `todo.md` (measure, then set `--timeout` or move to a background job). Meanwhile make `--workers` / `--timeout` configurable via env | ⬜ tracked in `todo.md` |
| P5 | Medium | No health endpoint. `/` returns "Hello World" (scaffold leftover); there is no Docker `HEALTHCHECK` and no readiness probe. The frontend got `/healthz` | **Done:** `GET /api/healthz` (`HealthView`, `state.check_health`) returns 200 `{"status": "ok"}` when the universe is loaded and the app DB can be read, else 503 `{"errors": {"": "not ready"}}` with a WARNING log. The Dockerfile `HEALTHCHECK` probes it with Python (no curl in the image; `--start-interval=2s`, so healthy ~4 s after start). In compose, the frontend waits for `service_healthy`. The "Hello World" route was removed. Note: the SSR proxy forwards all of `/api/`, so `/api/healthz` is public too (it reveals nothing) | ✅ |
| P6 | Medium | Dependencies are unpinned: version ranges, no lock file, `python:3.12-slim` without a patch version or digest. Two builds of the same commit can differ | **Done:** `requirements.in` lists the direct dependencies (ranges); `requirements.txt` is the lock generated by `pip-compile --generate-hashes` (exact versions and hashes, transitive deps included), installed with `--require-hashes`. Base image pinned as `python:3.12.15-slim@sha256:…`. Updating means re-running `pip-compile` / changing the tag and digest together (Dependabot or Renovate can automate both). `odds-core/Dockerfile` (CLI) still uses `python:3.12-slim` | ✅ |
| P7 | Medium | `APP_DB_PATH` is fixed to `BASE_DIR / "db.sqlite3"`. The target layout (DB on a separate read-only volume) and isolated test runs both need it configurable | `APP_DB_PATH = Path(os.environ.get("ODDS_APP_DB", BASE_DIR / "db.sqlite3"))` | ⬜ |
| P8 | Medium | Logging: only the `odds` logger is configured, at a fixed `INFO`. With `DEBUG = False`, Django's default config sends `django.request` errors only to `mail_admins` (and `ADMINS` is empty), so errors outside DRF views are lost. gunicorn access logs are off | Configure `django` / `django.request` to the console, read the level from env, and add `--access-logfile -`. Consider JSON logs for the platform | ⬜ |
| P9 | Low | The image `chown`s the whole app dir (code and `db.sqlite3`) to the runtime user, although runtime only reads | Keep files owned by root (world-readable); the app user needs no write access. Then even a bug cannot modify the DB | ⬜ |
| P10 | Low | The image installs `odds-core` in editable mode (`-e ../odds-core`) | **Done with P6:** a local path cannot be hash-checked, so `odds-core` left `requirements.txt`. The images install it with `pip install --no-deps /app/odds-core` (regular install); local dev runs `pip install -r requirements.txt`, then `pip install -e ../odds-core` as a separate command (in one command pip would demand a hash for it too); see `backend/README.md` | ✅ |
| P11 | Low | No `MIDDLEWARE` at all (`check --deploy` W001–W003), so no `X-Content-Type-Options: nosniff` and similar headers on API responses. CSRF is not needed: no cookies or sessions | **Done with P1:** `SecurityMiddleware`, `CommonMiddleware` and `XFrameOptionsMiddleware`, so every response has `X-Content-Type-Options: nosniff`, `Referrer-Policy`, `Cross-Origin-Opener-Policy` and `X-Frame-Options: DENY`; CSRF intentionally off, with the reason in a comment | ✅ |
| P12 | Low | No rate limiting or concurrency cap on a CPU-bound endpoint | Better at the platform / ingress level; DRF `AnonRateThrottle` needs a shared cache to work across workers | 🟡 platform |
| P13 | Low | `.gws/services/backend/Dockerfile` duplicates `backend/Dockerfile` with small differences (uid 1000), so the two will drift. Already happened once: P6 removed `-e ../odds-core` from `requirements.txt`, and both GWS images had to get the separate `odds-core` install by hand (done) | **Done:** the uid is now `ARG APP_UID=1000` in `backend/Dockerfile` (GWS runs the pod as uid 1000; harmless under Compose), so `.gws/services/backend/Dockerfile` is a byte-identical copy, checked with `cmp backend/Dockerfile .gws/services/backend/Dockerfile`. The copy stays until GWS is removed. `Dockerfile.dev` (runserver, file sync) has another job and stays separate; its base image is now pinned the same way | ✅ |

### Request size and cost limits (verified)

| Case | Result | Expected |
|---|---|---|
| 10,000 hunters (the max), `countdown` 100,000, hunters on every planet | 200 `{"odds": 72.9}` in 40 ms | ✅ |
| 2.6 MB body (within the field limits) | ✅ 413 `request body too large (at most 2.5 MB)`, one WARNING log line | 413 (B2) |
| 30 MB body | ✅ 413 in 30 ms (rejected before parsing, so memory is safe) | 413 (B2) |
| 100,000-deep nested array | ✅ 400 `invalid JSON`, no traceback | 400 (B3) |
| `GET /api/odds` | 405 JSON with `Allow: POST, OPTIONS` | ✅ |
| Form-encoded body | 415 `must be sent as application/json` | ✅ |
| `POST /api/odds/` (trailing slash), `GET /api/nope`, `GET /` | ✅ 404 `{"errors": {"": "not found"}}` (JSON), `DEBUG` on and off | JSON 404 (B4) |

With the current `universe.db` (5 routes) the computation is not a bottleneck. The risk is a large
`universe.db` and `autonomy`, which only the server operator controls (P4 / `todo.md`).

---

## 3. Code quality and readability

The code is small (≈530 lines), modules have one job each (`db` schema, `loader` write,
`repository` read, `state` startup constants, `views` HTTP), and the comments explain *why*
(transactions, journal mode, `busy_timeout`). The items below are refinements.

| # | Problem | Suggestion | |
|---|---|---|---|
| Q1 | `Path` means two things: `odds_core.Path` (a route) and `pathlib.Path`. `repository.py` renames the latter to `FilePath`, while `loader.py` / `state.py` use `Path` for files. Readers have to check the imports | **Done in the backend:** `Path` is always `pathlib.Path`; `repository.py` imports the odds-core type as `FlightPath`. Still open: renaming the type in `odds-core` itself (library + CLI) | 🟡 |
| Q2 | Data written but never read: `SOURCE_SHA256`, `MAX_PATHS`, `TRUNCATED`, `BUILT_AT`; `GENERATION` is only logged | Open, together with B1: `SOURCE_SHA256` and `MAX_PATHS` are what B1 should check | ⬜ |
| Q3 | Startup relies on side effects: `wsgi.py` / `asgi.py` set `ODDS_SERVER=1` in `os.environ` so that `AppConfig.ready()` can guess it runs in a server, plus an `argv` check for `runserver`. Django's docs advise against heavy work and DB access in `ready()` | **Done:** `odds/startup.py` `start()` is called explicitly at the end of `mysite/wsgi.py`; `WSGI_APPLICATION = "mysite.wsgi.application"` makes `runserver` use the same file (only in the serving process). `ready()`, the `ODDS_SERVER` env var and the `argv` check are gone. Verified: `check` / `shell` / `init_odds` start nothing; `runserver` (with and without reloader) builds and loads once; gunicorn loads once per worker; a bad config stops gunicorn ("Worker failed to boot"). `mysite/asgi.py` was removed: nothing used it (gunicorn and runserver are WSGI) and it duplicated the startup call. `odds/apps.py` was removed too: with `ready()` gone, `OddsConfig` only repeated Django's default config | ✅ |
| Q4 | Duplicate code: `load_config` → `ImproperlyConfigured(f"Invalid server input …")` appears in both `loader.py` and `state.py` | **Done:** `state.server_input_errors(config_path)`, a context manager used by `load_universe` and `populate` | ✅ |
| Q5 | `INSTALLED_APPS` still has `django.contrib.auth` and `contenttypes` while `DATABASES = {}`. Plan B1 says to drop them if nothing needs them | **Done:** `INSTALLED_APPS = ["rest_framework", "odds"]`; checks, server, 405/OPTIONS/400 responses unchanged | ✅ |
| Q6 | `SCHEMA.split(";")` looks fragile (it breaks on a `;` inside a string or a trigger) and gives no reason for not using `executescript` | **Done:** comment at the `split(";")` explaining that `executescript` would `COMMIT` the open transaction | ✅ |
| Q7 | No Python linting, formatting or type checking. The code has type hints, but nothing checks them; the frontend has ESLint, Prettier and `strict` | **Done:** `backend/pyproject.toml` configures `ruff` (lint: E/W/F/I/B/UP/SIM/C4/PTH/DJ/S/RUF; format, line length 120) and `mypy --strict` with the Django and DRF plugins; tools pinned by version (no hashes: they never reach the image) in a hand-written `requirements-dev.txt`. All code is annotated and all three pass. Commands in `backend/README.md`. Not yet: CI, a pre-commit hook, and the same tools for `odds-core` (mypy reads it but ignores its errors; it has 5 strict errors today) | ✅ |
| Q8 | Many comments point to plan sections ("plan B2", "plan B5"). That helps now but goes stale as the plan changes | Keep the reason in the comment itself; plan references are fine as extras |  ✅ |
| Q9 | `views.py`: the variable `k` and the early-exit rule (`countdown < min_total_days`) need the docs to understand | **Done:** `k` is now `encounters`, with one-line comments for it and for why the early exit is exact | ✅ |
| Q10 | The root URL lambda (`"Hello World"`) is a scaffold leftover | **Done:** the route was removed | ✅ |

---

## 4. Tests

There are none: `backend/` has no `tests/`, and `odds-core/tests/` exists but is empty (nothing
committed). Plan B6 already lists the right backend tests. In priority order:

1. **API contract** (DRF `APIClient` with `SimpleTestCase`, since there is no Django DB): the four
   challenge examples (0/81/90/100) and `triangle_loop` (100); every 400 shape (missing fields,
   `true`, `7.0`, strings, `countdown > 100000`, more than 10,000 hunters, invalid JSON, wrong
   content type); 405 with `Allow`; plus the bugs above as regressions (413 for an oversized body,
   400 for deep nesting, JSON 404).
2. **`populate` / `repository` round trip** on a temporary `APP_DB_PATH` (needs P7): row counts
   for the challenge DB; self-loop, duplicate and `TRAVEL_TIME > autonomy` rows skipped and
   logged; a second run gives the same rows; `input/universe.db` unchanged.
3. **Startup**: `ODDS_SKIP_INIT`; `ready()` does nothing under `check` / `init_odds` / tests;
   clear errors for missing tables, a bad config, a `META` mismatch, and a changed source hash
   (B1).
4. **`odds-core`** (plan L4): paths, base days, both phases, rounding. Also compare against a
   brute-force reference on small random graphs. This is the best protection for the algorithm.

Add them to CI with the linters from Q7.

---

## 5. Suggested order

1. ~~**P2** (Django 5.2 LTS)~~ ✅ and ~~**P1** (env-based settings)~~ ✅: small changes that matter for security.
2. **Tests, step 1** (API contract). This locks in the current correct behaviour before the
   other changes.
3. ~~**B2, B3, B4**~~ ✅, **B5**: one pass over `common/errors.py` and `urls.py` to make every error JSON, each
   with a test.
4. **B1 + P7 + Q2**: check the source hash and make the DB path configurable. Together they are
   what the `prod_architecture.md` target needs.
5. ~~**P5, P6**~~ ✅, **P8, P9**: health check, pinned dependencies, logging, read-only image.
6. ~~**Q3–Q7, Q9, Q10**~~ ✅; open: Q1 in `odds-core`, Q2 (with B1).
7. **P4**, as planned in `todo.md`, once measurements exist.

---

## 6. Already right

- **Correct results.** Through the real server: example 1 → 0, 2 → 81, 3 → 90, 4 → 100, as
  expected.
- **Atomic rebuild.** `populate` drops, recreates and fills all tables inside one
  `BEGIN IMMEDIATE` transaction, so readers see either the old build or the new one, and a
  failure keeps the old data.
- **Consistent reads.** `open_reader` reads paths and routes inside one read transaction, so a
  request never mixes two builds.
- **Fails fast.** A bad config, missing tables or a `META` mismatch stop the worker at boot with
  a clear message, instead of failing on the first request.
- **Build-time DB.** `init_odds` runs in the Dockerfile and `ODDS_SKIP_INIT=1`, so there are no
  concurrent writers in production, and `mode=ro` connections at runtime.
- **Strict, shared input validation.** `parse_empire` is shared with the CLI and mirrored in the
  frontend. It rejects booleans and `7.0` as integers, caps `countdown` and the hunter count, and
  reports every error at once. DRF's strict JSON rejects `NaN` / `Infinity`.
- **Bounded memory per request.** Paths are streamed with two cursors, phase 2 loads the graph
  only when needed, and the early exit skips the DB entirely when even the fastest path is too
  slow. Body size is capped before parsing (only the status code is wrong, B2).
- **Safe SQL.** All values are bound parameters; table names come from a constant tuple.
- **Clean API surface.** JSON-only renderer and parser, no auth/session machinery,
  `APPEND_SLASH = False` with one exact URL, `Allow` header on 405, no internal details in 500
  bodies.
- **Container basics.** Non-root user, `PYTHONUNBUFFERED`, no pip cache, and `.dockerignore`
  keeps the local `db.sqlite3`, `.git` and the frontend out of the build context.
