# graph60

Sparse random graph, 60 planets, 119 routes.

- Data size: 413.6 KiB (routes database 8.0 KiB, 4 Empire files)
- Planets: 60
- Routes: 119 rows, 119 usable; travel times 1-6 days
- Autonomy 10; Planet-0000 → Planet-0059

| Empire file | Countdown | Hunters | Tested | Odds |
|---|---:|---:|---|---:|
| no_hunters.json | 27 | 0 | None, 20 spare days | 100 |
| hunters_2000.json | 27 | 2,000 | 2,000 on random planets and days, 20 spare days | 90 |
| max_limits.json | 100,000 | 10,000 | 10,000 (the maximum) on random planets, days 0-200; countdown 100,000 (the maximum) | 90 |
| unreachable.json | 6 | 100 | 100 random; countdown one day shorter than the fastest path | 0 |
