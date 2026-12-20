"""decimalfp: exact fixed-point decimals. Division that is not exact returns a fraction, so it is rounded to 28 decimals (half even)."""
import math
import sys

from decimalfp import ROUNDING, Decimal

ROUND_HALF_EVEN, ROUND_HALF_UP = ROUNDING.ROUND_HALF_EVEN, ROUNDING.ROUND_HALF_UP

ZERO = Decimal(0)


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
            q = x / y
            r = q if isinstance(q, Decimal) else Decimal(q, 28)
        elif op == "rem":
            if y == 0:
                raise ZeroDivisionError
            r = x - y * math.trunc(x / y)  # sign of the dividend, as .NET (the library's % follows the divisor)
        elif op == "round":
            n = int(dp)
            r = x.quantize(Decimal(1) if n == 0 else Decimal("0." + "0" * (n - 1) + "1"), ROUND_HALF_UP if mode == "away" else ROUND_HALF_EVEN) if x.precision > n else x
        else:
            r = {"trunc": math.trunc, "floor": math.floor, "ceil": math.ceil}[op](x)
        return str(r)
    except ZeroDivisionError:
        return "ERR:div0"
    except (ValueError, ArithmeticError) as e:
        return "ERR:format" if op == "parse" else "ERR:overflow"
    except Exception:
        return "ERR:format"


for ln in sys.stdin:
    print(answer(ln.rstrip("\n")), flush=True)
