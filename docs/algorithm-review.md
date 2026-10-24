# Odds Algorithm

Step-by-step description of the odds algorithm. Rules: `docs/challenge.md`; overview: `docs/architecture.md`; implementation details: `docs/implementation-plan.md` (B2, B4).

Terms: a **route** is one row of `ROUTES` (a direct link between two planets); a **path** is a full trip from `departure` to `arrival`; a **leg** is one step of a path: the route between two consecutive stops, flown in one direction.

## Algorithm, step by step

### Part A: built once at startup

Done by `populate()` on the server, in memory in the CLI.

1. **Load the config** (`millennium-falcon.json`). `routes_db` is resolved relative to the JSON file.
2. **Read `ROUTES`** from the source DB, read-only, with `WHERE ORIGIN <> DESTINATION AND TRAVEL_TIME <= autonomy`. Dropped by the query:
   - Self-loops (`ORIGIN == DESTINATION`).
   - Rows with `TRAVEL_TIME > autonomy`: no jump can be longer than a full tank.
   - Rows where either comparison is not true, such as a NULL planet or a NULL or text `TRAVEL_TIME`.
3. Validate and filter out the rows the query returns.
ERROR on:
   - Rows with an empty planet,
   - `TRAVEL_TIME` that is not an integer or `<= 0`
Skipped:
   - Duplicates: same planets (in either order) and same `TRAVEL_TIME` as an earlier row; the first row is kept.
4. **Build an undirected graph.** Each route can be flown both ways; the order of `ORIGIN` / `DESTINATION` in a row has no meaning. Parallel routes with different travel times stay separate and are never collapsed to the shortest one (a longer route can be better, because time in hyperspace meets no hunter).
5. **Enumerate simple paths** (no planet visited twice) from departure to arrival with a DFS. For each one, compute `BASE_DAYS` by simulating the trip with a "refuel only when the next leg doesn't fit" rule:
   - start with a full tank;
   - for each leg `t`: if `t > fuel`, add 1 day and refill; then add `t` days and subtract `t` from fuel.

   This gives the fastest possible time for that path, with no waiting and ignoring hunters.
6. **Soft cap.** Keep only the `max_paths` paths with the lowest `BASE_DAYS` (default 10,000), using a max-heap ordered by `(BASE_DAYS, planet sequence, route row ids)`, the `PATH_ID` order, so ties at the cutoff never depend on DFS order. Once the heap is full, a partial path (not yet at the arrival) is pruned if its base days are `>=` the worst kept path's `BASE_DAYS` (any extension adds at least one day).
7. **Store** the kept paths in `PATHS` / `PATH_STOPS`, ordered by `BASE_DAYS`, and their base-schedule days in `PATH_DAYS`: one row `(PATH_ID, DAY, PLANET)` for every day the ship is on a planet on the base schedule (day 0 on `departure`, each arrival day, each refuel day; days in hyperspace have no row). `min_total_days` is the lowest `BASE_DAYS`.

On the challenge graph (autonomy 6, Tatooine → Endor) this gives 4 paths:

| PATH_ID | Path | Jump days | Forced refuels | BASE_DAYS |
|---|---|---|---|---|
| 1 | Tatooine → Hoth → Endor | 7 | 1 (Hoth) | 8 |
| 2 | Tatooine → Dagobah → Hoth → Endor | 8 | 1 (Dagobah) | 9 |
| 3 | Tatooine → Dagobah → Endor | 10 | 1 (Dagobah) | 11 |
| 4 | Tatooine → Hoth → Dagobah → Endor | 11 | 1 (Hoth) | 12 |

Base-schedule days (`PATH_DAYS`, 18 rows):

| PATH_ID | Days on planets |
|---|---|
| 1 | Tatooine 0, Hoth 6, Hoth 7 (refuel), Endor 8 |
| 2 | Tatooine 0, Dagobah 6, Dagobah 7 (refuel), Hoth 8, Endor 9 |
| 3 | Tatooine 0, Dagobah 6, Dagobah 7 (refuel), Endor 11 |
| 4 | Tatooine 0, Hoth 6, Hoth 7 (refuel), Dagobah 8, Endor 12 |

`min_total_days = 8`.

### Part B: per request (`get_encounters`, then `compute_odds`)

8. **Early exit.** If `countdown < min_total_days`, the answer is 0. The backend checks this before reading any path (`min_total_days` comes from `load_meta()`, read at every request); in the CLI the `BASE_DAYS <= countdown` filter (step 10) leaves no path and gives the same result.
9. **Index the hunters** as a set of `(planet, day)`, and compute `H` = the latest hunter day that is `<= countdown` (`-1` if there is none).
10. **Shared move rules (both phases).** The ship starts at `(departure, day 0, full tank)`. The start costs 1 encounter if hunters are on the departure planet on day 0.
   - **Wait:** +1 day, fuel unchanged.
   - **Refuel:** +1 day, tank back to full; only allowed when the tank isn't full.
   - **Jump** over a route of `t` days: allowed when `t <= fuel`; `day + t`, `fuel - t`.
   - Any move that ends after the countdown is dropped.
   - **Encounter rule:** the ship's location is tracked for each day and compared with the hunter locations for that day. One encounter for every day `d` on which the ship is on planet `p` and `(p, d)` is a hunter cell, whether it arrived, refuelled or waited there. Waiting means the ship is on the planet on the current day and the next day; it counts only for the days when hunters are there. Days in hyperspace never count. Day 0 on `departure` counts like any other day.
   - Each move ends on a new day, so the arrival day is counted by the move that brings the ship there, and a wait or refuel only adds the next day.
11. **Phase 1 (stored paths, fast).** Paths are streamed from the DB, cheapest first (`BASE_DAYS <= countdown` only), with their `PATH_STOPS` and `PATH_DAYS`. For each path:
    - **Base-schedule count:** count the `PATH_DAYS` rows whose `(PLANET, DAY)` is a hunter cell. The base schedule fits the countdown, so it is a real plan and the count is an upper bound for this path. If it is 0, return 100 (no search). Otherwise `k1 = min(k1, count)`.
    - **Search:** a dynamic program runs forward over `(position, day, fuel)`, where the only jump allowed is to the path's next stop; states with `encounters >= k1` are dropped. It can beat the count with waits or an earlier refuel (example 4: count 1 on path 2, the search finds 0 with one wait on Dagobah).
    - A state is pruned if `day + rem[position][fuel] > countdown`, where `rem` is the fastest way to finish the path from that stop with that fuel (same lazy-refuel simulation as `BASE_DAYS`).
    - Any state at day `>= H` is final: no more encounters can happen, and the `rem` check guarantees it can still finish.
    - `k1` = the minimum encounter count over all paths.
    - If `k1 = 0`, return 100 (stop reading paths). If no path fits the countdown, return `None` (unreachable, odds 0): any walk that arrives in time contains a simple path that is at least as fast, so phase 2 cannot help.
12. **Phase 2 (full graph, only when `k1 > 0`; it can only improve on phase 1).** The routes are loaded only now (`load_routes()`) and turned into a neighbour list (`build_neighbours`): each `ROUTES` row adds two entries, `ORIGIN → (DESTINATION, t)` and `DESTINATION → (ORIGIN, t)`. A Dijkstra search over `(planet, day, fuel)` with priority `(encounters, day)`. Jumps can go to any neighbour, so detours, loops and parallel routes are all covered.
    - States with `encounters >= k1` are never pushed: they can't beat phase 1.
    - States with `day + dist[planet] > countdown` are never pushed. `dist` is the shortest travel time to the arrival ignoring fuel (one Dijkstra from the arrival over the same two-way neighbour list), so it never cuts a state that could still finish.
    - After day `H`, the state key drops the day (earliest day kept per `(planet, fuel, encounters)`) and no waits are generated.
    - Skip a popped state if a better cost is already recorded; stop at the first popped state on the arrival. If the queue empties, phase 1 was already optimal.
13. **Result:** `get_encounters` returns `k = min(k1, k2)` (`None` if unreachable); `compute_odds(k)` gives the odds `100 × 0.9^k`, rounded:
    - 0 only when the arrival can't be reached;
    - whole values are returned as integers (100, 90, 81);
    - everything else gets 4 significant digits (72.9, 65.61, 0.004498);
    - when `0.9^k` underflows to 0 in floating point (k >= 7073), return `5e-324` instead, so a reachable trip never reads as 0.

### Cost

The work depends on the last hunter day `H`, not on `countdown`: phase 1 is `stops × (H + 1) × (autonomy + 1)` per path; phase 2 is at most `planets × (H + 1) × (autonomy + 1)` states up to day `H`, plus at most `planets × (autonomy + 1) × k1` after it.

### Checks

- The four challenge examples (Hoth hunters on days 6, 7, 8) give 0, 81, 90, 100, checked by hand:

| Example | countdown | Best plan | k | Odds |
|---|---|---|---|---|
| 1 | 7 | none (`min_total_days` is 8) | n/a | 0 |
| 2 | 8 | path 1: Hoth day 6 (hunter), refuel day 7 (hunter), Endor day 8 | 2 | 81 |
| 3 | 9 | path 2: Dagobah day 6, refuel 7, Hoth day 8 (hunter), Endor day 9 | 1 | 90 |
| 4 | 10 | path 2 + one wait: Dagobah 6, refuel 7, wait 8, Hoth 9, Endor 10 | 0 | 100 |

- `fixtures/triangle_loop/`: phase 1 gives `k1 = 1` (90), phase 2 finds the loop P0 → X → Y → Z → X → P3 with 0 encounters (100). Checked by hand.
- Rounding numbers checked with Python: k = 95 gives `0.004498`; `0.9^k` underflows to 0 first at k = 7073.
