"""Draws compare.json (run_compare.py): per library, how often its answer equals .NET's, for the money-like and the stress mix.

    python plot.py [--input target/competitors/compare.json] [--output benchmarks/results/compare_libraries.png]
"""
import argparse
import json
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from paths import COMPETITORS, RESULTS  # noqa: E402
KINDS = [("identical", "identical to .NET", "#2a9d8f"), ("same value, other scale", "same value, other scale (1.5 vs 1.50)", "#e9c46a"),
         ("different value", "different value", "#e76f51"), ("different error", "error vs. no error, or another error", "#6d597a")]
TITLES = {"money": "Money-like inputs (prices, rates, 0-4 decimals)", "stress": "Stress inputs (extreme scales, 96-bit edges, overflow)"}


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--input", type=Path, default=COMPETITORS / "compare.json")
    p.add_argument("--output", type=Path, default=RESULTS / "compare_libraries.png")
    args = p.parse_args()
    data = json.loads(args.input.read_text())
    fig, axes = plt.subplots(1, 2, figsize=(15, 6.2), sharey=True)
    order = sorted(data["mixes"]["money"], key=lambda n: data["mixes"]["money"][n]["counts"].get("identical", 0))
    for ax, mix in zip(axes, ("money", "stress"), strict=True):
        res = data["mixes"][mix]
        for y, name in enumerate(order):
            counts = res.get(name, {}).get("counts", {})
            total = sum(counts.values()) or 1
            left = 0.0
            for key, _, color in KINDS:
                w = 100 * counts.get(key, 0) / total
                ax.barh(y, w, left=left, color=color, edgecolor="white", linewidth=1.5, height=0.62)
                if key == "identical":
                    ax.text(max(left + w - 1, 3) if w > 12 else left + w + 1, y, (f"{w:.3f}%" if 99.9 < w < 100 else f"{w:.1f}%"), va="center", ha="right" if w > 12 else "left",
                            fontsize=10, fontweight="bold", color="white" if w > 12 else "#222")
                left += w
        ax.set_yticks(range(len(order)), order)
        ax.set_xlim(0, 100)
        ax.set_xlabel("% of cases")
        ax.set_title(TITLES[mix], fontsize=11)
        for s in ("top", "right"):
            ax.spines[s].set_visible(False)
    handles = [plt.Rectangle((0, 0), 1, 1, color=c) for _, _, c in KINDS]
    fig.legend(handles, [t for _, t, _ in KINDS], loc="lower center", ncol=4, frameon=False, fontsize=9)
    fig.suptitle(f"Same inputs, same operations: how often does each library return exactly what .NET {data['dotnet']} returns?  "
                 f"({data['cases']:,} cases per mix)", fontsize=12)
    fig.tight_layout(rect=(0, 0.06, 1, 0.95))
    fig.savefig(args.output, dpi=130)
    print(args.output)


if __name__ == "__main__":
    main()
