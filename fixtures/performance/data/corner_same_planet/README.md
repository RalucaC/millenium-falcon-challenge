# corner_same_planet

Departure is the arrival: done on day 0, so only a hunter there on day 0 counts.

- Data size: 8.3 KiB (routes database 8.0 KiB, 3 Empire files)
- Planets: 3
- Routes: 2 rows, 2 usable; travel times 1-2 days
- Autonomy 3; Home → Home

| Empire file | Countdown | Hunters | Tested | Odds |
|---|---:|---:|---|---:|
| no_hunters.json | 0 | 0 | None; countdown 0 | 100 |
| hunter_day0.json | 10 | 1 | On the departure (= arrival) on day 0 | 90 |
| hunter_day1.json | 10 | 2 | On the departure and a neighbour on day 1 only | 100 |
