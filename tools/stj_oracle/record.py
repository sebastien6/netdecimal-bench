"""Writes the recorded vectors that netdecimal replays without .NET, from a run of ``run.py writer``.

    python record.py RUN_DIR OUT.tsv.gz [--sets default,string] [--cap-default 20000]

Reads RUN_DIR/cases.jsonl and RUN_DIR/out_<version>.txt. One row per kept case, tab separated:
``option set``, ``tagged tree`` (compact JSON), ``answer of the reference runtime`` (``OK:<base64>`` or ``ERR:<exception type>``), then one ``<version>=<answer>`` column
for every other runtime whose answer differs (UNSUPPORTED included). Exhaustive categories are kept whole; the large random ones are cut to a cap by a regular stride
(the same cases on every run of the same input). The text is not secret, so nothing is hashed or masked.
"""

from __future__ import annotations

import argparse
import gzip
import re
from collections import Counter
from pathlib import Path

TAIL = re.compile(r',"([^"]*)"\]\n?$')
INTEGER = re.compile(r'\["i","(-?\d{19,})"\]')


def beyond_long(line: str) -> bool:
    return any(not -(2**63) <= int(m.group(1)) < 2**63 for m in INTEGER.finditer(line))


HEAD = re.compile(r'^\["([^"]*)",')
NUMERIC = ("double", "single", "long", "decimal", "bigint", "random-tree")
# Categories that are sampled, with their cap; every other category is kept whole.
CAPS = {
    "astral": 2000, "char-key": 1500, "char-in-text": 3000, "string-random": 4000, "key-random": 2000, "double-decades": 6000, "double-powers-of-two": 3000,
    "double-random-bits": 12000, "double-random-text": 12000, "double-random-ties": 8000, "single-random-bits": 8000, "single-decades": 1500, "long": 3000, "decimal-random": 10000,
    "datetime-random": 4000, "offset-random": 4000, "random-tree": 8000,
}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("run_dir")
    ap.add_argument("out")
    ap.add_argument("--sets", default="default,string")
    ap.add_argument("--reference", default="8.0.34")
    args = ap.parse_args()
    run = Path(args.run_dir)
    sets = set(args.sets.split(","))
    versions = sorted((p.stem[4:] for p in run.glob("out_*.txt")), key=lambda v: [int(x) for x in v.split(".")])
    others = [v for v in versions if v != args.reference]

    # first pass: how many cases of each capped category and set, to choose the stride
    totals: Counter[tuple[str, str]] = Counter()
    with open(run / "cases.jsonl", encoding="utf-8") as f:
        for line in f:
            s = HEAD.match(line).group(1)
            if s in sets:
                cat = TAIL.search(line).group(1)
                if s != "string" or cat.startswith(NUMERIC):
                    totals[(cat, s)] += 1

    seen: Counter[tuple[str, str]] = Counter()
    kept: Counter[str] = Counter()
    handles = {v: open(run / f"out_{v}.txt", encoding="utf-8") for v in versions}
    try:
        with open(run / "cases.jsonl", encoding="utf-8") as f, gzip.open(args.out, "wt", encoding="utf-8", compresslevel=9, newline="\n") as out:
            for line in f:
                answers = {v: h.readline().rstrip("\n") for v, h in handles.items()}
                s = HEAD.match(line).group(1)
                if s not in sets:
                    continue
                cat = TAIL.search(line).group(1)
                key = (cat, s)
                seen[key] += 1
                cap = CAPS.get(cat)
                if s == "string":  # the option only changes how numbers are written: a third of the rows is plenty
                    cap = (cap or 3000) // 3
                if cap is not None and totals[key] > cap:
                    stride = totals[key] / cap
                    if int(seen[key] / stride) == int((seen[key] - 1) / stride):
                        continue
                if s == "string" and not cat.startswith(NUMERIC):  # the option changes nothing else
                    continue
                if beyond_long(line) or cat == "bigint":  # a BigInteger (and a ulong, which the oracle builds as one) is written by STJ as an object of its properties: no number to imitate
                    continue
                ref = answers[args.reference]
                if ref.startswith("BUILD"):
                    continue
                tree = line[line.index(",") + 1 : line.rindex(",")]
                extra = [f"{v}={answers[v]}" for v in others if answers[v] != ref]
                out.write("\t".join([s, tree, ref, *extra]) + "\n")
                kept[cat] += 1
    finally:
        for h in handles.values():
            h.close()
    print(sum(kept.values()), "rows;", len(kept), "categories")
    for cat, n in sorted(kept.items()):
        print(f"  {cat:26}{n}")


if __name__ == "__main__":
    main()
