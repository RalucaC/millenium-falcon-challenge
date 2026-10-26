# odds-core

The "What are the odds?" algorithm as a pure-Python library (standard library only, Python 3.11+), shared by the Django backend and the `give-me-the-odds` command line tool, so both always give the same answer.

## The `give-me-the-odds` CLI

```bash
give-me-the-odds <millennium-falcon.json> <empire.json>
```

- The first argument is the Millennium Falcon configuration, the second the Empire data. The two files may be in different folders.
- `routes_db` in `millennium-falcon.json` is resolved relative to that JSON file, not to the current directory.
- stdout gets only the odds in percent (e.g. `81`, `72.9`). Errors go to stderr, one line per problem as `file: field: message`.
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

No local Python needed. The `cli` service (not started by `docker compose up`) mounts [`./fixtures`](../fixtures) read-only as its working directory `/data`, so paths are relative to [`fixtures/`](../fixtures/):

```bash
docker compose run --rm cli examples/millennium-falcon.json examples/example2/empire.json
# 81
```

The image is built on the first run; rebuild it after code changes with `docker compose build cli`. To use other input files, put them under [`fixtures/`](../fixtures/) (or mount another folder with `-v "$PWD/my-input:/data:ro"`).

### 4. Use the prebuilt binary (Linux x86_64)

[`odds-core/bin/give-me-the-odds-linux-x86_64`](bin/give-me-the-odds-linux-x86_64) is a single-file executable, committed to the repository. It needs Linux x86_64 with glibc 2.36 or newer (Debian 12, Ubuntu 22.04 and later):

```bash
odds-core/bin/give-me-the-odds-linux-x86_64 fixtures/examples/millennium-falcon.json fixtures/examples/example2/empire.json
# 81
```

Same arguments, output and exit codes as `give-me-the-odds`. It is built with PyInstaller from the entry script [`odds-core/give_me_the_odds.py`](give_me_the_odds.py).

**Rebuild it after any change to [`odds-core/src/`](src/)**, and commit it with that change (the binary does not update itself):

```bash
./odds-core/build-binary.sh
```

## Examples

[`fixtures/examples/`](../fixtures/examples/) holds the four challenge examples (one shared `millennium-falcon.json` and `universe.db`):

| Empire file | Odds |
|---|---|
| `example1/empire.json` | 0 |
| `example2/empire.json` | 81 |
| `example3/empire.json` | 90 |
| `example4/empire.json` | 100 |

## Tests

Install the dev tools once, from the repository root: `.venv/bin/pip install -e './odds-core[dev]'` (pytest, plus ruff
and mypy at the backend's versions). Then, from [`odds-core/`](./):

```bash
../.venv/bin/pytest                  # all tests
../.venv/bin/pytest tests/test_cli.py   # one file (-v lists each test, -k <word> filters by name)
```

The suite runs against [`src/`](src/) (not an installed copy) in under a second. Besides the examples above and [`fixtures/triangle_loop/`](../fixtures/triangle_loop/), it checks `cheapest_paths` against full enumeration of simple paths and `get_encounters` against a plain day-by-day search, on a few thousand random small graphs.

## Lint, format and type check

The tools are configured in [`pyproject.toml`](pyproject.toml). From [`odds-core/`](./):

```bash
../.venv/bin/ruff check .            # lint (pycodestyle, pyflakes, imports, bugbear, pyupgrade, security, ...)
../.venv/bin/ruff format .           # format (use --check to only report)
../.venv/bin/mypy                    # type check, strict (src and tests)
```

All three, and the tests, must pass before a commit. `ruff check --fix .` applies the safe fixes. The rules are
the backend's minus the Django ones; in [`tests/`](tests/), `assert` and `random` are allowed. The backend's `mypy` also
checks `odds_core`, since it reads its sources.


## Performance on large graphs
Since the challenge had no constraits regarding the data size (confirmed by email with Cedric), I took the liberty to test the algorithm with variours data sizes. 
I stoped it at 500000 planets due to the fact that dataset generation took about 15 minutes.

The CLI searches the whole graph directly, so its time grows with the size of the routes database.
All the Empire files of one graph take about the same time. 

Times below are per CLI run (process start to odds printed).
The median over the Empire files of each graph (3 runs each); memory is the peak of RAM usage during the process.

With input validation means the current code, where both json inputs are validated before algorithm run.
Without input validation means parts of the code had been commented out, letting only the algorithm run. 
For large graphs it impacts the performance with 30%. 

| Graph | Planets | Routes | Empire files | With input validation | Without input validation | Peak memory |
|---|---:|---:|---:|---:|---:|---:|
| `graph500` | 500 | 599 | 4 | 83 ms | 78 ms | 23 MiB |
| `graph1000` | 1,000 | 1,099 | 5 | 71 ms | 66 ms | 17 MiB |
| `graph10000` | 10,000 | 10,999 | 5 | 140 ms | 118 ms | 24 MiB |
| `graph100000` | 100,000 | 109,999 | 10 | 769 ms | 586 ms | 72 MiB |
| `graph500000` | 500,000 | 549,999 | 10 | 4.68 s | 3.24 s | 284 MiB |
Measured on my computer, an Intel Core i7-8750H (12 CPUs, 15.5 GiB RAM), Linux 6.14, Python 3.12.3, with [`odds-core/perf_cli.py`](perf_cli.py):

Conclusions:
- Up to ~10,000 planets a run is dominated by the Python start-up (~55 ms).
- From 100,000 planets on, reading and checking the routes and building the graph dominate: the input validation (Empire fields and route rows) costs about 25-30% of the run.

### How to run the performance tests
- Input datasets are stored in [`fixtures/performance/data/`](../fixtures/performance/data/)
- Output: The results are stored in `fixtures/performance/results/cli/_timestamp_` as two files: one md doc and one csv.

```bash
.venv/bin/python odds-core/perf_cli.py --dataset graph100000
```

The [`odds-core/perf_cli.py`](perf_cli.py) is a script that runs the cli with the datasets from the codebase.
```bash
python3 perf_cli.py --help
usage: perf_cli.py [-h] [--tier {quick,full,scale}] [--dataset DATASET] [--repeat REPEAT] [--cli {python,binary}]

CLI performance run: times `give-me-the-odds` on the performance datasets and writes a report.

options:
  -h, --help            show this help message and exit
  --tier {quick,full,scale}
                        quick, full or scale (default: every dataset)
  --dataset DATASET     run only this dataset (repeatable); ignores --tier
  --repeat REPEAT       runs per dataset and empire (default 3)
  --cli {python,binary}
                        python: odds-core/src (default); binary
```