"""ns per operation of Python decimal libraries on the same operands: ``python bench.py <lib> < operands`` prints JSON.

Operands are pre-parsed, so this times the arithmetic, not the text parsing. Best of 7 sweeps. Libraries: netdecimal, decimal, decimalfp, pythonnet.
"""
import json
import sys
import time

lib = sys.argv[1]
pairs = [ln.split("|")[1:3] for ln in sys.stdin.read().split("\n") if ln]
if lib == "netdecimal":
    from netdecimal import NetDecimal as D
    conv = D
elif lib == "decimal":
    from decimal import Decimal as D
    conv = D
elif lib == "decimalfp":
    from decimalfp import Decimal as D
    conv = D
else:
    from pythonnet import load
    load("coreclr")
    import clr  # noqa: F401
    from System import Decimal as D
    from System.Globalization import CultureInfo, NumberStyles
    inv = CultureInfo.InvariantCulture
    conv = lambda s: D.Parse(s, NumberStyles.Float, inv)  # noqa: E731
xs = [(conv(a), conv(b)) for a, b in pairs if b and float(b) != 0]
ops = {"add": (lambda x, y: x + y), "mul": (lambda x, y: x * y), "div": (lambda x, y: x / y)}
if lib == "pythonnet":
    ops = {"add": D.Add, "mul": D.Multiply, "div": D.Divide}
out = {}
for name, f in ops.items():
    best = 1e18
    for _ in range(7):
        t = time.perf_counter_ns()
        for x, y in xs:
            try:
                f(x, y)
            except Exception:  # noqa: S110  (overflow in a few stress-free cases is irrelevant to timing)
                pass
        best = min(best, (time.perf_counter_ns() - t) / len(xs))
    out[name] = best
print(json.dumps(out))
