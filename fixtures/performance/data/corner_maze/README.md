# corner_maze

5x5 grid with 8 walls, autonomy 4: patrols that force waits, detours and loops.

- Data size: 69.9 KiB (routes database 8.0 KiB, 4 Empire files)
- Planets: 24
- Routes: 32 rows, 32 usable; travel times 1-3 days
- Autonomy 4; R0C0 → R4C4

| Empire file | Countdown | Hunters | Tested | Odds |
|---|---:|---:|---|---:|
| patrol_column2_even_days.json | 23 | 155 | Middle column on even days; 6 spare days | 100 |
| blockade_column2.json | 23 | 305 | Middle column every day: it has to be crossed; 6 spare days | 90 |
| random_half.json | 21 | 738 | 50% of all planet-days; 4 spare days | 72.9 |
| random_most.json | 25 | 1,155 | 80% of all planet-days; 8 spare days | 53.14 |
