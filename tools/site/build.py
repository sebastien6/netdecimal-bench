"""Builds the GitHub Pages site of the results: ``python tools/site/build.py RESULTS_DIR SITE_DIR``.

Copies every ``.html``, ``.png`` and ``.json`` of the results folder into the site folder (same layout) and writes ``index.html``:
what was measured, with which netdecimal version and machine (from ``provenance.json``), and one table of links per runtime.
Only the standard library is used. The chart pages load plotly.js from its CDN, so they need internet (the index page does not).
"""

from __future__ import annotations

import html
import json
import re
import shutil
import sys
from pathlib import Path

REPO = "https://github.com/sebastien6/netdecimal"
BENCH = "https://github.com/sebastien6/netdecimal-bench"
KINDS = (
    ("accuracy", "Accuracy", "NetDecimal against the runtime on 10 million arithmetic cases"),
    ("parity", "Parity", "Python and TypeScript against the runtime: arithmetic, casts, members, bits, parse, JSON"),
    ("perf", "Speed", "System.Decimal on the runtime next to NetDecimal"),
)


def runtime_key(name: str) -> tuple[float, str]:
    m = re.fullmatch(r"net(\d+(?:\.\d+)?)", name)
    return (float(m.group(1)), name) if m else (1e9, name)


def runtime_label(name: str) -> str:
    version = name.removeprefix("net")
    return f".NET Core {version}" if version == "3.1" else f".NET {version}"


def copy_results(results: Path, site: Path) -> None:
    for source in sorted(results.rglob("*")):
        if source.is_file() and source.suffix in {".html", ".png", ".json"}:
            target = site / source.relative_to(results)
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source, target)


def provenance_block(results: Path) -> str:
    path = results / "provenance.json"
    if not path.is_file():
        return ""
    p = json.loads(path.read_text(encoding="utf-8"))
    nd, machine = p.get("netdecimal", {}), p.get("machine", {})
    rows = [
        ("netdecimal", f"{nd.get('describe') or nd.get('version', '?')}" + (" (uncommitted changes)" if nd.get("dirty") else "")),
        ("measured", p.get("date", "?")),
        (".NET runtimes", ", ".join(p.get("runtimes", []))),
        ("machine", f"{machine.get('cpu', '?')}, {machine.get('kernel', '?')}"),
        ("python / node", f"{machine.get('python', '?')} / {machine.get('node', '?')}"),
    ]
    body = "\n".join(f"<tr><th scope=row>{html.escape(k)}</th><td>{html.escape(v)}</td></tr>" for k, v in rows if v)
    return f"<h2>Provenance</h2>\n<table class=meta>\n{body}\n</table>\n"


def runtime_table(results: Path) -> str:
    present = {kind: {p.stem for p in (results / kind).glob("net*.html")} for kind, _, _ in KINDS}
    runtimes = sorted(set().union(*present.values()), key=runtime_key)
    if not runtimes:
        return "<p>No chart pages yet.</p>\n"
    head = "".join(f"<th scope=col title='{html.escape(text)}'>{label}</th>" for _, label, text in KINDS)
    rows = []
    for rt in runtimes:
        cells = []
        for kind, _, _ in KINDS:
            cells.append(f"<td><a href='{kind}/{rt}.html'>chart</a></td>" if rt in present[kind] else "<td>-</td>")
        rows.append(f"<tr><th scope=row>{html.escape(runtime_label(rt))}</th>{''.join(cells)}</tr>")
    extra = ""
    if (results / "perf" / "dotnet_versions.html").is_file():
        extra = "<p>All runtimes side by side: <a href='perf/dotnet_versions.html'>System.Decimal speed by .NET version</a>.</p>\n"
    return f"<table class=runtimes>\n<tr><th></th>{head}</tr>\n" + "\n".join(rows) + "\n</table>\n" + extra


def compare_block(results: Path) -> str:
    figures = []
    for name, caption in (("libraries", "Share of answers identical to .NET 8, by library"), ("speed", "Speed against .NET 8, by library")):
        if (results / "compare" / f"{name}.png").is_file():
            figures.append(f"<figure><img src='compare/{name}.png' alt='{html.escape(caption)}'><figcaption>{html.escape(caption)}</figcaption></figure>")
    if not figures:
        return ""
    return "<h2>Other libraries</h2>\n<p>Other decimal libraries against .NET 8, same inputs, default settings of each library.</p>\n" + "\n".join(figures) + "\n"


def stj_block(results: Path) -> str:
    sections = []
    for kind, label in (("writer", "Writer (JsonSerializer)"), ("reader", "Reader (Utf8JsonReader, JsonDocument)")):
        path = results / "stj" / f"{kind}.json"
        if not path.is_file():
            continue
        d = json.loads(path.read_text(encoding="utf-8"))
        rows = "\n".join(
            f"<tr><th scope=row>{html.escape(v)}</th><td>{d['per_runtime'][v]['differs_from_reference']:,}</td></tr>" for v in d["runtimes"]
        )
        sections.append(
            f"<h3>{label}</h3>\n<p>{d['cases']:,} cases on every runtime; answers that differ from .NET {html.escape(d['reference'])}:</p>\n"
            f"<table class=meta>\n{rows}\n</table>\n<p><a href='stj/{kind}.json'>counts per category and examples</a></p>\n"
        )
    if not sections:
        return ""
    return (
        "<h2>System.Text.Json</h2>\n<p>The writer and the reader of System.Text.Json on real .NET Core 3.1 to 11: every character, number shape, date, depth and byte "
        "sequence, run on every runtime. Differences between runtimes are listed in "
        f"<a href='{BENCH}/blob/main/results/stj/README.md'>results/stj/README.md</a>.</p>\n" + "".join(sections)
    )


PAGE = """<!doctype html>
<html lang="en">
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>netdecimal benchmarks</title>
<style>
  :root {{ color-scheme: light dark; }}
  body {{ font: 1rem/1.6 system-ui, sans-serif; max-width: 52rem; margin: 2.5rem auto; padding: 0 1rem; }}
  table {{ border-collapse: collapse; margin: 1rem 0; }}
  th, td {{ text-align: left; padding: .3rem .9rem .3rem 0; border-bottom: 1px solid color-mix(in srgb, currentColor 20%, transparent); }}
  table.runtimes td, table.runtimes th[scope=col] {{ text-align: center; }}
  table.meta th {{ font-weight: 600; white-space: nowrap; }}
  img {{ max-width: 100%; height: auto; }}
  figure {{ margin: 1rem 0; }}
  figcaption {{ font-size: .9rem; opacity: .75; }}
</style>
<h1>netdecimal benchmarks</h1>
<p><a href="{repo}">netdecimal</a> reproduces .NET <code>System.Decimal</code> and the .NET JSON formats in Rust, TypeScript and Python without any .NET dependency.
These pages show how close it is to the real thing and how fast it is. Every number comes from running real .NET runtimes (3.1 to 11) next to the library,
by the code of <a href="{bench}">netdecimal-bench</a>; the method is in <a href="{bench}/blob/main/bench/protocol/METHOD.md">METHOD.md</a>.</p>
{provenance}<h2>By .NET runtime</h2>
<p>Interactive charts: hover shows the values. plotly.js loads from a CDN, so the charts need internet.</p>
{runtimes}{compare}{stj}<h2>Run it yourself</h2>
<p>Clone <a href="{bench}">netdecimal-bench</a> and see its README: the same runs, on your machine, with your .NET runtimes.</p>
</html>
"""


def main(results: Path, site: Path) -> int:
    if not results.is_dir():
        print(f"no results folder {results}", file=sys.stderr)
        return 1
    site.mkdir(parents=True, exist_ok=True)
    copy_results(results, site)
    (site / "index.html").write_text(
        PAGE.format(repo=REPO, bench=BENCH, provenance=provenance_block(results), runtimes=runtime_table(results), compare=compare_block(results), stj=stj_block(results)),
        encoding="utf-8",
    )
    (site / ".nojekyll").write_text("", encoding="utf-8")
    print(f"site written to {site}")
    return 0


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    sys.exit(main(Path(sys.argv[1]), Path(sys.argv[2])))
