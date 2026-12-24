"""Runs bench.py / bench.mjs for every library and draws results/compare/speed.png and speed.html (run with the repo's .venv python)."""
import json
import math
import os
import subprocess
import sys
from pathlib import Path

import plotly.graph_objects as go
from plotly.subplots import make_subplots

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from paths import BENCH, COMPETITORS, NETDECIMAL, NETDECIMAL_PYTHON, RESULTS, TOOLS  # noqa: E402

sys.path.insert(0, str(TOOLS))
import charts  # noqa: E402

PY313 = str(COMPETITORS / "py313/bin/python")
subprocess.run([sys.executable, str(HERE / "gen_money.py"), "20000", "7"], stdout=(COMPETITORS / "perf_inputs.txt").open("w"), check=True)
data = (COMPETITORS / "perf_inputs.txt").read_text()
jobs = {
    "NetDecimal (Python, Rust)": ([str(NETDECIMAL_PYTHON), str(HERE / "bench.py"), "netdecimal"], {}),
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
height = 250 + 52 * len(names)
fig = make_subplots(rows=1, cols=3, shared_yaxes=True, horizontal_spacing=0.03, subplot_titles=[f"{op}  (ns per operation, log scale)" for op in ("add", "mul", "div")])
for col, op in enumerate(("add", "mul", "div"), start=1):
    vals = [res[n][op] for n in names]
    fig.add_trace(go.Bar(y=names, x=vals, orientation="h", marker_color=["#2a9d8f" if n.startswith("NetDecimal") else "#8d99ae" for n in names],
                         text=[f"{v:,.0f}" for v in vals], textposition="outside", cliponaxis=False, showlegend=False,
                         hovertemplate="%{x:,.1f} ns<extra></extra>"), row=1, col=col)
    fig.update_xaxes(type="log", range=[1, math.log10(max(vals) * 12)], row=1, col=col)
charts.base_layout(fig, title="Speed on the same 20,000 money-like operand pairs (operands pre-parsed, best of 7 sweeps, lower is faster)", width=1500, height=height)
fig.update_layout(bargap=0.35, margin={"t": 110, "b": 110, "l": 200})
fig.update_yaxes(showgrid=False)
charts.footnote(fig, "decimalfp division builds an exact fraction (no rounding to 28 digits), so its division time is not comparable. "
                "pythonnet pays for the Python-to-.NET call on every operation.", y=-55 / (height - 220), size=10)
charts.save(fig, RESULTS / "compare" / "speed.png")
