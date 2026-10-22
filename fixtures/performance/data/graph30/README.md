# graph30

Sparse random graph, 30 planets, 59 routes.

- Data size: 413.6 KiB (routes database 8.0 KiB, 4 Empire files)
- Planets: 30
- Routes: 59 rows, 59 usable; travel times 1-6 days
- Autonomy 10; Planet-0000 → Planet-0029

| Empire file | Countdown | Hunters | Tested | Odds |
|---|---:|---:|---|---:|
| no_hunters.json | 27 | 0 | None, 20 spare days | 100 |
| hunters_2000.json | 27 | 2,000 | 2,000 on random planets and days, 20 spare days | 65.61 |
| max_limits.json | 100,000 | 10,000 | 10,000 (the maximum) on random planets, days 0-200; countdown 100,000 (the maximum) | 81 |
| unreachable.json | 6 | 100 | 100 random; countdown one day shorter than the fastest path | 0 |
