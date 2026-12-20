"""Runs bench.py / bench.mjs for every library and draws benchmarks/results/compare_speed.png (run with the repo's .venv python)."""
import json
import os
import subprocess
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from paths import BENCH, COMPETITORS, NETDECIMAL, RESULTS  # noqa: E402
PY313 = str(COMPETITORS / "py313/bin/python")
subprocess.run([sys.executable, str(HERE / "gen_money.py"), "20000", "7"], stdout=(COMPETITORS / "perf_inputs.txt").open("w"), check=True)
data = (COMPETITORS / "perf_inputs.txt").read_text()
jobs = {
    "NetDecimal (Python, Rust)": ([str(NETDECIMAL / ".venv/bin/python"), str(HERE / "bench.py"), "netdecimal"], {}),
    "decimal (stdlib, C)": ([sys.executable, str(HERE / "bench.py"), "decimal"], {}),
    "decimalfp": ([PY313, str(HERE / "bench.py"), "decimalfp"], {}),
    "pythonnet (real .NET)": ([PY313, str(HERE / "bench.py"), "pythonnet"], {"DOTNET_ROOT": "/usr/lib/dotnet"}),
    "NetDecimal (TypeScript, Rust)": (["node", str(HERE / "bench.mjs"), "netdecimal"], {}),
    "decimal.js": (["node", str(HERE / "bench.mjs"), "decimal.js"], {}),
    "bignumber.js": (["node", str(HERE / "bench.mjs"), "bignumber.js"], {}),
    "decimal.js-light": (["node", str(HERE / "bench.mjs"), "decimal.js-light"], {}),
    "big.js": (["node", str(HERE / "bench.mjs"), "big.js"], {}),
}
res = {}
for name, (cmd, env) in jobs.items():
    r = subprocess.run(cmd, input=data, capture_output=True, text=True, env={**os.environ, **env})
    if r.returncode:
        print(name, "FAILED", r.stderr[-300:])
        continue
    res[name] = json.loads(r.stdout.strip().splitlines()[-1])
    print(name, {k: round(v) for k, v in res[name].items()}, flush=True)
(COMPETITORS / "speed.json").write_text(json.dumps(res, indent=1))
names = sorted(res, key=lambda n: res[n]["div"])
fig, axes = plt.subplots(1, 3, figsize=(15, 5.2), sharey=True)
for ax, op in zip(axes, ("add", "mul", "div"), strict=True):
    vals = [res[n][op] for n in names]
    ax.barh(range(len(names)), vals, color=["#2a9d8f" if n.startswith("NetDecimal") else "#8d99ae" for n in names], height=0.62)
    for y, v in enumerate(vals):
        ax.text(v, y, f" {v:,.0f}", va="center", fontsize=9)
    ax.set_xscale("log")
    ax.set_xlim(10, max(vals) * 12)
    ax.set_title(f"{op}  (ns per operation, log scale)", fontsize=11)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
axes[0].set_yticks(range(len(names)), names)
fig.suptitle("Speed on the same 20,000 money-like operand pairs (operands pre-parsed, best of 7 sweeps, lower is faster)", fontsize=11)
fig.tight_layout(rect=(0, 0.04, 1, 1))
fig.text(0.01, 0.01, "decimalfp division builds an exact fraction (no rounding to 28 digits), so its division time is not comparable. "
         "pythonnet pays for the Python-to-.NET call on every operation.", fontsize=8, color="#444")
fig.savefig(RESULTS / "compare_speed.png", dpi=130)
