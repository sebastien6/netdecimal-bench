"""Runs the same inputs on every installed .NET runtime and reports where the runtimes disagree (lab tool, runs on a laptop).

    python tools/live_oracle/matrix.py [--arith 400000] [--doubles 300000] [--seed 7] [--out target/matrix]

The oracle (``Oracle.csproj``) is compiled once, against .NET Core 3.1, and run on each runtime with ``--fx-version``: the behaviour
of ``decimal`` belongs to the runtime, not to the compiled program. Runtimes are looked up in the system install and in
``$DOTNET_ORACLE_ROOT`` (default ``~/.dotnet-oracle``), where you can add one with Microsoft's script, for example::

    bash dotnet-install.sh --channel 9.0 --runtime dotnet --install-dir ~/.dotnet-oracle --no-path

Output: one file per runtime and input set in ``--out``, and a table of differences per operation between neighbouring runtimes.
"""

from __future__ import annotations

import argparse
import collections
import os
import re
import subprocess
import sys
from pathlib import Path

from paths import LIVE as HERE, WORK  # noqa: E402
ENV = {**os.environ, "DOTNET_SYSTEM_GLOBALIZATION_INVARIANT": "1", "DOTNET_NOLOGO": "1", "DOTNET_CLI_TELEMETRY_OPTOUT": "1"}


def hosts() -> list[tuple[Path, Path]]:
    """(dotnet executable, its root) for the system install and the oracle folder, when they exist."""
    found = []
    for exe in (Path("/usr/bin/dotnet"), Path(os.environ.get("DOTNET_ORACLE_ROOT", "~/.dotnet-oracle")).expanduser() / "dotnet"):
        if exe.exists():
            found.append((exe, exe.resolve().parent))
    return found


def runtimes() -> list[tuple[str, Path, Path]]:
    """(version, dotnet executable, root) of every Microsoft.NETCore.App runtime found, oldest first."""
    out = []
    for exe, root in hosts():
        text = subprocess.run([str(exe), "--list-runtimes"], capture_output=True, text=True, check=True, env=ENV).stdout
        for m in re.finditer(r"Microsoft\.NETCore\.App (\d+\.\d+\.\d+) \[(.+?)\]", text):
            out.append((m.group(1), exe, Path(m.group(2)).parent.parent))
    return sorted(out, key=lambda r: tuple(int(x) for x in r[0].split(".")))


def label(version: str) -> str:
    major, minor, _ = version.split(".")
    return f"net{major}.{minor}" if int(major) < 5 else f"net{major}"


def build(out: Path) -> Path:
    """Compile the oracle against .NET Core 3.1 (the oldest target; any newer runtime can run it)."""
    dest = out / "oracle"
    subprocess.run(["dotnet", "build", str(HERE / "Oracle.csproj"), "-c", "Release", "-p:OracleFramework=netcoreapp3.1", "-p:LangVersion=latest",
                    "-o", str(dest), "-nologo", "-v", "q"], check=True, env=ENV, stdout=subprocess.DEVNULL)
    return dest / "Oracle.dll"


def generate(script: str, n: int, seed: int, target: Path) -> None:
    with target.open("wb") as f:
        subprocess.run([sys.executable, str(HERE / script), str(n), str(seed)], check=True, stdout=f)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--arith", type=int, default=400_000)
    ap.add_argument("--doubles", type=int, default=300_000)
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--out", type=Path, default=WORK / "matrix")
    args = ap.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    found = runtimes()
    if len(found) < 2:
        print("need at least two runtimes, see the docstring to install more", file=sys.stderr)
        return 2
    print("runtimes:", ", ".join(v for v, _, _ in found))
    dll = build(args.out)
    sets = {"arith": ("gen.py", args.arith), "dbl": ("gen_double.py", args.doubles)}
    for name, (script, n) in sets.items():
        generate(script, n, args.seed, args.out / f"{name}.in")
    outputs: dict[str, dict[str, list[str]]] = {name: {} for name in sets}
    for version, exe, root in found:
        for name in sets:
            with (args.out / f"{name}.in").open("rb") as i, (args.out / f"{name}.{label(version)}.out").open("wb") as o:
                subprocess.run([str(exe), "--fx-version", version, str(dll)], stdin=i, stdout=o, check=True, env={**ENV, "DOTNET_ROOT": str(root)})
            outputs[name][label(version)] = (args.out / f"{name}.{label(version)}.out").read_text().splitlines()
    labels = [label(v) for v, _, _ in found]
    worst = 0
    for name in sets:
        lines = (args.out / f"{name}.in").read_text().splitlines()
        print(f"\n== {name}: {len(lines)} inputs")
        for a, b in zip(labels, labels[1:], strict=False):
            diff: collections.Counter[str] = collections.Counter()
            total: collections.Counter[str] = collections.Counter()
            first: dict[str, tuple[str, str, str]] = {}
            for line, x, y in zip(lines, outputs[name][a], outputs[name][b], strict=True):
                op = line.split("|", 1)[0]
                total[op] += 1
                if x != y:
                    diff[op] += 1
                    first.setdefault(op, (line, x, y))
            worst += sum(diff.values())
            detail = ", ".join(f"{op} {c}/{total[op]}" for op, c in sorted(diff.items())) or "identical"
            print(f"{a:>7} -> {b:<7} {sum(diff.values()):>7} differ: {detail}")
            for op, (line, x, y) in sorted(first.items()):
                print(f"          e.g. {line}\n               {a}: {x}\n               {b}: {y}")
    return 0 if worst == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
