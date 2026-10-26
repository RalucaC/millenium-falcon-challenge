# Performance run 2026-10-26T12:04:24Z

- Commit: `dc9c7eb` (with uncommitted changes)
- Machine: Intel(R) Core(TM) i7-8750H CPU @ 2.20GHz, 12 CPUs, Linux; Python 3.12.3
- CLI: python -m odds_core.cli (odds-core/src); API: gunicorn, 1 worker, odds-core/src
- 3 repeat(s) per measurement: times are medians, memory is the highest peak RSS

## Backend one-time setup (per dataset)

| Dataset | Build app DB | Build peak memory | App DB size | Server startup | Idle worker memory |
|---|---:|---:|---:|---:|---:|
| challenge | 511.1 ms | 43.7 MiB | 20 KiB | 298.2 ms | 42.2 MiB |
| triangle_loop | 327.3 ms | 43.7 MiB | 20 KiB | 244.2 ms | 42.3 MiB |
| corner_islands | 304.6 ms | 43.7 MiB | 20 KiB | 234.1 ms | 42.2 MiB |
| corner_split | 297.5 ms | 43.6 MiB | 20 KiB | 234.5 ms | 42.3 MiB |
| corner_unusable_arrival | 304.3 ms | 43.7 MiB | 20 KiB | 238.1 ms | 42.1 MiB |
| corner_same_planet | 280.0 ms | 43.7 MiB | 20 KiB | 247.1 ms | 42.3 MiB |
| corner_long_routes | 340.2 ms | 43.7 MiB | 20 KiB | 229.6 ms | 42.2 MiB |
| corner_route_rows | 349.4 ms | 43.6 MiB | 20 KiB | 246.8 ms | 42.2 MiB |
| corner_hunter_inputs | 314.7 ms | 43.7 MiB | 20 KiB | 237.3 ms | 42.2 MiB |
| corner_k_ladder | 289.3 ms | 43.8 MiB | 20 KiB | 230.2 ms | 42.2 MiB |
| corner_k_tiny | 373.5 ms | 43.7 MiB | 20 KiB | 242.1 ms | 42.1 MiB |
| corner_complex | 907.1 ms | 58.6 MiB | 4,484 KiB | 228.3 ms | 42.1 MiB |
| corner_maze | 355.0 ms | 44.1 MiB | 136 KiB | 225.8 ms | 42.3 MiB |
| dense12 | 987.9 ms | 56.2 MiB | 3,424 KiB | 231.4 ms | 42.2 MiB |
| graph30 | 1.45 s | 60.2 MiB | 5,780 KiB | 241.5 ms | 42.1 MiB |
| graph60 | 4.47 s | 61.0 MiB | 6,356 KiB | 238.7 ms | 41.9 MiB |

## Per run: CLI vs API

CLI: one process per run (start, read inputs, build paths, search). API: one HTTP request to the running
server (paths already in its database). Memory: peak RSS of the CLI process; peak RSS of the server worker
during the request (it includes Django, ~42 MiB idle, and memory kept from earlier requests), and how much
the request added on top of what the worker held just before it.

| Dataset | Empire | Odds | CLI time | API time | CLI ÷ API | CLI peak memory | API worker peak | API request added |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| challenge | example1 | 0 | 57.1 ms | 1.3 ms | 43× | 22.3 MiB | 42.2 MiB | 0.0 MiB |
| challenge | example2 | 81 | 54.4 ms | 1.8 ms | 30× | 22.3 MiB | 42.5 MiB | 0.4 MiB |
| challenge | example3 | 90 | 52.3 ms | 1.8 ms | 30× | 22.3 MiB | 42.5 MiB | 0.0 MiB |
| challenge | example4 | 100 | 52.7 ms | 1.8 ms | 30× | 22.3 MiB | 42.5 MiB | 0.0 MiB |
| triangle_loop | loop | 100 | 54.6 ms | 1.9 ms | 29× | 22.3 MiB | 42.4 MiB | 0.1 MiB |
| corner_islands | island_hunters | 100 | 54.7 ms | 1.8 ms | 31× | 22.3 MiB | 42.4 MiB | 0.2 MiB |
| corner_islands | main_hunted | 90 | 52.4 ms | 1.8 ms | 29× | 22.3 MiB | 42.4 MiB | 0.0 MiB |
| corner_islands | main_hunted_slack | 100 | 55.0 ms | 1.8 ms | 31× | 22.5 MiB | 42.5 MiB | 0.1 MiB |
| corner_islands | everything_hunted | 72.9 | 52.3 ms | 1.9 ms | 28× | 22.5 MiB | 42.5 MiB | 0.0 MiB |
| corner_split | no_hunters | 0 | 57.0 ms | 1.5 ms | 39× | 22.5 MiB | 42.3 MiB | 0.0 MiB |
| corner_split | hunters | 0 | 52.6 ms | 1.4 ms | 36× | 22.5 MiB | 42.3 MiB | 0.0 MiB |
| corner_unusable_arrival | no_hunters | 0 | 55.8 ms | 1.3 ms | 42× | 22.5 MiB | 42.2 MiB | 0.1 MiB |
| corner_same_planet | no_hunters | 100 | 53.7 ms | 1.6 ms | 33× | 22.5 MiB | 42.5 MiB | 0.1 MiB |
| corner_same_planet | hunter_day0 | 90 | 59.0 ms | 1.7 ms | 36× | 22.5 MiB | 42.5 MiB | 0.0 MiB |
| corner_same_planet | hunter_day1 | 100 | 52.0 ms | 1.5 ms | 34× | 22.5 MiB | 42.5 MiB | 0.0 MiB |
| corner_long_routes | exact | 100 | 52.0 ms | 1.5 ms | 34× | 22.5 MiB | 42.4 MiB | 0.2 MiB |
| corner_long_routes | refuel_hunted | 81 | 76.8 ms | 1.9 ms | 40× | 22.5 MiB | 42.6 MiB | 0.2 MiB |
| corner_long_routes | one_day_short | 0 | 53.2 ms | 1.3 ms | 42× | 22.5 MiB | 42.6 MiB | 0.0 MiB |
| corner_long_routes | long_countdown | 90 | 56.4 ms | 2.0 ms | 29× | 22.5 MiB | 42.7 MiB | 0.1 MiB |
| corner_route_rows | fast | 100 | 55.8 ms | 1.9 ms | 29× | 22.5 MiB | 42.4 MiB | 0.2 MiB |
| corner_route_rows | fast_hunted | 90 | 54.1 ms | 1.9 ms | 29× | 22.5 MiB | 42.5 MiB | 0.2 MiB |
| corner_route_rows | slow_parallel_route | 100 | 51.9 ms | 1.6 ms | 33× | 22.5 MiB | 42.5 MiB | 0.0 MiB |
| corner_hunter_inputs | duplicates | 90 | 55.0 ms | 1.8 ms | 31× | 22.5 MiB | 42.4 MiB | 0.2 MiB |
| corner_hunter_inputs | unknown_planets | 100 | 53.7 ms | 1.6 ms | 34× | 22.5 MiB | 42.4 MiB | 0.0 MiB |
| corner_hunter_inputs | after_countdown | 100 | 52.7 ms | 1.6 ms | 34× | 22.5 MiB | 42.4 MiB | 0.0 MiB |
| corner_hunter_inputs | departure_day0 | 90 | 52.9 ms | 1.6 ms | 34× | 22.5 MiB | 42.4 MiB | 0.0 MiB |
| corner_hunter_inputs | arrival_hunted | 90 | 57.2 ms | 1.7 ms | 33× | 22.5 MiB | 42.5 MiB | 0.1 MiB |
| corner_hunter_inputs | arrival_hunted_slack | 100 | 53.4 ms | 1.9 ms | 28× | 22.5 MiB | 42.5 MiB | 0.0 MiB |
| corner_k_ladder | k00 | 100 | 54.8 ms | 1.8 ms | 30× | 22.5 MiB | 42.4 MiB | 0.2 MiB |
| corner_k_ladder | k01 | 90 | 53.3 ms | 1.7 ms | 32× | 22.5 MiB | 42.4 MiB | 0.0 MiB |
| corner_k_ladder | k02 | 81 | 51.9 ms | 1.8 ms | 29× | 22.5 MiB | 42.4 MiB | 0.0 MiB |
| corner_k_ladder | k03 | 72.9 | 52.7 ms | 1.8 ms | 29× | 22.5 MiB | 42.4 MiB | 0.0 MiB |
| corner_k_ladder | k05 | 59.05 | 52.6 ms | 1.8 ms | 29× | 22.5 MiB | 42.4 MiB | 0.0 MiB |
| corner_k_ladder | k08 | 43.05 | 54.6 ms | 1.9 ms | 29× | 22.5 MiB | 42.4 MiB | 0.0 MiB |
| corner_k_ladder | k13 | 25.42 | 57.5 ms | 2.1 ms | 28× | 22.5 MiB | 42.4 MiB | 0.0 MiB |
| corner_k_ladder | k22 | 9.848 | 55.4 ms | 2.0 ms | 28× | 22.5 MiB | 42.4 MiB | 0.0 MiB |
| corner_k_ladder | k22_slack1 | 31.38 | 53.9 ms | 2.0 ms | 27× | 22.5 MiB | 42.4 MiB | 0.0 MiB |
| corner_k_ladder | k22_slack5 | 90 | 57.5 ms | 2.2 ms | 26× | 22.5 MiB | 42.4 MiB | 0.0 MiB |
| corner_k_tiny | k60 | 0.1797 | 57.2 ms | 4.9 ms | 12× | 22.5 MiB | 42.5 MiB | 0.3 MiB |
| corner_k_tiny | k95 | 0.004498 | 60.4 ms | 5.9 ms | 10× | 22.5 MiB | 42.6 MiB | 0.1 MiB |
| corner_k_tiny | k98 | 0.003279 | 56.9 ms | 5.8 ms | 10× | 22.5 MiB | 42.8 MiB | 0.1 MiB |
| corner_complex | share10_slack0 | 100 | 51.4 ms | 1.8 ms | 28× | 22.5 MiB | 42.3 MiB | 0.1 MiB |
| corner_complex | share30_slack0 | 90 | 52.8 ms | 2.3 ms | 23× | 22.5 MiB | 42.7 MiB | 0.3 MiB |
| corner_complex | share50_slack2 | 100 | 54.3 ms | 2.8 ms | 20× | 22.5 MiB | 43.1 MiB | 0.1 MiB |
| corner_complex | share70_slack0 | 81 | 58.2 ms | 3.0 ms | 20× | 22.5 MiB | 43.3 MiB | 0.3 MiB |
| corner_complex | share85_slack4 | 65.61 | 57.5 ms | 3.2 ms | 18× | 22.5 MiB | 43.8 MiB | 0.2 MiB |
| corner_complex | share100_slack3 | 65.61 | 54.3 ms | 3.3 ms | 16× | 22.5 MiB | 44.1 MiB | 0.2 MiB |
| corner_maze | patrol_column2_even_days | 100 | 52.2 ms | 2.1 ms | 25× | 22.5 MiB | 42.6 MiB | 0.1 MiB |
| corner_maze | blockade_column2 | 90 | 54.2 ms | 3.0 ms | 18× | 22.5 MiB | 42.8 MiB | 0.1 MiB |
| corner_maze | random_half | 72.9 | 55.6 ms | 3.7 ms | 15× | 22.5 MiB | 43.3 MiB | 0.4 MiB |
| corner_maze | random_most | 53.14 | 55.5 ms | 5.5 ms | 10× | 22.5 MiB | 44.2 MiB | 0.4 MiB |
| dense12 | no_hunters | 100 | 52.4 ms | 1.6 ms | 32× | 22.5 MiB | 42.4 MiB | 0.2 MiB |
| dense12 | hunters_2000 | 81 | 57.8 ms | 148.2 ms | 0× | 22.5 MiB | 47.3 MiB | 3.3 MiB |
| dense12 | max_limits | 81 | 76.1 ms | 163.5 ms | 0× | 22.8 MiB | 56.1 MiB | 4.9 MiB |
| dense12 | unreachable | 0 | 54.8 ms | 1.5 ms | 35× | 22.8 MiB | 54.5 MiB | 0.0 MiB |
| graph30 | no_hunters | 100 | 55.4 ms | 1.7 ms | 33× | 22.8 MiB | 42.2 MiB | 0.1 MiB |
| graph30 | hunters_2000 | 65.61 | 60.5 ms | 22.5 ms | 3× | 22.8 MiB | 44.3 MiB | 1.2 MiB |
| graph30 | max_limits | 81 | 72.8 ms | 243.2 ms | 0× | 22.8 MiB | 57.3 MiB | 6.2 MiB |
| graph30 | unreachable | 0 | 55.5 ms | 1.5 ms | 37× | 22.8 MiB | 55.7 MiB | 0.0 MiB |
| graph60 | no_hunters | 100 | 55.2 ms | 1.6 ms | 34× | 22.8 MiB | 42.1 MiB | 0.2 MiB |
| graph60 | hunters_2000 | 90 | 60.5 ms | 12.4 ms | 5× | 22.8 MiB | 44.0 MiB | 1.0 MiB |
| graph60 | max_limits | 90 | 77.6 ms | 250.5 ms | 0× | 22.8 MiB | 57.9 MiB | 7.1 MiB |
| graph60 | unreachable | 0 | 56.0 ms | 1.5 ms | 37× | 22.8 MiB | 56.5 MiB | 0.0 MiB |

## When the backend's build pays off

Requests after which building the app database once costs less than running the CLI every time
(build time ÷ average time saved per request).

| Dataset | Build app DB | Saved per request | Break-even (requests) |
|---|---:|---:|---:|
| challenge | 511.1 ms | 52.4 ms | 9.7 |
| triangle_loop | 327.3 ms | 52.7 ms | 6.2 |
| corner_islands | 304.6 ms | 51.8 ms | 5.9 |
| corner_split | 297.5 ms | 53.4 ms | 5.6 |
| corner_unusable_arrival | 304.3 ms | 54.4 ms | 5.6 |
| corner_same_planet | 280.0 ms | 53.3 ms | 5.3 |
| corner_long_routes | 340.2 ms | 57.9 ms | 5.9 |
| corner_route_rows | 349.4 ms | 52.1 ms | 6.7 |
| corner_hunter_inputs | 314.7 ms | 52.5 ms | 6.0 |
| corner_k_ladder | 289.3 ms | 52.5 ms | 5.5 |
| corner_k_tiny | 373.5 ms | 52.6 ms | 7.1 |
| corner_complex | 907.1 ms | 52.0 ms | 17.4 |
| corner_maze | 355.0 ms | 50.8 ms | 7.0 |
| dense12 | 987.9 ms | none | — |
| graph30 | 1.45 s | none | — |
| graph60 | 4.47 s | none | — |

Odds check: ✅ CLI, API and expected values all agree
