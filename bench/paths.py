"""Where things are. The bench repository sits next to a checkout of netdecimal (or set NETDECIMAL_REPO) and reads its oracle sources from there."""
import os
from pathlib import Path

BENCH = Path(__file__).resolve().parent.parent
NETDECIMAL = Path(os.environ.get("NETDECIMAL_REPO", BENCH.parent / "netdecimal")).resolve()
NETDECIMAL_PYTHON = NETDECIMAL / "python" / ".venv" / "bin" / "python"  # netdecimal keeps its venv in python/.venv
LIVE = NETDECIMAL / "tools" / "live_oracle"
PARITY = NETDECIMAL / "tools" / "parity"
WORK = BENCH / "work"
RESULTS = BENCH / "results"
COMPETITORS = WORK / "competitors"
