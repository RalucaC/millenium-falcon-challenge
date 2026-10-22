# odds-core

The "What are the odds?" algorithm as a pure-Python library (standard library only, Python 3.11+), shared by the Django backend and the `give-me-the-odds` command line tool, so both always give the same answer.

## The `give-me-the-odds` CLI

```bash
give-me-the-odds <millennium-falcon.json> <empire.json>
```

- The first argument is the Millennium Falcon configuration, the second the Empire data. The two files may be in different folders.
- `routes_db` in `millennium-falcon.json` is resolved relative to that JSON file, not to the current directory.
- stdout gets only the odds in percent (e.g. `81`, `72.9`). Warnings (skipped routes) and errors go to stderr, one line per problem as `file: field: message`.
- Exit codes: `0` success (including odds `0`), `1` invalid or missing input files, `2` bad usage. `--help` shows the usage.
- The CLI never writes any file.

The commands below are run from the repository root.

### 1. Install it (recommended)

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install ./odds-core          # or: pip install -e ./odds-core while developing

give-me-the-odds fixtures/examples/millennium-falcon.json fixtures/examples/example2/empire.json
# 81
```

### 2. Run it without installing

```bash
PYTHONPATH=odds-core/src python3 -m odds_core.cli fixtures/examples/millennium-falcon.json fixtures/examples/example2/empire.json
# 81
```

### 3. Run it with Docker Compose

No local Python needed. The `cli` service (not started by `docker compose up`) mounts `./fixtures` read-only as its working directory `/data`, so paths are relative to `fixtures/`:

```bash
docker compose run --rm cli examples/millennium-falcon.json examples/example2/empire.json
# 81
```

The image is built on the first run; rebuild it after code changes with `docker compose build cli`. To use other input files, put them under `fixtures/` (or mount another folder with `-v "$PWD/my-input:/data:ro"`).

### 4. Use the prebuilt binary (Linux x86_64)

`odds-core/bin/give-me-the-odds-linux-x86_64` is a single-file executable, committed to the repository. It needs Linux x86_64 with glibc 2.36 or newer (Debian 12, Ubuntu 22.04 and later):

```bash
odds-core/bin/give-me-the-odds-linux-x86_64 fixtures/examples/millennium-falcon.json fixtures/examples/example2/empire.json
# 81
```

Same arguments, output and exit codes as `give-me-the-odds`. It is built with PyInstaller from the entry script `odds-core/give_me_the_odds.py`.

**Rebuild it after any change to `odds-core/src/`**, and commit it with that change (the binary does not update itself):

```bash
./odds-core/build-binary.sh
```

The script needs only Docker. It builds in a pinned Debian bookworm Python image with a pinned PyInstaller version (the older glibc there is what lets the binary run on more systems), then runs example 2 with the result. It leaves no `build/`, `dist/` or `.spec` behind.

## Examples

`fixtures/examples/` holds the four challenge examples (one shared `millennium-falcon.json` and `universe.db`):

| Empire file | Odds |
|---|---|
| `example1/empire.json` | 0 |
| `example2/empire.json` | 81 |
| `example3/empire.json` | 90 |
| `example4/empire.json` | 100 |

## Tests

Install the dev tools once, from the repository root: `.venv/bin/pip install -e './odds-core[dev]'` (pytest, plus ruff
and mypy at the backend's versions). Then, from `odds-core/`:

```bash
../.venv/bin/pytest                  # all tests
../.venv/bin/pytest tests/test_cli.py   # one file (-v lists each test, -k <word> filters by name)
```

The suite runs against `src/` (not an installed copy) in under a second. Besides the examples above and `fixtures/triangle_loop/`, it checks `cheapest_paths` against full enumeration of simple paths and `get_encounters` against a plain day-by-day search, on a few thousand random small graphs.

## Lint, format and type check

The tools are configured in `pyproject.toml`. From `odds-core/`:

```bash
../.venv/bin/ruff check .            # lint (pycodestyle, pyflakes, imports, bugbear, pyupgrade, security, ...)
../.venv/bin/ruff format .           # format (use --check to only report)
../.venv/bin/mypy                    # type check, strict (src and tests)
```

All three, and the tests, must pass before a commit. `ruff check --fix .` applies the safe fixes. The rules are
the backend's minus the Django ones; in `tests/`, `assert` and `random` are allowed. The backend's `mypy` also
checks `odds_core`, since it reads its sources.
