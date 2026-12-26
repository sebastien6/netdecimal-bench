# netdecimal-bench: regenerate the charts and numbers of results/ with real .NET runtimes. Local lab tool, nothing runs in CI.
# netdecimal must sit next to this checkout (or NETDECIMAL_REPO=...) and be built there: make build && make node.
NETDECIMAL ?= $(abspath ../netdecimal)
PY ?= uv run --no-project --with plotly --with kaleido --python $(NETDECIMAL)/python/.venv/bin/python
MILLIONS ?= 5
CASES ?= 10000000
ONLY ?=
SKIP ?=
ALLOW_DIRTY ?=
export NETDECIMAL_REPO := $(NETDECIMAL)

only = $(if $(ONLY),--only $(ONLY))
.PHONY: help results parity accuracy perf compare check

help: ## list the targets
	@grep -E '^[a-z-]+:.*?## ' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-10s\033[0m %s\n", $$1, $$2}'
	@echo "  options: ONLY=3.1,8,11  SKIP=perf  MILLIONS=5  CASES=10000000  ALLOW_DIRTY=1  NETDECIMAL=../netdecimal"

results: ## every stage (parity, accuracy, perf) on every installed .NET runtime, then results/provenance.json
	$(PY) bench/run_all.py --millions $(MILLIONS) --cases $(CASES) $(only) $(if $(SKIP),--skip $(SKIP)) $(if $(ALLOW_DIRTY),--allow-dirty)
parity: ## results/parity: Python and TypeScript against each runtime
	$(PY) bench/per_runtime.py --millions $(MILLIONS) $(only)
accuracy: ## results/accuracy: the compiled NetDecimal against each runtime, CASES cases
	$(PY) bench/charts.py --cases $(CASES) $(only)
perf: ## results/perf: System.Decimal speed on each runtime next to netdecimal
	$(PY) bench/perf_matrix.py $(only)
compare: ## results/compare: other decimal libraries against .NET 8 (needs their packages)
	python3 bench/compare/run_compare.py --cases 200000
	$(PY) bench/compare/plot.py
	$(PY) bench/compare/perf.py
check: ## the scripts compile
	$(PY) -m py_compile bench/*.py bench/compare/*.py reference-app/run.py
