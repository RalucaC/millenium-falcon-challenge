# corner_hunter_inputs

Unusual Empire data: duplicate hunters, unknown planets, days after the countdown, hunters on the departure on day 0 and on the arrival on the arrival day.

- Data size: 8.5 KiB (routes database 8.0 KiB, 6 Empire files)
- Planets: 3
- Routes: 2 rows, 2 usable; travel times 1-1 days
- Autonomy 2; Dep → Arr

| Empire file | Countdown | Hunters | Tested | Odds |
|---|---:|---:|---|---:|
| duplicates.json | 2 | 3 | The same hunter listed 3 times | 90 |
| unknown_planets.json | 2 | 2 | On planets that are not in the routes | 100 |
| after_countdown.json | 2 | 2 | On days after the countdown | 100 |
| departure_day0.json | 5 | 1 | On the departure on day 0 | 90 |
| arrival_hunted.json | 2 | 1 | On the arrival on the arrival day, no spare day | 90 |
| arrival_hunted_slack.json | 3 | 1 | Same, with 1 spare day | 100 |
