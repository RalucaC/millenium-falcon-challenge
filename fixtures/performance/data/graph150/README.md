# graph150

Sparse random graph, 150 planets, 299 routes.

- Data size: 425.7 KiB (routes database 20.0 KiB, 4 Empire files)
- Planets: 150
- Routes: 299 rows, 299 usable; travel times 1-6 days
- Autonomy 10; Planet-0000 → Planet-0149

| Empire file | Countdown | Hunters | Tested | Odds |
|---|---:|---:|---|---:|
| no_hunters.json | 27 | 0 | None, 20 spare days | 100 |
| hunters_2000.json | 27 | 2,000 | 2,000 on random planets and days, 20 spare days | 100 |
| max_limits.json | 100,000 | 10,000 | 10,000 (the maximum) on random planets, days 0-200; countdown 100,000 (the maximum) | 100 |
| unreachable.json | 6 | 100 | 100 random; countdown one day shorter than the fastest path | 0 |
