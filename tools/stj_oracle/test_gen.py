"""The two case generators: complete exhaustive categories, deterministic, well formed lines."""

import base64
import io
import json
import subprocess
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).parent


def lines(script: str, scale: str, seed: str = "1") -> list[list]:
    out = subprocess.run([sys.executable, str(HERE / script), scale, seed], capture_output=True, text=True, check=True).stdout
    return [json.loads(line) for line in io.StringIO(out)]


def test_writer_cases_are_deterministic_and_complete() -> None:
    a, b = lines("gen_extreme.py", "0.001"), lines("gen_extreme.py", "0.001")
    assert a == b
    count = Counter((cat, name) for name, _, cat in a)
    assert count[("char-value", "default")] == 0x10000  # every UTF-16 code unit, whatever the scale
    assert count[("char-key", "relaxed")] == 0x10000
    assert count[("offset-all", "default")] == 1681  # every offset from -14:00 to +14:00
    assert {"decimal-scale", "double-decades", "depth-a", "date-only", "single-decades"} <= {cat for _, _, cat in a}
    assert all(name in {"default", "relaxed", "string", "indented", "ignorenull", "camelkeys", "ranges-all"} for name, _, _ in a)


def test_other_seed_changes_only_the_random_categories() -> None:
    a, b = lines("gen_extreme.py", "0.001", "1"), lines("gen_extreme.py", "0.001", "2")
    exhaustive = {"char-value", "offset-all", "decimal-scale", "depth-a"}
    assert [x for x in a if x[2] in exhaustive] == [x for x in b if x[2] in exhaustive]
    assert [x for x in a if x[2] == "double-random-bits"] != [x for x in b if x[2] == "double-random-bits"]


def test_reader_cases_cover_every_escape_and_byte() -> None:
    cases = lines("gen_read.py", "0.001")
    count = Counter(cat for _, _, cat in cases)
    assert count["escape-u"] == 2 * 0x10000  # default and doc
    assert count["string-byte"] == 256 * 3
    assert count["utf8-two-bytes"] == 64 * 256 * 2
    assert {name for name, _, _ in cases} == {"default", "comments", "allowcomments", "deep", "doc"}
    for _, b64, _ in cases[:2000]:
        base64.b64decode(b64, validate=True)


def test_newtonsoft_reader_cases_are_deterministic_and_cover_the_leniencies() -> None:
    a, b = lines("../newtonsoft_oracle/gen_nread.py", "0.001"), lines("../newtonsoft_oracle/gen_nread.py", "0.001")
    assert a == b
    count = Counter(cat for _, _, cat in a)
    assert count["s-escape-u"] == 2 * 0x10000  # default and jtoken, every \\u value
    assert {"comment", "quotes-and-names", "literal", "commas-and-structure", "constructors-and-dates", "string-shapes", "duplicate-names", "depth-extra"} <= set(count)
    assert all(name in {"default", "decimal", "deep", "stream", "jtoken"} for name, _, _ in a)
    assert all(base64.b64decode(data) is not None for _, data, _ in a)
