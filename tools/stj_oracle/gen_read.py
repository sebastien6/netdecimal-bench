"""Cases for the System.Text.Json reader oracle: every shape of number, every escape, every byte of a string, every byte between tokens, depth around the limit
of 64, comments, trailing commas, and random damage to valid documents.

    python gen_read.py [SCALE] [SEED] > cases.jsonl

One line per case: ``[option set, base64 of the input bytes, category]``. Option sets: default, comments, allowcomments, deep, doc (see ReadOracle.cs).
SCALE (default 1) multiplies the random categories; every exhaustive category is always complete.
"""

from __future__ import annotations

import base64
import itertools
import json
import random
import struct
import sys
from collections.abc import Iterator

ALL = ["default", "comments", "allowcomments", "doc"]
CORE = ["default", "comments", "doc"]
Case = tuple[list[str], bytes, str]


def enc(text: str) -> bytes:
    return text.encode("utf-8", "surrogatepass")


# ─── numbers ───────────────────────────────────────────────────────────────────


def cat_number_grammar() -> Iterator[Case]:
    """Every combination of sign, integer part, fraction, exponent and the character that follows, in four contexts."""
    signs = ["", "-", "+", "--", "- "]
    ints = ["", "0", "00", "1", "01", "-0", "7", "10", "123", "0123", "9" * 20, "١"]
    fracs = [None, ".", ".0", ".5", ".00", ".5.", ".e5", "..1", ". 1"]
    exps = [None, "e", "E", "e0", "e5", "e+5", "e-5", "E+", "E-", "e5.5", "e+-5", "e05", "e999", "e-999", "e99999999999", "e 5"]
    tails = ["", " ", ",", "]", "}", "x", "e", ".", "-", "\x00", "\u00e9", "/", "0", "f"]
    for sign, i, f, e in itertools.product(signs, ints, fracs, exps):
        body = sign + i + (f or "") + (e or "")
        yield CORE, enc(body), "number-top"
        yield CORE, enc("[" + body + "]"), "number-in-array"
        yield CORE, enc('{"a":' + body + "}"), "number-in-object"
        for tail in tails:
            yield CORE[:1], enc("[" + body + tail + "]"), "number-then"


def cat_number_values(rng: random.Random, count: int) -> Iterator[Case]:
    texts = {"0", "-0", "0.0", "-0.0", "0e0", "1", "-1", "1.0", "1.10", "1.100", "0.1", "0.10", "1e1", "1E1", "1e+1", "1e-1", "1.5e3", "123e-2", "100e-2", "0.0000001", "1e-7",
             "9223372036854775807", "9223372036854775808", "-9223372036854775808", "-9223372036854775809", "18446744073709551615", "18446744073709551616",
             "2147483647", "2147483648", "-2147483648", "-2147483649", "4294967295", "4294967296",
             "79228162514264337593543950335", "79228162514264337593543950336", "-79228162514264337593543950335", "-79228162514264337593543950336",
             "7922816251426433759354395033.5", "7922816251426433759354395033.4", "0.0000000000000000000000000001", "0.00000000000000000000000000001", "0.00000000000000000000000000005",
             "0.00000000000000000000000000015", "1e28", "1e29", "1e-28", "1e-29", "5e-29", "1.5e-28", "1e-30", "9.999999999999999999999999999e28", "1e400", "-1e400", "1e-400", "1e309", "1e308",
             "1.7976931348623157e308", "1.7976931348623158e308", "1.797693134862315807e308", "1.7976931348623159e308", "1.7976931348623160e308", "4.9e-324", "4.94065645841246544e-324",
             "2.4703282292062327e-324", "2.4703282292062328e-324", "2.470328229206232720882e-324", "5e-324", "1e-323", "2.2250738585072014e-308", "2.2250738585072011e-308",
             "3.4028234663852886e38", "3.4028235677973366e38", "3.4028235677973362e38", "1.401298464324817e-45", "7.006492321624085e-46", "7.006492321624087e-46",
             "9007199254740993", "9007199254740992", "9007199254740991", "0.30000000000000004", "123456789012345678901234567890", "0." + "0" * 40 + "1", "1" + "0" * 400, "0." + "1" * 400,
             "1" + "0" * 400 + "e-400", "0." + "0" * 400 + "1e400", "1e0000000000000000000005", "1e-0000000000000000000005", "-" + "9" * 100}
    for n in range(1, 45):
        texts.add("1" * n)
        texts.add("0." + "1" * n)
        texts.add("-" + "9" * n + "." + "9" * n)
        texts.add("1" * n + "e-" + str(n))
    for scale in range(0, 40):
        texts.add("0." + "0" * scale + "1")
        texts.add("1" + "0" * scale)
        texts.add("1." + "0" * scale)
    for t in sorted(texts):
        yield ALL[:2] + ["doc"], enc(f"[{t}]"), "number-value"
    for _ in range(count):
        kind = rng.randrange(5)
        if kind == 0:
            x = struct.unpack("<d", struct.pack("<Q", rng.getrandbits(64)))[0]
            if x != x or x in (float("inf"), float("-inf")):
                continue
            t = repr(x)
        elif kind == 1:
            t = f"{rng.choice(['', '-'])}{rng.randint(0, 10 ** rng.randint(1, 40))}"
        elif kind == 2:
            digits = str(rng.randint(1, 10 ** rng.randint(1, 35)))
            cut = rng.randint(0, len(digits))
            t = f"{rng.choice(['', '-'])}{digits[:cut] or '0'}.{digits[cut:] or '0'}"
        elif kind == 3:
            t = f"{rng.randint(1, 10 ** rng.randint(1, 30))}e{rng.randint(-340, 340)}"
        else:
            t = f"{rng.randint(1, 10 ** rng.randint(1, 18))}.{rng.randint(0, 10 ** rng.randint(1, 20))}{rng.choice(['e', 'E'])}{rng.choice(['', '+', '-'])}{rng.randint(0, 40)}"
        yield ["default", "doc"], enc(f"[{t}]"), "number-random"


# ─── strings and bytes ─────────────────────────────────────────────────────────


def cat_escapes() -> Iterator[Case]:
    for b in range(256):
        yield CORE, bytes([0x22, 0x5C, b, 0x22]), "escape-letter"  # "\<byte>"
    for unit in range(0x10000):
        yield ["default", "doc"], enc(f'"\\u{unit:04X}"'), "escape-u"
        yield ["default"], enc(f'"\\u{unit:04x}"'), "escape-u-lower"
        yield ["default"], enc('{"\\u%04X":1}' % unit), "escape-u-key"
    broken = ["\\u", "\\u1", "\\u12", "\\u123", "\\u12G4", "\\u+123", "\\u 123", "\\U0041", "\\u00411", "\\uD800", "\\uDC00", "\\uD800\\uDC00", "\\uDBFF\\uDFFF", "\\uD800\\u0041",
              "\\uDC00\\uD800", "\\uD800\\uD800", "\\uD800x", "x\\uDC00", "\\uD800\\", "\\uD800\\n", "\\uD83D\\uDE00", "\\ud83d\\ude00", "\\ud83d\\uDE00", "\\uD83D\\uDE0", "\\/", "\\\"", "\\\\"]
    for body in broken:
        for pre, post in (("", ""), ("a" * 15, ""), ("a" * 16, "a"), ("", "a" * 33), ("a" * 100, "a" * 100)):
            yield CORE, enc(f'"{pre}{body}{post}"'), "escape-shapes"
            yield ["default"], enc('{"' + pre + body + post + '":0}'), "escape-shapes-key"
    for b in range(256):
        yield CORE, bytes([0x22, b, 0x22]), "string-byte"
        yield ["default"], bytes([0x7B, 0x22, b, 0x22, 0x3A, 0x30, 0x7D]), "key-byte"
        yield ["default"], bytes([0x22]) + b"a" * 17 + bytes([b]) + b"a" * 17 + bytes([0x22]), "string-byte-in-text"


def cat_utf8() -> Iterator[Case]:
    """Valid and invalid UTF-8 inside a string: every two-byte pair, the edges of the three- and four-byte forms, truncations."""
    for lead in range(0xC0, 0x100):
        for b2 in range(0x100):
            yield CORE[:1] + ["doc"], bytes([0x22, lead, b2, 0x22]), "utf8-two-bytes"
    edge = [0x00, 0x7F, 0x80, 0x8F, 0x90, 0x9F, 0xA0, 0xBF, 0xC0, 0xFF]
    for lead in range(0xE0, 0xF8):
        for b2, b3, b4 in itertools.product(edge, edge, edge):
            yield ["default"], bytes([0x22, lead, b2, b3, b4, 0x22]), "utf8-four-bytes"
            yield ["default"], bytes([0x22, lead, b2, b3, 0x22]), "utf8-three-bytes"
    for cp in [0x80, 0x7FF, 0x800, 0xD7FF, 0xE000, 0xFFFD, 0xFFFF, 0x10000, 0x10FFFF, 0x110000, 0x1FFFFF]:
        data = bytearray()
        if cp < 0x800:
            data += bytes([0xC0 | cp >> 6, 0x80 | cp & 0x3F])
        elif cp < 0x10000:
            data += bytes([0xE0 | cp >> 12, 0x80 | cp >> 6 & 0x3F, 0x80 | cp & 0x3F])
        else:
            data += bytes([0xF0 | cp >> 18, 0x80 | cp >> 12 & 0x3F, 0x80 | cp >> 6 & 0x3F, 0x80 | cp & 0x3F])
        for cut in range(len(data) + 1):
            yield ["default", "doc"], b'"' + bytes(data[:cut]) + b'"', "utf8-cut"
            yield ["default"], b'"' + bytes(data[:cut]), "utf8-cut-open"
    for cp in (0xD800, 0xDBFF, 0xDC00, 0xDFFF):  # a surrogate written as three bytes (CESU-8 style)
        yield ["default", "doc"], b'"' + bytes([0xE0 | cp >> 12, 0x80 | cp >> 6 & 0x3F, 0x80 | cp & 0x3F]) + b'"', "utf8-surrogate"
    for bom in (b"\xef\xbb\xbf", b"\xff\xfe", b"\xfe\xff", b"\xef\xbb", b"\xff\xfe\x00\x00"):
        yield CORE, bom + b"[1]", "bom"
        yield CORE, bom, "bom"
    yield CORE, "[1]".encode("utf-16-le"), "utf16-input"
    yield CORE, "\ufeff[1]".encode("utf-16"), "utf16-input"


# ─── structure ─────────────────────────────────────────────────────────────────


def cat_between_tokens() -> Iterator[Case]:
    for b in range(256):
        for template in (b"%s[1]", b"[%s1]", b"[1%s]", b"[1,%s2]", b'{%s"a":1}', b'{"a"%s:1}', b'{"a":%s1}', b'{"a":1%s}', b"[1]%s", b"%s"):
            yield CORE, template.replace(b"%s", bytes([b])), "byte-between-tokens"
    for ws in (b" ", b"\t", b"\n", b"\r", b"\r\n", b" \t\r\n" * 5, b" " * 100):
        yield CORE, ws.join([b"[", b"1", b",", b"2", b"]"]), "whitespace"
        yield CORE, ws.join([b"{", b'"a"', b":", b"[", b"]", b"}"]), "whitespace"


def cat_literals() -> Iterator[Case]:
    words = ["true", "false", "null", "True", "FALSE", "Null", "tru", "fals", "nul", "truee", "falsee", "nulll", "t", "f", "n", "NaN", "Infinity", "-Infinity", "undefined", "nan", "inf",
             "true1", "null1", "true_", "tr ue", "truefalse", "nulltrue", "\ufeff", "'a'", "'", "`a`", "0x10", "0b1", "1_000", "١٢٣", ".5", "5.", "+1", "+", "-", "e5", "--1", "-+1", "/", "*", "\\", ""]
    for w in words:
        yield CORE, enc(w), "literal-top"
        yield CORE, enc(f"[{w}]"), "literal-in-array"
        yield CORE[:1], enc(f'{{"a":{w}}}'), "literal-in-object"
        yield CORE[:1], enc(f"[{w},{w}]"), "literal-twice"
        yield CORE[:1], enc(f"{w} {w}"), "literal-twice-top"


def cat_punctuation() -> Iterator[Case]:
    docs = ["", " ", "[", "]", "{", "}", "[]", "{}", "[ ]", "{ }", "[,]", "{,}", "[1,]", "[,1]", "[1,,2]", "[1 2]", "[1;2]", '{"a":1,}', '{,"a":1}', '{"a":1,,"b":2}', '{"a"}', '{"a":}', '{"a" 1}',
            '{"a":1 "b":2}', '{1:2}', "{null:1}", "{true:1}", "{[]:1}", '{"a":1}}', "[1]]", "[[1]", "[1]x", "[1] [2]", "1 2", "[] []", "{}{}", "[1,2", '{"a":1', '{"a"', '{"a":', '"abc', '"abc\\',
            '{"a":1}\n', '{"a":1}\n\n', " \n[ 1 , 2 ] \r\n", '{"":1}', '{"a":1,"a":2}', '{"a":1,"A":2}', '{"a":{"a":{"a":{}}}}', "[[[[]]]]", "[{},[],{}]", '[""]', '["a","b"]', "\x00", "[\x00]", "\x1a",
            '{"a":1}{"b":2}', "[1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,17,18,19,20]", "[" + ",".join(["1"] * 1000) + "]", '{"' + "k" * 5000 + '":1}', '"' + "x" * 100000 + '"']
    for d in docs:
        for s in ALL:
            yield [s], enc(d), "punctuation"


def cat_comments() -> Iterator[Case]:
    comments = ["/**/", "/* */", "/* a */", "/* * / */", "/* /* */", "/*/", "/*", "/* a", "//", "// a", "// a\n", "// a\r\n", "// a\r", "// /* */\n", "/ /", "/", "/a", "/* \n */", "/* \u2028 */", "// \u2028\n",
                "/*\u0000*/", "// \x00\n", "/* é */", "/* \xff */", "#", "# a\n", "/* a */ /* b */", "// a\n// b\n"]
    positions = ["%s[1]", "[%s1]", "[1%s]", "[1%s,2]", "[1,%s2]", "[1,2%s]", '{%s"a":1}', '{"a"%s:1}', '{"a":%s1}', '{"a":1%s}', '{"a":1%s,"b":2}', "[1]%s", "%s", "[1,%s]", '{"a":1,%s}']
    for c in comments:
        for pos in positions:
            for s in ALL:
                yield [s], enc(pos.replace("%s", c)), "comment"
    for doc in ("[1,]", "[1,2,]", '{"a":1,}', "[1,,]", "[,]", '{"a":1,,}', "[1,\n]", "[1, /* c */ ]", '{"a":1, // c\n}', "[[1,],]", '[{"a":1,},]', "[1,]]", "{,}"):
        for s in ALL:
            yield [s], enc(doc), "trailing-comma"


def nest(kind: str, depth: int) -> bytes:
    out = bytearray()
    for i in range(depth):
        k = kind if kind != "mixed" else ("a" if i % 2 else "o")
        out += b"[" if k == "a" else b'{"k":'
    out += b"0"
    for i in reversed(range(depth)):
        k = kind if kind != "mixed" else ("a" if i % 2 else "o")
        out += b"]" if k == "a" else b"}"
    return bytes(out)


def cat_depth() -> Iterator[Case]:
    for kind in ("a", "o", "mixed"):
        for depth in [*range(0, 72), 100, 128, 129, 255, 256, 257, 1000, 2000]:
            for s in ("default", "comments", "deep", "doc"):
                yield [s], nest(kind, depth), f"depth-{kind}"
            yield ["default"], nest(kind, depth)[:-1], f"depth-{kind}-cut"
    for depth in (63, 64, 65):
        for s in ALL:
            yield [s], b"[" * depth, "depth-unclosed"
            yield [s], b"[" * depth + b"]" * depth, "depth-empty"


# ─── documents and damage ──────────────────────────────────────────────────────


def random_value(rng: random.Random, depth: int):
    pick = rng.random()
    if depth < 4 and pick < 0.25:
        return [random_value(rng, depth + 1) for _ in range(rng.randrange(5))]
    if depth < 4 and pick < 0.5:
        return {"".join(rng.choice("abcXYZ_é\u20ac\"\\/ \n\ud83d") for _ in range(rng.randrange(6))): random_value(rng, depth + 1) for _ in range(rng.randrange(5))}
    kind = rng.randrange(7)
    if kind == 0:
        return None
    if kind == 1:
        return rng.random() < 0.5
    if kind == 2:
        return rng.randint(-(2**70), 2**70)
    if kind == 3:
        return struct.unpack("<d", struct.pack("<Q", rng.getrandbits(64)))[0]
    if kind == 4:
        return rng.randint(0, 10**12) / 10 ** rng.randint(0, 12)
    return "".join(rng.choice("abc é\u20ac\u2028\"\\\t\x00\x1f/<>&😀\ud7ff\ue000") for _ in range(rng.randrange(20)))


def dump(rng: random.Random, value) -> bytes:
    text = json.dumps(value, ensure_ascii=rng.random() < 0.5, indent=rng.choice([None, None, 1, 2, "\t"]), separators=rng.choice([None, (",", ":")]), allow_nan=False)
    return text.encode("utf-8", "surrogatepass")


def valid_documents(rng: random.Random, count: int) -> Iterator[bytes]:
    for _ in range(count):
        try:
            yield dump(rng, random_value(rng, 0))
        except ValueError:
            continue


def cat_valid(rng: random.Random, count: int) -> Iterator[Case]:
    for doc in valid_documents(rng, count):
        yield ["default", "doc"], doc, "valid-document"


INTERESTING = [b'"', b"\\", b"{", b"}", b"[", b"]", b",", b":", b"0", b"1", b"9", b"e", b"E", b"+", b"-", b".", b" ", b"\n", b"/", b"*", b"\x00", b"\xff", b"\xc3", b"\xed\xa0\x80", b"tru", b"null", b"\\u", b"\\ud800"]


def damage(rng: random.Random, doc: bytes) -> bytes:
    data = bytearray(doc)
    for _ in range(rng.choice([1, 1, 1, 2, 3])):
        if not data:
            data += rng.choice(INTERESTING)
            continue
        op = rng.randrange(6)
        i = rng.randrange(len(data))
        if op == 0:
            data[i] ^= 1 << rng.randrange(8)
        elif op == 1:
            data[i : i + 1] = rng.choice(INTERESTING)
        elif op == 2:
            data[i:i] = rng.choice(INTERESTING)
        elif op == 3:
            del data[i : i + rng.randint(1, 4)]
        elif op == 4:
            del data[i:]
        else:
            data[i:i] = data[max(0, i - 8) : i]
    return bytes(data)


def cat_damaged(rng: random.Random, count: int) -> Iterator[Case]:
    for doc in valid_documents(rng, count):
        yield ["default", "comments", "doc"], damage(rng, doc), "damaged-document"


def main(scale: float, seed: int) -> None:
    rng = random.Random(seed)
    n = lambda c: max(1, int(c * scale))  # noqa: E731
    parts = [cat_number_grammar(), cat_number_values(rng, n(200000)), cat_escapes(), cat_utf8(), cat_between_tokens(), cat_literals(), cat_punctuation(), cat_comments(), cat_depth(),
             cat_valid(rng, n(150000)), cat_damaged(rng, n(500000))]
    out = sys.stdout
    for part in parts:
        for sets, data, category in part:
            b64 = base64.b64encode(data).decode("ascii")
            for name in sets:
                out.write(f'["{name}","{b64}","{category}"]\n')


if __name__ == "__main__":
    main(float(sys.argv[1]) if len(sys.argv) > 1 else 1.0, int(sys.argv[2]) if len(sys.argv) > 2 else 1)
