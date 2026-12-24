"""Draws compare.json (run_compare.py): per library, how often its answer equals .NET's, for the money-like and the stress mix.

    python plot.py [--input target/competitors/compare.json] [--output results/compare/libraries.png]   (the HTML page is written next to the PNG)
"""
import argparse
import json
import sys
from pathlib import Path

import plotly.graph_objects as go
from plotly.subplots import make_subplots

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from paths import COMPETITORS, RESULTS, TOOLS  # noqa: E402

sys.path.insert(0, str(TOOLS))
import charts  # noqa: E402

KINDS = [("identical", "identical to .NET", "#2a9d8f"), ("same value, other scale", "same value, other scale (1.5 vs 1.50)", "#e9c46a"),
         ("different value", "different value", "#e76f51"), ("different error", "error vs. no error, or another error", "#6d597a")]
TITLES = {"money": "Money-like inputs (prices, rates, 0-4 decimals)", "stress": "Stress inputs (extreme scales, 96-bit edges, overflow)"}


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--input", type=Path, default=COMPETITORS / "compare.json")
    p.add_argument("--output", type=Path, default=RESULTS / "compare" / "libraries.png")
    args = p.parse_args()
    data = json.loads(args.input.read_text())
    order = sorted(data["mixes"]["money"], key=lambda n: data["mixes"]["money"][n]["counts"].get("identical", 0))
    fig = make_subplots(rows=1, cols=2, shared_yaxes=True, subplot_titles=[TITLES["money"], TITLES["stress"]], horizontal_spacing=0.03)
    for col, mix in enumerate(("money", "stress"), start=1):
        res = data["mixes"][mix]
        for key, text, color in KINDS:
            widths, labels = [], []
            for name in order:
                counts = res.get(name, {}).get("counts", {})
                w = 100 * counts.get(key, 0) / (sum(counts.values()) or 1)
                widths.append(w)
                labels.append((f"{w:.3f}%" if 99.9 < w < 100 else f"{w:.1f}%") if key == "identical" and w else "")
            fig.add_trace(go.Bar(name=text, y=order, x=widths, orientation="h", marker={"color": color, "line": {"color": "white", "width": 1.5}},
                                 text=labels, textposition="inside", insidetextanchor="end", textfont={"color": "white", "size": 12},
                                 legendgroup=key, showlegend=col == 1, hovertemplate="%{x:.3f} %<extra>" + text + "</extra>"), row=1, col=col)
    charts.base_layout(fig, title=f"Same inputs, same operations: how often does each library return exactly what .NET {data['dotnet']} returns?  "
                       f"({data['cases']:,} cases per mix)", width=1500, height=140 + 62 * len(order) + 130)
    fig.update_layout(barmode="stack", bargap=0.3, legend={"orientation": "h", "yanchor": "top", "y": -0.12, "xanchor": "center", "x": 0.5}, margin={"t": 120, "b": 110, "l": 170})
    fig.update_xaxes(range=[0, 100], title_text="% of cases")
    fig.update_yaxes(showgrid=False)
    charts.save(fig, args.output)


if __name__ == "__main__":
    main()
