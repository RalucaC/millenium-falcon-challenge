# graph10000

Very sparse random graph, 10000 planets, 10999 routes; hunters placed for exactly 1, 2, 4, 5 and 10 encounters.

- Data size: 628.2 KiB (routes database 352.0 KiB, 5 Empire files)
- Planets: 10000
- Routes: 10999 rows, 10999 usable; travel times 1-6 days
- Autonomy 10; Planet-0000 → Planet-9999

| Empire file | Countdown | Hunters | Tested | Odds |
|---|---:|---:|---|---:|
| k01.json | 109 | 905 | 905 on random reachable planet-days, 10 spare days: exactly 1 unavoidable | 90 |
| k02.json | 109 | 1,346 | 1,346 on random reachable planet-days, 10 spare days: exactly 2 unavoidable | 81 |
| k04.json | 109 | 1,674 | 1,674 on random reachable planet-days, 10 spare days: exactly 4 unavoidable | 65.61 |
| k05.json | 109 | 1,686 | 1,686 on random reachable planet-days, 10 spare days: exactly 5 unavoidable | 59.05 |
| k10.json | 109 | 2,702 | 2,702 on random reachable planet-days, 10 spare days: exactly 10 unavoidable | 34.87 |
