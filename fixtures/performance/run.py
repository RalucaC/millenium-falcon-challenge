"""Performance suite: runs the same datasets through the CLI and the backend API, and records time and memory.

Run from the repository root with the project's virtualenv (it needs Django, DRF and gunicorn):

    .venv/bin/python fixtures/performance/run.py                 # quick tier, 3 repeats
    .venv/bin/python fixtures/performance/run.py --tier full     # also the large graphs (slow)
    .venv/bin/python fixtures/performance/run.py --tier scale    # also the scaling graphs (very slow)
    .venv/bin/python fixtures/performance/run.py --dataset graph60 --repeat 5

Both sides run the same odds_core code (odds-core/src) with the same Python; the only difference is
that the backend builds its app database once per dataset and then serves requests from it, while the
CLI recomputes everything on every run. Every measurement is appended to results/cli-vs-backend/history.csv and the
comparison for this run is written to results/cli-vs-backend/latest.md. Exit code 1 if any odds differ.
"""

import argparse
import csv
import http.client
import json
import os
import platform
import socket
import statistics
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
BACKEND = ROOT / "backend"
BINARY = ROOT / "odds-core" / "bin" / "give-me-the-odds-linux-x86_64"
RESULTS = HERE / "results" / "cli-vs-backend"
TIERS = ["quick", "full", "scale"]  # each tier includes the ones before it
HISTORY = RESULTS / "history.csv"
COLUMNS = [
    "run_id", "commit", "dirty", "machine", "python", "cli", "dataset", "empire",
    "target", "step", "repeat", "seconds", "peak_rss_kib", "rss_before_kib", "db_bytes", "odds", "expected",
]  # fmt: skip


@dataclass
class Sample:
    target: str  # "cli" or "api"
    step: str  # "run" (cli); "build", "startup", "request" (api)
    seconds: float
    peak_rss_kib: int
    dataset: str
    empire: str = ""
    repeat: int = 0
    db_bytes: int = 0
    odds: float | None = None
    expected: float | None = None
    rss_before_kib: int = 0  # api request: worker RSS just before it


@dataclass
class Run:
    run_id: str
    samples: list[Sample] = field(default_factory=list)


# Measuring


def measure_process(cmd: list[str], env: dict[str, str], cwd: Path) -> tuple[float, int, int, str, str]:
    """Runs `cmd` to completion: (wall seconds, peak RSS in KiB of that process, exit code, stdout, stderr)."""
    with tempfile.TemporaryFile() as err:
        start = time.perf_counter()
        process = subprocess.Popen(cmd, env=env, cwd=cwd, stdout=subprocess.PIPE, stderr=err)  # noqa: S603
        out = process.stdout.read() if process.stdout else b""
        # wait4 instead of wait: it also returns the child's own resource usage (ru_maxrss, KiB on Linux).
        _, status, usage = os.wait4(process.pid, 0)
        seconds = time.perf_counter() - start
        process.returncode = os.waitstatus_to_exitcode(status)
        process.stdout.close()
        err.seek(0)
        return seconds, usage.ru_maxrss, process.returncode, out.decode(), err.read().decode()


def proc_status(pid: int, key: str) -> int:
    """A `/proc/<pid>/status` memory value in KiB (VmRSS: now, VmHWM: peak since start or last reset)."""
    for line in Path(f"/proc/{pid}/status").read_text().splitlines():
        if line.startswith(key + ":"):
            return int(line.split()[1])
    raise KeyError(key)


def reset_peak(pid: int) -> None:
    """Resets VmHWM to the current RSS (Linux 4.0+), so the next read is the peak of what follows."""
    Path(f"/proc/{pid}/clear_refs").write_text("5")


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


class Backend:
    """A gunicorn server (1 worker, as in the image but with one worker for a clean measurement) on one dataset."""

    def __init__(self, env: dict[str, str], log: Path):
        self.port = free_port()
        self.log = log.open("w")
        command = [sys.executable, "-m", "gunicorn", "mysite.wsgi:application", "--bind", f"127.0.0.1:{self.port}"]
        command += ["--workers", "1", "--timeout", "600", "--no-control-socket"]
        self.start = time.perf_counter()
        self.master = subprocess.Popen(  # noqa: S603
            command, env={**env, "ODDS_SKIP_INIT": "1"}, cwd=BACKEND, stdout=self.log, stderr=self.log
        )
        self.startup_seconds = self._wait_ready()
        children = Path(f"/proc/{self.master.pid}/task/{self.master.pid}/children").read_text().split()
        self.worker = int(children[0])

    def _wait_ready(self) -> float:
        deadline = time.monotonic() + 120
        while time.monotonic() < deadline:
            if self.master.poll() is not None:
                raise RuntimeError(f"gunicorn exited with {self.master.returncode}, see {self.log.name}")
            try:
                status, _ = self.request("GET", "/api/healthz")
                if status == 200:
                    return time.perf_counter() - self.start
            except OSError:
                pass
            time.sleep(0.05)
        raise RuntimeError(f"gunicorn not ready after 120 s, see {self.log.name}")

    def request(self, method: str, path: str, body: bytes | None = None) -> tuple[int, bytes]:
        connection = http.client.HTTPConnection("127.0.0.1", self.port, timeout=600)
        try:
            connection.request(method, path, body=body, headers={"Content-Type": "application/json"})
            response = connection.getresponse()
            return response.status, response.read()
        finally:
            connection.close()

    def odds(self, body: bytes) -> tuple[float, int, int, float]:
        """POST /api/odds: (seconds, worker peak RSS and RSS just before, in KiB, odds).

        A Python process keeps memory it used for earlier requests, so the peak alone mixes this request
        with the past ones: peak minus RSS before is what this request added on top.
        """
        before = proc_status(self.worker, "VmRSS")
        reset_peak(self.worker)
        start = time.perf_counter()
        status, content = self.request("POST", "/api/odds", body)
        seconds = time.perf_counter() - start
        if status != 200:
            raise RuntimeError(f"POST /api/odds returned {status}: {content[:200]!r}")
        return seconds, proc_status(self.worker, "VmHWM"), before, json.loads(content)["odds"]

    def stop(self) -> None:
        self.master.terminate()
        self.master.wait(timeout=30)
        self.log.close()


# Running


def run_dataset(dataset: dict, run: Run, repeat: int, cli: str, base_env: dict[str, str], workdir: Path) -> None:
    name = dataset["name"]
    config = (HERE / dataset["config"]).resolve()
    app_db = workdir / f"{name}.sqlite3"
    env = {**base_env, "MILLENNIUM_FALCON_CONFIG": str(config), "ODDS_APP_DB": str(app_db)}

    print(f"{name}: building the backend app database", flush=True)
    seconds, peak, code, out, err = measure_process([sys.executable, "manage.py", "init_odds"], env, BACKEND)
    if code != 0:
        raise RuntimeError(f"init_odds failed for {name}:\n{out}{err}")
    run.samples.append(Sample("api", "build", seconds, peak, name, db_bytes=app_db.stat().st_size))

    backend = Backend(env, workdir / f"{name}.gunicorn.log")
    try:
        idle = proc_status(backend.worker, "VmRSS")
        run.samples.append(Sample("api", "startup", backend.startup_seconds, idle, name))
        for empire in dataset["empires"]:
            empire_path = (HERE / empire["file"]).resolve()
            body = empire_path.read_bytes()
            expected = empire.get("expected")
            cli_cmd = [str(BINARY)] if cli == "binary" else [sys.executable, "-m", "odds_core.cli"]
            for i in range(1, repeat + 1):
                # CLI and API alternate, so slow drift on the machine affects both alike.
                seconds, peak, code, out, err = measure_process(
                    [*cli_cmd, str(config), str(empire_path)], base_env, ROOT
                )
                if code != 0:
                    raise RuntimeError(f"CLI failed on {name}/{empire['name']}:\n{err}")
                run.samples.append(
                    Sample("cli", "run", seconds, peak, name, empire["name"], i, odds=float(out), expected=expected)
                )
                seconds, peak, before, odds = backend.odds(body)
                run.samples.append(
                    Sample(
                        "api",
                        "request",
                        seconds,
                        peak,
                        name,
                        empire["name"],
                        i,
                        odds=odds,
                        expected=expected,
                        rss_before_kib=before,
                    )
                )
            print(f"  {empire['name']}: done", flush=True)
    finally:
        backend.stop()


# Recording and reporting


def git(*args: str) -> str:
    return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, check=False).stdout.strip()  # noqa: S603, S607


def machine() -> str:
    cpu = next(
        (
            line.split(":", 1)[1].strip()
            for line in Path("/proc/cpuinfo").read_text().splitlines()
            if line.startswith("model name")
        ),
        platform.processor(),
    )
    return f"{cpu}, {os.cpu_count()} CPUs, {platform.system()}"


def append_history(run: Run, meta: dict[str, str]) -> None:
    RESULTS.mkdir(parents=True, exist_ok=True)
    new_file = not HISTORY.exists()
    with HISTORY.open("a", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=COLUMNS)
        if new_file:
            writer.writeheader()
        for s in run.samples:
            writer.writerow({
                **meta, "run_id": run.run_id, "dataset": s.dataset, "empire": s.empire, "target": s.target,
                "step": s.step, "repeat": s.repeat or "", "seconds": f"{s.seconds:.6f}", "peak_rss_kib": s.peak_rss_kib,
                "rss_before_kib": s.rss_before_kib or "", "db_bytes": s.db_bytes or "",
                "odds": "" if s.odds is None else s.odds,
                "expected": "" if s.expected is None else s.expected,
            })  # fmt: skip


def previous_medians(run_id: str, meta: dict[str, str]) -> dict[tuple[str, str, str], float]:
    """Median seconds per (dataset, empire, target) in the latest earlier run that measured it, on the same
    machine and CLI kind (runs of a single dataset do not hide the others)."""
    if not HISTORY.exists():
        return {}
    with HISTORY.open(newline="") as f:
        rows = [
            r
            for r in csv.DictReader(f)
            if r["machine"] == meta["machine"] and r["cli"] == meta["cli"] and r["run_id"] < run_id
        ]
    groups: dict[str, dict[tuple[str, str, str], list[float]]] = {}
    for r in rows:
        if r["step"] in ("run", "request"):
            groups.setdefault(r["run_id"], {}).setdefault((r["dataset"], r["empire"], r["target"]), []).append(
                float(r["seconds"])
            )
    medians: dict[tuple[str, str, str], float] = {}
    for earlier in sorted(groups):  # later runs overwrite earlier ones
        medians.update({key: statistics.median(values) for key, values in groups[earlier].items()})
    return medians


def fmt_time(seconds: float) -> str:
    return f"{seconds * 1000:.1f} ms" if seconds < 1 else f"{seconds:.2f} s"


def fmt_mem(kib: int) -> str:
    return f"{kib / 1024:.1f} MiB"


def write_report(
    run: Run, meta: dict[str, str], datasets: list[dict], args: argparse.Namespace, previous: dict
) -> bool:
    """Writes results/cli-vs-backend/latest.md and prints it. Returns False if any odds differ."""
    ok = True
    lines = [
        f"# Performance run {run.run_id}",
        "",
        f"- Commit: `{meta['commit']}`{' (with uncommitted changes)' if meta['dirty'] == 'yes' else ''}",
        f"- Machine: {meta['machine']}; Python {meta['python']}",
        f"- CLI: {'PyInstaller binary' if meta['cli'] == 'binary' else 'python -m odds_core.cli (odds-core/src)'}; "
        f"API: gunicorn, 1 worker, odds-core/src",
        f"- {args.repeat} repeat(s) per measurement: times are medians, memory is the highest peak RSS",
        "",
        "## Backend one-time setup (per dataset)",
        "",
        "| Dataset | Build app DB | Build peak memory | App DB size | Server startup | Idle worker memory |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    by = lambda d, t, s: [x for x in run.samples if x.dataset == d and x.target == t and x.step == s]  # noqa: E731
    for d in datasets:
        build, startup = by(d["name"], "api", "build")[0], by(d["name"], "api", "startup")[0]
        lines.append(
            f"| {d['name']} | {fmt_time(build.seconds)} | {fmt_mem(build.peak_rss_kib)} "
            f"| {build.db_bytes / 1024:,.0f} KiB | {fmt_time(startup.seconds)} | {fmt_mem(startup.peak_rss_kib)} |"
        )
    lines += [
        "",
        "## Per run: CLI vs API",
        "",
        "CLI: one process per run (start, read inputs, build paths, search). API: one HTTP request to the running",
        "server (paths already in its database). Memory: peak RSS of the CLI process; peak RSS of the server worker",
        "during the request (it includes Django, ~42 MiB idle, and memory kept from earlier requests), and how much",
        "the request added on top of what the worker held just before it.",
        "",
        "| Dataset | Empire | Odds | CLI time | API time | CLI ÷ API "
        "| CLI peak memory | API worker peak | API request added |",
        "|---|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    break_even = []
    for d in datasets:
        cli_total = api_total = 0.0
        for e in d["empires"]:
            cli = [s for s in by(d["name"], "cli", "run") if s.empire == e["name"]]
            api = [s for s in by(d["name"], "api", "request") if s.empire == e["name"]]
            cli_t, api_t = statistics.median(s.seconds for s in cli), statistics.median(s.seconds for s in api)
            cli_total, api_total = cli_total + cli_t, api_total + api_t
            odds = {s.odds for s in cli + api}
            expected = e.get("expected")
            same = len(odds) == 1 and (expected is None or odds == {float(expected)})
            ok &= same
            odds_text = (
                f"{cli[0].odds:g}"
                if same
                else f"❌ CLI {sorted({s.odds for s in cli})}, API {sorted({s.odds for s in api})}, expected {expected}"
            )
            lines.append(
                f"| {d['name']} | {e['name']} | {odds_text} | {fmt_time(cli_t)} | {fmt_time(api_t)} "
                f"| {cli_t / api_t:,.0f}\u00d7 | {fmt_mem(max(s.peak_rss_kib for s in cli))} "
                f"| {fmt_mem(max(s.peak_rss_kib for s in api))} "
                f"| {fmt_mem(max(s.peak_rss_kib - s.rss_before_kib for s in api))} |"
            )
        n = len(d["empires"])
        build = by(d["name"], "api", "build")[0].seconds
        saved = (cli_total - api_total) / n
        break_even.append(
            f"| {d['name']} | {fmt_time(build)} | {fmt_time(saved)} | {build / saved:.1f} |"
            if saved > 0
            else f"| {d['name']} | {fmt_time(build)} | none | — |"
        )
    lines += [
        "",
        "## When the backend's build pays off",
        "",
        "Requests after which building the app database once costs less than running the CLI every time",
        "(build time ÷ average time saved per request).",
        "",
        "| Dataset | Build app DB | Saved per request | Break-even (requests) |",
        "|---|---:|---:|---:|",
        *break_even,
    ]
    changes = []
    for d in datasets:
        for e in d["empires"]:
            for target, step in (("cli", "run"), ("api", "request")):
                key = (d["name"], e["name"], target)
                if key in previous:
                    now = statistics.median(s.seconds for s in by(d["name"], target, step) if s.empire == e["name"])
                    change = (now - previous[key]) / previous[key] * 100
                    changes.append(
                        f"| {d['name']} | {e['name']} | {target.upper()} | {fmt_time(previous[key])} "
                        f"| {fmt_time(now)} | {change:+.0f}% |"
                    )
    if changes:
        lines += [
            "",
            "## Change since the previous run (same machine and CLI kind)",
            "",
            "| Dataset | Empire | Target | Previous | Now | Change |",
            "|---|---|---|---:|---:|---:|",
            *changes,
        ]
    lines += [
        "",
        f"Odds check: {'✅ CLI, API and expected values all agree' if ok else '❌ some odds differ (see above)'}",
        "",
    ]
    report = "\n".join(lines)
    RESULTS.mkdir(parents=True, exist_ok=True)
    (RESULTS / "latest.md").write_text(report, encoding="utf-8")
    print("\n" + report)
    return ok


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument(
        "--tier",
        choices=TIERS,
        default="quick",
        help="quick (default), full (adds the large graphs) or scale (adds the scaling graphs, 500+ planets)",
    )
    parser.add_argument("--dataset", action="append", help="run only this dataset (repeatable); ignores --tier")
    parser.add_argument("--repeat", type=int, default=3, help="measurements per dataset, empire and target (default 3)")
    parser.add_argument(
        "--cli",
        choices=["python", "binary"],
        default="python",
        help="python: odds-core/src (default); binary: the PyInstaller executable",
    )
    parser.add_argument("--no-history", action="store_true", help="do not append to results/cli-vs-backend/history.csv")
    args = parser.parse_args()

    manifest = json.loads((HERE / "datasets.json").read_text())["datasets"]
    if args.dataset:
        unknown = set(args.dataset) - {d["name"] for d in manifest}
        if unknown:
            parser.error(f"unknown dataset(s): {', '.join(sorted(unknown))}")
        datasets = [d for d in manifest if d["name"] in args.dataset]
    else:
        datasets = [d for d in manifest if TIERS.index(d["tier"]) <= TIERS.index(args.tier)]
    if args.cli == "binary" and not BINARY.exists():
        parser.error(f"{BINARY} not found: build it with odds-core/build-binary.sh")

    # Same code on both sides: odds-core/src first on the path, not the copy installed in the virtualenv.
    base_env = {**os.environ, "PYTHONPATH": str(ROOT / "odds-core" / "src"), "PYTHONDONTWRITEBYTECODE": "1"}
    meta = {
        "commit": git("rev-parse", "--short", "HEAD"),
        "dirty": "yes" if git("status", "--porcelain", "--untracked-files=no") else "no",
        "machine": machine(),
        "python": platform.python_version(),
        "cli": args.cli,
    }
    run = Run(datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"))
    with tempfile.TemporaryDirectory(prefix="odds-perf-") as workdir:
        for dataset in datasets:
            run_dataset(dataset, run, args.repeat, args.cli, base_env, Path(workdir))

    previous = previous_medians(run.run_id, meta)
    ok = write_report(run, meta, datasets, args, previous)
    if not args.no_history:
        append_history(run, meta)
        print(f"appended {len(run.samples)} measurements to {HISTORY.relative_to(ROOT)}")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
