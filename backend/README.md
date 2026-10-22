# backend

The Django + DRF API: `POST /api/odds` returns the odds for the posted Empire data, and `GET /api/healthz` reports whether the server is ready. The algorithm comes from the [`odds-core`](../odds-core/README.md) library.

The commands below are run from the `backend/` folder, with the virtual environment at the repository root (`../.venv`).

## Run it locally

```bash
python3.12 -m venv ../.venv
../.venv/bin/pip install -r requirements.txt
../.venv/bin/pip install -e ../odds-core

../.venv/bin/python manage.py runserver
# builds db.sqlite3 from input/ on start, then serves http://localhost:8000/api/odds
```

`odds-core` is installed in editable mode (`-e`), so changes to it apply without reinstalling. It is not listed in `requirements.txt`, and it needs its own `pip install` command: as soon as one requirement has a hash, pip checks hashes for everything in the same command, and a local folder has none (`cannot be installed when requiring hashes`).

With Docker instead: `docker compose up --build backend` from the repository root.

## Configuration

Environment variables (all optional):

| Variable | Default | Meaning |
|---|---|---|
| `DJANGO_DEBUG` | off | `1` / `true` shows Django's debug pages. Never in production: they list the URL patterns and settings |
| `DJANGO_ALLOWED_HOSTS` | `localhost,127.0.0.1,backend` | Comma-separated host names the server answers; any other `Host` gets a JSON 400. The SSR proxy forwards the browser's `Host`, so in production this is the public domain, e.g. `millenium-falcon.getwebstack.com,127.0.0.1` (keep `127.0.0.1` for the container `HEALTHCHECK`). A leading dot allows subdomains (`.getwebstack.dev`) |
| `DJANGO_SECRET_KEY` | random per process | Nothing signs data today (no sessions, CSRF or auth), so a random key is enough. Set it from a secret store as soon as something does |
| `MILLENNIUM_FALCON_CONFIG` | `input/millennium-falcon.json` | Server config; its `routes_db` is resolved relative to it |
| `ODDS_MAX_PATHS` | `10000` | Soft cap on the stored paths |
| `ODDS_SKIP_INIT` | unset (`1` in the image) | `1`: do not rebuild `db.sqlite3` at startup, only read it |

## Dependencies

- `requirements.in`: the direct dependencies, with version ranges. **Edit this file.**
- `requirements.txt`: the lock file generated from it, with exact versions and hashes for every package (including indirect ones). **Never edit it by hand.** The Docker image installs it with `pip install --require-hashes`.

The lock is generated with [pip-tools](https://pip-tools.readthedocs.io/). Use Python 3.12, the version of the Docker image, so the lock matches what the image installs.

### One-time setup

```bash
../.venv/bin/pip install pip-tools
```

### Regenerate the lock after editing `requirements.in`

```bash
../.venv/bin/pip-compile --generate-hashes --strip-extras requirements.in
```

Versions already in `requirements.txt` are kept as long as they still match the ranges in `requirements.in`.

### Upgrade to the newest versions the ranges allow

```bash
# every package
../.venv/bin/pip-compile --generate-hashes --strip-extras --upgrade requirements.in

# one package
../.venv/bin/pip-compile --generate-hashes --strip-extras --upgrade-package djangorestframework requirements.in
```

### Install the new lock locally

```bash
../.venv/bin/pip-sync requirements.txt
../.venv/bin/pip install -e ../odds-core
```

`pip-sync` removes every package not in `requirements.txt` (except pip-tools itself), including `odds-core`, so install `odds-core` again afterwards.

Commit `requirements.in` and `requirements.txt` together, then rebuild the image (`docker compose up --build backend`).

### Base image

The Dockerfile pins the base image by version and digest (`python:3.12.15-slim@sha256:…`). To update it, change both together:

```bash
docker pull python:3.12-slim
docker image inspect python:3.12-slim --format '{{index .RepoDigests 0}}'   # the new digest
docker run --rm python:3.12-slim python --version                          # the new version
```
