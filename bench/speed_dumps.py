"""Speed of netdecimal.wire.dumps against orjson.dumps on 10,000 rows (the rows of tests/test_wire.py::test_speed_close_to_plain_orjson).

    python speed_dumps.py            # needs: pip install netdecimal orjson

Prints the best of 15 sweeps of each and the ratio (the unit test allows 3). Run it on each machine you want to compare.
"""
import platform
import sys
import time

import orjson
from netdecimal.wire import dumps

rows = [
    {
        "Id": i,
        "Code": f"EX{i:06d}",
        "Name": f"Centre operationnel numero {i}",
        "Parent": i % 7,
        "Updated": "2026-12-01T10:00:00",
        "Active": True,
        "Note": None,
        "Weight": 12.5,
        "Label": f"C{i}",
        "Group": i // 3,
    }
    for i in range(10000)
]


def best(fn) -> float:
    """Fastest of 15 sweeps, in seconds."""
    times = []
    for _ in range(15):
        start = time.perf_counter()
        fn(rows)
        times.append(time.perf_counter() - start)
    return min(times)


ours, theirs = best(dumps), best(orjson.dumps)
print(f"{platform.system()} {platform.machine()}, Python {sys.version.split()[0]}")
print(f"ours {ours * 1000:.2f} ms   orjson {theirs * 1000:.2f} ms   ratio {ours / theirs:.2f}")
