"""Regenerate every result of this repository in one go, and record what produced them. Local lab tool: run it on a quiet machine.

    $NETDECIMAL_REPO/python/.venv/bin/python bench/run_all.py [--millions 5] [--cases 10000000] [--only 3.1,8,11] [--skip parity,accuracy,perf]
                                                        [--allow-dirty]

Stages, in this order (each one is also a script of its own):

* ``parity``   netdecimal (Python and TypeScript) against every installed .NET runtime: arithmetic, casts, conversions, members, JSON
               (``per_runtime.py``, which runs the suites that the netdecimal checkout defines: a new feature there appears here by itself)
* ``accuracy`` the compiled NetDecimal against each runtime's System.Decimal, many cases (``charts.py``)
* ``perf``     System.Decimal on each runtime next to netdecimal (``perf_matrix.py``)

Before it starts it refuses to run when the netdecimal checkout has uncommitted changes (the results could not be reproduced; ``--allow-dirty``
overrides, and the file says so) or when the compiled extension is missing. When it ends it writes ``results/provenance.json``: the netdecimal
version and commit, the machine, the runtimes, the options and the date. Then review ``git diff --stat results`` and send the change as a
pull request (``main`` is protected).
"""

from __future__ import annotations

import argparse
import datetime
import json
import platform
import re
import subprocess
import sys
import time
from pathlib import Path

from paths import BENCH, NETDECIMAL, RESULTS  # noqa: E402
from matrix import runtimes  # noqa: E402

HERE = Path(__file__).resolve().parent
STAGES = ("parity", "accuracy", "perf")
# Counts that are not a failure: the same answer, a documented difference (README of netdecimal, "Known differences"), a runtime without the member.
FINE = {"identical", "known difference", "same value, other scale"}


def git(*args: str) -> str:
    return subprocess.run(["git", "-C", str(NETDECIMAL), *args], capture_output=True, text=True, check=True).stdout.strip()


def source() -> dict:
    """The netdecimal checkout the results come from, refusing one that cannot be named."""
    if not (NETDECIMAL / ".git").exists():
        raise SystemExit(f"{NETDECIMAL} is not a git checkout of netdecimal (set NETDECIMAL_REPO)")
    import netdecimal

    if netdecimal.BACKEND != "rust":
        raise SystemExit("the compiled extension is missing: run `make build` in netdecimal and start this script with its python/.venv python")
    if not (NETDECIMAL / "node" / "dist").is_dir():
        raise SystemExit("node/ is not built: run `make node` in netdecimal")
    return {
        "version": netdecimal.__version__,
        "commit": git("rev-parse", "HEAD"),
        "describe": git("describe", "--tags", "--always"),
        "branch": git("rev-parse", "--abbrev-ref", "HEAD"),
        "dirty": bool(git("status", "--porcelain")),
    }


def machine() -> dict:
    cpu = ""
    flags = ""
    for line in Path("/proc/cpuinfo").read_text().splitlines():
        if line.startswith("model name") and not cpu:
            cpu = line.split(":", 1)[1].strip()
        if line.startswith("flags") and not flags:
            flags = line
    node = subprocess.run(["node", "-v"], capture_output=True, text=True).stdout.strip()
    return {
        "cpu": cpu,
        "avx512": " avx512f" in flags,
        "kernel": platform.release(),
        "python": platform.python_version(),
        "node": node,
    }


def stage(name: str, script: str, args: list[str]) -> None:
    print(f"\n=== {name}: {script} {' '.join(args)}", flush=True)
    started = time.time()
    subprocess.run([sys.executable, str(HERE / script), *args], check=True)
    print(f"=== {name} done in {(time.time() - started) / 60:.1f} min", flush=True)


def failures(results: Path, since: float) -> tuple[list[str], list[str]]:
    """(failures, expected) among the parity files written by this run: a count that is neither an identical answer nor a documented difference.

    Arithmetic may hold up to 1 in 10,000 differences, if every one is a remainder (%) of extreme operands: netdecimal is exact there, .NET returns
    a wrong value (3.1 to 10) or throws (11); the same limit as netdecimal's tools/parity/check.py. The JSON of .NET Core 3.1 prints a double with 15 digits, which netdecimal does only
    with ``dotnet=3.1`` in ``wire.dumps`` (decision O14, not implemented yet): listed as expected, not as a failure.
    """
    bad, expected = [], []
    for path in sorted((results / "parity").glob("net*.json")):
        if path.stat().st_mtime < since:
            continue  # a file of an older run, for a runtime that was not part of this one
        runtime = path.stem
        for suite, s in json.loads(path.read_text())["suites"].items():
            for who, counts in s["results"].items():
                for kind, n in counts.items():
                    line = f"{runtime:>7} {suite}/{who}: {n:,} {kind}"
                    ops = {k.split(": ")[2] for k in s["examples"] if k.startswith(f"{who}: {kind}: ")}
                    if kind in FINE or (suite == "arithmetic" and ops == {"rem"} and n <= 1e-4 * s["cases"]):
                        continue
                    (expected if (suite == "json" and runtime == "net3.1") else bad).append(line)
    return bad, expected


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--millions", type=float, default=5.0, help="parity: cases per suite and runtime (millions)")
    ap.add_argument("--cases", type=int, default=10_000_000, help="accuracy: cases per runtime")
    ap.add_argument("--only", default="", help="comma separated runtimes such as 3.1,8,11 (default: all found)")
    ap.add_argument("--skip", default="", help=f"stages to leave out, from {', '.join(STAGES)}")
    ap.add_argument("--allow-dirty", action="store_true")
    args = ap.parse_args()
    skip = {s.strip() for s in args.skip.split(",") if s.strip()}
    if skip - set(STAGES):
        raise SystemExit(f"unknown stage: {sorted(skip - set(STAGES))}")

    started = time.time()
    src = source()
    if src["dirty"] and not args.allow_dirty:
        raise SystemExit(f"{NETDECIMAL} has uncommitted changes: commit them, or pass --allow-dirty (the provenance will say so)")
    found = [v for v, _, _ in runtimes()]
    print(f"netdecimal {src['version']} ({src['describe']}, {src['commit'][:10]}{', DIRTY' if src['dirty'] else ''}) on .NET {', '.join(found)}")

    only = ["--only", args.only] if args.only else []
    if "parity" not in skip:
        stage("parity", "per_runtime.py", ["--millions", str(args.millions), *only])
    if "accuracy" not in skip:
        stage("accuracy", "charts.py", ["--cases", str(args.cases), *only])
    if "perf" not in skip:
        stage("perf", "perf_matrix.py", only)

    RESULTS.mkdir(exist_ok=True)
    provenance = {
        "netdecimal": src,
        "machine": machine(),
        "runtimes": found,
        "stages": [s for s in STAGES if s not in skip],
        "options": {"millions": args.millions, "cases": args.cases, "only": args.only},
        "date": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%MZ"),
    }
    (RESULTS / "provenance.json").write_text(json.dumps(provenance, indent=1) + "\n")
    bad, expected = failures(RESULTS, started)
    print("\nresults/provenance.json written.")
    if expected:
        print("expected until wire.dumps(dotnet=3.1) exists (O14):\n  " + "\n  ".join(expected))
    if bad:
        print("DIFFERENCES that are not a documented one:\n  " + "\n  ".join(bad))
        return 1
    print("every parity answer is identical to .NET or a documented difference.")
    print(f"next: git -C {BENCH} diff --stat results   then a branch, a commit and a pull request.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
