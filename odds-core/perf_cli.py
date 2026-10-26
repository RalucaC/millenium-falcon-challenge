"""CLI performance run: times `give-me-the-odds` on the performance datasets and writes a report.

Run from anywhere with the project's virtualenv (only the standard library is needed):

    .venv/bin/python odds-core/perf_cli.py                    # every dataset (scale tier), 3 repeats
    .venv/bin/python odds-core/perf_cli.py --tier quick       # only the small and medium graphs
    .venv/bin/python odds-core/perf_cli.py --tier full        # also graph100 and graph150, not graph500
    .venv/bin/python odds-core/perf_cli.py --dataset graph60 --repeat 5
    .venv/bin/python odds-core/perf_cli.py --cli binary       # the PyInstaller executable

Every run writes fixtures/performance/results/cli/<timestamp>/report.md (machine, commit, a table of the
times per dataset and empire) and samples.csv (every measurement). Exit code 1 if any odds differ from
the expected value of the dataset.
"""

import argparse
import csv
import json
import os
import platform
import statistics
import subprocess
import sys
import tempfile
import time
from datetime import UTC, datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
PERFORMANCE = ROOT / "fixtures" / "performance"
RESULTS = PERFORMANCE / "results" / "cli"
BINARY = HERE / "bin" / "give-me-the-odds-linux-x86_64"
TIERS = ["quick", "full", "scale"]  # each tier includes the ones before it


def measure(cmd: list[str], env: dict[str, str]) -> tuple[float, int, int, str, str]:
    """Runs `cmd` to completion: (wall seconds, peak RSS in KiB of that process, exit code, stdout, stderr)."""
    with tempfile.TemporaryFile() as err:
        start = time.perf_counter()
        process = subprocess.Popen(cmd, env=env, cwd=ROOT, stdout=subprocess.PIPE, stderr=err)  # noqa: S603
        out = process.stdout.read() if process.stdout else b""
        # wait4 instead of wait: it also returns the child's own resource usage (ru_maxrss, KiB on Linux).
        _, status, usage = os.wait4(process.pid, 0)
        seconds = time.perf_counter() - start
        if process.stdout:
            process.stdout.close()
        err.seek(0)
        return seconds, usage.ru_maxrss, os.waitstatus_to_exitcode(status), out.decode(), err.read().decode()


def git(*args: str) -> str:
    return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, check=False).stdout.strip()  # noqa: S603, S607


def machine() -> dict[str, str]:
    cpuinfo = Path("/proc/cpuinfo")
    cpu = next(
        (
            line.split(":", 1)[1].strip()
            for line in (cpuinfo.read_text().splitlines() if cpuinfo.exists() else [])
            if line.startswith("model name")
        ),
        platform.processor() or platform.machine(),
    )
    meminfo = Path("/proc/meminfo")
    memory = next(
        (
            f"{int(line.split()[1]) / 1024 / 1024:.1f} GiB"
            for line in (meminfo.read_text().splitlines() if meminfo.exists() else [])
            if line.startswith("MemTotal:")
        ),
        "unknown",
    )
    return {
        "cpu": f"{cpu}, {os.cpu_count()} CPUs",
        "memory": memory,
        "os": f"{platform.system()} {platform.release()}",
        "host": platform.node(),
        "python": f"{platform.python_version()} ({sys.executable})",
    }


def fmt_time(seconds: float) -> str:
    return f"{seconds * 1000:.1f} ms" if seconds < 1 else f"{seconds:.2f} s"


def fmt_mem(kib: int) -> str:
    return f"{kib / 1024:.1f} MiB"


def main() -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").split("\n\n")[0])
    parser.add_argument("--tier", choices=TIERS, default="scale", help="quick, full or scale (default: every dataset)")
    parser.add_argument("--dataset", action="append", help="run only this dataset (repeatable); ignores --tier")
    parser.add_argument("--repeat", type=int, default=3, help="runs per dataset and empire (default 3)")
    parser.add_argument(
        "--cli", choices=["python", "binary"], default="python", help="python: odds-core/src (default); binary"
    )
    args = parser.parse_args()

    manifest = json.loads((PERFORMANCE / "datasets.json").read_text())["datasets"]
    if args.dataset:
        unknown = set(args.dataset) - {d["name"] for d in manifest}
        if unknown:
            parser.error(f"unknown dataset(s): {', '.join(sorted(unknown))}")
        datasets = [d for d in manifest if d["name"] in args.dataset]
    else:
        datasets = [d for d in manifest if TIERS.index(d["tier"]) <= TIERS.index(args.tier)]
    if args.cli == "binary" and not BINARY.exists():
        parser.error(f"{BINARY} not found: build it with odds-core/build-binary.sh")

    # odds-core/src first on the path, not the copy installed in the virtualenv.
    env = {**os.environ, "PYTHONPATH": str(HERE / "src"), "PYTHONDONTWRITEBYTECODE": "1"}
    cli = [str(BINARY)] if args.cli == "binary" else [sys.executable, "-m", "odds_core.cli"]
    started = datetime.now(UTC)
    commit = git("rev-parse", "--short", "HEAD")
    dirty = bool(git("status", "--porcelain", "--untracked-files=no"))
    info = machine()

    samples: list[dict] = []
    rows: list[str] = []
    ok = True
    total = 0.0
    for dataset in datasets:
        config = (PERFORMANCE / dataset["config"]).resolve()
        for empire in dataset["empires"]:
            empire_path = (PERFORMANCE / empire["file"]).resolve()
            expected = empire.get("expected")
            times, peaks, odds = [], [], set()
            for i in range(1, args.repeat + 1):
                seconds, peak, code, out, err = measure([*cli, str(config), str(empire_path)], env)
                if code != 0:
                    raise RuntimeError(f"CLI failed on {dataset['name']}/{empire['name']}:\n{err}")
                times.append(seconds)
                peaks.append(peak)
                odds.add(float(out))
                samples.append({
                    "dataset": dataset["name"], "empire": empire["name"], "repeat": i,
                    "seconds": f"{seconds:.6f}", "peak_rss_kib": peak, "odds": float(out), "expected": expected,
                })  # fmt: skip
            median = statistics.median(times)
            total += median
            same = len(odds) == 1 and (expected is None or odds == {float(expected)})
            ok &= same
            odds_text = f"{next(iter(odds)):g}" if same else f"❌ {sorted(odds)}, expected {expected}"
            rows.append(
                f"| {dataset['name']} | {empire['name']} | {odds_text} | {fmt_time(median)} "
                f"| {fmt_time(min(times))} | {fmt_time(max(times))} | {fmt_mem(max(peaks))} |"
            )
            print(f"{dataset['name']}/{empire['name']}: {fmt_time(median)}", flush=True)

    lines = [
        f"# CLI performance run {started:%Y-%m-%dT%H:%M:%SZ}",
        "",
        f"- Commit: `{commit}`{' (with uncommitted changes)' if dirty else ''}",
        f"- Machine: {info['cpu']}, {info['memory']} RAM; {info['os']}; host `{info['host']}`",
        f"- Python: {info['python']}",
        f"- CLI: {'PyInstaller binary' if args.cli == 'binary' else 'python -m odds_core.cli (odds-core/src)'}",
        f"- Datasets: {', '.join(d['name'] for d in datasets)}",
        f"- {args.repeat} repeat(s) per empire: Median is the reported time, memory is the highest peak RSS",
        "",
        "One process per run: start, read inputs, search the graph, print the odds.",
        "",
        "| Dataset | Empire | Odds | Median | Min | Max | Peak memory |",
        "|---|---|---:|---:|---:|---:|---:|",
        *rows,
        "",
        f"Total of the medians: {fmt_time(total)}",
        "",
        f"Odds check: {'✅ all odds match the expected values' if ok else '❌ some odds differ (see above)'}",
        "",
    ]
    report = "\n".join(lines)

    out_dir = RESULTS / f"{started:%Y-%m-%dT%H-%M-%SZ}"
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "report.md").write_text(report, encoding="utf-8")
    with (out_dir / "samples.csv").open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(samples[0]) if samples else ["dataset"])
        writer.writeheader()
        writer.writerows(samples)
    print("\n" + report)
    print(f"written to {out_dir.relative_to(ROOT)}/")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
