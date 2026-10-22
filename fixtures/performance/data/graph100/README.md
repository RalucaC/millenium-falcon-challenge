# graph100

Sparse random graph, 100 planets, 199 routes.

- Data size: 421.8 KiB (routes database 16.0 KiB, 4 Empire files)
- Planets: 100
- Routes: 199 rows, 199 usable; travel times 1-6 days
- Autonomy 10; Planet-0000 → Planet-0099

| Empire file | Countdown | Hunters | Tested | Odds |
|---|---:|---:|---|---:|
| no_hunters.json | 32 | 0 | None, 20 spare days | 100 |
| hunters_2000.json | 32 | 2,000 | 2,000 on random planets and days, 20 spare days | 90 |
| max_limits.json | 100,000 | 10,000 | 10,000 (the maximum) on random planets, days 0-200; countdown 100,000 (the maximum) | 100 |
| unreachable.json | 11 | 100 | 100 random; countdown one day shorter than the fastest path | 0 |
