# graph1000

Very sparse random graph, 1000 planets, 1099 routes; hunters placed for exactly 1, 2, 4, 5 and 10 encounters.

- Data size: 84.6 KiB (routes database 44.0 KiB, 5 Empire files)
- Planets: 1000
- Routes: 1099 rows, 1099 usable; travel times 1-6 days
- Autonomy 10; Planet-0000 → Planet-0999

| Empire file | Countdown | Hunters | Tested | Odds |
|---|---:|---:|---|---:|
| k01.json | 69 | 171 | 171 on random reachable planet-days, 10 spare days: exactly 1 unavoidable | 90 |
| k02.json | 69 | 187 | 187 on random reachable planet-days, 10 spare days: exactly 2 unavoidable | 81 |
| k04.json | 69 | 217 | 217 on random reachable planet-days, 10 spare days: exactly 4 unavoidable | 65.61 |
| k05.json | 69 | 258 | 258 on random reachable planet-days, 10 spare days: exactly 5 unavoidable | 59.05 |
| k10.json | 69 | 386 | 386 on random reachable planet-days, 10 spare days: exactly 10 unavoidable | 34.87 |
