# corner_long_routes

Travel times in the thousands; one route exactly equal to the autonomy, one a day longer (skipped); a refuel forced by one missing day of fuel.

- Data size: 11.6 KiB (routes database 8.0 KiB, 4 Empire files)
- Planets: 5
- Routes: 6 rows, 5 usable (1 longer than the autonomy skipped); travel times 1-5000 days
- Autonomy 5000; Dep → Arr

| Empire file | Countdown | Hunters | Tested | Odds |
|---|---:|---:|---|---:|
| exact.json | 5,002 | 0 | None; countdown equal to the fastest path (5,002 days) | 100 |
| refuel_hunted.json | 5,002 | 2 | On the refuel planet, on its arrival and refuel days | 81 |
| one_day_short.json | 5,001 | 0 | None; countdown one day shorter than the fastest path | 0 |
| long_countdown.json | 100,000 | 130 | Departure days 0-29 and the refuel planet days 2,500-2,599 | 90 |
