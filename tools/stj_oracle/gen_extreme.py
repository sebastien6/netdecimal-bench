"""Cases for the System.Text.Json writer oracle: every character, every string length, every decimal scale, the edges of double and float
formatting, dates at every resolution and offset, depth around the limit of 64, plus random trees.

    python gen_extreme.py [SCALE] [SEED] > cases.jsonl

One line per case: ``[option set, tagged tree, category]``. The tagged trees are those of tools/wire_oracle/gen.py (strings are lists of UTF-16 code units so
that lone surrogates survive) plus: ``["g", hex32]`` a float, ``["to", y, mo, d, h, mi, s, ticks, offset_minutes]`` a DateTimeOffset (offset 0 included),
``["do", y, mo, d]`` a DateOnly (only .NET 6 and later has the type; earlier runtimes answer ERR:Unsupported). SCALE (default 1) multiplies the random categories.
Every exhaustive category is always complete, whatever SCALE.
"""

from __future__ import annotations

import json
import math
import random
import struct
import sys
from collections.abc import Iterator
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "wire_oracle"))
import gen as base  # noqa: E402  (the random trees of the Newtonsoft oracle)

TEXT = ["default", "relaxed", "indented", "camelkeys", "ranges-all"]
NUMBER = ["default", "string", "indented"]
PLAIN = ["default", "indented", "ignorenull"]
MAXV = 2**96 - 1
Case = tuple[list[str], list, str]


def u(text: str) -> list[int]:
    """The UTF-16 code units of a Python string (astral characters become a pair)."""
    data = text.encode("utf-16-le", "surrogatepass")
    return [int.from_bytes(data[i : i + 2], "little") for i in range(0, len(data), 2)]


def s(units: list[int]) -> list:
    return ["s", units]


def key_obj(key_units: list[int], value: list) -> list:
    return ["o", [[key_units, value]]]


def f64(x: float) -> list:
    return ["f", f"{struct.unpack('<Q', struct.pack('<d', x))[0]:016x}"]


def f64_bits(bits: int) -> list:
    return ["f", f"{bits:016x}"]


def f32_bits(bits: int) -> list:
    return ["g", f"{bits:08x}"]


def ulp_neighbours(x: float) -> Iterator[float]:
    yield x
    if math.isfinite(x):
        yield math.nextafter(x, math.inf)
        yield math.nextafter(x, -math.inf)


# ─── strings and keys ──────────────────────────────────────────────────────────


def cat_char() -> Iterator[Case]:
    """Every UTF-16 code unit alone, as a value and as a key."""
    for unit in range(0x10000):
        yield TEXT, s([unit]), "char-value"
        yield TEXT, key_obj([unit], ["n"]), "char-key"


def cat_char_in_context() -> Iterator[Case]:
    """A code unit between plain text: the vectorised search for the first character to escape works on blocks, so position and neighbours matter."""
    probes = [0x22, 0x5C, 0x3C, 0x3E, 0x26, 0x27, 0x2B, 0x60, 0x7F, 0x00, 0x1F, 0xE9, 0x2028, 0x20AC, 0xFFFD, 0xD83D, 0xDE00, 0xD800, 0xDC00]
    for length in [*range(0, 70), 95, 96, 97, 127, 128, 129, 255, 256, 257, 511, 512, 513, 1023, 1024, 1025, 4095, 4096, 4097]:
        positions = range(length) if length <= 66 else sorted({0, 1, 14, 15, 16, 17, 31, 32, 33, 63, 64, 65, length // 2, length - 2, length - 1})
        for position in positions:
            if position >= length:
                continue
            for probe in probes:
                units = [0x61] * length
                units[position] = probe
                yield TEXT[:2], s(units), "char-in-text"
        yield TEXT[:2], s([0x61] * length), "plain-text"


def cat_surrogates(rng: random.Random, count: int) -> Iterator[Case]:
    edges = [0x10000, 0x10001, 0x1F600, 0x10FFFF, 0xE0001, 0x20000, 0x2FFFF]
    for cp in edges + [rng.randrange(0x10000, 0x110000) for _ in range(count)]:
        yield TEXT[:2], s(u(chr(cp))), "astral"
    pairs = [(0xD800, 0xDC00), (0xDBFF, 0xDFFF), (0xDC00, 0xD800), (0xD800, 0xD800), (0xDC00, 0xDC00), (0xD800, 0x61), (0x61, 0xDC00)]
    for hi, lo in pairs:
        for prefix in ([], [0x61], [0x61] * 15, [0x61] * 16, [0x61] * 31, [0x61] * 32):
            for suffix in ([], [0x61], [0x61] * 16):
                yield TEXT[:2], s(prefix + [hi, lo] + suffix), "surrogate-shapes"
                yield TEXT[:2], key_obj(prefix + [hi, lo] + suffix, ["n"]), "surrogate-keys"


def cat_strings_random(rng: random.Random, count: int) -> Iterator[Case]:
    pool = [*range(0x20), 0x22, 0x5C, 0x2F, 0x3C, 0x3E, 0x26, 0x27, 0x2B, 0x60, 0x7F, 0x80, 0x85, 0xA0, 0xAD, 0xE9, 0x2028, 0x2029, 0xFEFF, 0xFFFD, 0xFFFE, 0xFFFF,
            0xD800, 0xDBFF, 0xDC00, 0xDFFF, *range(0x41, 0x5B), *range(0x61, 0x7B), 0x4E2D, 0x1F600 & 0xFFFF]
    for _ in range(count):
        units: list[int] = []
        for _ in range(rng.choice([0, 1, 2, 5, 16, 17, 40, 100])):
            units.extend(u(chr(rng.randrange(0x10000, 0x110000))) if rng.random() < 0.05 else [rng.choice(pool) if rng.random() < 0.7 else rng.randrange(0x10000)])
        yield TEXT, s(units), "string-random"
        yield TEXT, key_obj(units, s(units[::-1])), "key-random"


# ─── numbers ───────────────────────────────────────────────────────────────────


def cat_decimal() -> Iterator[Case]:
    mantissas = [0, 1, 2, 5, 9, 10, 11, 99, 100, 101, 999, 1000, 12345, 10**9, 10**9 + 1, 2**31, 2**32, 10**18, 2**63, 2**64, 10**19, 10**27, 10**28 - 1, 10**28,
                 10**28 + 1, 2**95, 2**95 + 1, 79228162514264337593543950334, MAXV, 12345678901234567890123456789, 1000000000000000000000000000, 9999999999999999999999999999]
    for scale in range(29):
        for m in mantissas:
            if m > MAXV:
                continue
            digits = str(m).rjust(scale + 1, "0")
            text = digits[: len(digits) - scale] + ("." + digits[-scale:] if scale else "")
            yield NUMBER, ["d", text], "decimal-scale"
            if m:
                yield NUMBER, ["d", "-" + text], "decimal-scale"
    yield NUMBER, ["d", "-0"], "decimal-negative-zero"
    for scale in range(1, 29):
        yield NUMBER, ["d", "-0." + "0" * scale], "decimal-negative-zero"


def cat_decimal_random(rng: random.Random, count: int) -> Iterator[Case]:
    for _ in range(count):
        m = min(rng.getrandbits(rng.randint(1, 96)), MAXV)
        sc = rng.randint(0, 28)
        digits = str(m).rjust(sc + 1, "0")
        text = digits[: len(digits) - sc] + ("." + digits[-sc:] if sc else "")
        yield NUMBER, ["d", ("-" if rng.random() < 0.5 and m else "") + text], "decimal-random"


def cat_double(rng: random.Random, count: int) -> Iterator[Case]:
    seen: set[int] = set()

    def emit(x: float, cat: str) -> Iterator[Case]:
        bits = struct.unpack("<Q", struct.pack("<d", x))[0]
        if bits not in seen:
            seen.add(bits)
            yield NUMBER, f64_bits(bits), cat

    for e in range(-330, 311):  # every decade, with the neighbours in the last place
        for lead in (1, 5, 9, 12345678901234567, 9007199254740993):
            try:
                x = float(f"{lead}e{e}")
            except OverflowError:
                continue
            for y in ulp_neighbours(x):
                yield from emit(y, "double-decades")
                yield from emit(-y, "double-decades")
    for e in range(-1074, 1024):  # every power of two
        for y in ulp_neighbours(math.ldexp(1.0, e)):
            yield from emit(y, "double-powers-of-two")
    for k in range(14, 19):  # the switch between integer and exponent notation around 1e15..1e17 and the integers next to it
        for d in (-2, -1, 0, 1, 2):
            for lead in (1, 9, 5):
                yield from emit(float(lead * 10**k + d), "double-integers")
    for x in (0.0, -0.0, 1.0, -1.0, 0.1, 0.5, 5e-324, 2.2250738585072014e-308, 2.225073858507201e-308, 1.7976931348623157e308, 123456789012345678.0, 1e21, 1e22, 1e23,
              9.999999999999999e22, 4.35, 0.3, 2.0 / 3.0, 1e-5, 1e-6, 1e-7, 0.0001, 0.00001, 100.0, 1e2, 1.5e300, 4.9e-324):
        for y in ulp_neighbours(x):
            yield from emit(y, "double-known")
    for bits in (0x7FF8000000000000, 0xFFF8000000000000, 0x7FF0000000000001, 0x7FF0000000000000, 0xFFF0000000000000, 0x7FFFFFFFFFFFFFFF):
        yield NUMBER, f64_bits(bits), "double-nonfinite"
    for _ in range(count):
        yield from emit(struct.unpack("<d", struct.pack("<Q", rng.getrandbits(64)))[0], "double-random-bits")
        yield from emit(float(f"{rng.choice(['', '-'])}{rng.randint(1, 10 ** rng.randint(1, 17))}e{rng.randint(-30, 30)}"), "double-random-text")
        yield from emit(rng.randrange(10**15, 2**53) + rng.choice([0.0, 0.25, 0.5, 0.75]), "double-random-ties")


def cat_single(rng: random.Random, count: int) -> Iterator[Case]:
    seen: set[int] = set()
    for e in range(-46, 39):
        for lead in (1, 5, 9, 16777217):
            try:
                x = float(f"{lead}e{e}")
                bits = struct.unpack("<I", struct.pack("<f", x))[0]
            except (OverflowError, struct.error):
                continue
            for d in (-1, 0, 1):
                b = (bits + d) & 0xFFFFFFFF
                if b not in seen:
                    seen.add(b)
                    yield NUMBER, f32_bits(b), "single-decades"
    for bits in (0, 0x80000000, 1, 0x00800000, 0x7F7FFFFF, 0x7F800000, 0xFF800000, 0x7FC00000, 0xFFC00000, 0x4B000000, 0x4B7FFFFF, 0x4B800000, 0x4CBEBC20, 0x358637BD):
        yield NUMBER, f32_bits(bits), "single-known"
    for _ in range(count):
        yield NUMBER, f32_bits(rng.getrandbits(32)), "single-random-bits"


def cat_long(rng: random.Random, count: int) -> Iterator[Case]:
    values = {0, 1, -1, 2**63 - 1, -(2**63), 2**31, -(2**31), 2**53, 2**53 + 1, -(2**53) - 1}
    for k in range(64):
        values.update({2**k, -(2**k), 2**k - 1, 2**k + 1})
    for k in range(19):
        values.update({10**k, -(10**k), 10**k - 1, 10**k + 1})
    values.update(rng.randint(-(2**63), 2**63 - 1) for _ in range(count))
    for v in sorted(x for x in values if -(2**63) <= x < 2**63):
        yield NUMBER, ["i", str(v)], "long"


def cat_bigint() -> Iterator[Case]:
    """Beyond long, System.Numerics.BigInteger: kept as a record of what STJ does (it has no converter for it)."""
    for v in (2**63, -(2**63) - 1, 2**64, 2**96, 10**30, -(10**30)):
        yield NUMBER[:1], ["i", str(v)], "bigint"


# ─── dates ─────────────────────────────────────────────────────────────────────


def cat_dates(rng: random.Random, count: int) -> Iterator[Case]:
    years = [1, 2, 4, 100, 400, 1000, 1582, 1900, 1969, 1970, 1999, 2000, 2001, 2023, 2024, 2100, 9998, 9999]
    for y in years:
        for mo, d in ((1, 1), (2, 28), (2, 29), (3, 1), (4, 30), (6, 15), (12, 31)):
            if mo == 2 and d == 29 and not (y % 4 == 0 and (y % 100 != 0 or y % 400 == 0)):
                continue
            yield PLAIN[:2], ["day", y, mo, d], "date-day"
            yield PLAIN[:2], ["do", y, mo, d], "date-only"
            yield PLAIN[:2], ["t", y, mo, d, 0, 0, 0, 0, None], "datetime-midnight"
            yield PLAIN[:2], ["t", y, mo, d, 23, 59, 59, 9999999, None], "datetime-last-tick"
            yield PLAIN[:2], ["t", y, mo, d, 12, 30, 45, 0, 0], "datetime-utc"
    ticks = {0, 1, 9, 10, 99, 100, 999, 1000, 9999, 10000, 99999, 100000, 999999, 1000000, 9999999, 1200000, 1230000, 1234560, 1234567, 5000000, 9000000, 9999990}
    for k in range(8):
        ticks.update(set(range(10**k, 10 ** (k + 1), max(1, 10**k))) if k < 7 else set())
    for t in sorted(x for x in ticks if x < 10**7):
        yield PLAIN[:2], ["t", 2024, 5, 17, 8, 9, 10, t, None], "datetime-ticks"
        yield PLAIN[:2], ["to", 2024, 5, 17, 8, 9, 10, t, 330], "offset-ticks"
    for off in range(-840, 841):  # every offset the type allows, in minutes
        yield PLAIN[:2], ["to", 2024, 6, 1, 12, 0, 0, 0, off], "offset-all"
        yield PLAIN[:2], ["to", 2024, 6, 1, 12, 34, 56, 1234567, off], "offset-all-ticks"
    for y, mo, d, h, off in ((1, 1, 1, 14, 0), (9999, 12, 31, 9, 0), (9999, 12, 31, 9, -840), (1, 1, 2, 0, 840), (1, 1, 1, 0, 0), (9999, 12, 31, 23, 0)):
        yield PLAIN[:2], ["to", y, mo, d, h, 59 if h == 23 else 0, 59 if h == 23 else 0, 9999999 if h == 23 else 0, off], "date-extremes"
    for _ in range(count):
        y, mo, d = rng.randint(1, 9999), rng.randint(1, 12), rng.randint(1, 28)
        args = [y, mo, d, rng.randrange(24), rng.randrange(60), rng.randrange(60), rng.randrange(10**7)]
        yield PLAIN[:2], ["t", *args, rng.choice([None, 0])], "datetime-random"
        off = rng.randint(-840, 840)
        if not ((y == 1 and off > 0 and args[3] * 60 + args[4] < off) or (y == 9999 and mo == 12 and d == 31 and off < 0)):
            yield PLAIN[:2], ["to", *args, off], "offset-random"


# ─── structure ─────────────────────────────────────────────────────────────────


def nested(kind: str, depth: int, leaf: list) -> list:
    t = leaf
    for i in range(depth):
        k = kind if kind != "mixed" else ("a" if i % 2 else "o")
        t = ["a", [t]] if k == "a" else ["o", [[u("k"), t]]]
    return t


def cat_depth() -> Iterator[Case]:
    for kind in ("a", "o", "mixed"):
        for depth in [*range(0, 72), 100, 128, 256, 1000]:
            yield PLAIN[:2], nested(kind, depth, ["n"]), f"depth-{kind}"
            yield PLAIN[:1], nested(kind, depth, ["a", []]), f"depth-{kind}-empty"


def cat_shapes(rng: random.Random) -> Iterator[Case]:
    leaves = [["n"], ["b", True], ["b", False], ["i", "0"], ["f", "0" * 16], ["d", "0"], ["d", "1.50"], s([]), s(u("x")), ["a", []], ["o", []], ["day", 2024, 2, 29]]
    for leaf in leaves:
        yield PLAIN, leaf, "top-level"
        yield PLAIN, ["a", [leaf, leaf]], "array-of"
        yield PLAIN, ["o", [[u("a"), leaf], [u("b"), leaf]]], "object-of"
    for n in (0, 1, 2, 3, 15, 16, 17, 100, 1000, 5000):
        yield PLAIN, ["a", [["i", str(i)] for i in range(n)]], "array-length"
        yield PLAIN, ["o", [[u(f"key{i}"), ["i", str(i)]] for i in range(n)]], "object-size"
    for key in ("", "0", "1", "10", "2", "Id", "ID", "id", "__proto__", "a b", "Ünï", "A", "ABC", "aBC", "URL", "x_y", "-", "\u00e9", "I", "İ", "ǅ"):
        yield ["default", "camelkeys"], ["o", [[u(key), ["n"]], [u(key + "z"), ["b", True]]]], "key-shapes"
    yield PLAIN, ["o", [[u("n"), ["n"]], [u("d"), ["d", "1.0"]], [u("e"), ["a", []]], [u("p"), ["o", [[u("q"), ["n"]]]]]]], "null-handling"


def cat_random(rng: random.Random, count: int) -> Iterator[Case]:
    for _ in range(count):
        yield ["default", "relaxed", "string", "indented"], base.tree(rng, 0), "random-tree"


def main(scale: float, seed: int) -> None:
    rng = random.Random(seed)
    n = lambda base_count: max(1, int(base_count * scale))  # noqa: E731
    parts = [
        cat_char(), cat_char_in_context(), cat_surrogates(rng, n(20000)), cat_strings_random(rng, n(100000)),
        cat_decimal(), cat_decimal_random(rng, n(200000)), cat_double(rng, n(300000)), cat_single(rng, n(100000)), cat_long(rng, n(50000)), cat_bigint(),
        cat_dates(rng, n(100000)), cat_depth(), cat_shapes(rng), cat_random(rng, n(200000)),
    ]
    out = sys.stdout
    for part in parts:
        for sets, tree, category in part:
            for name in sets:
                out.write(json.dumps([name, tree, category], separators=(",", ":")) + "\n")


if __name__ == "__main__":
    main(float(sys.argv[1]) if len(sys.argv) > 1 else 1.0, int(sys.argv[2]) if len(sys.argv) > 2 else 1)
