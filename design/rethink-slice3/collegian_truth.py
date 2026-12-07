"""The Collegian truth set for slice 3: every date the owner settled (collegian-scans), as one record a date.

Sources (all the owner's settlements, collegian-scans on main):
- decisions.jsonl: per date, the puzzle page (verdict found + seq) or absent (last line per date wins);
- answer_keys.jsonl: the key saved for each puzzle (issue, seq, region in native pixels), matcher's or the owner's;
- answer_decisions.jsonl: the owner's /answers calls (verdict none = no key printed), last per id wins;
- answer_puzzles.jsonl: what the OLD matcher said per puzzle before the owner looked (status matched + key).
- issues.tsv: what the OLD page finder (scan.py, OCR-text ranking) said before the owner settled (verdict, seq).
"""
from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

SCANS = Path.home() / "Projects" / "collegian-scans"


def jl(p: Path) -> list[dict]:
    return [json.loads(l) for l in p.read_text(encoding="utf-8").splitlines() if l.strip()]


def truth(scans: Path = SCANS) -> dict[str, dict]:
    last = {}
    for d in jl(scans / "decisions.jsonl"):
        last[d["date"]] = d
    keys = {k["id"]: k for k in jl(scans / "answer_keys.jsonl")}
    calls = {}
    for d in jl(scans / "answer_decisions.jsonl"):
        calls[d["id"]] = d
    old_keys = {p["id"]: p for p in jl(scans / "answer_puzzles.jsonl")}
    with open(scans / "issues.tsv", encoding="utf-8") as f:
        old_pages = {r["date"]: r for r in csv.DictReader(f, delimiter="\t")}
    out = {}
    for date in sorted(last):
        d = last[date]
        r = {"date": date, "verdict": d["verdict"], "seq": d.get("seq"), "kind": d.get("kind") or "regular"}
        if d["verdict"] == "found":
            k = keys.get(date)
            c = calls.get(date)
            if k is not None:
                x, y, w, h = k["region"]
                r["key"] = {"issue": k["issue"], "seq": k["seq"], "box": [x, y, x + w, y + h],
                            "how": "owner" if (c and c["verdict"] == "key") else "matcher, owner accepted"}
            elif c is not None and c["verdict"] == "none":
                r["key"] = None  # no key printed (or not in the archive): the owner's call
            else:
                r["key"] = "unknown"
            o = old_keys.get(date)
            r["old_matcher"] = ({"issue": o["key"]["issue"], "seq": o["key"]["seq"], "quad": o["key"]["quad"]}
                                if o and o.get("status") == "matched" and o.get("key") else None)
            r["old_matcher_status"] = o.get("status") if o else None
        op = old_pages.get(date, {})
        r["old_finder"] = {"verdict": op.get("verdict"), "seq": int(op["seq"]) if op.get("seq") else None,
                           "guess": op.get("guess") or None, "score": op.get("score")}
        r["pages"] = int(op["pages"]) if op.get("pages") else None
        out[date] = r
    return out


if __name__ == "__main__":
    t = truth()
    import collections
    print(len(t), collections.Counter(r["verdict"] for r in t.values()))
    print(collections.Counter(("key" if isinstance(r.get("key"), dict) else str(r.get("key")))
                              for r in t.values() if r["verdict"] == "found"))
    # where keys ran, by month: offset in issues between the puzzle's issue and the key's
    dates = sorted(t)
    pos = {d: i for i, d in enumerate(dates)}
    by = collections.defaultdict(collections.Counter)
    for r in t.values():
        k = r.get("key")
        if isinstance(k, dict) and k["issue"] in pos:
            by[r["date"][:7]][pos[k["issue"]] - pos[r["date"]]] += 1
    for m in sorted(by):
        print(m, dict(by[m]))
    if len(sys.argv) > 1:
        print(json.dumps(t[sys.argv[1]], indent=1))
