"""Feeds the same inputs to real .NET and to other decimal libraries, and counts how often each one gives the same answer.

    python run_compare.py [--cases N] [--fx-version 8.0.34] [--out FILE]

Needs the libraries installed under target/competitors (node_modules, a Python 3.13 venv with decimalfp and pythonnet); the settings
of each library are in its adapter next to this file, so anyone can check they are the best the library offers.
Two input mixes: ``money`` (prices and rates, 0 to 4 decimals) and ``stress`` (the parity suite: extreme scales and overflow edges).
"""

import argparse
import collections
import json
import os
import subprocess
import sys
import tempfile
from decimal import Decimal
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from paths import COMPETITORS as COMP, LIVE, NETDECIMAL, NETDECIMAL_PYTHON  # noqa: E402
from matrix import ENV, build  # noqa: E402

PY313 = COMP / "py313" / "bin" / "python"

MIXES = {"money": HERE / "gen_money.py", "stress": LIVE / "gen.py"}


def contenders(dotnet: int) -> dict:
    """name -> (command, extra environment)."""
    js = lambda lib: (["node", str(HERE / "js_lib.mjs"), lib], {})  # noqa: E731
    return {
        "NetDecimal (Python)": ([str(NETDECIMAL_PYTHON), str(NETDECIMAL / "tools/parity/eval.py"), "arithmetic"], {"PARITY_DOTNET": str(dotnet)}),
        "NetDecimal (TypeScript)": (["node", str(NETDECIMAL / "tools/parity/eval.mjs"), "arithmetic"], {"PARITY_DOTNET": str(dotnet)}),
        "pythonnet": ([str(PY313), str(HERE / "py_pythonnet.py")], {"DOTNET_ROOT": "/usr/lib/dotnet"}),
        "decimal (stdlib)": ([sys.executable, str(HERE / "py_decimal.py")], {}),
        "decimalfp": ([str(PY313), str(HERE / "py_decimalfp.py")], {}),
        "decimal.js": js("decimal.js"),
        "bignumber.js": js("bignumber.js"),
        "decimal.js-light": js("decimal.js-light"),
        "big.js": js("big.js"),
    }


def classify(want: str, got: str) -> str:
    """How an answer compares with .NET's."""
    if got == want:
        return "identical"
    if want.startswith("ERR") or got.startswith("ERR"):
        return "different error"
    try:
        return "same value, other scale" if Decimal(want).compare(Decimal(got)).is_zero() else "different value"
    except Exception:
        return "different value"


def run_resilient(cmd: list, extra: dict, lines: list, tmp: Path):
    """Answers of a contender, one per input line; a crash is recorded as ERR:crash for that line and the run resumes after it."""
    got: list = []
    start = 0
    crashes = 0
    lines = [ln for ln in lines if ln]
    while start < len(lines):
        feed = tmp / "feed"
        feed.write_text("\n".join(lines[start:]) + "\n")
        with feed.open("rb") as i, (tmp / "part").open("wb") as o:
            r = subprocess.run(cmd, stdin=i, stdout=o, stderr=subprocess.PIPE, env={**os.environ, **extra})
        part = (tmp / "part").read_text().split("\n")
        part = part[:-1] if part and part[-1] == "" else part
        got += part
        if r.returncode == 0:
            break
        if len(part) >= len(lines) - start:  # failed after answering everything
            return None, crashes
        got.append("ERR:crash")
        crashes += 1
        start += len(part) + 1
    return got + [""], crashes


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--cases", type=int, default=200_000)
    p.add_argument("--fx-version", default="8.0.34")
    p.add_argument("--dotnet-major", type=int, default=8)
    p.add_argument("--only", nargs="*", help="run only these contenders")
    p.add_argument("--out", type=Path, default=COMP / "compare.json")
    args = p.parse_args()
    report: dict = {"dotnet": args.fx_version, "cases": args.cases, "mixes": {}}
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        oracle = build(tmp)
        for mix, gen in MIXES.items():
            inputs, expected, answers = tmp / "in", tmp / "want", tmp / "got"
            with inputs.open("wb") as f:
                subprocess.run([sys.executable, str(gen), str(args.cases), "1"], stdout=f, check=True)
            with inputs.open("rb") as i, expected.open("wb") as o:
                subprocess.run(["dotnet", "--fx-version", args.fx_version, str(oracle)], stdin=i, stdout=o, check=True, env=ENV)
            want = expected.read_text().split("\n")
            lines = inputs.read_text().split("\n")
            res: dict = {}
            for name, (cmd, extra) in contenders(args.dotnet_major).items():
                if args.only and name not in args.only:
                    continue
                got, crashes = run_resilient(cmd, extra, lines, tmp)
                if got is None:
                    print(name, "FAILED")
                    continue
                c = collections.Counter()
                by_op: dict = collections.defaultdict(collections.Counter)
                ex: dict = {}
                for ln, w, g in zip(lines, want, got, strict=False):
                    if not ln:
                        continue
                    k = classify(w, g)
                    op = ln.split("|")[0]
                    c[k] += 1
                    by_op[op][k] += 1
                    if k != "identical":
                        ex.setdefault(f"{k}: {op}", [ln, w, g])
                res[name] = {"crashes": crashes, "counts": dict(c), "by_op": {o: dict(v) for o, v in by_op.items()}, "examples": ex}
                print(mix, name, dict(c), flush=True)
            report["mixes"][mix] = res
    args.out.write_text(json.dumps(report, indent=1) + "\n")
    print(args.out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
