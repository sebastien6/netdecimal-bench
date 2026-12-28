"""One performance chart per installed .NET runtime, plus one that puts them side by side. Local lab tool: run it on a quiet machine.

    python bench/perf_matrix.py [--passes 200] [--repeat 5] [--results results] [--out target/perf] [--only 3.1,8,11]

The same 1,000 pairs of business-like operands (``bench/protocol/operands.txt``, one file for every language) go to System.Decimal on each runtime (``PerfOracle``,
compiled once against .NET Core 3.1) and to Python ``Decimal``, pure-Python NetDecimal and compiled NetDecimal here. Prints the numbers.
The protocol is the same on every side (``bench/protocol/METHOD.md``): a 1.5 s warm-up, 5 trials, the median, the cost of the loop itself subtracted.
Each figure is the best of ``--repeat`` independent runs (every run is the median of 5 trials after a warm-up): a single run varies a lot
with the JIT and the scheduler (the same runtime gave 5.7 to 18 ns for ``add`` on five runs), the best run is the steady state it can reach.
Writes ``perf/dotnet.json``, ``perf/net<version>.png`` (and .html) per runtime and ``perf/dotnet_versions.png`` (and .html).
The loop that feeds the operation is measured and subtracted on every side, so the figures are the operation itself; each result still
needs its object in Python and TypeScript (a value in C#), which is part of what those languages cost.
"""

from __future__ import annotations

import argparse
import json
import os
import platform
import subprocess
import sys
from decimal import Decimal, getcontext
from pathlib import Path

import plotly.graph_objects as go

HERE = Path(__file__).resolve().parent
from paths import NETDECIMAL, RESULTS, TOOLS, WORK, stamp  # noqa: E402

sys.path.insert(0, str(TOOLS))
import charts  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent / "protocol"))
from matrix import ENV, label, runtimes  # noqa: E402
import operands  # noqa: E402
import workload  # noqa: E402

import netdecimal  # noqa: E402
from netdecimal import NetDecimal, NetDecimalPy  # noqa: E402

OPS = ["add", "mul", "div", "round2"]
COLORS = {"dotnet": "#6a3d9a", "decimal": "#999999", "pure": "#e31a1c", "rust": "#1f78b4", "ts": "#2a9d8f"}
PURPLES = ["#dadaeb", "#cbc9e2", "#bcbddc", "#9e9ac8", "#807dba", "#6a51a3", "#54278f", "#3f007d"]  # light to dark: older to newer runtime
NOTE = (".NET: direct calls from C#. Same operands, loop and protocol everywhere (loop cost subtracted); Python and TypeScript still allocate the object of each result. Best of 5 runs.\n"
        "Default JIT settings (dynamic PGO is on from .NET 8): one operation can vary 2 to 3 times between runs, see \"runs\" in perf/dotnet.json.")


def machine() -> str:
    cpu = next((ln.split(":", 1)[1].strip() for ln in Path("/proc/cpuinfo").read_text().splitlines() if ln.startswith("model name")), platform.processor())
    wsl = " (WSL2)" if "microsoft" in platform.release().lower() else ""
    return f"{cpu}{wsl}"


def build(out: Path) -> Path:
    subprocess.run(["dotnet", "build", str(HERE / "perf_oracle" / "PerfOracle.csproj"), "-c", "Release", "-p:OracleFramework=netcoreapp3.1", "-p:LangVersion=latest",
                    "-o", str(out / "oracle"), "-nologo", "-v", "q"], check=True, env=ENV, stdout=subprocess.DEVNULL)
    return out / "oracle" / "PerfOracle.dll"


def per_runtime_chart(path: Path, version: str, dotnet: dict, py: dict, where: str) -> None:
    series = [(f".NET {version} System.Decimal", dotnet, COLORS["dotnet"]), ("Python Decimal (C)", py["decimal"], COLORS["decimal"]),
              ("NetDecimal pure Python", py["pure"], COLORS["pure"]), ("NetDecimal compiled (Rust), from Python", py["rust"], COLORS["rust"])]
    if "ts" in py:  # a chart drawn from an older dotnet.json has no TypeScript series
        series.append(("NetDecimal compiled (Rust), from TypeScript", py["ts"], COLORS["ts"]))
    fig = go.Figure()
    for name, data, color in series:
        fig.add_trace(go.Bar(name=name, x=OPS, y=[data[o] for o in OPS], marker_color=color, text=[f"{data[o]:.0f}" for o in OPS], textposition="outside",
                             textfont={"size": 10}, cliponaxis=False, hovertemplate="%{y:.1f} ns<extra>" + name + "</extra>"))
    charts.base_layout(fig, title=f"One operation: netdecimal from Python and TypeScript against .NET {version}<br><sup>{where}</sup>", width=1150, height=640)
    fig.update_layout(barmode="group", legend={"orientation": "h", "yanchor": "top", "y": -0.1, "xanchor": "center", "x": 0.5, "entrywidth": 330, "entrywidthmode": "pixels"}, margin={"t": 110, "b": 230})
    fig.update_yaxes(type="log", dtick=1, title_text="ns per operation (log scale, lower is better)")
    charts.footnote(fig, NOTE, y=-0.33, size=10)
    charts.save(fig, path)


def versions_chart(path: Path, results: dict[str, dict], py: dict, where: str) -> None:
    names = list(results)
    fig = go.Figure()
    for k, name in enumerate(names):
        color = PURPLES[round(k * (len(PURPLES) - 1) / max(1, len(names) - 1))]
        fig.add_trace(go.Bar(name=f".NET {name}", x=OPS, y=[results[name][o] for o in OPS], marker_color=color, hovertemplate="%{y:.1f} ns<extra>.NET " + name + "</extra>"))
    lines = [("NetDecimal compiled (Rust), from Python", "rust", COLORS["rust"]), ("Python Decimal (C)", "decimal", COLORS["decimal"])]
    if "ts" in py:
        lines.append(("NetDecimal compiled (Rust), from TypeScript", "ts", COLORS["ts"]))
    for name, key, color in lines:  # a short horizontal tick per operation, drawn over the bars
        fig.add_trace(go.Scatter(name=name, x=OPS, y=[py[key][o] for o in OPS], mode="markers", marker={"symbol": "line-ew", "size": 70, "color": color, "line": {"color": color, "width": 3}},
                                 hovertemplate="%{y:.1f} ns<extra>" + name + "</extra>"))
    charts.base_layout(fig, title=f"System.Decimal on every .NET runtime, and netdecimal from Python and TypeScript<br><sup>{where}</sup>", width=1250, height=640)
    fig.update_layout(barmode="group", legend={"orientation": "h", "yanchor": "top", "y": -0.1, "xanchor": "center", "x": 0.5, "entrywidth": 340, "entrywidthmode": "pixels"}, margin={"t": 110, "b": 290})
    fig.update_yaxes(type="log", dtick=1, title_text="ns per operation (log scale, lower is better)")
    charts.footnote(fig, "Bars: .NET direct calls from C#, best of 5 runs after a 1.5 s warm-up. Lines: Python and TypeScript, same operands, best of 5 runs.\n"
                    "Default JIT settings (dynamic PGO is on from .NET 8): one operation can vary 2 to 3 times between runs, see \"runs\" in perf/dotnet.json.", y=-0.44, size=10)
    charts.save(fig, path)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--passes", type=int, default=200)
    ap.add_argument("--repeat", type=int, default=5)
    ap.add_argument("--results", type=Path, default=RESULTS)
    ap.add_argument("--out", type=Path, default=WORK / "perf")
    ap.add_argument("--only", default="")
    ap.add_argument("--redraw", action="store_true", help="draw the charts again from perf/dotnet.json, measuring nothing")
    args = ap.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    (args.results / "perf").mkdir(parents=True, exist_ok=True)
    if args.redraw:
        saved = json.loads((args.results / "perf" / "dotnet.json").read_text())
        for name, res in saved["dotnet_ns"].items():
            per_runtime_chart(args.results / "perf" / f"net{name}.png", res["version"], res, saved["python_ns"], saved["machine"])
        versions_chart(args.results / "perf" / "dotnet_versions.png", saved["dotnet_ns"], saved["python_ns"], saved["machine"])
        return 0
    want = {w.strip() for w in args.only.split(",") if w.strip()}
    found = [r for r in runtimes() if not want or r[0].rsplit(".", 1)[0] in want or r[0].split(".")[0] in want]
    a, b = operands.load()
    shared = operands.FILE
    getcontext().prec = 28
    def best(runs: list[dict]) -> dict:
        return {o: min(r[o] for r in runs) for o in OPS}

    cases = {
        "decimal": ([Decimal(x) for x in a], [Decimal(x) for x in b], False),
        "pure": ([NetDecimalPy(x) for x in a], [NetDecimalPy(x) for x in b], True),
        "rust": ([NetDecimal(x) for x in a], [NetDecimal(x) for x in b], True),
    }
    py = {name: best([workload.measure(xs, ys, method_round=m) for _ in range(args.repeat)]) for name, (xs, ys, m) in cases.items()}
    py["ts"] = best([json.loads(subprocess.run(["node", "--expose-gc", str(Path(__file__).resolve().parent / "protocol" / "perf.mjs"), str(shared)], check=True, capture_output=True, text=True,
                                                env={**os.environ, "NETDECIMAL_REPO": str(NETDECIMAL)}).stdout) for _ in range(args.repeat)])
    node = subprocess.run(["node", "-v"], capture_output=True, text=True).stdout.strip()
    where = f"{machine()}, netdecimal {netdecimal.__version__} ({netdecimal.BACKEND} backend), Node {node}, {stamp().split(' · ')[1]}"
    print(where)
    print("python:", {k: {o: round(v[o]) for o in OPS} for k, v in py.items()})
    dll = build(args.out)
    results: dict[str, dict] = {}
    for version, exe, root in found:
        runs = [json.loads(subprocess.run([str(exe), "--fx-version", version, str(dll), str(shared), str(args.passes)], check=True,
                                          capture_output=True, text=True, env={**ENV, "DOTNET_ROOT": str(root)}).stdout) for _ in range(args.repeat)]
        results[label(version)[3:]] = {**best(runs), "version": version, "runs": runs}
        print(f"{label(version):>7}: " + "  ".join(f"{o} {results[label(version)[3:]][o]:6.1f} ns" for o in OPS), flush=True)
        per_runtime_chart(args.results / "perf" / f"{label(version)}.png", version, results[label(version)[3:]], py, where)
    versions_chart(args.results / "perf" / "dotnet_versions.png", results, py, where)
    (args.results / "perf" / "dotnet.json").write_text(json.dumps({"machine": where, "operands": 1000, "python_ns": py, "dotnet_ns": results}, indent=1) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
