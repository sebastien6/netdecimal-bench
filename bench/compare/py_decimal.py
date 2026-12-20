"""Python's decimal module, configured as close to .NET as it goes: 28 digits, half to even, remainder with the sign of the dividend."""
import sys
from decimal import (ROUND_CEILING, ROUND_DOWN, ROUND_FLOOR, ROUND_HALF_EVEN, ROUND_HALF_UP, Decimal, DivisionByZero,
                     InvalidOperation, getcontext)

c = getcontext()
c.prec, c.rounding, c.Emax, c.Emin = 28, ROUND_HALF_EVEN, 999_999, -999_999


def answer(line: str) -> str:
    op, a, b, dp, mode = line.split("|")
    try:
        x, y = Decimal(a or "0"), Decimal(b or "0")
        if op == "parse":
            r = x
        elif op == "add":
            r = x + y
        elif op == "sub":
            r = x - y
        elif op == "mul":
            r = x * y
        elif op == "div":
            r = x / y
        elif op == "rem":
            r = x % y
        elif op == "round":
            n = int(dp)
            r = x if -x.as_tuple().exponent <= n else x.quantize(Decimal(1).scaleb(-n), rounding=ROUND_HALF_UP if mode == "away" else ROUND_HALF_EVEN)
        else:
            r = x.to_integral_value(rounding={"trunc": ROUND_DOWN, "floor": ROUND_FLOOR, "ceil": ROUND_CEILING}[op])
        return format(r, "f")
    except DivisionByZero:
        return "ERR:div0"
    except InvalidOperation:
        if op == "parse" or not (a.replace(".", "").lstrip("-").isdigit()):
            return "ERR:format"
        return "ERR:div0" if op in ("div", "rem") and y == 0 else "ERR:overflow"


for ln in sys.stdin:
    print(answer(ln.rstrip("\n")))
