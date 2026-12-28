"""Where things are. The bench repository holds every line of .NET and the tools around it; it sits next to a checkout of netdecimal (or set NETDECIMAL_REPO), which it tests and into which it writes recorded vectors."""
import os
from pathlib import Path

BENCH = Path(__file__).resolve().parent.parent
NETDECIMAL = Path(os.environ.get("NETDECIMAL_REPO", BENCH.parent / "netdecimal")).resolve()
NETDECIMAL_PYTHON = NETDECIMAL / "python" / ".venv" / "bin" / "python"  # netdecimal keeps its venv in python/.venv
TOOLS = BENCH / "tools"  # the oracles (.NET), the generators and comparers, the parity run, charts.py (the shared plotly theme)
LIVE = TOOLS / "live_oracle"
PARITY = TOOLS / "parity"
WORK = BENCH / "work"
RESULTS = BENCH / "results"
COMPETITORS = WORK / "competitors"


def stamp() -> str:
    """Which netdecimal the charts come from, and when: printed on the charts, so a new run always changes them."""
    import datetime
    import subprocess

    def git(*a: str) -> str:
        return subprocess.run(["git", "-C", str(NETDECIMAL), *a], capture_output=True, text=True).stdout.strip()

    dirty = " + uncommitted changes" if git("status", "--porcelain") else ""
    return f"netdecimal {git('describe', '--tags', '--always')}{dirty} · {datetime.date.today().isoformat()}"
