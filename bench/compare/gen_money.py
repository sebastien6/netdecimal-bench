"""Inputs shaped like business data ("op|a|b|dp|mode" per line): prices, quantities, rates, 0 to 4 decimals, up to about a billion."""
import random
import sys


def amount(r: random.Random) -> str:
    """One money-like operand; trailing zeros are kept because .NET keeps them."""
    scale = r.choice([0, 1, 2, 2, 2, 2, 3, 4, 4, 6])
    whole = r.choice([r.randint(0, 100), r.randint(0, 10_000), r.randint(0, 1_000_000), r.randint(0, 1_000_000_000)])
    text = f"{whole}.{r.randrange(10**scale):0{scale}d}" if scale else str(whole)
    return ("-" if r.random() < 0.15 and whole else "") + text


def main(n: int, seed: int) -> None:
    """Write ``n`` lines to stdout."""
    r = random.Random(seed)
    out = []
    for _ in range(n):
        k, a, b = r.random(), amount(r), amount(r)
        if k < 0.25:
            out.append(f"add|{a}|{b}||")
        elif k < 0.40:
            out.append(f"sub|{a}|{b}||")
        elif k < 0.60:
            out.append(f"mul|{a}|{b}||")
        elif k < 0.80:
            out.append(f"div|{a}|{b}||")
        elif k < 0.85:
            out.append(f"rem|{a}|{b}||")
        else:
            out.append(f"round|{a}||{r.randint(0, 4)}|{r.choice(['even', 'away'])}")
    sys.stdout.write("\n".join(out) + "\n")


if __name__ == "__main__":
    main(int(sys.argv[1]), int(sys.argv[2]))
