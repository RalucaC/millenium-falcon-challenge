# corner_islands

Departure and arrival in one component; other islands, a planet with only a self-loop, and one only reachable by a route longer than the autonomy. Hunters on the islands never matter.

- Data size: 10.6 KiB (routes database 8.0 KiB, 4 Empire files)
- Planets: 12, 2 of them without a usable route
- Routes: 10 rows, 8 usable (1 self-loop, 1 longer than the autonomy skipped); travel times 1-4 days
- Autonomy 6; Dep → Arr

| Empire file | Countdown | Hunters | Tested | Odds |
|---|---:|---:|---|---:|
| island_hunters.json | 6 | 49 | Every day on every planet outside the departure's component | 100 |
| main_hunted.json | 6 | 2 | One on each of the two fastest paths, no spare day | 90 |
| main_hunted_slack.json | 7 | 2 | Same, with 1 spare day to wait them out | 100 |
| everything_hunted.json | 8 | 45 | Every planet of the departure's component, every day | 72.9 |
