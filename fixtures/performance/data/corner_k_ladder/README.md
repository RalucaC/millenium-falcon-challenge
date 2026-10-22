# corner_k_ladder

Chain of 12 planets, autonomy 1: with no slack every day is spent on a planet, so the hunters fix k exactly (0 to 22): odds 100, 90, 81, 72.9, 59.05, 43.05, 25.42, 9.848.

- Data size: 10.9 KiB (routes database 8.0 KiB, 10 Empire files)
- Planets: 12
- Routes: 11 rows, 11 usable; travel times 1-1 days
- Autonomy 1; C00 → C11

| Empire file | Countdown | Hunters | Tested | Odds |
|---|---:|---:|---|---:|
| k00.json | 21 | 0 | None | 100 |
| k01.json | 21 | 1 | On the first 1 of the 22 forced planet-days, no spare day | 90 |
| k02.json | 21 | 2 | On the first 2 of the 22 forced planet-days, no spare day | 81 |
| k03.json | 21 | 3 | On the first 3 of the 22 forced planet-days, no spare day | 72.9 |
| k05.json | 21 | 5 | On the first 5 of the 22 forced planet-days, no spare day | 59.05 |
| k08.json | 21 | 8 | On the first 8 of the 22 forced planet-days, no spare day | 43.05 |
| k13.json | 21 | 13 | On the first 13 of the 22 forced planet-days, no spare day | 25.42 |
| k22.json | 21 | 22 | On the first 22 of the 22 forced planet-days, no spare day | 9.848 |
| k22_slack1.json | 22 | 22 | All 22 forced planet-days, 1 spare day | 31.38 |
| k22_slack5.json | 26 | 22 | All 22 forced planet-days, 5 spare days | 90 |
