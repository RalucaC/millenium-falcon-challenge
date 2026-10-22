# Performance run 2026-10-22T15:12:22Z

- Commit: `cd323ef` (with uncommitted changes)
- Machine: Intel(R) Core(TM) i7-8750H CPU @ 2.20GHz, 12 CPUs, Linux; Python 3.12.3
- CLI: python -m odds_core.cli (odds-core/src); API: gunicorn, 1 worker, odds-core/src
- 3 repeat(s) per measurement: times are medians, memory is the highest peak RSS

## Backend one-time setup (per dataset)

| Dataset | Build app DB | Build peak memory | App DB size | Server startup | Idle worker memory |
|---|---:|---:|---:|---:|---:|
| challenge | 308.8 ms | 43.7 MiB | 36 KiB | 247.5 ms | 42.1 MiB |
| triangle_loop | 340.3 ms | 43.6 MiB | 36 KiB | 246.9 ms | 42.2 MiB |
| corner_islands | 340.7 ms | 43.7 MiB | 36 KiB | 249.1 ms | 42.2 MiB |
| corner_split | 315.2 ms | 43.6 MiB | 36 KiB | 242.7 ms | 42.1 MiB |
| corner_unusable_arrival | 333.3 ms | 43.6 MiB | 36 KiB | 237.9 ms | 42.2 MiB |
| corner_same_planet | 359.8 ms | 43.6 MiB | 36 KiB | 246.7 ms | 42.2 MiB |
| corner_long_routes | 315.2 ms | 43.6 MiB | 36 KiB | 241.9 ms | 42.0 MiB |
| corner_route_rows | 360.6 ms | 43.6 MiB | 36 KiB | 238.6 ms | 42.1 MiB |
| corner_hunter_inputs | 320.5 ms | 43.7 MiB | 36 KiB | 240.7 ms | 42.1 MiB |
| corner_k_ladder | 303.1 ms | 43.5 MiB | 36 KiB | 246.6 ms | 41.9 MiB |
| corner_k_tiny | 340.5 ms | 43.7 MiB | 36 KiB | 246.0 ms | 42.1 MiB |
| corner_complex | 1.20 s | 64.7 MiB | 8,056 KiB | 242.1 ms | 42.1 MiB |
| corner_maze | 358.1 ms | 44.5 MiB | 236 KiB | 249.6 ms | 42.2 MiB |
| dense12 | 1.34 s | 60.3 MiB | 6,424 KiB | 241.5 ms | 42.2 MiB |
| graph30 | 1.85 s | 66.7 MiB | 10,888 KiB | 247.8 ms | 42.1 MiB |
| graph60 | 5.06 s | 68.5 MiB | 11,960 KiB | 241.9 ms | 42.2 MiB |

## Per run: CLI vs API

CLI: one process per run (start, read inputs, build paths, search). API: one HTTP request to the running
server (paths already in its database). Memory: peak RSS of the CLI process; peak RSS of the server worker
during the request (it includes Django, ~42 MiB idle, and memory kept from earlier requests), and how much
the request added on top of what the worker held just before it.

| Dataset | Empire | Odds | CLI time | API time | CLI ÷ API | CLI peak memory | API worker peak | API request added |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| challenge | example1 | 0 | 55.4 ms | 1.1 ms | 51× | 22.4 MiB | 42.1 MiB | 0.0 MiB |
| challenge | example2 | 81 | 55.7 ms | 1.6 ms | 35× | 22.4 MiB | 42.4 MiB | 0.3 MiB |
| challenge | example3 | 90 | 54.4 ms | 1.5 ms | 36× | 22.4 MiB | 42.4 MiB | 0.0 MiB |
| challenge | example4 | 100 | 53.8 ms | 1.5 ms | 35× | 22.4 MiB | 42.4 MiB | 0.0 MiB |
| triangle_loop | loop | 100 | 53.9 ms | 1.6 ms | 34× | 22.4 MiB | 42.4 MiB | 0.2 MiB |
| corner_islands | island_hunters | 100 | 57.7 ms | 1.6 ms | 35× | 22.4 MiB | 42.5 MiB | 0.2 MiB |
| corner_islands | main_hunted | 90 | 55.7 ms | 1.5 ms | 38× | 22.4 MiB | 42.5 MiB | 0.0 MiB |
| corner_islands | main_hunted_slack | 100 | 59.0 ms | 1.5 ms | 40× | 22.4 MiB | 42.5 MiB | 0.0 MiB |
| corner_islands | everything_hunted | 72.9 | 57.3 ms | 1.6 ms | 36× | 22.4 MiB | 42.6 MiB | 0.1 MiB |
| corner_split | no_hunters | 0 | 55.9 ms | 1.0 ms | 53× | 22.4 MiB | 42.1 MiB | 0.0 MiB |
| corner_split | hunters | 0 | 58.1 ms | 1.1 ms | 54× | 22.4 MiB | 42.2 MiB | 0.1 MiB |
| corner_unusable_arrival | no_hunters | 0 | 56.3 ms | 1.0 ms | 54× | 22.4 MiB | 42.2 MiB | 0.0 MiB |
| corner_same_planet | no_hunters | 100 | 55.5 ms | 1.5 ms | 36× | 22.4 MiB | 42.3 MiB | 0.2 MiB |
| corner_same_planet | hunter_day0 | 90 | 54.1 ms | 1.4 ms | 38× | 22.4 MiB | 42.3 MiB | 0.0 MiB |
| corner_same_planet | hunter_day1 | 100 | 54.3 ms | 1.4 ms | 38× | 22.4 MiB | 42.3 MiB | 0.0 MiB |
| corner_long_routes | exact | 100 | 56.5 ms | 1.5 ms | 38× | 22.4 MiB | 42.3 MiB | 0.2 MiB |
| corner_long_routes | refuel_hunted | 81 | 56.3 ms | 1.7 ms | 33× | 22.4 MiB | 42.5 MiB | 0.2 MiB |
| corner_long_routes | one_day_short | 0 | 55.6 ms | 1.0 ms | 54× | 22.4 MiB | 42.5 MiB | 0.0 MiB |
| corner_long_routes | long_countdown | 90 | 58.9 ms | 1.8 ms | 32× | 22.4 MiB | 42.6 MiB | 0.1 MiB |
| corner_route_rows | fast | 100 | 59.2 ms | 1.5 ms | 39× | 22.4 MiB | 42.4 MiB | 0.2 MiB |
| corner_route_rows | fast_hunted | 90 | 55.0 ms | 1.5 ms | 36× | 22.4 MiB | 42.4 MiB | 0.0 MiB |
| corner_route_rows | slow_parallel_route | 100 | 55.0 ms | 1.5 ms | 37× | 22.4 MiB | 42.4 MiB | 0.0 MiB |
| corner_hunter_inputs | duplicates | 90 | 53.6 ms | 1.6 ms | 34× | 22.4 MiB | 42.4 MiB | 0.2 MiB |
| corner_hunter_inputs | unknown_planets | 100 | 54.1 ms | 1.5 ms | 35× | 22.4 MiB | 42.4 MiB | 0.0 MiB |
| corner_hunter_inputs | after_countdown | 100 | 54.7 ms | 1.4 ms | 39× | 22.4 MiB | 42.4 MiB | 0.0 MiB |
| corner_hunter_inputs | departure_day0 | 90 | 55.0 ms | 1.4 ms | 39× | 22.4 MiB | 42.4 MiB | 0.0 MiB |
| corner_hunter_inputs | arrival_hunted | 90 | 56.9 ms | 1.5 ms | 39× | 22.4 MiB | 42.4 MiB | 0.0 MiB |
| corner_hunter_inputs | arrival_hunted_slack | 100 | 54.1 ms | 1.4 ms | 38× | 22.4 MiB | 42.4 MiB | 0.0 MiB |
| corner_k_ladder | k00 | 100 | 56.1 ms | 1.5 ms | 38× | 22.4 MiB | 42.2 MiB | 0.2 MiB |
| corner_k_ladder | k01 | 90 | 54.5 ms | 1.4 ms | 38× | 22.4 MiB | 42.3 MiB | 0.2 MiB |
| corner_k_ladder | k02 | 81 | 54.7 ms | 1.6 ms | 35× | 22.4 MiB | 42.3 MiB | 0.0 MiB |
| corner_k_ladder | k03 | 72.9 | 54.6 ms | 1.8 ms | 31× | 22.4 MiB | 42.3 MiB | 0.0 MiB |
| corner_k_ladder | k05 | 59.05 | 55.0 ms | 1.8 ms | 31× | 22.4 MiB | 42.3 MiB | 0.0 MiB |
| corner_k_ladder | k08 | 43.05 | 56.0 ms | 1.7 ms | 34× | 22.4 MiB | 42.3 MiB | 0.0 MiB |
| corner_k_ladder | k13 | 25.42 | 55.0 ms | 1.7 ms | 33× | 22.4 MiB | 42.5 MiB | 0.1 MiB |
| corner_k_ladder | k22 | 9.848 | 55.4 ms | 1.8 ms | 31× | 22.4 MiB | 42.6 MiB | 0.1 MiB |
| corner_k_ladder | k22_slack1 | 31.38 | 54.4 ms | 1.8 ms | 31× | 22.4 MiB | 42.6 MiB | 0.0 MiB |
| corner_k_ladder | k22_slack5 | 90 | 55.5 ms | 1.7 ms | 33× | 22.4 MiB | 42.6 MiB | 0.0 MiB |
| corner_k_tiny | k60 | 0.1797 | 60.4 ms | 4.8 ms | 12× | 22.4 MiB | 42.6 MiB | 0.6 MiB |
| corner_k_tiny | k95 | 0.004498 | 60.9 ms | 6.4 ms | 9× | 22.4 MiB | 42.7 MiB | 0.1 MiB |
| corner_k_tiny | k98 | 0.003279 | 61.1 ms | 6.1 ms | 10× | 22.4 MiB | 42.9 MiB | 0.1 MiB |
| corner_complex | share10_slack0 | 100 | 398.2 ms | 1.8 ms | 224× | 35.3 MiB | 42.4 MiB | 0.3 MiB |
| corner_complex | share30_slack0 | 90 | 393.3 ms | 2.0 ms | 201× | 35.4 MiB | 42.8 MiB | 0.3 MiB |
| corner_complex | share50_slack2 | 100 | 391.3 ms | 2.3 ms | 172× | 35.3 MiB | 43.2 MiB | 0.1 MiB |
| corner_complex | share70_slack0 | 81 | 389.5 ms | 2.5 ms | 155× | 35.6 MiB | 43.5 MiB | 0.3 MiB |
| corner_complex | share85_slack4 | 65.61 | 391.6 ms | 3.4 ms | 116× | 35.6 MiB | 43.8 MiB | 0.2 MiB |
| corner_complex | share100_slack3 | 65.61 | 395.0 ms | 3.2 ms | 124× | 35.6 MiB | 44.2 MiB | 0.2 MiB |
| corner_maze | patrol_column2_even_days | 100 | 62.6 ms | 2.5 ms | 25× | 22.4 MiB | 42.6 MiB | 0.3 MiB |
| corner_maze | blockade_column2 | 90 | 63.0 ms | 3.8 ms | 17× | 22.4 MiB | 42.9 MiB | 0.1 MiB |
| corner_maze | random_half | 72.9 | 63.1 ms | 4.0 ms | 16× | 22.4 MiB | 43.2 MiB | 0.2 MiB |
| corner_maze | random_most | 53.14 | 65.9 ms | 7.7 ms | 9× | 22.4 MiB | 44.2 MiB | 0.4 MiB |
| dense12 | no_hunters | 100 | 643.5 ms | 1.5 ms | 429× | 30.4 MiB | 42.3 MiB | 0.2 MiB |
| dense12 | hunters_2000 | 81 | 700.8 ms | 322.4 ms | 2× | 30.5 MiB | 47.4 MiB | 3.8 MiB |
| dense12 | max_limits | 81 | 766.0 ms | 389.8 ms | 2× | 31.6 MiB | 56.3 MiB | 4.9 MiB |
| dense12 | unreachable | 0 | 657.0 ms | 1.1 ms | 575× | 30.1 MiB | 54.6 MiB | 0.0 MiB |
| graph30 | no_hunters | 100 | 1.01 s | 1.5 ms | 657× | 37.6 MiB | 42.3 MiB | 0.2 MiB |
| graph30 | hunters_2000 | 65.61 | 1.03 s | 54.7 ms | 19× | 38.0 MiB | 45.7 MiB | 2.0 MiB |
| graph30 | max_limits | 81 | 1.19 s | 535.2 ms | 2× | 38.8 MiB | 58.6 MiB | 7.0 MiB |
| graph30 | unreachable | 0 | 1.02 s | 1.2 ms | 867× | 37.5 MiB | 57.0 MiB | 0.0 MiB |
| graph60 | no_hunters | 100 | 4.12 s | 1.6 ms | 2,639× | 39.6 MiB | 42.5 MiB | 0.2 MiB |
| graph60 | hunters_2000 | 90 | 4.09 s | 14.1 ms | 290× | 39.8 MiB | 44.3 MiB | 1.0 MiB |
| graph60 | max_limits | 90 | 4.28 s | 642.4 ms | 7× | 41.1 MiB | 58.6 MiB | 8.0 MiB |
| graph60 | unreachable | 0 | 3.90 s | 1.2 ms | 3,331× | 39.3 MiB | 56.7 MiB | 0.0 MiB |

## When the backend's build pays off

Requests after which building the app database once costs less than running the CLI every time
(build time ÷ average time saved per request).

| Dataset | Build app DB | Saved per request | Break-even (requests) |
|---|---:|---:|---:|
| challenge | 308.8 ms | 53.4 ms | 5.8 |
| triangle_loop | 340.3 ms | 52.3 ms | 6.5 |
| corner_islands | 340.7 ms | 55.9 ms | 6.1 |
| corner_split | 315.2 ms | 56.0 ms | 5.6 |
| corner_unusable_arrival | 333.3 ms | 55.3 ms | 6.0 |
| corner_same_planet | 359.8 ms | 53.2 ms | 6.8 |
| corner_long_routes | 315.2 ms | 55.3 ms | 5.7 |
| corner_route_rows | 360.6 ms | 54.9 ms | 6.6 |
| corner_hunter_inputs | 320.5 ms | 53.2 ms | 6.0 |
| corner_k_ladder | 303.1 ms | 53.5 ms | 5.7 |
| corner_k_tiny | 340.5 ms | 55.0 ms | 6.2 |
| corner_complex | 1.20 s | 390.7 ms | 3.1 |
| corner_maze | 358.1 ms | 59.1 ms | 6.1 |
| dense12 | 1.34 s | 513.1 ms | 2.6 |
| graph30 | 1.85 s | 913.0 ms | 2.0 |
| graph60 | 5.06 s | 3.93 s | 1.3 |

## Change since the previous run (same machine and CLI kind)

| Dataset | Empire | Target | Previous | Now | Change |
|---|---|---|---:|---:|---:|
| challenge | example1 | CLI | 57.2 ms | 55.4 ms | -3% |
| challenge | example1 | API | 1.1 ms | 1.1 ms | +3% |
| challenge | example2 | CLI | 55.7 ms | 55.7 ms | -0% |
| challenge | example2 | API | 1.6 ms | 1.6 ms | -4% |
| challenge | example3 | CLI | 56.9 ms | 54.4 ms | -4% |
| challenge | example3 | API | 1.6 ms | 1.5 ms | -3% |
| challenge | example4 | CLI | 58.2 ms | 53.8 ms | -8% |
| challenge | example4 | API | 1.6 ms | 1.5 ms | -2% |
| triangle_loop | loop | CLI | 55.6 ms | 53.9 ms | -3% |
| triangle_loop | loop | API | 1.7 ms | 1.6 ms | -6% |
| dense12 | no_hunters | CLI | 621.5 ms | 643.5 ms | +4% |
| dense12 | no_hunters | API | 1.5 ms | 1.5 ms | +2% |
| dense12 | hunters_2000 | CLI | 718.3 ms | 700.8 ms | -2% |
| dense12 | hunters_2000 | API | 306.8 ms | 322.4 ms | +5% |
| dense12 | max_limits | CLI | 821.8 ms | 766.0 ms | -7% |
| dense12 | max_limits | API | 404.3 ms | 389.8 ms | -4% |
| dense12 | unreachable | CLI | 652.0 ms | 657.0 ms | +1% |
| dense12 | unreachable | API | 1.2 ms | 1.1 ms | -3% |
| graph30 | no_hunters | CLI | 1.05 s | 1.01 s | -4% |
| graph30 | no_hunters | API | 1.6 ms | 1.5 ms | -3% |
| graph30 | hunters_2000 | CLI | 1.05 s | 1.03 s | -2% |
| graph30 | hunters_2000 | API | 57.7 ms | 54.7 ms | -5% |
| graph30 | max_limits | CLI | 1.22 s | 1.19 s | -3% |
| graph30 | max_limits | API | 614.9 ms | 535.2 ms | -13% |
| graph30 | unreachable | CLI | 1.01 s | 1.02 s | +2% |
| graph30 | unreachable | API | 1.2 ms | 1.2 ms | -4% |
| graph60 | no_hunters | CLI | 4.09 s | 4.12 s | +1% |
| graph60 | no_hunters | API | 1.6 ms | 1.6 ms | -1% |
| graph60 | hunters_2000 | CLI | 4.10 s | 4.09 s | -0% |
| graph60 | hunters_2000 | API | 13.8 ms | 14.1 ms | +2% |
| graph60 | max_limits | CLI | 4.29 s | 4.28 s | -0% |
| graph60 | max_limits | API | 665.5 ms | 642.4 ms | -3% |
| graph60 | unreachable | CLI | 4.27 s | 3.90 s | -9% |
| graph60 | unreachable | API | 1.2 ms | 1.2 ms | +1% |

Odds check: ✅ CLI, API and expected values all agree
