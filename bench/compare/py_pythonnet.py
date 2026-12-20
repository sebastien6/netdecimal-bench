"""pythonnet: calls the real System.Decimal of the .NET runtime installed here."""
import sys

from pythonnet import load

load("coreclr")
import clr  # noqa: E402,F401
from System import Decimal, Math, MidpointRounding  # noqa: E402
from System.Globalization import CultureInfo, NumberStyles  # noqa: E402

inv = CultureInfo.InvariantCulture


def answer(line: str) -> str:
    op, a, b, dp, mode = line.split("|")
    try:
        x = Decimal.Parse(a or "0", NumberStyles.Float, inv)
        y = Decimal.Parse(b or "0", NumberStyles.Float, inv)
        if op == "parse":
            r = x
        elif op == "add":
            r = Decimal.Add(x, y)
        elif op == "sub":
            r = Decimal.Subtract(x, y)
        elif op == "mul":
            r = Decimal.Multiply(x, y)
        elif op == "div":
            r = Decimal.Divide(x, y)
        elif op == "rem":
            r = Decimal.Remainder(x, y)
        elif op == "round":
            r = Math.Round(x, int(dp), MidpointRounding.AwayFromZero if mode == "away" else MidpointRounding.ToEven)
        else:
            r = {"trunc": Math.Truncate, "floor": Math.Floor, "ceil": Math.Ceiling}[op](x)
        return r.ToString(inv)
    except Exception as e:  # .NET exceptions arrive as Python exceptions named after the .NET class
        return {"OverflowException": "ERR:overflow", "DivideByZeroException": "ERR:div0", "FormatException": "ERR:format",
                "ArgumentOutOfRangeException": "ERR:range"}.get(type(e).__name__, "ERR:" + type(e).__name__)


for ln in sys.stdin:
    print(answer(ln.rstrip("\n")))
