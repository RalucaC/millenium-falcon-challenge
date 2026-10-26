# CLI performance run 2026-10-25T11:11:44Z

- Commit: `ef3e750` (with uncommitted changes)
- Machine: Intel(R) Core(TM) i7-8750H CPU @ 2.20GHz, 12 CPUs, 15.5 GiB RAM; Linux 6.14.0-35-generic; host `muxi`
- Python: 3.12.3 (/media/raluca/milo1/raluca/repos/millenium-falcon/.venv/bin/python3)
- CLI: python -m odds_core.cli (odds-core/src)
- Datasets: graph500000
- 3 repeat(s) per empire: Median is the reported time, memory is the highest peak RSS

One process per run: start, read inputs, search the graph, print the odds.

| Dataset | Empire | Odds | Median | Min | Max | Peak memory |
|---|---|---:|---:|---:|---:|---:|
| graph500000 | k01 | 90 | 3.24 s | 3.22 s | 4.05 s | 283.4 MiB |
| graph500000 | k03 | 72.9 | 3.22 s | 3.15 s | 3.46 s | 283.5 MiB |
| graph500000 | k05 | 59.05 | 3.22 s | 3.16 s | 3.27 s | 283.5 MiB |
| graph500000 | k06 | 53.14 | 3.13 s | 3.10 s | 3.19 s | 283.6 MiB |
| graph500000 | k07 | 47.83 | 3.46 s | 3.23 s | 3.59 s | 283.6 MiB |
| graph500000 | k13 | 25.42 | 3.22 s | 3.13 s | 3.25 s | 283.5 MiB |
| graph500000 | k18 | 15.01 | 3.28 s | 3.26 s | 3.45 s | 283.7 MiB |
| graph500000 | k25 | 7.179 | 3.27 s | 3.26 s | 3.35 s | 283.7 MiB |
| graph500000 | k27 | 5.815 | 3.24 s | 3.19 s | 3.35 s | 283.7 MiB |
| graph500000 | k32 | 3.434 | 3.44 s | 3.25 s | 3.64 s | 283.8 MiB |

Total of the medians: 32.72 s

Odds check: ✅ all odds match the expected values
