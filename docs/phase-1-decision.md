# Phase 1: why it only counts the base schedules

`get_encounters` (`odds-core/src/odds_core/pathfinder.py`) works in two phases:

- **Phase 1** reads the stored paths, cheapest first, and counts the encounters of each path's base
  schedule (`PATH_DAYS`: no waits, refuel only when the next leg does not fit). The smallest count is
  `k1`, an upper bound. It also answers two cases on its own: no path fits the countdown (odds 0) and a
  base schedule with no encounters (odds 100).
- **Phase 2** searches the whole graph over `(planet, day, fuel)` for fewer than `k1` encounters. It tries
  every wait, refuel and jump, including detours and loops, so it is exact.

Phase 1 used to also try, for each stored path, to beat its base schedule by waiting or refuelling along
that path (`_best_on_path`). **That step was removed.** This document records the tests that led to
the decision.

## The versions compared

| Version | What phase 1 tried on each path |
|---|---|
| Exact search | Every wait and refuel along the path, day by day (the original `_best_on_path`) |
| Plain rule | Fixed spare days (`countdown - base_days`); on each planet, wait while there are no hunters there the next day |
| Rule with a check | As the plain rule, but a wait is kept only if it reduces the encounters ahead |
| Best waits | On each planet, try every number of waits and keep the one with the fewest encounters ahead (the base schedule shifted by the waits) |
| **None (kept)** | Nothing: base-schedule counts only |

## Test 1: correctness against an exhaustive search

A reference function tried every possible day-by-day plan along a path (every wait, refuel and jump) and
gave the true minimum. The versions were run on random small paths (1 to 6 legs, autonomy 1 to 6, up
to 10 hunters, 1 to 3 spare days unless noted).

| Version | Paths where phase 1 missed the best plan on the path |
|---|---|
| Exact search | 0 of 7,397 |
| Plain rule | 611 of 6,216 |
| Rule with a check | 973 of 6,216 |
| Best waits | 80 of 6,216 |

What the misses showed:

- **A refuel can move for free.** Autonomy 6, path A → B (1) → C (5) → D (1), countdown 8 = `base_days`
  (no spare day), hunters on C on days 6 and 7. The base schedule refuels on C (2 encounters). Refuelling
  on B instead gives 1 encounter at no extra cost. The rules based on spare days cannot see this: a
  refuel changes the fuel, so the rest of the trip is no longer the base schedule shifted.
- **One wait is often not enough.** Autonomy 5, P0 → P1 (1), countdown 3, hunters on P1 on days 1 and
  2: one wait still lands on a hunter, two waits avoid both. The rule with a check stopped after the
  first wait, so it missed more than the plain rule.
- **Waits on two planets can be needed together.** Autonomy 1, P0 → P1 (1) → P2 (1), countdown 5,
  hunters on P1 day 1, P0 days 2 and 3, P2 day 4. Waiting once on P0 only moves the hit from P1 day 1
  to P2 day 4; a second wait on P1 removes it (0 encounters). Best waits judges each planet against the
  rest of the base schedule with no more waits, so it keeps 1 encounter.

**The final answers were always right**, whatever phase 1 did: phase 2 is exact and searches below
`k1`. A weaker phase 1 only means a larger `k1`, so phase 2 runs more often or for longer.

## Test 2: does phase 1 save time?

`get_encounters` was timed in-process on every dataset and Empire file of `fixtures/performance/data/`
(70 runs; median of 3 per run). All versions gave the same answer on every run.

| Phase 1 | Total time | Phase 2 runs |
|---|---:|---:|
| Best waits | 0.98 s | 31 |
| Exact search | 0.55 s | 29 |
| Plain rule (earlier run) | 0.27 s | 31 |
| **None** | **0.12 s** | **34** |

The runs where the choice matters:

| Dataset / Empire | Best waits | Exact search | None |
|---|---:|---:|---:|
| graph60 / `max_limits.json` | 388 ms | 186 ms | 28 ms |
| graph30 / `max_limits.json` | 283 ms | 148 ms | 25 ms |
| dense12 / `max_limits.json` | 118 ms | 126 ms | 15 ms |
| dense12 / `hunters_2000.json` | 103 ms | 45 ms | 15 ms |
| graph100 / `hunters_2000.json` | 44 ms | 5 ms | 7 ms |

Phase 2 in the backend also reads `ROUTES` from SQLite (`load_routes`): 0.4 to 0.9 ms on these datasets
(66 to 299 routes), so the few extra phase 2 runs cost little.

## Conclusions

1. **Phase 1 runs on every path that fits the countdown**, up to 10,000 of them. Even a cheap search
   per path adds up, and it costs more than phase 2 saves.
2. **It rarely avoids phase 2.** Without it, phase 2 ran in 34 of 70 runs instead of 29-31. When phase 2
   runs anyway, a slightly better `k1` makes it only a little faster.
3. **It is not needed for correctness.** Phase 2 finds every plan that waits or refuels early, on the
   stored paths and off them.
4. **The base-schedule counts stay.** They cost one set lookup per `PATH_DAYS` row, give the bound `k1`
   that keeps phase 2 small, return 100 at once when a base schedule has no encounters, and decide
   "unreachable" (odds 0) without phase 2.

**Limit of the measurements:** `graph500` (the largest dataset) has no config in
`fixtures/performance/data/`, so very large graphs were not measured. On a much larger graph phase 2
grows faster than phase 1, which could change the balance. If that happens, the exact search (version 1)
is the one to bring back: it was the only version with no misses.

## What changed

- `_best_on_path` was removed from `pathfinder.py`; phase 1 is the base-schedule loop.
- New test `test_waits_are_found_by_phase_2` (`odds-core/tests/test_pathfinder.py`): in example 4,
  phase 1 alone gives 1 encounter and phase 2 finds the 0 (wait on Tatooine).
- Example 4 now goes through phase 2: `k1 = 1` from path 2's base schedule, then phase 2 finds a
  0-encounter plan, such as wait on Tatooine to day 1, Dagobah day 7, refuel day 8, Hoth day 9, Endor
  day 10.
