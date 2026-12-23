"""One parity chart per installed .NET runtime: netdecimal (Python and TypeScript) against that runtime's System.Decimal and Newtonsoft.Json.

    python tools/parity/per_runtime.py [--millions 5] [--jobs 4] [--only 3.1,8,11] [--results results] [--out target/parity-runtimes]

Needs a built extension (``make build``) and a built ``node/`` (``make node``). Builds the two oracles once against .NET Core 3.1, runs
``run.py`` for every runtime with ``--fx-version``, and draws ``<results>/parity/net<version>.png`` (and the ``.json`` next to it).
The ``dotnet=`` the packages imitate for the (decimal)double cast follows the runtime: the exact cast from .NET 11, the 15-digit one before.
"""

from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from paths import NETDECIMAL, PARITY, RESULTS, WORK, stamp  # noqa: E402
from matrix import ENV, build, label, runtimes  # noqa: E402


def build_wire(out: Path) -> Path:
    """Compile the Newtonsoft oracle against .NET Core 3.1 from a scratch copy (the repository's lock file stays untouched)."""
    src = out / "wire-src"
    src.mkdir(parents=True, exist_ok=True)
    shutil.copy(NETDECIMAL / "tools" / "wire_oracle" / "Program.cs", src / "Program.cs")
    project = (NETDECIMAL / "tools" / "wire_oracle" / "WireOracle.csproj").read_text()
    for old, new in (("<TargetFramework>net8.0</TargetFramework>", "<TargetFramework>netcoreapp3.1</TargetFramework>"),
                     ("<RestorePackagesWithLockFile>true</RestorePackagesWithLockFile>", "<RestorePackagesWithLockFile>false</RestorePackagesWithLockFile>")):
        if old not in project:
            raise SystemExit(f"tools/wire_oracle/WireOracle.csproj changed: {old} not found")
        project = project.replace(old, new)
    (src / "WireOracle.csproj").write_text(project)
    dest = out / "wire"
    subprocess.run(["dotnet", "build", str(src / "WireOracle.csproj"), "-c", "Release", "-p:LangVersion=latest", "-o", str(dest), "-nologo", "-v", "q"],
                   check=True, env=ENV, stdout=subprocess.DEVNULL)
    return dest / "WireOracle.dll"


def one(version: str, exe: Path, root: Path, arith: Path, wire: Path, millions: float, results: Path, out: Path) -> str:
    name = label(version)
    data, png = results / "parity" / f"{name}.json", results / "parity" / f"{name}.png"
    major = int(version.split(".")[0])
    log = out / f"parity_{name}.log"
    with log.open("w") as f:
        subprocess.run([sys.executable, str(PARITY / "run.py"), "--arithmetic-oracle", str(arith), "--json-oracle", str(wire), "--millions", str(millions),
                        "--dotnet-exe", str(exe), "--dotnet-root", str(root), "--fx-version", version, "--dotnet-major", str(major), "--out", str(data)],
                       check=True, stdout=f, stderr=subprocess.STDOUT)
        subprocess.run([sys.executable, str(PARITY / "plot.py"), "--input", str(data), "--output", str(png), "--label", version, "--stamp", stamp()],
                       check=True, stdout=f, stderr=subprocess.STDOUT)
    import json

    suites = json.loads(data.read_text())["suites"]
    cells = []
    for suite, s in suites.items():
        for contender, counts in s["results"].items():
            same = counts.get("identical", 0)
            cells.append(f"{suite}/{contender}: {same:,}/{s['cases']:,}")
    return f"{png.name}  " + "  ".join(cells)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--millions", type=float, default=5.0)
    ap.add_argument("--jobs", type=int, default=4)
    ap.add_argument("--only", default="")
    ap.add_argument("--results", type=Path, default=RESULTS)
    ap.add_argument("--out", type=Path, default=WORK / "parity-runtimes")
    args = ap.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    (args.results / "parity").mkdir(parents=True, exist_ok=True)
    want = {w.strip() for w in args.only.split(",") if w.strip()}
    found = [r for r in runtimes() if not want or r[0].rsplit(".", 1)[0] in want or r[0].split(".")[0] in want]
    print("runtimes:", ", ".join(v for v, _, _ in found), f"| {args.millions:g} million cases per suite and runtime", flush=True)
    arith, wire = build(args.out), build_wire(args.out)
    with ThreadPoolExecutor(max_workers=args.jobs) as pool:
        jobs = {v: pool.submit(one, v, exe, root, arith, wire, args.millions, args.results, args.out) for v, exe, root in found}
        for v, job in jobs.items():
            print(f"{label(v):>7}: {job.result()}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
