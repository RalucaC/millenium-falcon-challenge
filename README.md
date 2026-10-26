# millenium-falcon-challenge

This repository contains the implementation of the Developer Technical Test @ Dataiku:
https://github.com/dataiku/millenium-falcon-challenge

## Quick start

### Production

The application is deployed at **https://millenium-falcon.getwebstack.com**. Upload an `empire.json` file
(e.g. one of `fixtures/examples/example*/empire.json`) to get the odds. The deployment is described in
[`k8s/production/README.md`](k8s/production/README.md).

### Local, with Docker Compose

From the repository root:

```bash
docker compose up --build
```

- Frontend: http://localhost:4200
- Backend API: http://localhost:8000 (`POST /api/odds` with the Empire JSON as body)

The backend uses the challenge configuration in [`backend/input/`](backend/input/).

The CLI executable:

```bash
./give-me-the-odds-linux-x86_64 fixtures/examples/millennium-falcon.json fixtures/examples/example2/empire.json
# 81
```

Other ways to run the CLI (local install, docker compose) are described in [`odds-core/README.md`](odds-core/README.md).

## Components

### 1. Angular frontend
Path: [`frontend/`](frontend/)
Readme: [`frontend/README.md`](frontend/README.md)

### 2. Django backend
Path: [`backend/`](backend/)
Readme: [`backend/README.md`](backend/README.md)

### 3. CLI and shared algorithm library (`odds_core`)
Path: [`odds-core/`](odds-core/)
Readme: [`odds-core/README.md`](odds-core/README.md)

### 4. Kubernetes manifests for the production deployment
Path: [`k8s/production/`](k8s/production/)
Readme: [`k8s/production/README.md`](k8s/production/README.md)

### 5. Datasets and output for testing
Since the challenge did not mention any limits in terms of planets numbers or file limits, I generated datasets up to 500,000 planets.
Path: [`fixtures/`](fixtures/)
Including:
- [`fixtures/examples`](fixtures/examples): the provided examples
- [`fixtures/triangle_loop`](fixtures/triangle_loop): a scenario where the best plan is a loop, better than anything phase 1 of the algorithm finds. See [`fixtures/triangle_loop/README.md`](fixtures/triangle_loop/README.md)
- [`fixtures/performance`](fixtures/performance): multiple datasets covering corner cases, dense graphs and large graphs (up to 500,000 planets)
- [`fixtures/performance/datasets.json`](fixtures/performance/datasets.json): a description of each dataset
- [`fixtures/performance/generate.py`](fixtures/performance/generate.py): the script used to generate the datasets
- [`fixtures/performance/run.py`](fixtures/performance/run.py): runs the backend and the CLI against the datasets and writes a comparison to [`fixtures/performance/results/cli-vs-backend`](fixtures/performance/results/cli-vs-backend)
- [`fixtures/performance/results`](fixtures/performance/results): all the results from `run.py` and from the CLI's own test script [`odds-core/perf_cli.py`](odds-core/perf_cli.py)

### 6. Documents
Path: [`docs/`](docs/)
The folder contains all the documents generated and used during the implementation of this project.
- [`docs/challenge.md`](docs/challenge.md): the challenge statement
- [`docs/architecture.md`](docs/architecture.md): the general project description
- [`docs/algorithm-review.md`](docs/algorithm-review.md): the description of the algorithm
- [`docs/phase-1-decision.md`](docs/phase-1-decision.md): why phase 1 of the algorithm stays simple
- [`docs/implementation-plan.md`](docs/implementation-plan.md): the implementation plan with the technical details
- [`docs/code-review/`](docs/code-review/): the code review findings written with Claude Code. I then went through the findings, decided which to fix, and fixed them. Anouther round of code review was done by me and is tracked in the commits and later improvements.
- [`docs/AI_interaction.md`](docs/AI_interaction.md): how AI was used in this project
- [`docs/todo.md`](docs/todo.md): known limitations and next steps

## Algorithm
The problem:
Find the number of encounters between the Millennium Falcon and the bounty hunters.
Compute the odds based on this number.

1. **Input:**
   - `millennium-falcon.json`: autonomy, departure, arrival and the path to `universe.db`;
   - `empire.json`: countdown and bounty hunters `(planet, day)`.
2. **Read and clean the routes list:** read the `ROUTES` table from `universe.db`. Filter out duplicates, self-loops and routes longer than the autonomy (`read_routes()`).
3. **Read the hunters** Load the hunter days, filter out the days that are over the countdown (`_hunters()`). 
4. **Distances to the arrival:** Run Dijkstra to determine the travel time from each planet to the destination `distances_to()`.
5. **Main search:** a Dijkstra over states `(encounters, day, planet, fuel)`. Order the priority queue by `(encounters, day)`, so the state with the fewest encounters comes out first. 
It starts with `(0, 0, Tatooine, 6)` (encounters 0, day 0, departure, full tank). 
From each state popped, it pushes the next states:
   - **jump** to a neighbour, if the fuel allows it
   - **refuel**: to the same planet, plus 1 day, full tank;
   - **wait**: to the same planet, plus 1 day, same tank.
Increase encounters if hunters are in that day on that planet.

6. **Pruning:** Drop the states when they cannot lead to a better answer. 
- Drop the states that cannot reach the destination on time. 
- Keep in the queue only the best state before and after the last hunter day. 
    - As long as there are encounter chances, keep the states with the minimum number of encounters. 
    - After the last encounter day, waiting is useless, so the best states are those with the minimum day.

When arriving at destination, return the number of encounters.

### Complexity

Notation: `P` planets, `R` routes, `A` autonomy, `H` last hunter day (`H ≤ countdown`).
- **Main search:** The queue contains one extra state:
    - per neighbour
    - per wait 
    - per refuel

So over all states that's `O(H × A × (P + R))` pushes, each costing `O(log)` in the heap:
- **Time** `O(H × A × (P + R) × log(H × A × P))`.

**CLI:** reads the routes and runs this search directly.

**Backend:** precomputes once at startup (`manage.py init_odds`) the cheapest simple paths. The paths are stored in the database and used in phase 1 on each request.

Each request runs in two phases:
1. **Phase 1:** count the encounters on the stored schedules. This gives an upper bound `k1` and returns
   immediately when a path has no hunter (100%) or no path fits the countdown (0%).
2. **Phase 2:** only if `k1 > 0`, the whole-graph search above, which only explores states with fewer than `k1` encounters.

## Performance

Obtained by running: [`fixtures/performance/run.py`](fixtures/performance/run.py) on the datasets from [`fixtures/performance`](fixtures/performance)
Full results: [`fixtures/performance/results/`](fixtures/performance/results/).

| Dataset | Planets / routes | CLI (per run) | Backend: build at startup | Backend: per request |
|---|---|---:|---:|---:|
| challenge examples | 4 / 5 | ~55 ms | 0.5 s | ~1.5–2 ms |
| corner_complex | 15, ~30% of pairs linked | ~55 ms | 0.9 s | 1.8–3.3 ms |
| dense12 | 12 / 66 (complete graph) | 52–76 ms | 1.0 s | 1.5–164 ms |
| graph60 | 60 / 119 | 55–78 ms | 4.5 s | 1.5–250 ms |
| graph10000 | 10,000 / 10,999 | — | did not finish in 30 min | — |
| graph100000 | 100,000 / 109,999 | — | did not finish in 40 min (> 5 GB) | — |
| graph500000 | 500,000 / 549,999 | ~3.2 s | not measured | not measured |

Measured on an Intel i7-8750H laptop (12 CPUs, 15.5 GiB RAM), Python 3.12.
## AI usage

I built this project with Claude Code (Opus 5.5 model) as an assistant, from the plan to the final review (about 15 sessions). The detailed log of the
planning and the first implementation steps is in [`docs/AI_interaction.md`](docs/AI_interaction.md). Later interactions were not trakked in this file.

**How the work was split:**
- **Design decisions were mine.** The AI proposed options, pointed out inconsistencies and did most of the writing;
  I reviewed every step, corrected it or changed direction.
Key decisions I made or corrected:
  - the hunter rule: every day spent on a planet with hunters counts, including waiting (the AI first assumed waiting was free);
  - storing the cheapest simple paths with their base schedules
  - one pure-Python library shared by the backend and the CLI, so they cannot disagree;
  - the two-phase search (fast phase over the stored paths, then an exact bounded search), after tracing with the AI why a loop case gave 90% instead of 100% ([`fixtures/triangle_loop`](fixtures/triangle_loop));
  - building the app database into the Docker image.
- **Planning:** the AI wrote [`docs/implementation-plan.md`](docs/implementation-plan.md) in short iterations from [`docs/challenge.md`](docs/challenge.md) and
  [`docs/architecture.md`](docs/architecture.md); I reviewed each round.
- **Implementation:** the AI wrote most of the code ([`odds-core`](odds-core), backend, frontend, Docker and Kubernetes files) from the plan, milestone by milestone.
- **Reviews:** the AI produced the code reviews in [`docs/code-review/`](docs/code-review/); I chose which findings to fix, and did a further round of review myself (tracked in the commits).
- **Testing and performance:** the AI wrote the automated tests, generated the performance datasets and ran the measurements; I chose what to test, what type of graphs to cover (islands, dense, sparse, etc) and how far to push the dataset sizes.
- **Documentation:** the AI drafted the READMEs and docs; I edited them.

**How I verified the AI's work:**
- a line-by-line review of the code, and comments I added by hand where the code needed explaining;
- the automated tests (library, CLI, backend and frontend), including tests that compare the algorithm with a simple brute-force search on 750 random small graphs, and the path search with a full enumeration on 1,500 more;
- the lint and strict type checks;
- manual runs of the four challenge examples through the CLI, the API, the web page and the production deployment.
