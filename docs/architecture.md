1. Django Web server
Version: 5.2 LTS
Functionalities:

a. Startup
When the web server starts, an initialisation script should run doing the followings:
- create an Sqlite database 
- read the local file called "millennium-falcon.json"
- input folder contains the "millennium-falcon.json" file and the database
{
  "autonomy": 6,
  "departure": "Tatooine",
  "arrival": "Endor",
  "routes_db": "universe.db"
}
- extract the path to the Sqlite database: routes_db and populate the db

- Path algo implementation
Scope: use the fields "autonomy", "departure", "arrival" (config) and "countdown", "bounty_hunters" (empire data) to find the path from departure to arrival, within the countdown, that minimises the number of bounty hunter encounters. The probability of success is then 0.9^k (capture probability 1 - 0.9^k), with k the minimal number of encounters.

Algorithm logic (two phases: stored paths, then a bounded time-expanded search)
Full step-by-step description and checks: [docs/algorithm-review.md](algorithm-review.md). Implementation details: [docs/implementation-plan.md](implementation-plan.md), sections B2 and B4.

Encounter rule
- the algorithm tracks the ship's location for each day and compares it with the bounty hunter locations given for each day
- one encounter for every day d on which the ship is on planet p and bounty hunters are on p on day d; days in hyperspace never count
- waiting on a planet means the ship is on it on the current day and the next day: it counts only for the days when hunters are there
- the ship is on the departure planet on day 0: that counts as an encounter if bounty hunters are there on day 0

At startup (once)
- transform the routes into an undirected graph (travel time in days as the weight of each route); skip self-loops, duplicate routes (same planets in either order and same travel time; first one kept) and routes with travel time > autonomy, each with a warning; keep parallel routes with different travel times separate
- enumerate the simple paths (no planet twice) from departure to arrival; for each compute BASE_DAYS = jump days + one day per forced refuel (refuel only when the next jump does not fit)
- keep the cheapest paths (soft cap, default 10,000) in the SQLite database; min_total_days = smallest BASE_DAYS
- for each kept path, also store the days the ship is on a planet on its base schedule (table PATH_DAYS: day 0 on departure, every arrival day and every refuel day)

Per request
- if countdown < min_total_days: odds = 0
- moves from a state (planet, day, fuel), each one ending on a new day; a move is dropped if that day is after the countdown, and adds +1 encounter if the ship is on a hunted planet that day:
  - jump to a neighbour with travel time t, if t <= fuel: new state (neighbour, day + t, fuel - t)
  - refuel, if fuel < autonomy: new state (planet, day + 1, autonomy)
  - wait: new state (planet, day + 1, fuel). This lets the ship dodge bounty hunters by arriving or staying on a planet on a different day
- phase 1 (fast): for each stored path, cheapest first, count the encounters of its base schedule from PATH_DAYS (if 0: odds = 100, stop); this count is an upper bound. Then find the fewest encounters along that path with waits and refuels (forward search over (position, day, fuel), keeping only states that can still reach the arrival in time). k1 = the minimum over all paths. If k1 = 0, odds = 100 and phase 2 is skipped
- phase 2 (only if k1 > 0): Dijkstra on the time-expanded state graph (planet, day, fuel) over the whole graph, so detours and loops are covered. Priority queue ordered by (encounters, day); never push a state with encounters >= k1 or one that can no longer reach the arrival in time; stop at the first popped state on the arrival (k2). If none is found, phase 1 was already optimal
- after the last bounty hunter day no encounter can happen, so the search after that day only checks that the arrival can be reached in time (the work does not grow with countdown)
- k = min(k1, k2); odds = 100 * 0.9^k (probability of success)

API Endpoint:
POST /api/odds
Payload:
{
  "countdown": 6, 
  "bounty_hunters": [
    {"planet": "Tatooine", "day": 4 },
    {"planet": "Dagobah", "day": 5 }
  ]
}
Response: 
{
  odds: x
}

2. Angular web app
Latest version: v22
Routes:
  / => Component with a file import module and an api call
Colors and app design inspired by Start Wars universe.
Example: 
Tatooine – Sun-scorched yellows and oranges.
Hoth – Stark whites and icy blues.
Endor – Deep greens, emphasizing nature.
Mustafar – Fiery reds, symbolizing chaos and destruction.
The Death Star – Industrial grays, evoking a cold and lifeless structure.

3. CLI in Python
Example:
give-me-the-odds fixtures/examples/millennium-falcon.json fixtures/examples/example2/empire.json
81

Where:
fixtures/examples/millennium-falcon.json (shared by the four challenge examples; universe.db is in the same folder)
{
  "autonomy": 6,
  "departure": "Tatooine",
  "arrival": "Endor",
  "routes_db": "universe.db"
}
and 

fixtures/examples/example2/empire.json
{
  "countdown": 8,
  "bounty_hunters": [
    {"planet": "Hoth", "day": 6 },
    {"planet": "Hoth", "day": 7 },
    {"planet": "Hoth", "day": 8 }
  ]
}

Return the odds: 81 (Tatooine → Hoth on day 6, hunters; refuel on Hoth on day 7, hunters; Hoth → Endor on day 8: 2 encounters, 100 * 0.9^2 = 81).
Should implement the same algorithm as the backend via a common library.
