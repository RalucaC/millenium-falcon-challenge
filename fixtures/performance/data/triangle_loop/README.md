# triangle_loop

Best plan loops through off-path planets: needs the full-graph search (phase 2).

- Data size: 8.8 KiB (routes database 8.0 KiB, 1 Empire file)
- Planets: 5
- Routes: 5 rows, 5 usable; travel times 1-1 days
- Autonomy 10; P0 → P3
- Files: [`fixtures/triangle_loop/`](../../../triangle_loop/)

| Empire file | Countdown | Hunters | Tested | Odds |
|---|---:|---:|---|---:|
| empire.json | 5 | 13 | On the departure, the arrival and the loop planets on chosen days: only the loop avoids them | 100 |
