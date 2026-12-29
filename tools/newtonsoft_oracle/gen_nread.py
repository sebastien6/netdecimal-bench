"""Cases for the Newtonsoft.Json reader oracle: the cases of the System.Text.Json reader oracle (every number shape, escape, byte, depth ...), which show where
the lenient reader agrees with the strict one, and the leniencies that only Newtonsoft has (comments, single quotes, unquoted names, NaN, undefined, constructors,
missing values, trailing commas, raw control characters in strings, unusual whitespace, trailing content ...).

    python gen_nread.py [SCALE] [SEED] > cases.jsonl

One line per case: ``[option set, base64 of the input bytes, category]``. Option sets: default, decimal, deep, stream, jtoken (see ReadOracle.cs).
"""

from __future__ import annotations

import base64
import itertools
import random
import sys
from collections.abc import Iterator
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "stj_oracle"))
import gen_read  # noqa: E402

ALL = ["default", "decimal", "jtoken"]
Case = tuple[list[str], bytes, str]


def enc(text: str) -> bytes:
    return text.encode("utf-8", "surrogatepass")


def from_stj(sets: list[str], data: bytes, category: str) -> Case:
    """The sets of the STJ oracle (default, comments, allowcomments, deep, doc) become the sets of this one."""
    mapped = ["default", "decimal", "jtoken"] if category.startswith(("number", "valid", "damaged")) else ["default", "jtoken"]
    if category.startswith(("depth", "bom", "utf8", "utf16")):
        mapped += ["deep", "stream"]
    return mapped, data, category


def cat_comments() -> Iterator[Case]:
    comments = ["/* c */", "/**/", "/* a * b */", "/* /* */", "// c\n", "// c\r\n", "// c", "/", "/*", "/* c", "*/", "/ /", "//\n", "/*/", "/**", "/***/", "#c\n", "<!-- c -->"]
    spots = ["{}{}", "{}[1]", "[{}1]", "[1{}]", "[1,{}2]", "[1{},2]", '{{"a"{}:1}}', '{{"a":{}1}}', '{{"a":1{}}}', '{{"a":1,{}"b":2}}', "[{}]", "{{{}}}", "{}1", "1{}", "[1]{}", "[1]{}2"]
    for c, s in itertools.product(comments, spots):
        yield ALL[:1] + ["jtoken"], enc(s.format(c, c) if s.count("{}") == 2 else s.format(c)), "comment"


def cat_quotes_and_names() -> Iterator[Case]:
    docs = ["'a'", "['a']", "{'a':1}", "{'a':'b'}", "'a\"b'", '"a\'b"', "'a\\'b'", "'a'b'", "'", "''", "['a',\"b\"]", "{a:1}", "{a_b:1}", "{$a:1}", "{1:1}", "{a b:1}", "{a:b}", "{ a : 1 }", "{a}", "{:1}",
            "{\"a\":1,b:2}", "{'a':1,\"b\":2}", "{é:1}", "{\\u0061:1}", "{a\\u0062:1}", "{a-b:1}", "{true:1}", "{null:1}", "{1a:1}", "{a:1,}", "{,}", "{,a:1}", "{a:1,,b:2}", "{\"a\"}", "{\"a\":}", "{\"a\" 1}"]
    for d in docs:
        yield ALL[:1] + ["jtoken"], enc(d), "quotes-and-names"


def cat_literals() -> Iterator[Case]:
    words = ["NaN", "Infinity", "-Infinity", "+Infinity", "nan", "NAN", "infinity", "undefined", "Undefined", "null", "NULL", "Null", "true", "True", "TRUE", "false", "False", "nul", "nulll", "truee", "tru", "fals",
             "-NaN", "- Infinity", "-infinity", "Infinit", "Infinityy", "-", "+", "+1", "+0", "-+1", "0x10", "0X10", "0b1", "0o7", "1_000", "١", "1e", "1e+", "1.", ".5", "-.5", "1.e1", "00", "01", "-01", "1.5.2", "1e5e5", "1ee5",
             "0.0e", "0e0", "1d", "1f", "1m", "1L", "1u", "NaNN", "NaN1", "Infinity1", "undefinedd", "\u00a0", "\ufeff", "\u0000", "\u001a"]
    for w in words:
        for ctx in ("{}", "[{}]", '{{"a":{}}}', "[{},1]", "[1,{}]"):
            yield ALL, enc(ctx.format(w)), "literal"


def cat_missing_values_and_commas() -> Iterator[Case]:
    docs = ["[,]", "[,,]", "[1,]", "[1,,]", "[,1]", "[1,,2]", "[1,,,2]", "[[],]", "[{},]", "[1,2,]", "[,,1]", "[ , ]", "[1 2]", "[1;2]", "[1:2]", "{,}", "{\"a\":1,}", "{\"a\":1,,}", "{\"a\":,}", "{\"a\":,\"b\":1}",
            "{\"a\"::1}", "{\"a\":1 \"b\":2}", "{\"a\":1;\"b\":2}", "[null,]", "[undefined,]", "[,undefined]", "[1,\n]", "[1,/**/]", "[,/**/1]", "]", "}", "[}", "{]", "[1}", "{\"a\":1]", "[[1]", "[1]]", "{\"a\":{}", "{}}", "[", "{", "{\"a\"", "{\"a\":", "{\"a\":1", "{\"a\":1,"]
    for d in docs:
        yield ALL[:1] + ["jtoken"], enc(d), "commas-and-structure"


def cat_constructors_and_dates() -> Iterator[Case]:
    docs = ["new Date(1)", "new Date()", "new Date(1,2)", "new Foo(1,'a')", "[new Date(0)]", "{\"a\":new Date(0)}", "new Date(", "new", "new Date", "new Date(1", "new Date 1", "new  Date( 1 )", "newDate(1)", "new Date(1)x", "new Date(new Date(1))",
            "new Date(\"x\")", "new Date(null)", "new Date(,)", "new Date(1,)", "new Date(1,,2)", "new 1(1)", "new _a(1)", "new a-b(1)", "\"/Date(0)/\"", "\"\\/Date(0)\\/\"", "\"\\/Date(0+0100)\\/\"", "\"2020-01-01T00:00:00Z\"", "\"2020-01-01\"", "\"/Date(\"", "\"abc\""]
    for d in docs:
        yield ALL[:1] + ["jtoken"], enc(d), "constructors-and-dates"


def cat_strings() -> Iterator[Case]:
    docs = []
    for b in range(0x100):
        docs.append(b'"a' + bytes([b]) + b'b"')
        docs.append(b"'a" + bytes([b]) + b"b'")
    for e in ["\\x41", "\\a", "\\v", "\\0", "\\'", "\\/", "\\u12", "\\u123", "\\u12345", "\\uD800", "\\uDC00", "\\uD800\\uD800", "\\uD800\\u0041", "\\uDC00\\uD800", "\\uD83D\\uDE00", "\\U0041", "\\", "\\\n", "\\\r\n", "\\ ", "\\u 123", "\\u+123", "\\uGGGG", "\\u00zz"]:
        docs.append(('"' + e + '"').encode())
        docs.append(("'" + e + "'").encode())
        docs.append(('{"' + e + '":1}').encode())
    docs += [b'"a\nb"', b'"a\r\nb"', b'"a\tb"', b'"a\x00b"', b'"\xc3\x28"', b'"\xff"', b'"\xed\xa0\x80"', b'"\xf4\x90\x80\x80"', b'"\xe2\x82"', b'"abc', b"'abc", b'"abc\\', b'"\\u00', b'']
    for d in docs:
        yield ALL[:1] + ["jtoken"], d, "string-shapes"


def cat_whitespace_and_content() -> Iterator[Case]:
    ws = [" ", "\t", "\n", "\r", "\r\n", "\u000b", "\u000c", "\u0085", "\u00a0", "\u1680", "\u2000", "\u2028", "\u2029", "\u202f", "\u205f", "\u3000", "\ufeff", "\u200b", "\u0000", "\u001a", "\u007f"]
    for w in ws:
        for ctx in ("{}[1]", "[{}1]", "[1{}]", "[1{},2]", '{{"a"{}:1}}', '{{"a":{}1}}', '{{"a":1{}}}', "{}1", "1{}", "{}", "{}null", "null{}", '"a"{}', "{}\"a\""):
            yield ALL[:1] + ["jtoken"], enc(ctx.format(w)), "whitespace"
    tails = ["1 2", "1,2", "[1][2]", "[1] [2]", "{} {}", "{}{}", "[1]x", "[1]/**/", "[1]//", "[1]/", "[1]\n\n", "[1]\x00", "[1] ,", "null null", "true false", "\"a\" \"b\"", "1 //c\n2", "[1]\ufeff", "1\u00a0", "[] 1", "[]\n/*c*/\n[]"]
    for t in tails:
        yield ALL[:1] + ["jtoken"], enc(t), "trailing-content"
    for d in ["", " ", "\n", "/**/", "//c", "\ufeff", "\ufeff ", "null", "  null  "]:
        yield ALL[:1] + ["jtoken", "stream"], enc(d), "empty-and-minimal"


def cat_duplicates() -> Iterator[Case]:
    docs = ['{"a":1,"a":2}', '{"a":1,"b":2,"a":3}', '{"a":1,"a":{"b":1},"a":[]}', '{"a":{"b":1},"a":{"c":2}}', '{"a":1,"A":2}', '{"a":1,"\\u0061":2}', '{"":1,"":2}', '[{"a":1,"a":2},{"a":3}]',
            '{"a":[1],"a":[2]}', '{"a":null,"a":1}', '{"a":1,"a":null}', '{"__proto__":1}', '{"$type":"x"}', '{"$id":"1","$ref":"1"}', '{"$ref":"x"}', '{"$values":[1]}', '{"a":1,"b":2,"a":3,"b":4}']
    for d in docs:
        yield ["default", "jtoken"], enc(d), "duplicate-names"


def cat_depth_extra() -> Iterator[Case]:
    for n in list(range(55, 75)) + [100, 127, 128, 129, 250, 255, 256, 257, 500, 1000, 2000]:
        for kind in ("[", '{"a":'):
            close = "]" if kind == "[" else "}"
            body = kind * n + "1" + close * n
            yield ["default", "deep", "jtoken"], enc(body), "depth-extra"
            yield ["default", "deep", "jtoken"], enc(kind * n + close * n if kind == "[" else '{"a":' * (n - 1) + "{}" + "}" * (n - 1)), "depth-extra-empty"
            yield ["default", "deep"], enc(kind * n), "depth-extra-unclosed"


def cat_numbers_extra(rng: random.Random, count: int) -> Iterator[Case]:
    """Numbers whose handling differs between double, decimal and BigInteger in Newtonsoft: integers around long and ulong, a decimal with 28 and 29 digits, exponents, -0."""
    fixed = ["-0", "-0.0", "0.0", "-0e0", "9223372036854775807", "9223372036854775808", "-9223372036854775808", "-9223372036854775809", "18446744073709551615", "18446744073709551616", "1" + "0" * 400, "-1" + "0" * 400,
             "79228162514264337593543950335", "79228162514264337593543950336", "0.0000000000000000000000000001", "0.00000000000000000000000000001", "1e28", "1e29", "1e-28", "1e-29", "1e308", "1e309", "-1e309", "1e-400",
             "1.7976931348623157e308", "1.7976931348623159e308", "5e-324", "2e-324", "4.9406564584124654e-324", "123456789012345678901234567890.123456789012345678901234567890", "0.1", "0.10", "1.0", "100", "1e2", "1E2", "1e+2", "1.5e-3"]
    for t in fixed:
        yield ALL, enc("[" + t + "]"), "numbers-extra"
        yield ALL[:1], enc(t), "numbers-extra-top"
    for _ in range(count):
        digits = "".join(rng.choice("0123456789") for _ in range(rng.randint(1, 40)))
        frac = "".join(rng.choice("0123456789") for _ in range(rng.randint(0, 40)))
        exp = rng.choice(["", "", f"e{rng.randint(-40, 40)}", f"E{rng.randint(-340, 320)}"])
        yield ALL, enc("[" + rng.choice(["", "-"]) + (digits.lstrip("0") or "0") + ("." + frac if frac else "") + exp + "]"), "numbers-random"


def main(scale: float, seed: int) -> None:
    rng = random.Random(seed)
    n = lambda c: max(1, int(c * scale))  # noqa: E731
    stj = [gen_read.cat_number_grammar(), gen_read.cat_number_values(rng, n(100000)), gen_read.cat_escapes(), gen_read.cat_utf8(), gen_read.cat_between_tokens(), gen_read.cat_literals(),
           gen_read.cat_punctuation(), gen_read.cat_comments(), gen_read.cat_depth(), gen_read.cat_valid(rng, n(100000)), gen_read.cat_damaged(rng, n(500000))]
    own = [cat_comments(), cat_quotes_and_names(), cat_literals(), cat_missing_values_and_commas(), cat_constructors_and_dates(), cat_strings(), cat_whitespace_and_content(), cat_duplicates(),
           cat_depth_extra(), cat_numbers_extra(rng, n(100000))]
    out = sys.stdout
    for part in stj:
        for sets, data, category in part:
            sets, data, category = from_stj(sets, data, category)
            b64 = base64.b64encode(data).decode("ascii")
            for name in sets:
                out.write(f'["{name}","{b64}","s-{category}"]\n')
    for part in own:
        for sets, data, category in part:
            b64 = base64.b64encode(data).decode("ascii")
            for name in sets:
                out.write(f'["{name}","{b64}","{category}"]\n')


if __name__ == "__main__":
    main(float(sys.argv[1]) if len(sys.argv) > 1 else 1.0, int(sys.argv[2]) if len(sys.argv) > 2 else 1)
