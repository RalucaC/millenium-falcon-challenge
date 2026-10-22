# corner_route_rows

Duplicate rows (same and reversed order), parallel routes with different times, self-loops and a route longer than the autonomy: the CLI prints a warning for each skipped row.

- Data size: 8.3 KiB (routes database 8.0 KiB, 3 Empire files)
- Planets: 3
- Routes: 9 rows, 4 usable (2 duplicate, 2 self-loop, 1 longer than the autonomy skipped); travel times 1-4 days
- Autonomy 5; A → C

| Empire file | Countdown | Hunters | Tested | Odds |
|---|---:|---:|---|---:|
| fast.json | 3 | 0 | None | 100 |
| fast_hunted.json | 3 | 1 | On the fastest path's middle planet | 90 |
| slow_parallel_route.json | 5 | 4 | On the fast schedule's planet-days: the slower parallel route wins | 100 |
