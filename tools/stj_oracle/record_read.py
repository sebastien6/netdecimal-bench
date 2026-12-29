"""Writes the recorded vectors of the reader that netdecimal replays without .NET, from a run of ``run.py reader``.

    python record_read.py RUN_DIR OUT.tsv.gz [--cap 6000] [--caps number-random=30000,damaged-document=20000]

Reads RUN_DIR/cases.jsonl and RUN_DIR/out_<version>.txt. Only the option set ``default`` is kept (``doc`` answers the same on every case of the run). One row per kept case,
tab separated: ``category``, ``base64 of the input bytes``, ``answer of the reference runtime`` (``OK:<base64 of the events>``, or ``ERR`` for any refusal: the position in an
error message belongs to .NET and is not imitated), then ``DIFF`` when another runtime gave another answer (only .NET Core 3.1 to 6 do, on ``TryGetDouble``).
Exhaustive categories are kept whole; large ones are cut to a cap by a regular stride (the same cases on every run of the same input).
"""

from __future__ import annotations

import argparse
import gzip
import json
from collections import Counter
from pathlib import Path


def events_of(answer: str) -> str:
    return answer if answer.startswith("OK:") else "ERR"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("run_dir")
    ap.add_argument("out")
    ap.add_argument("--reference", default="8.0.34")
    ap.add_argument("--cap", type=int, default=2500)
    ap.add_argument("--caps", default="number-random=14000,damaged-document=8000,valid-document=8000,number-then=3000")
    args = ap.parse_args()
    caps = {k: int(v) for k, v in (kv.split("=") for kv in args.caps.split(",") if kv)}
    run = Path(args.run_dir)
    versions = sorted(p.stem[4:] for p in run.glob("out_*.txt"))
    others = [v for v in versions if v != args.reference]

    totals: Counter[str] = Counter()
    with open(run / "cases.jsonl", encoding="utf-8") as f:
        for line in f:
            s, _, cat = json.loads(line)
            if s == "default":
                totals[cat] += 1
    stride = {cat: max(1, -(-n // caps.get(cat, args.cap))) for cat, n in totals.items()}

    seen: Counter[str] = Counter()
    kept: Counter[str] = Counter()
    handles = {v: open(run / f"out_{v}.txt", encoding="utf-8") for v in versions}
    try:
        with open(run / "cases.jsonl", encoding="utf-8") as cases, gzip.open(args.out, "wt", encoding="utf-8", newline="\n", compresslevel=9) as out:
            for line in cases:
                answers = {v: h.readline().rstrip("\n") for v, h in handles.items()}
                s, b64, cat = json.loads(line)
                if s != "default" or answers[args.reference].startswith("BUILD"):
                    continue
                i = seen[cat]
                seen[cat] += 1
                if i % stride[cat]:
                    continue
                ref = answers[args.reference]
                diff = any(answers[v] != ref for v in others)
                out.write(f"{cat}\t{b64}\t{events_of(ref)}{chr(9) + 'DIFF' if diff else ''}\n")
                kept[cat] += 1
    finally:
        for h in handles.values():
            h.close()
    for cat in sorted(kept):
        print(f"{cat:28}{totals[cat]:>10} cases {kept[cat]:>8} kept")
    print(sum(kept.values()), "rows")


if __name__ == "__main__":
    main()
