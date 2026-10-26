# AI Interaction Summary

How AI (Claude Code) was used while designing and building the "What are the odds?" application. The work started with **planning** (rows 1-21; the output is `docs/implementation-plan.md`) and then moved to **implementation** (rows 22 onwards). At this point the application runs with Docker Compose in dev mode and the four challenge examples have been tested manually through the web app. The CLI has been written and smoke-tested by hand on the same examples; no automated tests exist yet.

## Inputs given to the AI

- `docs/challenge.md`: the problem statement and rules.
- `docs/architecture.md`: the intended components (Django backend, Angular frontend, TypeScript CLI) and the pathfinding algorithm.
- The existing scaffolds in `backend/` and `frontend/`, and the provided `backend/input/` (`millennium-falcon.json`, `universe.db`).

## How the work went

The AI wrote and revised one document, `docs/implementation-plan.md`, in short iterations. Each round the user reviewed the result, corrected it or changed direction, and the AI applied the change. The user made every design decision; the AI proposed options, pointed out inconsistencies and did the writing and bookkeeping.

| # | User request / decision | What the AI did |
|---|---|---|
| 1 | Create an implementation plan for backend and frontend from the architecture file. | Read the architecture and challenge docs and the scaffolds, and wrote the first plan: Django + DRF startup init, pathfinder, `POST /odds`, Angular upload page, tests and milestones. |
| 2 | The server input files live in `/input`, next to the database. | Checked `backend/input/`, then updated the plan to read the config and `universe.db` from there. |
| 3 | Skip the database copy; keep only the input file. | Rewrote the plan to read `input/universe.db` directly. |
| 4 | "All routes are in memory, right?" | Confirmed, explained the cost. |
| 5 | Revert: keep the data in a SQLite database. | Restored the copy into an app database, and made requests read from it rather than keep an in-memory cache. |
| 6 | Idea: store all possible paths in the database to simplify the API algorithm. "Am I wrong?" | Explained why the idea does not help in that form (cost depends on the request's hunters, waits and refuels), and proposed a precomputed minimal-travel-time table for pruning instead. |
| 7 | Add the precomputed minimal travel time and explain the pruning. | Added the table, the safe-lower-bound argument and three pruning rules. |
| 8 | Plan the forced refuel days. | Made the table fuel-aware. |
| 9 | Treat departure and arrival as startup constants, like the routes. | Moved them into a startup constants object with an early-exit value. |
| 10 | Review the plan for unclear or inconsistent parts. | Found and fixed several issues (Django `DATABASES` vs plain `sqlite3`, a startup guard that would have skipped init under gunicorn, duplicate fixture locations, section order) and listed open questions. |
| 11 | Drop the live-state filter; handle several workers at deployment (init container); the example database equals the input one; complex test databases will be separate fixtures. | Applied all four, split startup into `populate()` and `load_universe()`, and added `manage.py init_odds` and `ODDS_SKIP_INIT`. |
| 12 | Document the databases, their structure and when each is read or written. | Added the structure and access-timeline section. |
| 13 | Show the rows each table would contain for the given database. | Read the provided database and computed the `MIN_TRAVEL_TIME` rows with a throwaway script. |
| 14 | "I don't get your numbers and the algorithm is not clear." The user proposed their own design: enumerate the routes (4 for this graph) at init with their base cost including recharge, and handle only the waits at the API level. | Dropped the fuel-state table. Redesigned around stored routes (`PATHS`, `PATH_STOPS`), recomputed the base days (8, 9, 11, 12), and corrected the user's cost for one route (9, not 8 + 1 + 1: the wait is request-driven). |
| 15 | Clarified the hunter rules: every day spent on a hunter cell is an encounter, including waiting; a refuel takes one day. | Aligned the DP with those rules. Pointed out that they make "simple routes only" an upper bound, not exact, and listed three options (accept, exact full search, hybrid). The user chose a different approach (row 17). |
| 16 | Explain `pos` and `leg_time`; skip any route longer than the autonomy; rename the columns to `position` and `cost`. | Added the explanation and a worked example, the skip-and-log rule at startup, and applied the renames. |
| 17 | Resolve the exactness caveat: avoid hunted planets only when the countdown permits it. | Added a per-route countdown check (`rem`: fewest days left from each stop and fuel level) and detour moves (step out to a neighbour, optionally wait/refuel there, step back) that are explored only while slack remains. Noted that multi-hop loops are still not modelled. |
| 18 | Create a common algorithm library for the backend and the CLI; the CLI is an executable taking the two input files. | Pointed out that a Python backend and a TypeScript CLI cannot share one library and asked which way to go; the user chose a pure-Python library plus a Python CLI. Added the `odds_core` package (layout, public API, what stays out of it), the `give-me-the-odds` CLI (arguments, output, exit codes, console script / optional PyInstaller binary), moved the algorithm tests and fixtures into the library, and flagged the Docker context and `backend/.git` issues. |
| 19 | Asked a review agent for a full review of the plan, then fixed the findings one by one. | The review agent implemented the plan and a reference search in throwaway scripts and reported issues. First fixes: detours over parallel routes. The user asked why a multi-hop loop case gave 90% instead of 100%; the AI traced the case day by day. The user chose a hybrid: a fast phase over the stored paths, followed by a bounded full search for detours. The AI rewrote B3 accordingly (exact result, phase 1 bound prunes phase 2). |
| 20 | Continued the review fixes: questioned why paths are kept in memory; chose a soft cap on stored paths; accepted input limits, the rounding rule, and the startup fixes; chose to build the app DB into the Docker image, with a separate note for the target production setup. | Made paths streamed (not held in memory) at init and per request, added the soft cap with a bounded DFS, stopped both search phases at the last hunter day, added shared input limits and the odds rounding rule (`compute_odds`), fixed the `PATH_STOPS` row count (14, not 13), restricted startup to server entry points, added a `META` table and `busy_timeout`, moved the DB build into the image, and wrote a production architecture note (init container + shared multi-node volume; later removed and transfrmed in a backend improvement task on `todo.md`). |
| 21 | Accepted `SimpleTestCase` and the `{"errors": {...}}` API error shape; chose a shared example config, the Angular SSR server as the production proxy for `/odds`, 90% when departure == arrival with hunters on day 0, and ignoring self-loop routes with a warning. | Applied all of them, plus the remaining minor review fixes (stale text, terminology, source-row validation, deterministic path ids, PyInstaller entry script, exact `/odds` URL, current-state corrections, section renumbering). |
| 22 | Implement the upload page (F1-F3). | Removed the placeholder `crisis-list` / `heroes-list` components and routes, added `provideHttpClient(withFetch())`, the dev proxy (`proxy.conf.json` wired in `angular.json`) and a frontend Dockerfile, and wrote `empire.model.ts` (client-side validation mirroring the backend limits) and the `OddsPage` component (file input and drag-and-drop, summary, result and error display) with `OddsService`. |
| 23 | Add the odds endpoint to the backend (B1, B5). | Added the `odds` Django app with `POST /odds` (`OddsView`, DRF), registered the URL, updated the settings and WSGI entry point, and added a backend Dockerfile. |
| 24 | Set up the shared library package and the dev environment (L1). | Created the `odds-core` package (`pyproject.toml` with the `give-me-the-odds` console script, its own Dockerfile), the root `.gitignore` and `.dockerignore`, and `docker-compose.yml` to run the backend and frontend together in dev mode. |
| 25 | Implement the algorithm library and wire it into the backend (L2-L3, B2-B5). | Wrote the `odds_core` modules (`config`, `empire`, `universe`, `routes_builder`, `pathfinder` with phase 1 and phase 2, `odds`, `models`, `errors`) and the backend layer: app database access (`db.py`), startup `populate()` / `load_universe()` (`loader.py`, `state.py`, `apps.py`), `repository.py`, the `manage.py init_odds` command, the `{"errors": {...}}` error shape and `asgi.py`. Refined the odds page to match. |
| 26 | Ran the application with `docker compose` in dev mode and tested the four challenge examples by hand through the upload page. | Not an AI step: the app returned the expected odds for all four examples (0, 81, 90, 100). |
| 27 | "Based on the implementation plan, what is left to be done?" | Compared the plan with the files in the repository. Reported as missing: `odds_core/cli.py` (the console script declared in `pyproject.toml` points at a module that does not exist yet) and the PyInstaller entry script, all automated tests (library, CLI, backend, frontend specs), `fixtures/generated/`, the README run instructions and the optional `GET /health`. Suggested the CLI and the library tests as the next step. |
| 28 | Asked why each move is checked against the countdown, given that `countdown < min_total_days` already returns 0 and encounters add no days. | Explained that waits, optional refuels, longer paths and phase 2 detours all add days, so the early exit only proves that the cheapest base schedule fits (example 2: waiting on Hoth would arrive on day 9 with countdown 8). Noted that the "can still reach the arrival in time" prune already covers the plain `day <= countdown` test, and suggested merging the two into one rule in `docs/architecture.md`. No file was changed. |
| 29 | Continue with the remaining CLI work (C1-C2), without tests; then remove the file name repeated in the "file not found" message. | Wrote `odds_core/cli.py` (`main()` for the existing console script and `run()` chaining the library steps; only the odds on stdout, warnings and `file: field: message` errors on stderr, exit codes 0 / 1 / 2) and the PyInstaller entry script `odds-core/give_me_the_odds.py`. The CLI validates both JSON files before reading the routes, so every input problem is reported at once (the plan listed `load_empire` after `cheapest_paths`). Smoke-tested the installed command by hand: examples 1-4 give 0, 81, 90, 100, `triangle_loop` gives 100 when run from another folder, bad input exits 1 with every problem listed, a missing argument exits 2. Then removed the path from the library's "file not found" / "cannot read" messages, since the CLI and the backend already prefix them with the file path. |

## Where the user corrected or overrode the AI

- The first plan copied the database and then read everything into memory; the user asked to remove the copy, then reverted to a SQLite database. The AI's later "pre-store all paths" explanation led the user to a clearer design of their own.
- The AI's fuel-state distance table was hard to follow. The user replaced it with a route-based design that is easier to reason about.
- The AI first assumed waiting was free of encounters; the user corrected the rule (each day on a hunter cell counts).
- The AI misread one point about refuelling; the user confirmed it takes one day.

## What was verified and what was not

- Checked by running commands (planning): the contents of `backend/input/` and the five rows in `universe.db`.
- Checked by hand (planning): the route base days and the four challenge examples (0, 81, 90, 100) against the plan's algorithm.
- Checked manually (implementation): the full stack running with Docker Compose in dev mode returns 0, 81, 90 and 100 for the four example `empire.json` files uploaded through the web page.
- Checked manually (CLI, row 29): the installed `give-me-the-odds` prints 0, 81, 90, 100 for the four examples and 100 for `triangle_loop`, with the expected exit codes on bad input.
- Not done: there are no automated tests yet (library, CLI, backend or frontend). The claim that the two-phase search matches the full search is still only covered by the review's throwaway scripts; the plan's reference-comparison test does not exist yet.

## Open items

1. Optionally try the PyInstaller single-file build (C2); it has not been built yet.
2. Automated tests: library (L4), CLI (C3), backend (B6) and frontend (F4), plus `fixtures/generated/`.
3. README run instructions for the library, CLI, backend and frontend.
4. Optional `GET /health` endpoint.
5. Optionally merge the "move dropped after the countdown" and "can still reach the arrival in time" rules in `docs/architecture.md` (row 28).
