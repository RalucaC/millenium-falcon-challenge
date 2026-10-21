# What are the odds?

Compute and display the odds that the Millennium Falcon reaches Endor before the Death Star destroys it (countdown), given possible bounty hunter encounters. Deliverables: a backend, a single-page front-end and a CLI.

## Rules

### Routes
The ship has a map of planets and the travel time (in days) between them. Routes can be travelled in both directions.

### Autonomy & fuel
- Autonomy is the maximum fuel tank capacity, in days of travel.
- Each hyperspace jump consumes fuel equal to its travel time.
- If remaining fuel is insufficient for the next jump, the ship must refuel: it takes 1 day and refills the tank to full.
- Example: autonomy 6, after a 4-day jump 2 days of fuel remain. To go to a planet 3+ days away, refuel first (1 day).
- The ship can also wait on a planet for 1 or more days (e.g. to avoid bounty hunters).

### Bounty hunters
Known locations and days where bounty hunters are present. There is a 10% chance of capture:
- when arriving on a planet on a day it has bounty hunters;
- when refueling on a planet on a day it has bounty hunters.

Total probability of capture, with `k` capture attempts:

$$
P = \frac{1}{10} + \frac{9}{10^2} + \frac{9^2}{10^3} + \dots + \frac{9^{k-1}}{10^k} = 1 - 0.9^k
$$

| Situation | Probability |
|---|---|
| 1 planet with bounty hunters | 0.1 |
| 1 planet with bounty hunters + refuel there | 0.19 |
| 2 planets with bounty hunters | 0.19 |
| 3 planets with bounty hunters | 0.271 |

## Inputs

### Back-end config: `millennium-falcon.json`

```json
{
  "autonomy": 6,
  "departure": "Tatooine",
  "arrival": "Endor",
  "routes_db": "universe.db"
}
```

- `autonomy` (integer): autonomy in days.
- `departure` (string): planet where the ship is on day 0.
- `arrival` (string): planet the ship must reach at or before the countdown.
- `routes_db` (string): path to the SQLite database, absolute or relative to the `millennium-falcon.json` file.

### Routes database: SQLite table `ROUTES`

| Column | Type | Constraint |
|---|---|---|
| `ORIGIN` | TEXT | not null / not empty |
| `DESTINATION` | TEXT | not null / not empty |
| `TRAVEL_TIME` | INTEGER | strictly positive |

### Empire data: `empire.json`

```json
{
  "countdown": 6,
  "bounty_hunters": [
    {"planet": "Tatooine", "day": 4 },
    {"planet": "Dagobah", "day": 5 }
  ]
}
```

- `countdown` (integer): days before the Death Star destroys Endor.
- `bounty_hunters` (list): `planet` (string, not null/empty) and `day` (integer, 0 = today).

## Outputs

Probability of success, from 0 to 100%:
- **0%**: Endor cannot be reached before the countdown.
- **x%** (0 < x < 100): Endor can be reached, but the ship might be captured.
- **100%**: Endor can be reached without crossing a planet with bounty hunters.

## Components

- **Back-end**: reads `millennium-falcon.json` at startup, computes the odds.
- **Front-end**: single-page app; user uploads `empire.json`, page displays the odds as a percentage.
- **CLI**: takes the paths to `millennium-falcon.json` and `empire.json`, prints the probability as a number from 0 to 100.

```bash
$ give-me-the-odds example2/millennium-falcon.json example2/empire.json
81
```

## Examples

Shared `millennium-falcon.json` (above, autonomy 6, Tatooine → Endor) and `universe.db`:

| ORIGIN | DESTINATION | TRAVEL_TIME |
|---|---|---|
| Tatooine | Dagobah | 6 |
| Dagobah | Endor | 4 |
| Dagobah | Hoth | 1 |
| Hoth | Endor | 1 |
| Tatooine | Hoth | 6 |

`empire.json` has bounty hunters on Hoth on days 6, 7 and 8; only `countdown` changes:

| Example | countdown | Expected | Plan |
|---|---|---|---|
| 1 | 7 | 0% | Impossible: a refuel day is needed, so 8+ days. |
| 2 | 8 | 81% | Tatooine → Hoth (day 6, 10% risk), refuel on Hoth (day 7, 10% risk), Hoth → Endor. |
| 3 | 9 | 90% | Tatooine → Dagobah, refuel, Dagobah → Hoth (day 8, 10% risk), Hoth → Endor. |
| 4 | 10 | 100% | Tatooine → Dagobah, refuel, wait 1 day on Dagobah, → Hoth → Endor. Or wait 1 day on Tatooine first, then the same route. |
