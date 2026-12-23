# netdecimal-bench

Accuracy, parity and speed measurements for [netdecimal](https://github.com/sebastien6/netdecimal), kept out of the library repository so that repository stays about the code.

Everything is measured against **real .NET** (the `System.Decimal` of the installed runtimes), never against numbers typed by hand.

| What | Script | Result |
|---|---|---|
| Other decimal libraries vs .NET 8 (accuracy, speed) | `bench/compare/` | `results/compare/libraries.png`, `speed.png` |
| NetDecimal vs .NET 3.1 to 11, 10M cases each | `bench/charts.py`, `bench/matrix.py` | `results/accuracy/net<v>.png` |
| NetDecimal Python and TypeScript vs each runtime (arithmetic, casts, JSON) | `bench/per_runtime.py` | `results/parity/net<v>.png` (+ `.json`) |
| `System.Decimal` speed on each runtime | `bench/perf_matrix.py` | `results/perf/net<v>.png`, `dotnet_versions.png`, `dotnet.json` |

## Setup

Clone this repository **next to** netdecimal (or set `NETDECIMAL_REPO`), build netdecimal there (`make build`, `make node`), and run everything with netdecimal's Python:

    git clone https://github.com/sebastien6/netdecimal
    git clone https://github.com/sebastien6/netdecimal-bench
    cd netdecimal-bench
    PY=../netdecimal/python/.venv/bin/python
    $PY bench/charts.py            # one chart per installed .NET runtime
    $PY bench/per_runtime.py
    $PY bench/perf_matrix.py
    python3 bench/compare/run_compare.py --cases 200000 && $PY bench/compare/plot.py && $PY bench/compare/perf.py

The oracle sources (`Oracle.csproj`, the generators, the JSON oracle) stay in the netdecimal repository, where its own CI uses them.
More .NET runtimes: `DOTNET_ORACLE_ROOT` (default `~/.dotnet-oracle`) is searched next to `/usr/bin/dotnet`; Microsoft's `dotnet-install.sh` fills it.

## Library comparison

Libraries are installed under `work/competitors/` (git-ignored): `npm install --ignore-scripts decimal.js bignumber.js decimal.js-light big.js` in `node/`, and a Python 3.13 venv `py313/` with `pythonnet` and `decimalfp`.
Each adapter (`bench/compare/py_*.py`, `js_lib.mjs`) states the best-case settings of its library: read them, and open an issue if you think one is unfair.
A library that crashes on an input (decimalfp does, in its C code, on some tiny divisors) is recorded as `ERR:crash` for that line and the run goes on.
