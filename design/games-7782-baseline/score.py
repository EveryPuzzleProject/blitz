#!/usr/bin/env python3
"""Compare a candidate .xd with a key .xd.

    python score.py candidate.xd key.xd [--all-headers] [--json]

Reports:
  - grid: size, cells that differ (count and r,c positions, 1-based)
  - clues, matched by (clue set, direction, number): missing from the candidate,
    extra in the candidate, and for clues in both, a class:
        exact     identical text
        minor     differs only in whitespace, punctuation, case or quote style
        words     differs in words (both strings printed)
    plus the count of clues whose "~ ANSWER" differs, where both give one
  - headers that differ (by default only content headers; --all-headers also
    compares the pipeline's provenance headers such as Source, Assembly)

The xd is parsed simply: "Key: value" header lines up to the first blank line;
the grid is the next block of non-blank lines; after it, lines like
"A1. text ~ ANSWER" are clues ("A1 ^Easier: text" is clue A1 of the set
"Easier"), and any other line (notes, flags) is ignored.
"""
import json
import re
import sys
import unicodedata

# "A1. text ~ ANSWER" or "A1 ^Easier: text" (a second clue set for the same slot)
CLUE = re.compile(r"^([AD])(\d+)(?:\.|\s*\^\s*([^:\s]+):)\s+(.*)$")
GRIDLINE = re.compile(r"^\S+$")

# Headers that record how the pipeline made the file, not what was printed.
PROVENANCE = {
    "solution", "solution-source", "source", "clue-source", "assembly",
    "text-review", "ships-with", "edition", "transcription", "xdid", "receipt",
    "copyright-note", "review", "proof",
}

QUOTES = str.maketrans({
    "‘": "'", "’": "'", "‚": "'", "‛": "'", "`": "'", "´": "'",
    "“": '"', "”": '"', "„": '"', "‟": '"', "«": '"', "»": '"',
    "–": "-", "—": "-", "−": "-",
})


def parse(path):
    text = open(path, encoding="utf-8-sig").read().replace("\r\n", "\n")
    lines = text.split("\n")
    i = 0
    headers = {}
    # headers: up to the first blank line
    while i < len(lines) and lines[i].strip():
        m = re.match(r"^([^:]+):\s?(.*)$", lines[i])
        if m:
            k = m.group(1).strip()
            headers[k] = (headers[k] + " | " + m.group(2)) if k in headers else m.group(2).strip()
        i += 1
    while i < len(lines) and not lines[i].strip():
        i += 1
    grid = []
    while i < len(lines) and lines[i].strip():
        s = lines[i].strip()
        if CLUE.match(s) and grid:
            break
        grid.append(s)
        i += 1
    clues = {}
    ignored = 0
    started = False
    rest_lines = lines[i:]
    for j, ln in enumerate(rest_lines):
        s = ln.strip()
        if not s:
            continue
        m = CLUE.match(s)
        if not m:
            # the first non-clue line after the clues starts the notes: stop there,
            # so note lines such as "A1: blank-from-image" are never read as clues
            if started:
                ignored += sum(1 for x in rest_lines[j:] if x.strip())
                break
            ignored += 1
            continue
        started = True
        d, n, cset, rest = m.groups()
        ans = None
        if re.search(r"\s~(\s|$)", rest):
            rest, _, ans = rest.rpartition("~")
            rest, ans = rest.strip(), ans.strip()
        key = ((cset or "").lower(), d, int(n))
        if key in clues:  # a repeated number: keep both, mark the second
            key = key + ("dup",)
        clues[key] = (rest, ans)
    return {"headers": headers, "grid": grid, "clues": clues, "ignored_lines": ignored}


def norm(s):
    s = unicodedata.normalize("NFKC", s or "").translate(QUOTES).lower()
    return re.sub(r"[^0-9a-z]+", "", s)


def classify(a, b):
    if a == b:
        return "exact"
    if norm(a) == norm(b):
        return "minor"
    return "words"


def label(key):
    cset, d, n = key[:3]
    return f"{d}{n}" + (f" ^{cset}" if cset else "") + (" (dup)" if len(key) > 3 else "")


def sortkey(key):
    return (key[0], key[1], key[2], len(key))


def compare(cand, keyx, all_headers=False):
    out = {}
    g1, g2 = cand["grid"], keyx["grid"]
    h1, w1 = len(g1), max((len(r) for r in g1), default=0)
    h2, w2 = len(g2), max((len(r) for r in g2), default=0)
    diffs = []
    for r in range(max(h1, h2)):
        for c in range(max(w1, w2)):
            a = g1[r][c] if r < h1 and c < len(g1[r]) else None
            b = g2[r][c] if r < h2 and c < len(g2[r]) else None
            if (a or "").upper() != (b or "").upper():
                diffs.append({"r": r + 1, "c": c + 1, "candidate": a, "key": b})
    out["grid"] = {"candidate_size": f"{w1}x{h1}", "key_size": f"{w2}x{h2}",
                   "same_size": (w1, h1) == (w2, h2), "cells_differ": len(diffs), "cells": diffs}

    c1, c2 = cand["clues"], keyx["clues"]
    missing = sorted((k for k in c2 if k not in c1), key=sortkey)
    extra = sorted((k for k in c1 if k not in c2), key=sortkey)
    both = sorted((k for k in c1 if k in c2), key=sortkey)
    counts = {"exact": 0, "minor": 0, "words": 0, "key_has_no_text": 0}
    words, minor, keyless = [], [], []
    ans_diff = []
    for k in both:
        t1, a1 = c1[k]
        t2, a2 = c2[k]
        if norm(t2) in ("", "missing"):  # the key's own placeholder: "[missing]"
            counts["key_has_no_text"] += 1
            keyless.append({"clue": label(k), "candidate": t1})
            cl = None
        else:
            cl = classify(t1, t2)
            counts[cl] += 1
        if cl is None:
            pass
        elif cl == "words":
            words.append({"clue": label(k), "candidate": t1, "key": t2})
        elif cl == "minor":
            minor.append({"clue": label(k), "candidate": t1, "key": t2})
        if a1 and a2 and norm(a1) != norm(a2):
            ans_diff.append({"clue": label(k), "candidate": a1, "key": a2})
    out["clues"] = {
        "key_clues": len(c2), "candidate_clues": len(c1), "in_both": len(both),
        "missing": [label(k) for k in missing], "extra": [label(k) for k in extra],
        "classes": counts, "differs_in_words": words, "differs_minor": minor,
        "key_has_no_text": keyless,
        "answers_differ": ans_diff,
    }

    hk1 = {k.lower(): v for k, v in cand["headers"].items()}
    hk2 = {k.lower(): v for k, v in keyx["headers"].items()}
    hd = []
    skipped = sorted(k for k in set(hk1) | set(hk2) if k in PROVENANCE)
    for k in sorted(set(hk1) | set(hk2)):
        if k in PROVENANCE and not all_headers:
            continue
        a, b = hk1.get(k), hk2.get(k)
        if a == b:
            continue
        hd.append({"header": k, "candidate": a, "key": b,
                   "class": "missing" if a is None else "extra" if b is None else classify(a, b)})
    out["headers"] = {"differ": hd, "not_compared": [] if all_headers else skipped}
    return out


def report(res):
    g = res["grid"]
    print(f"GRID  candidate {g['candidate_size']}  key {g['key_size']}"
          + ("" if g["same_size"] else "  (SIZES DIFFER)"))
    print(f"  cells that differ: {g['cells_differ']}")
    if g["cells"]:
        print("  " + " ".join(f"r{d['r']}c{d['c']}:{d['candidate'] or '-'}/{d['key'] or '-'}"
                              for d in g["cells"][:400]) + (" ..." if len(g["cells"]) > 400 else ""))
    c = res["clues"]
    print(f"\nCLUES  key {c['key_clues']}  candidate {c['candidate_clues']}  in both {c['in_both']}")
    print(f"  exact {c['classes']['exact']}   whitespace/punctuation/case/quotes only {c['classes']['minor']}"
          f"   differs in words {c['classes']['words']}")
    if c["key_has_no_text"]:
        print(f"  key has no text ([missing]) for {len(c['key_has_no_text'])}, not scored: "
              + "; ".join(f"{d['clue']}: {d['candidate']}" for d in c["key_has_no_text"]))
    print(f"  missing from candidate ({len(c['missing'])}): {' '.join(c['missing'])}")
    print(f"  extra in candidate ({len(c['extra'])}): {' '.join(c['extra'])}")
    if c["differs_in_words"]:
        print("  differs in words:")
        for d in c["differs_in_words"]:
            print(f"    {d['clue']}\n      candidate: {d['candidate']}\n      key:       {d['key']}")
    if c["answers_differ"]:
        print(f"  answers (~) that differ ({len(c['answers_differ'])}): "
              + " ".join(f"{d['clue']}:{d['candidate']}/{d['key']}" for d in c["answers_differ"]))
    h = res["headers"]
    print(f"\nHEADERS that differ: {len(h['differ'])}")
    for d in h["differ"]:
        print(f"  {d['header']} [{d['class']}]\n    candidate: {d['candidate']}\n    key:       {d['key']}")
    if h["not_compared"]:
        print(f"  (provenance headers not compared: {', '.join(h['not_compared'])}; --all-headers to include)")


def main(argv):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    args = [a for a in argv if not a.startswith("--")]
    if len(args) != 2:
        print(__doc__)
        return 2
    res = compare(parse(args[0]), parse(args[1]), all_headers="--all-headers" in argv)
    if "--json" in argv:
        print(json.dumps(res, ensure_ascii=False, indent=1))
    else:
        report(res)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
