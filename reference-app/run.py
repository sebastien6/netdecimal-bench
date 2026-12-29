"""Run the scenarios against the C# truth and the Python and TypeScript services, and compare the answers byte for byte.

    <library>/python/.venv/bin/python reference-app/run.py [--only csharp python node]

The library is found through NETDECIMAL_REPO (default: the sibling directory ../netdecimal), built beforehand (`make build`, and
`pnpm build` in node/). Only the services this script starts are stopped.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
LIBRARY = Path(os.environ.get("NETDECIMAL_REPO", HERE.parent.parent / "netdecimal")).resolve()
PORTS = {"csharp": 5101, "python": 5102, "node": 5103}


def command(name: str) -> tuple[list[str], dict[str, str]]:
    port = str(PORTS[name])
    env = dict(os.environ)
    if name == "csharp":
        return ["dotnet", "run", "--project", str(HERE / "csharp"), "-c", "Release", "--no-launch-profile", "--urls", f"http://127.0.0.1:{port}"], env
    if name == "python":
        return [sys.executable, str(HERE / "python" / "server.py"), port], env
    modules = HERE / "node" / "node_modules"
    modules.mkdir(exist_ok=True)
    link = modules / "netdecimal"
    if not link.exists():
        link.symlink_to(LIBRARY / "node", target_is_directory=True)
    return [shutil.which("node") or "node", str(HERE / "node" / "server.mjs"), port], env


def post(port: int, body: str) -> tuple[int, bytes]:
    request = urllib.request.Request(f"http://127.0.0.1:{port}/invoice", data=body.encode(), method="POST")
    try:
        with urllib.request.urlopen(request, timeout=10) as response:  # nosec B310 - the URL is the fixed http://127.0.0.1 one above, never a file: or user scheme
            return response.status, response.read()
    except urllib.error.HTTPError as error:
        return error.code, error.read()


def wait(port: int) -> None:
    for _ in range(120):
        try:
            post(port, '{"lines":[]}')
            return
        except OSError:
            time.sleep(0.5)
    raise SystemExit(f"nothing answers on port {port}")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--only", nargs="+", choices=sorted(PORTS), default=sorted(PORTS))
    names = parser.parse_args().only
    if "csharp" not in names:
        names = ["csharp", *names]
    cases = json.loads((HERE / "cases" / "invoice.json").read_text())
    started: list[subprocess.Popen] = []
    try:
        for name in names:
            argv, env = command(name)
            started.append(subprocess.Popen(argv, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL))  # noqa: S603
        for name in names:
            wait(PORTS[name])
        failures = 0
        for case in cases:
            answers = {name: post(PORTS[name], case["body"]) for name in names}
            truth = answers["csharp"]
            bad = [n for n in names if answers[n] != truth]
            failures += bool(bad)
            print(f"{'OK  ' if not bad else 'DIFF'} {case['name']}")
            for n in bad:
                print(f"       csharp: {truth[0]} {truth[1].decode()}\n       {n}: {answers[n][0]} {answers[n][1].decode()}")
        print(f"\n{len(cases) - failures} of {len(cases)} scenarios identical on {', '.join(names)}")
        return 1 if failures else 0
    finally:
        for process in started:
            process.terminate()
        for process in started:
            try:
                process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                process.kill()


if __name__ == "__main__":
    raise SystemExit(main())
