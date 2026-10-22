# dense12

Complete graph of 12 planets: millions of simple paths, soft cap reached.

- Data size: 413.5 KiB (routes database 8.0 KiB, 4 Empire files)
- Planets: 12
- Routes: 66 rows, 66 usable; travel times 1-6 days
- Autonomy 6; Planet-0000 → Planet-0011

## Structure

Complete graph: every pair of the 12 planets is linked by one route (12 × 11 / 2 = 66 routes). Travel times are random, 1-6 days (12 routes of 1 day, 9 of 2, 15 of 3, 17 of 4, 8 of 5, 5 of 6), so with autonomy 6 every route is usable. The departure and the arrival are linked directly: 3 days, the fastest path.

A simple path (no planet visited twice) can go through any k of the 10 other planets, in any order: 10!/(10-k)! paths for each k from 0 to 10, **9,864,101** in all (3,628,800 of them visit every planet). Only the 10,000 cheapest are stored (soft cap reached); the full-graph search covers the rest.

| Empire file | Countdown | Hunters | Tested | Odds |
|---|---:|---:|---|---:|
| no_hunters.json | 23 | 0 | None, 20 spare days | 100 |
| hunters_2000.json | 23 | 2,000 | 2,000 on random planets and days, 20 spare days | 81 |
| max_limits.json | 100,000 | 10,000 | 10,000 (the maximum) on random planets, days 0-200; countdown 100,000 (the maximum) | 81 |
| unreachable.json | 2 | 100 | 100 random; countdown one day shorter than the fastest path | 0 |
