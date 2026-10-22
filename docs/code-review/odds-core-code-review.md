# odds-core Code Review

Review of the `odds-core` library and CLI (`odds-core/`) for correctness, robustness and code
quality. Reviewed at commit `bba2189` (2026-10-22). The algorithm's design is reviewed in
[`docs/algorithm-review.md`](../algorithm-review.md); here it is read as code.

## Summary

Small (≈800 lines), well-typed, well-documented library with a clear split: input loading
(`config`, `empire`, `universe`), path precompute (`routes_builder`), search (`pathfinder`) and
formatting (`odds`). **Results are correct:** the CLI returns 0 / 81 / 90 / 100 on the four
challenge examples. Validation is thorough and reports every problem at once.

**Fixed since the review:** C1 (the 12 s case now runs in 0.05 s; on 15,000 random graphs and caps it returns exactly the same paths as before); C2 (deeply nested JSON gives `invalid JSON`, exit 1); C3; Q1 (70 tests in `odds-core/tests/`, run with `pytest` in `odds-core/`); Q2 (ruff + strict mypy, commands in `odds-core/README.md`); Q3 (`run` made private); Q4 (the CLI always uses `DEFAULT_MAX_PATHS`). Q5 closed as by design. Q6 (shared `read_json` / `is_json_int` in `_json.py`); K1–K3 (pinned base image, `.dockerignore`, PyInstaller build documented).

The main gaps: **no tests**, one **exponential blowup** in `cheapest_paths`, and the library has
none of the lint / typing / pinning the backend now has.

## 1. Bugs

### C1. `cheapest_paths` explores every simple path when the arrival is unreachable (medium) — fixed

`routes_builder.py:46-86`. Pruning only starts once `max_paths` complete paths are kept. If the
arrival is in another component (or there are fewer than `max_paths` paths), the DFS enumerates
every simple path of the departure's component, which is exponential.
*Verified:* an 11-planet complete graph plus a disconnected arrival takes **12 s**; each extra
planet multiplies that by ~10. The backend runs this at build time (`init_odds`), the CLI on every call.
**Fix:** compute `_distances_to(arrival)` once (it already exists in `pathfinder`), skip planets
with no distance, and prune when `day + dist[planet] > worst kept day` (`>`, so a path tying the
worst kept day can still win the tie-break).

### C2. Deeply nested JSON crashes the CLI with a traceback (low) — fixed

`config.py:16`, `empire.py:16`. `json.loads` raises `RecursionError`, which is not caught, so
`give-me-the-odds` prints a traceback instead of `invalid JSON` with exit code 1.
*Verified* with `'[' * 100000`. **Fix:** add `RecursionError` to the caught exceptions (same as
backend B3).

### C3. Phase 1 keeps reading paths after the countdown (low) — fixed

`pathfinder.py:56`. Paths come sorted by `base_days`, so `continue` should be `break`: once one
path is too slow, all following ones are. Only the CLI loses time here (it loops over all
stored paths in memory); the backend already filters `BASE_DAYS <= countdown` in SQL.

## 2. Code quality

- **Q1. No tests.** *(fixed)* `odds-core/tests/` is empty. Priorities: the four examples and
  `triangle_loop` fixture end to end; `compute_odds` rounding/underflow; validation messages;
  `cheapest_paths` truncation and tie order; `_best_on_path` vs `_best_on_graph` agreement on
  random small graphs (property test).
- **Q2. No lint / format / type check.** *(fixed)* Backend uses ruff + strict mypy; `pyproject.toml` here has
  no tool config or dev dependencies. Strict mypy would flag `cli.py:41` (`config` and `empire`
  are `Optional` after the error check) and `config.py:60` (`db_path` may be `None`).
- **Q3. Public `run()` raises a private `_InputErrors`** *(fixed)* (`cli.py:24,78`). Either make it public or
  keep `run` private.
- **Q4. `max_paths` is a `run()` argument but not a CLI flag** *(fixed)*, so the soft-cap warning tells the
  user about a limit they cannot change.
- **Q5. Mixed `int | float` return** *(by design: CLI and API both return the number 0–100 from `compute_odds`; only the frontend formats it as a percent, `< 0.01%` for tiny values)* from `compute_odds`, and `5e-324` printed for huge `k`. It is
  documented, but surprising for API clients; worth stating in the README output contract.
- **Q6. Small duplication:** *(fixed)* `load_config` / `load_empire` share the same read-and-parse block, and
  `_is_int` (config) duplicates the check in `_check_integer` (empire). A shared `_read_json` /
  `is_json_int` helper would remove both.

## 3. Packaging

- **K1. Docker image not pinned** *(fixed)* (`python:3.12-slim` without digest), unlike the backend (P10).
- **K2. `odds-core/build/` is copied into the image.** *(fixed)* It is git-ignored but missing from
  `.dockerignore`; stale files in `build/lib` can end up in the installed package.
- **K3. `give_me_the_odds.py` only works after `pip install`** *(fixed: it is the PyInstaller entry script; the Linux binary is built by `odds-core/build-binary.sh` into `odds-core/bin/`)* (it imports `odds_core` without
  `src/` on the path). Document it or drop it in favour of the `give-me-the-odds` entry point.

## 4. Already right

- Read-only SQLite access (`mode=ro`), column types checked row by row, bad rows reported together.
- Frozen, slotted dataclasses for every model; the public API is explicit in `__init__.__all__`.
- Deterministic tie-breaking in `cheapest_paths` (heap key matches the `PATH_ID` order).
- `get_encounters` accepts streamed paths and loads the graph lazily, only if phase 2 runs.
- Clean CLI contract: odds alone on stdout, warnings and errors on stderr, documented exit codes.

## 5. Suggested order

C1 → Q1 (tests, starting with the fixtures) → C2, C3 → Q2 → K1–K3 → Q3–Q6.
