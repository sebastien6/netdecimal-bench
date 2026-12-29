# netdecimal-bench: regenerate the charts and numbers of results/ with real .NET runtimes. Local lab tool; CI only compiles, lints and tests the scripts (nothing there runs .NET).
# netdecimal must sit next to this checkout (or NETDECIMAL_REPO=...) and be built there: make build && make node.
NETDECIMAL ?= $(abspath ../netdecimal)
PY ?= --python $(NETDECIMAL)/python/.venv/bin/python
UV ?= uv run --no-project --with plotly --with kaleido $(PY)
MILLIONS ?= 5
CASES ?= 10000000
ONLY ?=
SKIP ?=
ALLOW_DIRTY ?=
export NETDECIMAL_REPO := $(NETDECIMAL)

only = $(if $(ONLY),--only $(ONLY))
.PHONY: help results parity parity-net8 accuracy perf compare check lint test bench-python bench-wire plot-perf site stj-writer stj-reader newtonsoft-reader

help: ## list the targets
	@grep -E '^[a-z-]+:.*?## ' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-10s\033[0m %s\n", $$1, $$2}'
	@echo "  options: ONLY=3.1,8,11  SKIP=perf  MILLIONS=5  CASES=10000000  ALLOW_DIRTY=1  NETDECIMAL=../netdecimal"

results: ## every stage (parity, accuracy, perf) on every installed .NET runtime, then results/provenance.json
	$(UV) bench/run_all.py --millions $(MILLIONS) --cases $(CASES) $(only) $(if $(SKIP),--skip $(SKIP)) $(if $(ALLOW_DIRTY),--allow-dirty)
parity: ## results/parity: Python and TypeScript against each runtime
	$(UV) bench/per_runtime.py --millions $(MILLIONS) $(only)
accuracy: ## results/accuracy: the compiled NetDecimal against each runtime, CASES cases
	$(UV) bench/charts.py --cases $(CASES) $(only)
perf: ## results/perf: System.Decimal speed on each runtime next to netdecimal
	$(UV) bench/perf_matrix.py $(only)
compare: ## results/compare: other decimal libraries against .NET 8 (needs their packages)
	uv run bench/compare/run_compare.py --cases 200000
	$(UV) bench/compare/plot.py
	$(UV) bench/compare/perf.py
parity-net8: ## netdecimal (Python and TypeScript) against .NET 8 in one run, 1M-case suites by default; work/parity.png (the chart of the netdecimal README)
	dotnet build -c Release tools/live_oracle -p:OracleFramework=net8.0 -o work/oracle -v q
	dotnet build -c Release tools/wire_oracle -o work/wire-oracle -v q
	$(UV) tools/parity/run.py --arithmetic-oracle work/oracle/Oracle.dll --json-oracle work/wire-oracle/WireOracle.dll --out work/parity.json $(if $(MILLIONS),--millions $(MILLIONS))
	$(UV) tools/parity/plot.py
test: ## the tests of the tools themselves
	$(UV) -m pytest -q -p no:cacheprovider tools
lint: ## ruff: syntax errors, undefined names, unused imports (pyproject.toml)
	$(UV) -m ruff check tools bench reference-app
site: ## the website of the results (the "pages" workflow builds the same) into work/site
	$(UV) tools/site/build.py results work/site
stj-writer: ## System.Text.Json writer oracle on every installed runtime (SCALE=10 is the published run, about 59 million cases)
	$(UV) tools/stj_oracle/run.py writer --scale $(or $(SCALE),1) --seed $(or $(SEED),1)
stj-reader: ## System.Text.Json reader oracle on every installed runtime (SCALE=5 is the published run, about 11.5 million cases)
	$(UV) tools/stj_oracle/run.py reader --scale $(or $(SCALE),1) --seed $(or $(SEED),1)
newtonsoft-reader: ## Newtonsoft.Json reader oracle on every installed runtime (SCALE=5 is the published run, about 13 million cases)
	$(UV) tools/stj_oracle/run.py newtonsoft-reader --scale $(or $(SCALE),1) --seed $(or $(SEED),1)
check: ## the scripts compile
	$(UV) -m py_compile tools/stj_oracle/*.py tools/newtonsoft_oracle/*.py tools/site/build.py bench/*.py bench/compare/*.py tools/*.py tools/*/*.py reference-app/run.py
bench-python: ## speed of the Python package: python Decimal, pure-Python NetDecimal and the Rust-backed NetDecimal, with the shared protocol (netdecimal built next to this repository)
	$(UV) bench/python/bench_python.py
bench-wire: ## netdecimal.wire against plain json and orjson (orjson is information only: uv fetches it for this run)
	$(UV) --with orjson bench/python/bench_wire.py
plot-perf: ## work/perf-python.png: the Python package, and the Rust core from the criterion data of netdecimal (run cargo bench there first)
	$(UV) bench/plot_perf.py
