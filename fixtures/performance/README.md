# Performance suite

Runs the same datasets through the **CLI** and the **backend API** and records time and memory for every
run, so the two can be compared and tracked over time.

Both sides run the same `odds_core` code ([`odds-core/src`](../../odds-core/src)) with the same Python. The one difference is the
backend's database: it builds its app database once per dataset (`manage.py init_odds`, which stores the
cheapest paths) and then answers each request from it, while the CLI computes everything on every run.

## Run it

From the repository root, with the project virtualenv (it needs the backend's packages: Django, DRF, gunicorn):

```bash
.venv/bin/python fixtures/performance/run.py                     # quick tier, ~2 minutes
.venv/bin/python fixtures/performance/run.py --tier full         # adds graph100 and graph150, ~10 minutes
.venv/bin/python fixtures/performance/run.py --tier scale        # also adds graph500, ~6 more minutes
.venv/bin/python fixtures/performance/run.py --dataset graph60   # one dataset (repeatable)
.venv/bin/python fixtures/performance/run.py --repeat 5          # more repeats (default 3)
.venv/bin/python fixtures/performance/run.py --cli binary        # the PyInstaller binary instead of odds-core/src
.venv/bin/python fixtures/performance/run.py --no-history        # try things without recording them
```

Your `backend/db.sqlite3` is not touched: each dataset gets its own app database in a temporary folder
(through `ODDS_APP_DB`) and its own gunicorn server on a free port.

Exit code 1 if the CLI, the API and the expected odds do not all agree.

## What is measured

| Target | Step | Time | Memory |
|---|---|---|---|
| CLI | `run`: one process per run (start Python, read inputs, build paths, search) | wall time of the process | peak RSS of the process |
| API | `build`: `manage.py init_odds`, once per dataset | wall time of the process | peak RSS of the process, plus the app DB size |
| API | `startup`: gunicorn until `/api/healthz` answers | wall time | worker RSS when idle |
| API | `request`: one `POST /api/odds` to the running server | HTTP round trip | worker peak RSS during the request, and its RSS just before |

The server runs with **1 worker** (the image runs 2), so the worker's memory is measured alone. A Python
process keeps memory it used for earlier requests, so the report also shows how much each request added
on top of what the worker already held. Times are medians of the repeats; memory is the highest peak.

## Results

- [`results/cli-vs-backend/history.csv`](results/cli-vs-backend/history.csv): every measurement of every run, one row each, appended (commit it to keep the
  history). Columns: run id (UTC time), commit and whether the tree had uncommitted changes, machine (CPU),
  Python version, CLI kind, dataset, empire, target, step, repeat, seconds, peak RSS, RSS before (API
  requests), app DB size (API build), odds, expected odds.
- [`results/cli-vs-backend/latest.md`](results/cli-vs-backend/latest.md): the report of the last run. Backend setup costs per dataset; CLI vs API time and
  memory per dataset and Empire file; after how many requests the backend's one-time build has paid off;
  and the change in time since the previous run **on the same machine** (times from different machines
  are not comparable).

## Datasets

Listed in [`datasets.json`](datasets.json) (tier, description, config, Empire files and expected odds). Each dataset also has a
short `data/<name>/README.md`, written by [`generate.py`](generate.py) from the files: data size, planets, routes (usable
and skipped), and for each Empire file its countdown, number of hunters, what they test and the expected odds.

| Dataset | Tier | Graph |
|---|---|---|
| `challenge` | quick | The four challenge examples ([`fixtures/examples/`](../examples/)) |
| `triangle_loop` | quick | The loop case that needs the full-graph search ([`fixtures/triangle_loop/`](../triangle_loop/)) |
| `corner_*` | quick | Eleven small graphs, one per corner case (below) |
| `dense12` | quick | Complete graph of 12 planets: millions of simple paths, so the 10,000-path soft cap is reached |
| `graph30`, `graph60` | quick | Sparse random graphs: 30 / 60 planets, 59 / 119 routes |
| `graph100`, `graph150` | full | Sparse random graphs: 100 / 150 planets, 199 / 299 routes |
| `graph500` | scale | Very sparse random graph: 500 planets, 599 routes (average degree 2.4) |
| `graph1000` | scale | Very sparse random graph: 1000 planets, 1099 routes (average degree 2.2); hunters placed for exactly 1, 2, 4, 5 and 10 encounters |
| `graph10000` | scale | Very sparse random graph: 10000 planets, 10999 routes (average degree 2.2); hunters placed for exactly 1, 2, 4, 5 and 10 encounters |
| `graph100000` | scale | Very sparse random graph: 100000 planets, 109999 routes (average degree 2.2); 10 Empire files with random unavoidable encounters |
| `graph500000` | scale | Very sparse random graph: 500000 planets, 549999 routes (average degree 2.2); 10 Empire files with the k of `graph100000` (1, 3, 5, 6, 7, 13, 18, 25, 27, 32) |

### Corner cases

Small graphs, each built around one situation, with Empire files chosen to give a wide range of odds
(100, 90, 81, 72.9, 65.61, 59.05, 53.14, 43.05, 31.38, 25.42, 9.848, 0.1797, 0.004498, 0.003279, 0):

| Dataset | What it covers |
|---|---|
| `corner_islands` | Departure and arrival in one component; other islands, a planet whose only row is a self-loop (isolated), one reachable only by a route longer than the autonomy; hunters on the islands never count |
| `corner_split` | Departure and arrival on different islands: 0, whatever the countdown |
| `corner_unusable_arrival` | The arrival's only routes are too long for the autonomy or a self-loop: 0 |
| `corner_same_planet` | Departure is the arrival: done on day 0, only a hunter there on day 0 counts |
| `corner_long_routes` | Travel times in the thousands, a route exactly equal to the autonomy, one a day longer (skipped), a refuel forced by one missing day of fuel, countdown 100,000 |
| `corner_route_rows` | Duplicate rows (same and reversed order), parallel routes, self-loops, a too-long route: every skipped row is left out of the graph |
| `corner_hunter_inputs` | Duplicate hunters, unknown planets, days after the countdown, hunters on the departure on day 0 and on the arrival |
| `corner_k_ladder` | 12-planet chain, autonomy 1, no slack: the hunters fix k exactly, 0 to 22 |
| `corner_k_tiny` | 50-planet chain: up to 98 forced encounters, odds below 0.01% |
| `corner_complex` | 15 planets, ~30% of pairs linked, some routes too long; hunters on 10% to 100% of all planet-days |
| `corner_maze` | 5x5 grid with walls: patrols and blockades that force waits, detours and loops |

Travel times are positive integers (the challenge's rule; 0 only appears as the cost of the starting point).

### Generated graphs

Each generated graph has four Empire files:

- `no_hunters`: countdown 20 days above the fastest path, no hunters;
- `hunters_2000`: same countdown, 2,000 hunters;
- `max_limits`: the input limits, countdown 100,000 and 10,000 hunters (days 0–200);
- `unreachable`: countdown one day below the fastest path, so the backend answers without reading its paths.

The generated files ([`data/`](data/)) are committed, so every run and every machine reads exactly the same input.
To change or add datasets, edit `GRAPHS` in [`generate.py`](generate.py) and run (from the repository root):

```bash
PYTHONPATH=odds-core/src .venv/bin/python fixtures/performance/generate.py            # all
PYTHONPATH=odds-core/src .venv/bin/python fixtures/performance/generate.py graph60    # only these
```

Generation is seeded, so it gives the same files again. The expected odds in [`datasets.json`](datasets.json) are computed
by `odds_core` exactly as the CLI does, and checked against an independent day-by-day search over the raw
route rows (every Empire file with a countdown up to 5,000 days) and, for most corner cases, against
hand-computed encounter counts. Any disagreement stops the generation.

Building the paths grows quickly with the graph size: about 4 s at 60 planets, 22 s at 150 planets, and a
300-planet graph did not finish in 10 minutes. That is why the `full` tier stops at 150 planets.

The `scale` tier measures larger graphs: planets doubled from 500 until one run takes 10 s or more. At 500
planets the density of the graphs above (one extra route per planet) does not finish, and neither did sparse
graphs whose routes only link nearby planets (500 to 2,000 planets, stopped after 60 s each). `graph500` is
sparser (100 extra routes): every CLI run takes ~27 s, so the series stops there.
