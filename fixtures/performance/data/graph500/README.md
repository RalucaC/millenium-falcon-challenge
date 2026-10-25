# graph500

Very sparse random graph, 500 planets, 599 routes.

- Data size: 434.1 KiB (routes database 28.0 KiB, 4 Empire files)
- Planets: 500
- Routes: 599 rows, 599 usable; travel times 1-6 days
- Autonomy 10; Planet-0000 → Planet-0499

| Empire file | Countdown | Hunters | Tested | Odds |
|---|---:|---:|---|---:|
| no_hunters.json | 51 | 0 | None, 20 spare days | 100 |
| hunters_2000.json | 51 | 2,000 | 2,000 on random planets and days, 20 spare days | 100 |
| max_limits.json | 100,000 | 10,000 | 10,000 (the maximum) on random planets, days 0-200; countdown 100,000 (the maximum) | 100 |
| unreachable.json | 30 | 100 | 100 random; countdown one day shorter than the fastest path | 0 |
