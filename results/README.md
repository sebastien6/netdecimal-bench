# Results

One folder per kind of measurement, one file per .NET runtime (`net3.1`, `net5` … `net11`).

| Folder | What it shows | Written by |
|---|---|---|
| `accuracy/` | NetDecimal against each runtime on 10 million arithmetic cases | `bench/charts.py` |
| `parity/` | Python and TypeScript against each runtime: arithmetic, casts, members, bits, parse, JSON (`.png` and the counts in `.json`) | `bench/per_runtime.py` |
| `perf/` | `System.Decimal` speed on each runtime next to NetDecimal (`dotnet.json` holds the numbers, `dotnet_versions.png` compares the runtimes) | `bench/perf_matrix.py` |
| `compare/` | other decimal libraries against .NET 8: `libraries.png` (accuracy), `speed.png` | `bench/compare/` |

`compare_libraries.png` at this level is a copy of `compare/libraries.png`. The published netdecimal READMEs (PyPI, npm, crates.io)
link to that address, so it stays until a netdecimal release that links `compare/libraries.png` is out.
