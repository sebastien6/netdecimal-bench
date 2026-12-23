"""One parity chart per installed .NET runtime: the compiled NetDecimal against the live System.Decimal of that runtime.

    python tools/live_oracle/charts.py [--cases 10000000] [--seed 7] [--out target/charts] [--results results]
                                       [--only 3.1,8,11] [--keep]

Compiles the oracle once (see ``matrix.py``), generates the inputs once, runs every runtime in parallel, compares each answer file
with ``compare.py`` and writes ``<results>/accuracy/net<version>.png``. The answer files are deleted unless ``--keep`` is given.
Prints one line per runtime: how many cases are identical and how many differ, by kind.
"""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from paths import LIVE, RESULTS, WORK  # noqa: E402
from matrix import ENV, build, generate, label, runtimes



def one(version: str, exe: Path, root: Path, dll: Path, inputs: Path, out: Path, results: Path, keep: bool) -> tuple[str, str]:
    name = label(version)
    answers = out / f"arith.{name}.out"
    with inputs.open("rb") as i, answers.open("wb") as o:
        subprocess.run([str(exe), "--fx-version", version, str(dll)], stdin=i, stdout=o, check=True, env={**ENV, "DOTNET_ROOT": str(root)})
    png = results / "accuracy" / f"{name}.png"
    text = subprocess.run([sys.executable, str(LIVE / "compare.py"), str(inputs), str(answers), str(png), version],
                          check=True, capture_output=True, text=True).stdout
    if not keep:
        answers.unlink()
    rows = {m.group(1).strip(): int(m.group(2)) for m in re.finditer(r"^  (.+?)\s{2,}(\d+)\s+[\d.]+ %$", text, re.M)}
    total = sum(rows.values())
    differing = ", ".join(f"{k} {v}" for k, v in rows.items() if k != "identical" and v)
    return name, f"{rows.get('identical', 0):>10,} of {total:,} identical" + (f"; {differing}" if differing else "; no difference") + f"  -> {png.name}"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--cases", type=int, default=10_000_000)
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--out", type=Path, default=WORK / "charts")
    ap.add_argument("--results", type=Path, default=RESULTS)
    ap.add_argument("--only", default="", help="comma separated versions such as 3.1,8,11 (default: every runtime found)")
    ap.add_argument("--keep", action="store_true")
    args = ap.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    (args.results / "accuracy").mkdir(parents=True, exist_ok=True)
    want = {w.strip() for w in args.only.split(",") if w.strip()}
    found = [r for r in runtimes() if not want or r[0].rsplit(".", 1)[0] in want or r[0].split(".")[0] in want]
    print("runtimes:", ", ".join(v for v, _, _ in found), f"| {args.cases:,} cases each", flush=True)
    dll = build(args.out)
    inputs = args.out / "arith.in"
    generate("gen.py", args.cases, args.seed, inputs)
    with ThreadPoolExecutor(max_workers=min(len(found), 8)) as pool:
        jobs = [pool.submit(one, v, exe, root, dll, inputs, args.out, args.results, args.keep) for v, exe, root in found]
        for job in jobs:
            name, line = job.result()
            print(f"{name:>7}: {line}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
