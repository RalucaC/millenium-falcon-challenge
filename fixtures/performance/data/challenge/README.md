# challenge

The four challenge examples: 5 routes, 4 planets.

- Data size: 8.7 KiB (routes database 8.0 KiB, 4 Empire files)
- Planets: 4
- Routes: 5 rows, 5 usable; travel times 1-6 days
- Autonomy 6; Tatooine → Endor
- Files: `fixtures/examples/`

| Empire file | Countdown | Hunters | Tested | Odds |
|---|---:|---:|---|---:|
| example1/empire.json | 7 | 3 | Hoth days 6-8; countdown shorter than the fastest path | 0 |
| example2/empire.json | 8 | 3 | Hoth days 6-8, no spare day: arrival and refuel on Hoth are both hunted | 81 |
| example3/empire.json | 9 | 3 | Hoth days 6-8, 1 spare day: a detour avoids one | 90 |
| example4/empire.json | 10 | 3 | Hoth days 6-8, 2 spare days: waiting avoids them all | 100 |
