# netdecimal-bench

Accuracy, parity and speed measurements for [netdecimal](https://github.com/sebastien6/netdecimal), kept out of the library repository so that repository stays about the code.

**Website:** <https://sebastien6.github.io/netdecimal-bench/> (an index and every chart page, rebuilt by the `pages` workflow when `results/` changes; `make site` builds it locally into `work/site`).

Everything is measured against **real .NET** (the `System.Decimal` of the installed runtimes), never against numbers typed by hand.

| What | Script | Result |
|---|---|---|
| Other decimal libraries vs .NET 8 (accuracy, speed) | `bench/compare/` | `results/compare/libraries.png`, `speed.png` |
| NetDecimal vs .NET 3.1 to 11, 10M cases each | `bench/charts.py`, `bench/matrix.py` | `results/accuracy/net<v>.png` |
| NetDecimal Python and TypeScript vs each runtime (arithmetic, casts, JSON) | `bench/per_runtime.py` | `results/parity/net<v>.png` (+ `.json`) |
| `System.Decimal` speed on each runtime | `bench/perf_matrix.py` | `results/perf/net<v>.png`, `dotnet_versions.png`, `dotnet.json` |
| System.Text.Json writer and reader on .NET 3.1 to 11 (59 million and 11.5 million cases) | `tools/stj_oracle/` (`make stj-writer`, `make stj-reader`) | `results/stj/` (counts, examples, README of the differences) |
| Newtonsoft.Json reader on .NET 3.1 to 11 (13 million cases) | `tools/newtonsoft_oracle/` (`make newtonsoft-reader`; run by `tools/stj_oracle/run.py`) | `results/newtonsoft/` (counts, examples, README of the differences and of the gap to the netdecimal reader) |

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

Every line of .NET lives here, none in netdecimal: `tools/live_oracle` (System.Decimal), `tools/wire_oracle` (Newtonsoft.Json), `tools/stj_oracle` (System.Text.Json), `tools/newtonsoft_oracle` (the Newtonsoft.Json reader), `tools/members` (which .NET version has which member), the generators and comparers next to them, and `tools/parity` (the run that compares both packages with .NET). The answers they record are committed in netdecimal (`testdata/dotnet/`), so its tests replay them without .NET. To record again, run the `compare_*.py` scripts of `tools/live_oracle` with `--record` and the path of the file in netdecimal's `testdata/dotnet/` (the PR into netdecimal is yours to open).
More .NET runtimes: `DOTNET_ORACLE_ROOT` (default `~/.dotnet-oracle`) is searched next to `/usr/bin/dotnet`; Microsoft's `dotnet-install.sh` fills it.

## Regenerate the results

`make help` lists everything. Build netdecimal first (`make build && make node` there), next to this checkout (or `NETDECIMAL_REPO=...`). `make parity-net8` is the one-runtime parity run (the chart of the netdecimal README), `make stj` compares System.Text.Json across runtimes, `make test` tests the tools.

    make results                       # parity, accuracy and perf on every installed .NET runtime, then results/provenance.json
    make results ONLY=3.1,8,11         # some runtimes only
    make results SKIP=perf MILLIONS=1  # leave a stage out, fewer cases
    make parity | accuracy | perf      # one stage
    make compare                       # other decimal libraries against .NET 8 (needs their packages, see bench/compare)
    make check                         # the scripts compile

Everything runs on your machine, nothing in CI; use a quiet machine for `perf`. `run_all.py` refuses a netdecimal checkout with uncommitted changes (`ALLOW_DIRTY=1` overrides, and
`provenance.json` says so), and exits non-zero on any difference that is not a documented one. Then: `git switch -c results/vX.Y.Z && git add results && git commit && git push`, and a pull request (`main` is protected).

## Library comparison

Libraries are installed under `work/competitors/` (git-ignored): `npm install --ignore-scripts decimal.js bignumber.js decimal.js-light big.js` in `node/`, and a Python 3.13 venv `py313/` with `pythonnet` and `decimalfp`.
Each adapter (`bench/compare/py_*.py`, `js_lib.mjs`) states the best-case settings of its library: read them, and open an issue if you think one is unfair.
A library that crashes on an input (decimalfp does, in its C code, on some tiny divisors) is recorded as `ERR:crash` for that line and the run goes on.
