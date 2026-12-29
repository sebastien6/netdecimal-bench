"""Runs the System.Text.Json oracle on every installed .NET runtime and tabulates how the runtimes differ.

    python run.py writer [--scale 1] [--seed 1]      cases of gen_extreme.py (millions: every character, decimal scale, double edge, date, depth ...)
    python run.py reader [--scale 1] [--seed 1]      cases of gen_read.py (every number shape, escape, byte sequence, option set ...)
    python run.py newtonsoft-reader [--scale 1] [--seed 1]   cases of ../newtonsoft_oracle/gen_nread.py, read by Newtonsoft.Json (JsonTextReader)

The oracle (StjOracle.csproj, StjReadOracle.csproj) is built once for .NET Core 3.1 and run with ``--fx-version`` on each runtime found in ~/.dotnet-oracle and in
the system dotnet, all runtimes at the same time. Prints, per runtime, how many answers are OK / ERR / UNSUPPORTED (an UNSUPPORTED answer is never counted as a difference) and how many differ from the reference runtime
(default .NET 8), then, per category of case, the runtimes that differ. Writes ``results/stj/<kind>.json`` (counts and a few examples of every difference).
The raw answers stay in work/stj-<kind>-runs/ (large; not committed).
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import time
from collections import Counter, defaultdict
from contextlib import ExitStack
from pathlib import Path

HERE = Path(__file__).resolve().parent
BENCH = HERE.parents[1]
WORK = BENCH / "work"
NEWTONSOFT = HERE.parent / "newtonsoft_oracle"
# kind: (project, generator, assembly, folder of the raw answers, folder of the summary)
PROJECTS = {
    "writer": (HERE / "StjOracle.csproj", HERE / "gen_extreme.py", "StjOracle.dll", "stj-writer", "stj"),
    "reader": (HERE / "StjReadOracle.csproj", HERE / "gen_read.py", "StjReadOracle.dll", "stj-reader", "stj"),
    "newtonsoft-reader": (NEWTONSOFT / "NewtonsoftReadOracle.csproj", NEWTONSOFT / "gen_nread.py", "NewtonsoftReadOracle.dll", "newtonsoft-reader", "newtonsoft"),
}
HEAD = re.compile(r'^\["([^"]*)"')
TAIL = re.compile(r',"([^"]*)"\]\n?$')
EXAMPLES = 3


def runtimes() -> dict[str, tuple[str, str]]:
    found: dict[str, tuple[str, str]] = {}
    for root in (Path.home() / ".dotnet-oracle", Path("/usr/lib/dotnet")):
        shared = root / "shared" / "Microsoft.NETCore.App"
        if shared.is_dir():
            for v in shared.iterdir():
                exe = root / "dotnet" if (root / "dotnet").exists() else Path("dotnet")
                found[v.name] = (str(exe), str(root))
    return dict(sorted(found.items(), key=lambda kv: [int(p) for p in kv[0].split(".")]))


def kind_of(answer: str) -> str:
    head = answer.split(":", 1)[0]
    return head if head in {"OK", "ERR", "BUILD", "UNSUPPORTED"} else "OTHER"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("kind", choices=sorted(PROJECTS))
    ap.add_argument("--scale", type=float, default=1.0)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--reference", default="8")
    ap.add_argument("--only", default="", help="comma separated major versions to run, e.g. 3.1,8,11 (3.1 means 3.1.x)")
    ap.add_argument("--out", default="")
    ap.add_argument("--results", default="", help="folder of the summary (default results/stj, results/newtonsoft for the Newtonsoft oracle)")
    args = ap.parse_args()
    project, generator, dll_name, raw, folder = PROJECTS[args.kind]
    out = Path(args.out) if args.out else WORK / f"{raw}-runs"
    out.mkdir(parents=True, exist_ok=True)
    subprocess.run(["dotnet", "build", str(project), "-c", "Release", "-o", str(WORK / f"{raw}-oracle"), "-v", "q", "--nologo"], check=True)
    dll = WORK / f"{raw}-oracle" / dll_name

    cases = out / "cases.jsonl"
    started = time.time()
    with open(cases, "w") as f:
        subprocess.run([sys.executable, str(generator), str(args.scale), str(args.seed)], stdout=f, check=True)
    print(f"cases written in {time.time() - started:.0f}s")

    wanted = [w for w in args.only.split(",") if w]
    found = {v: r for v, r in runtimes().items() if not wanted or any(v == w or v.startswith(w + ".") for w in wanted)}
    started = time.time()
    procs = {}
    with ExitStack() as stack:
        for version, (exe, root) in found.items():
            env = {**os.environ, "DOTNET_ROOT": root, "DOTNET_SYSTEM_GLOBALIZATION_INVARIANT": "1", "DOTNET_gcServer": "0"}
            fin = stack.enter_context(open(cases, "rb"))
            fout = stack.enter_context(open(out / f"out_{version}.txt", "wb"))
            procs[version] = subprocess.Popen([exe, "exec", "--fx-version", version, str(dll)], stdin=fin, stdout=fout, env=env)
        for version, proc in procs.items():
            if proc.wait() != 0:
                print(f"runtime {version} exited with {proc.returncode}", file=sys.stderr)
                return 1
    print(f"{len(found)} runtimes ran in {time.time() - started:.0f}s")

    versions = list(found)
    ref = next(v for v in versions if v.startswith(args.reference + "."))
    per = {v: Counter() for v in versions}
    diff_total = {v: 0 for v in versions}
    cat_cases: Counter[str] = Counter()
    cat_diff: dict[str, Counter[str]] = defaultdict(Counter)
    examples: dict[str, dict[str, list]] = defaultdict(lambda: defaultdict(list))
    total = 0
    with ExitStack() as stack:
        fcases = stack.enter_context(open(cases, "r", encoding="utf-8"))
        files = {v: stack.enter_context(open(out / f"out_{v}.txt", "r", encoding="utf-8")) for v in versions}
        for line in fcases:
            total += 1
            answers = {v: files[v].readline().rstrip("\n") for v in versions}
            category = TAIL.search(line).group(1)
            cat_cases[category] += 1
            want = answers[ref]
            for v, a in answers.items():
                per[v][kind_of(a)] += 1
                if a != want and a != "UNSUPPORTED" and want != "UNSUPPORTED":  # a runtime that lacks the option or the type is not a different answer
                    diff_total[v] += 1
                    cat_diff[category][v] += 1
                    if len(examples[category][v]) < EXAMPLES:
                        examples[category][v].append({"set": HEAD.match(line).group(1), "case": line[:300].rstrip(), "reference": want[:300], "this": a[:300]})
        for v, fh in files.items():
            if fh.readline():
                raise SystemExit(f"runtime {v} answered more lines than there are cases")
    for v in versions:
        if sum(per[v].values()) != total:
            raise SystemExit(f"runtime {v} answered {sum(per[v].values())} of {total} cases")

    print(f"\n{total} cases, reference .NET {ref}\n")
    print(f"{'runtime':10}{'OK':>10}{'ERR':>10}{'UNSUPP':>10}{'BUILD':>8}{'OTHER':>8}{'differs from ' + ref:>22}")
    for v in versions:
        c = per[v]
        print(f"{v:10}{c['OK']:>10}{c['ERR']:>10}{c['UNSUPPORTED']:>10}{c['BUILD']:>8}{c['OTHER']:>8}{diff_total[v]:>22}")
    if any(per[v]["BUILD"] or per[v]["OTHER"] for v in versions):
        print("\nWARNING: BUILD or OTHER answers are bugs of a generator or of the oracle, never answers of System.Text.Json")
    print("\ncategories where a runtime differs (cases, then diffs per runtime):")
    for cat in sorted(cat_diff):
        cells = " ".join(f"{v}:{n}" for v, n in sorted(cat_diff[cat].items(), key=lambda kv: [int(p) for p in kv[0].split(".")]))
        print(f"  {cat:26}{cat_cases[cat]:>9}  {cells}")
    clean = [c for c in cat_cases if c not in cat_diff]
    print(f"\n{len(clean)} categories identical on every runtime: {', '.join(sorted(clean))}")

    summary = {
        "kind": args.kind, "scale": args.scale, "seed": args.seed, "cases": total, "reference": ref, "runtimes": versions,
        "per_runtime": {v: {**{k: per[v][k] for k in ("OK", "ERR", "UNSUPPORTED", "BUILD", "OTHER")}, "differs_from_reference": diff_total[v]} for v in versions},
        "categories": {c: {"cases": cat_cases[c], "differs": dict(cat_diff.get(c, {}))} for c in sorted(cat_cases)},
        "examples": {c: dict(e) for c, e in sorted(examples.items())},
    }
    results = Path(args.results) if args.results else BENCH / "results" / folder
    results.mkdir(parents=True, exist_ok=True)
    (results / f"{args.kind}.json").write_text(json.dumps(summary, indent=1, ensure_ascii=True) + "\n")
    print(f"\nsummary written to {results / (args.kind + '.json')}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
