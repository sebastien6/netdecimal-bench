"""One performance chart per installed .NET runtime, plus one that puts them side by side. Local lab tool: run it on a quiet machine.

    python bench/perf_matrix.py [--passes 200] [--repeat 5] [--results results] [--out target/perf] [--only 3.1,8,11]

The same 1,000 pairs of business-like operands (seed 7, as ``benchmarks/plot.py``) go to System.Decimal on each runtime (``PerfOracle``,
compiled once against .NET Core 3.1) and to Python ``Decimal``, pure-Python NetDecimal and compiled NetDecimal here. Prints the numbers,
Each figure is the best of ``--repeat`` independent runs (every run is the median of 5 trials after a warm-up): a single run varies a lot
with the JIT and the scheduler (the same runtime gave 5.7 to 18 ns for ``add`` on five runs), the best run is the steady state it can reach.
Writes ``perf/dotnet.json``, ``perf/net<version>.png`` per runtime and ``perf/dotnet_versions.png``.
The .NET numbers are direct calls from C#; the Python ones include the interpreter loop and the object each result needs.
"""

from __future__ import annotations

import argparse
import json
import os
import platform
import random
import subprocess
import sys
from decimal import Decimal, getcontext
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

HERE = Path(__file__).resolve().parent
from paths import NETDECIMAL, RESULTS, WORK, stamp  # noqa: E402

sys.path.insert(0, str(NETDECIMAL / "benchmarks"))
from matrix import ENV, label, runtimes  # noqa: E402
from plot import measure, operand  # noqa: E402

import netdecimal  # noqa: E402
from netdecimal import NetDecimal, NetDecimalPy  # noqa: E402

OPS = ["add", "mul", "div", "round2"]
COLORS = {"dotnet": "#6a3d9a", "decimal": "#999999", "pure": "#e31a1c", "rust": "#1f78b4", "ts": "#2a9d8f"}
INK, MUTED = "#0b0b0b", "#52514e"


def machine() -> str:
    cpu = next((ln.split(":", 1)[1].strip() for ln in Path("/proc/cpuinfo").read_text().splitlines() if ln.startswith("model name")), platform.processor())
    wsl = " (WSL2)" if "microsoft" in platform.release().lower() else ""
    return f"{cpu}{wsl}"


def build(out: Path) -> Path:
    subprocess.run(["dotnet", "build", str(HERE / "perf_oracle" / "PerfOracle.csproj"), "-c", "Release", "-p:OracleFramework=netcoreapp3.1", "-p:LangVersion=latest",
                    "-o", str(out / "oracle"), "-nologo", "-v", "q"], check=True, env=ENV, stdout=subprocess.DEVNULL)
    return out / "oracle" / "PerfOracle.dll"


def per_runtime_chart(path: Path, version: str, dotnet: dict, py: dict, where: str) -> None:
    fig, ax = plt.subplots(figsize=(9.5, 5.4))
    series = [(f".NET {version} System.Decimal", dotnet, COLORS["dotnet"]), ("Python Decimal (C)", py["decimal"], COLORS["decimal"]),
              ("NetDecimal pure Python", py["pure"], COLORS["pure"]), ("NetDecimal compiled (Rust), from Python", py["rust"], COLORS["rust"])]
    if "ts" in py:  # a chart drawn from an older dotnet.json has no TypeScript series
        series.append(("NetDecimal compiled (Rust), from TypeScript", py["ts"], COLORS["ts"]))
    w = 0.8 / len(series)
    for i, (name, data, color) in enumerate(series):
        xs = [j + (i - (len(series) - 1) / 2) * w for j in range(len(OPS))]
        bars = ax.bar(xs, [data[o] for o in OPS], w, label=name, color=color)
        for b, o in zip(bars, OPS, strict=True):
            ax.text(b.get_x() + b.get_width() / 2, b.get_height() * 1.06, f"{data[o]:.0f}", ha="center", fontsize=7, color=INK)
    ax.set_xticks(range(len(OPS)), OPS)
    ax.set_yscale("log")
    ax.set_ylabel("ns per operation (log scale, lower is better)", color=MUTED)
    ax.set_ylim(top=ax.get_ylim()[1] * 6)  # room above the tallest bar for its label and the legend
    ax.legend(fontsize=8.5, loc="upper left", ncols=2)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    fig.suptitle(f"One operation: netdecimal from Python and TypeScript against .NET {version}", fontsize=12.5, color=INK)
    ax.set_title(where, fontsize=9, color=MUTED)
    fig.text(0.01, 0.01, ".NET: direct calls from C#. Python and TypeScript: include the interpreter loop and the object of each result. 1,000 operand pairs, best of 5 runs.\n"
             + "Default JIT settings (dynamic PGO is on from .NET 8): one operation can vary 2 to 3 times between runs, see \"runs\" in perf/dotnet.json.", fontsize=7.5, color=MUTED)
    fig.tight_layout(rect=(0, 0.05, 1, 0.97))
    fig.savefig(path, dpi=140)
    plt.close(fig)


def versions_chart(path: Path, results: dict[str, dict], py: dict, where: str) -> None:
    fig, ax = plt.subplots(figsize=(12, 5.6))
    names = list(results)
    cmap = plt.get_cmap("Purples")
    w = 0.8 / len(names)
    for k, name in enumerate(names):
        xs = [j + (k - (len(names) - 1) / 2) * w for j in range(len(OPS))]
        ax.bar(xs, [results[name][o] for o in OPS], w * 0.92, label=f".NET {name}", color=cmap(0.35 + 0.6 * k / max(1, len(names) - 1)))
    for j, o in enumerate(OPS):
        ax.hlines(py["rust"][o], j - 0.45, j + 0.45, colors=COLORS["rust"], linewidth=2.4, label="NetDecimal compiled (Rust), from Python" if j == 0 else None)
        ax.hlines(py["decimal"][o], j - 0.45, j + 0.45, colors=COLORS["decimal"], linewidth=2.4, linestyles="--", label="Python Decimal (C)" if j == 0 else None)
        if "ts" in py:
            ax.hlines(py["ts"][o], j - 0.45, j + 0.45, colors=COLORS["ts"], linewidth=2.4, linestyles=":", label="NetDecimal compiled (Rust), from TypeScript" if j == 0 else None)
    ax.set_xticks(range(len(OPS)), OPS)
    ax.set_yscale("log")
    ax.set_ylabel("ns per operation (log scale, lower is better)", color=MUTED)
    ax.legend(fontsize=8, ncols=2, loc="upper left")
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    fig.suptitle("System.Decimal on every .NET runtime, and netdecimal from Python and TypeScript", fontsize=12.5, color=INK)
    ax.set_title(where, fontsize=9, color=MUTED)
    fig.text(0.01, 0.01, "Bars: .NET direct calls from C#, best of 5 runs after a 1.5 s warm-up. Lines: Python and TypeScript, same operands, best of 5 runs.\n"
             + "Default JIT settings (dynamic PGO is on from .NET 8): one operation can vary 2 to 3 times between runs, see \"runs\" in perf/dotnet.json.", fontsize=7.5, color=MUTED)
    fig.tight_layout(rect=(0, 0.05, 1, 0.97))
    fig.savefig(path, dpi=140)
    plt.close(fig)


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
    random.seed(7)
    a, b = [operand() for _ in range(1000)], [operand() for _ in range(1000)]
    operands = args.out / "operands.txt"
    operands.write_text("\n".join(f"{x}|{y}" for x, y in zip(a, b, strict=True)) + "\n")
    getcontext().prec = 28
    def best(runs: list[dict]) -> dict:
        return {o: min(r[o] for r in runs) for o in OPS}

    cases = {
        "decimal": ([Decimal(x) for x in a], [Decimal(x) for x in b], lambda d: round(d, 2)),
        "pure": ([NetDecimalPy(x) for x in a], [NetDecimalPy(x) for x in b], lambda d: d.round(2)),
        "rust": ([NetDecimal(x) for x in a], [NetDecimal(x) for x in b], lambda d: d.round(2)),
    }
    py = {name: best([measure(*case) for _ in range(args.repeat)]) for name, case in cases.items()}
    py["ts"] = best([json.loads(subprocess.run(["node", str(HERE / "perf_ts.mjs"), str(operands)], check=True, capture_output=True, text=True,
                                                env={**os.environ, "NETDECIMAL_REPO": str(NETDECIMAL)}).stdout) for _ in range(args.repeat)])
    node = subprocess.run(["node", "-v"], capture_output=True, text=True).stdout.strip()
    where = f"{machine()}, netdecimal {netdecimal.__version__} ({netdecimal.BACKEND} backend), Node {node}, {stamp().split(' · ')[1]}"
    print(where)
    print("python:", {k: {o: round(v[o]) for o in OPS} for k, v in py.items()})
    dll = build(args.out)
    results: dict[str, dict] = {}
    for version, exe, root in found:
        runs = [json.loads(subprocess.run([str(exe), "--fx-version", version, str(dll), str(operands), str(args.passes)], check=True,
                                          capture_output=True, text=True, env={**ENV, "DOTNET_ROOT": str(root)}).stdout) for _ in range(args.repeat)]
        results[label(version)[3:]] = {**best(runs), "version": version, "runs": runs}
        print(f"{label(version):>7}: " + "  ".join(f"{o} {results[label(version)[3:]][o]:6.1f} ns" for o in OPS), flush=True)
        per_runtime_chart(args.results / "perf" / f"{label(version)}.png", version, results[label(version)[3:]], py, where)
    versions_chart(args.results / "perf" / "dotnet_versions.png", results, py, where)
    (args.results / "perf" / "dotnet.json").write_text(json.dumps({"machine": where, "operands": 1000, "python_ns": py, "dotnet_ns": results}, indent=1) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
