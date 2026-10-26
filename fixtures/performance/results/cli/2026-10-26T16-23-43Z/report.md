# CLI performance run 2026-10-26T16:23:43Z

- Commit: `7a8b43f` (with uncommitted changes)
- Machine: Intel(R) Core(TM) i7-8750H CPU @ 2.20GHz, 12 CPUs, 15.5 GiB RAM; Linux 6.14.0-35-generic; host `muxi`
- Python: 3.12.3 (/media/raluca/milo1/raluca/repos/millenium-falcon/.venv/bin/python3)
- CLI: python -m odds_core.cli (odds-core/src)
- Datasets: challenge, triangle_loop, corner_islands, corner_split, corner_unusable_arrival, corner_same_planet, corner_long_routes, corner_route_rows, corner_hunter_inputs, corner_k_ladder, corner_k_tiny, corner_complex, corner_maze, dense12, graph30, graph60, graph100, graph150, graph500, graph1000, graph10000, graph100000, graph500000
- 3 repeat(s) per empire: Median is the reported time, memory is the highest peak RSS

One process per run: start, read inputs, search the graph, print the odds.

| Dataset | Empire | Odds | Median | Min | Max | Peak memory |
|---|---|---:|---:|---:|---:|---:|
| challenge | example1 | 0 | 74.3 ms | 65.9 ms | 97.0 ms | 16.3 MiB |
| challenge | example2 | 81 | 103.2 ms | 89.2 ms | 118.0 ms | 16.4 MiB |
| challenge | example3 | 90 | 56.0 ms | 54.6 ms | 86.6 ms | 16.4 MiB |
| challenge | example4 | 100 | 56.9 ms | 55.6 ms | 89.9 ms | 16.5 MiB |
| triangle_loop | loop | 100 | 56.8 ms | 55.3 ms | 63.8 ms | 16.5 MiB |
| corner_islands | island_hunters | 100 | 55.8 ms | 55.7 ms | 88.9 ms | 16.4 MiB |
| corner_islands | main_hunted | 90 | 65.1 ms | 56.1 ms | 85.4 ms | 16.4 MiB |
| corner_islands | main_hunted_slack | 100 | 71.5 ms | 51.3 ms | 101.1 ms | 16.4 MiB |
| corner_islands | everything_hunted | 72.9 | 61.7 ms | 55.6 ms | 89.4 ms | 16.5 MiB |
| corner_split | no_hunters | 0 | 60.2 ms | 57.2 ms | 87.7 ms | 16.3 MiB |
| corner_split | hunters | 0 | 55.2 ms | 53.5 ms | 84.2 ms | 16.3 MiB |
| corner_unusable_arrival | no_hunters | 0 | 54.5 ms | 53.0 ms | 84.8 ms | 16.3 MiB |
| corner_same_planet | no_hunters | 100 | 61.2 ms | 58.3 ms | 103.1 ms | 16.4 MiB |
| corner_same_planet | hunter_day0 | 90 | 55.4 ms | 54.8 ms | 86.3 ms | 16.5 MiB |
| corner_same_planet | hunter_day1 | 100 | 61.9 ms | 54.4 ms | 103.9 ms | 16.4 MiB |
| corner_long_routes | exact | 100 | 54.8 ms | 54.1 ms | 83.7 ms | 16.4 MiB |
| corner_long_routes | refuel_hunted | 81 | 57.0 ms | 53.3 ms | 85.0 ms | 16.5 MiB |
| corner_long_routes | one_day_short | 0 | 62.0 ms | 55.1 ms | 102.6 ms | 16.4 MiB |
| corner_long_routes | long_countdown | 90 | 65.2 ms | 55.9 ms | 98.3 ms | 16.5 MiB |
| corner_route_rows | fast | 100 | 52.3 ms | 51.8 ms | 85.6 ms | 16.4 MiB |
| corner_route_rows | fast_hunted | 90 | 54.2 ms | 54.2 ms | 83.6 ms | 16.5 MiB |
| corner_route_rows | slow_parallel_route | 100 | 63.2 ms | 56.0 ms | 87.0 ms | 16.5 MiB |
| corner_hunter_inputs | duplicates | 90 | 61.9 ms | 56.0 ms | 103.6 ms | 16.5 MiB |
| corner_hunter_inputs | unknown_planets | 100 | 54.6 ms | 54.3 ms | 86.2 ms | 16.3 MiB |
| corner_hunter_inputs | after_countdown | 100 | 53.7 ms | 52.7 ms | 84.9 ms | 16.4 MiB |
| corner_hunter_inputs | departure_day0 | 90 | 74.7 ms | 56.6 ms | 104.0 ms | 16.4 MiB |
| corner_hunter_inputs | arrival_hunted | 90 | 55.7 ms | 54.6 ms | 55.9 ms | 16.5 MiB |
| corner_hunter_inputs | arrival_hunted_slack | 100 | 55.1 ms | 53.3 ms | 83.6 ms | 16.4 MiB |
| corner_k_ladder | k00 | 100 | 56.4 ms | 53.6 ms | 86.6 ms | 16.4 MiB |
| corner_k_ladder | k01 | 90 | 61.7 ms | 57.0 ms | 102.1 ms | 16.5 MiB |
| corner_k_ladder | k02 | 81 | 54.9 ms | 52.0 ms | 89.9 ms | 16.5 MiB |
| corner_k_ladder | k03 | 72.9 | 55.9 ms | 54.5 ms | 82.9 ms | 16.5 MiB |
| corner_k_ladder | k05 | 59.05 | 53.8 ms | 53.0 ms | 85.3 ms | 16.4 MiB |
| corner_k_ladder | k08 | 43.05 | 55.2 ms | 53.1 ms | 84.9 ms | 16.4 MiB |
| corner_k_ladder | k13 | 25.42 | 54.5 ms | 54.3 ms | 57.8 ms | 16.4 MiB |
| corner_k_ladder | k22 | 9.848 | 56.7 ms | 56.2 ms | 85.1 ms | 16.5 MiB |
| corner_k_ladder | k22_slack1 | 31.38 | 55.8 ms | 54.4 ms | 83.5 ms | 16.5 MiB |
| corner_k_ladder | k22_slack5 | 90 | 63.7 ms | 54.9 ms | 101.2 ms | 16.4 MiB |
| corner_k_tiny | k60 | 0.1797 | 58.5 ms | 57.0 ms | 88.4 ms | 16.7 MiB |
| corner_k_tiny | k95 | 0.004498 | 62.3 ms | 58.3 ms | 96.6 ms | 16.8 MiB |
| corner_k_tiny | k98 | 0.003279 | 61.2 ms | 61.1 ms | 88.6 ms | 16.6 MiB |
| corner_complex | share10_slack0 | 100 | 55.0 ms | 53.2 ms | 84.0 ms | 16.4 MiB |
| corner_complex | share30_slack0 | 90 | 56.4 ms | 54.1 ms | 88.6 ms | 16.4 MiB |
| corner_complex | share50_slack2 | 100 | 57.8 ms | 56.9 ms | 84.7 ms | 16.6 MiB |
| corner_complex | share70_slack0 | 81 | 64.2 ms | 55.9 ms | 87.6 ms | 16.6 MiB |
| corner_complex | share85_slack4 | 65.61 | 61.4 ms | 61.2 ms | 88.2 ms | 16.7 MiB |
| corner_complex | share100_slack3 | 65.61 | 72.5 ms | 58.1 ms | 103.7 ms | 16.7 MiB |
| corner_maze | patrol_column2_even_days | 100 | 72.5 ms | 59.2 ms | 108.6 ms | 16.4 MiB |
| corner_maze | blockade_column2 | 90 | 58.6 ms | 56.4 ms | 89.2 ms | 16.6 MiB |
| corner_maze | random_half | 72.9 | 57.5 ms | 56.8 ms | 86.0 ms | 16.7 MiB |
| corner_maze | random_most | 53.14 | 60.3 ms | 57.7 ms | 88.6 ms | 16.7 MiB |
| dense12 | no_hunters | 100 | 60.8 ms | 55.6 ms | 107.6 ms | 16.5 MiB |
| dense12 | hunters_2000 | 81 | 61.8 ms | 58.5 ms | 88.4 ms | 17.1 MiB |
| dense12 | max_limits | 81 | 74.8 ms | 72.2 ms | 76.8 ms | 19.5 MiB |
| dense12 | unreachable | 0 | 56.2 ms | 55.1 ms | 83.7 ms | 16.3 MiB |
| graph30 | no_hunters | 100 | 55.7 ms | 55.3 ms | 86.2 ms | 16.4 MiB |
| graph30 | hunters_2000 | 65.61 | 59.2 ms | 58.8 ms | 62.7 ms | 17.1 MiB |
| graph30 | max_limits | 81 | 72.1 ms | 70.5 ms | 102.7 ms | 19.5 MiB |
| graph30 | unreachable | 0 | 56.9 ms | 54.3 ms | 83.0 ms | 16.4 MiB |
| graph60 | no_hunters | 100 | 63.2 ms | 55.2 ms | 87.7 ms | 16.4 MiB |
| graph60 | hunters_2000 | 90 | 69.7 ms | 60.1 ms | 105.2 ms | 17.0 MiB |
| graph60 | max_limits | 90 | 76.2 ms | 75.7 ms | 109.9 ms | 19.9 MiB |
| graph60 | unreachable | 0 | 56.1 ms | 54.8 ms | 84.5 ms | 16.3 MiB |
| graph100 | no_hunters | 100 | 57.6 ms | 56.4 ms | 73.2 ms | 16.5 MiB |
| graph100 | hunters_2000 | 90 | 61.5 ms | 61.1 ms | 89.0 ms | 17.3 MiB |
| graph100 | max_limits | 100 | 81.2 ms | 80.6 ms | 111.7 ms | 20.2 MiB |
| graph100 | unreachable | 0 | 59.6 ms | 55.7 ms | 87.3 ms | 16.4 MiB |
| graph150 | no_hunters | 100 | 55.5 ms | 54.0 ms | 84.8 ms | 16.5 MiB |
| graph150 | hunters_2000 | 100 | 61.3 ms | 59.0 ms | 88.3 ms | 17.1 MiB |
| graph150 | max_limits | 100 | 79.6 ms | 77.1 ms | 136.1 ms | 19.9 MiB |
| graph150 | unreachable | 0 | 58.5 ms | 55.1 ms | 59.3 ms | 16.4 MiB |
| graph500 | no_hunters | 100 | 60.3 ms | 59.2 ms | 90.5 ms | 16.8 MiB |
| graph500 | hunters_2000 | 100 | 119.6 ms | 87.7 ms | 129.8 ms | 18.8 MiB |
| graph500 | max_limits | 100 | 143.4 ms | 135.1 ms | 168.8 ms | 23.1 MiB |
| graph500 | unreachable | 0 | 62.2 ms | 57.5 ms | 108.5 ms | 16.7 MiB |
| graph1000 | k01 | 90 | 63.1 ms | 61.1 ms | 90.8 ms | 17.3 MiB |
| graph1000 | k02 | 81 | 69.7 ms | 65.0 ms | 94.6 ms | 17.3 MiB |
| graph1000 | k04 | 65.61 | 62.3 ms | 62.0 ms | 94.1 ms | 17.2 MiB |
| graph1000 | k05 | 59.05 | 62.9 ms | 61.9 ms | 70.6 ms | 17.2 MiB |
| graph1000 | k10 | 34.87 | 65.1 ms | 61.9 ms | 119.9 ms | 17.4 MiB |
| graph10000 | k01 | 90 | 126.4 ms | 123.4 ms | 151.0 ms | 22.7 MiB |
| graph10000 | k02 | 81 | 130.6 ms | 123.4 ms | 151.6 ms | 22.9 MiB |
| graph10000 | k04 | 65.61 | 126.9 ms | 125.6 ms | 173.5 ms | 23.6 MiB |
| graph10000 | k05 | 59.05 | 137.9 ms | 136.8 ms | 194.9 ms | 23.7 MiB |
| graph10000 | k10 | 34.87 | 142.2 ms | 139.0 ms | 167.5 ms | 23.8 MiB |
| graph100000 | k01 | 90 | 744.8 ms | 727.6 ms | 827.9 ms | 71.8 MiB |
| graph100000 | k03 | 72.9 | 793.1 ms | 719.7 ms | 855.8 ms | 71.9 MiB |
| graph100000 | k05 | 59.05 | 761.8 ms | 753.3 ms | 878.6 ms | 71.9 MiB |
| graph100000 | k06 | 53.14 | 771.4 ms | 710.0 ms | 809.2 ms | 71.8 MiB |
| graph100000 | k07 | 47.83 | 754.1 ms | 744.8 ms | 799.0 ms | 71.8 MiB |
| graph100000 | k13 | 25.42 | 860.0 ms | 833.3 ms | 908.5 ms | 71.8 MiB |
| graph100000 | k18 | 15.01 | 815.6 ms | 776.8 ms | 815.9 ms | 71.9 MiB |
| graph100000 | k25 | 7.179 | 809.8 ms | 778.2 ms | 813.8 ms | 71.9 MiB |
| graph100000 | k27 | 5.815 | 776.0 ms | 758.2 ms | 954.6 ms | 72.0 MiB |
| graph100000 | k32 | 3.434 | 763.9 ms | 740.5 ms | 799.3 ms | 72.0 MiB |
| graph500000 | k01 | 90 | 4.25 s | 4.25 s | 4.33 s | 283.4 MiB |
| graph500000 | k03 | 72.9 | 4.32 s | 4.29 s | 4.72 s | 283.3 MiB |
| graph500000 | k05 | 59.05 | 4.23 s | 4.12 s | 4.34 s | 283.5 MiB |
| graph500000 | k06 | 53.14 | 4.32 s | 4.23 s | 4.56 s | 283.4 MiB |
| graph500000 | k07 | 47.83 | 4.37 s | 4.36 s | 4.41 s | 283.6 MiB |
| graph500000 | k13 | 25.42 | 4.31 s | 4.27 s | 4.40 s | 283.6 MiB |
| graph500000 | k18 | 15.01 | 4.22 s | 4.22 s | 4.26 s | 283.6 MiB |
| graph500000 | k25 | 7.179 | 4.32 s | 4.18 s | 4.48 s | 283.6 MiB |
| graph500000 | k27 | 5.815 | 4.39 s | 4.37 s | 4.43 s | 283.7 MiB |
| graph500000 | k32 | 3.434 | 4.38 s | 4.34 s | 4.57 s | 283.6 MiB |

Total of the medians: 56.70 s

Odds check: ✅ all odds match the expected values
