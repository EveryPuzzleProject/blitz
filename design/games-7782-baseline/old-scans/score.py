#!/usr/bin/env python3
"""Compare a candidate .xd with a key .xd (h2h2: old puzzles, odd shapes, printed labels).

    python score.py candidate.xd key.xd [--all-headers] [--json]

Adapted from h2h/score.py. What changed, and why:
  - Both xd layouts are read: the plain one (headers, blank, grid, blank, clues, notes)
    and the sectioned one (## Metadata / ## Grid / ## Clues / ## Labels ...), which the
    New York World keys use.
  - Clue labels can be a number with a direction (A12, D3) or a printed label of the
    form "1-10", "E-29", "25-61" (the World labels a word by its two end squares).
    Clues are matched by their PRINTED label: a key line "A4. text" followed by
    "A4 ^Printed: 1-2" is matched to a candidate line "1-2. text" (and to "A4. text" +
    "A4 ^Printed: 1-2"). A pair label is matched without direction.
  - "^Printed", "^Correction", "^Fits", "^Note", "^Answer-Correction" lines are
    attributes of the clue above them, not clue sets. Any other "^Name:" line is a
    second clue set (as in h2h).
  - Key clues with no text (an unclued word: "A1. ~ BA") are not scored, whether or not
    the candidate has them.
  - Grid: cells are compared one by one and classed: letters that differ; a square the
    candidate left unknown ("?" or ".") where the key has a letter; shape differences
    (one side has a letter, the other a non-square "_" or block "#"); and block kind
    ("#" against "_"), which is a convention difference, reported but not an error.
  - Headers: only Title, Author and Byline are compared by default (the keys carry many
    editorial headers a transcriber cannot produce from the page); --all-headers compares
    every header.

Reports:
  - grid: sizes, cells by class (with r,c positions, 1-based)
  - clues, matched by (clue set, label): missing from the candidate, extra in the
    candidate, and for clues in both a class: exact / minor (whitespace, punctuation,
    case, quote style only) / words (both strings printed); answers (~) that differ
  - headers that differ
"""
import json
import re
import sys
import unicodedata

LABEL = r"[AD]?(?:\d+-[0-9A-Za-z]+|[A-Za-z]-\d+|\d+)"
CLUE = re.compile(r"^(" + LABEL + r")(?:\.|\s*\^\s*([^:\s]+):)(?:\s+(.*))?$")
ATTRS = {"printed", "correction", "fits", "note", "answer-correction", "offgrid"}
CONTENT_HEADERS = {"title", "author", "byline"}
UNKNOWN = {"?", "."}
NONSQUARE = {"_", "#"}

QUOTES = str.maketrans({
    "‘": "'", "’": "'", "‚": "'", "‛": "'", "`": "'", "´": "'",
    "“": '"', "”": '"', "„": '"', "‟": '"', "«": '"', "»": '"',
    "–": "-", "—": "-", "−": "-",
})


def split_label(lab):
    """'A12' -> ('A', '12'); '1-10' -> ('', '1-10'); 'A1-10' -> ('', '1-10')."""
    lab = unicodedata.normalize("NFKC", lab).translate(QUOTES).replace(" ", "").upper()
    m = re.match(r"^([AD])(\d+)$", lab)
    if m:
        return m.group(1), m.group(2).lstrip("0") or "0"
    m = re.match(r"^[AD]?(\d+-[0-9A-Z]+|[A-Z]-\d+)$", lab)
    if m:
        a, b = m.group(1).split("-")
        return "", f"{a.lstrip('0') or a}-{b.lstrip('0') or b}"
    return "", lab


def parse_clue_lines(lines):
    """Returns ({(set, dir, label): (text, answer, line_label)}, ignored_count)."""
    entries = []  # [label, set, text, answer, attrs]
    ignored = 0
    started = False
    for j, ln in enumerate(lines):
        s = ln.strip()
        if not s:
            continue
        m = CLUE.match(s)
        if not m:
            if started:  # the first non-clue line after the clues starts the notes
                ignored += sum(1 for x in lines[j:] if x.strip())
                break
            ignored += 1
            continue
        started = True
        lab, cset, rest = m.group(1), m.group(2), (m.group(3) or "")
        if cset and cset.lower() in ATTRS:
            for e in reversed(entries):
                if e[0] == lab and e[1] == "":
                    e[4][cset.lower()] = rest.strip()
                    break
            continue
        ans = None
        if re.search(r"(^|\s)~(\s|$)", rest):
            rest, _, ans = rest.rpartition("~")
            rest, ans = rest.strip(), ans.strip()
        entries.append([lab, (cset or "").lower(), rest.strip(), ans, {}])
    clues = {}
    for lab, cset, text, ans, attrs in entries:
        printed = attrs.get("printed")
        d, n = split_label(printed if printed else lab)
        if printed and d == "" and "-" not in n:
            d = split_label(lab)[0]  # a printed plain number keeps the line's direction
        key = (cset, d, n)
        if key in clues:
            key = key + ("dup",)
        clues[key] = (text, ans, lab)
    return clues, ignored


def parse(path):
    text = open(path, encoding="utf-8-sig").read().replace("\r\n", "\n")
    lines = text.split("\n")
    if any(re.match(r"^## \S", ln) for ln in lines):
        sections, cur = {}, None
        for ln in lines:
            m = re.match(r"^## (.+?)\s*$", ln)
            if m:
                cur = m.group(1).strip().lower()
                sections.setdefault(cur, [])
                continue
            if cur is not None:
                sections[cur].append(ln)
        headers = {}
        for ln in sections.get("metadata", []):
            m = re.match(r"^([^:]+):\s?(.*)$", ln)
            if m and ln.strip():
                k = m.group(1).strip()
                headers[k] = (headers[k] + " | " + m.group(2)) if k in headers else m.group(2).strip()
        grid = [ln.strip() for ln in sections.get("grid", []) if ln.strip()]
        clues, ignored = parse_clue_lines(sections.get("clues", []))
        return {"headers": headers, "grid": grid, "clues": clues, "ignored_lines": ignored}
    i = 0
    headers = {}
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
    clues, ignored = parse_clue_lines(lines[i:])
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
    n = key[2]
    m = re.match(r"^(\d+)", n)
    return (key[0], key[1], int(m.group(1)) if m else 10**6, n, len(key))


def cell_class(a, b):
    """a = candidate cell, b = key cell (either may be None outside a grid)."""
    au, bu = (a or "").upper(), (b or "").upper()
    if au == bu:
        return None
    if au in NONSQUARE and bu in NONSQUARE:
        return "block_kind"  # '#' against '_': a convention difference
    if (au in NONSQUARE or au == "") != (bu in NONSQUARE or bu == ""):
        if au in UNKNOWN and bu not in NONSQUARE and bu != "":
            return "unknown"
        if bu in UNKNOWN and au not in NONSQUARE and au != "":
            return "key_unknown"
        return "shape"
    if au in UNKNOWN:
        return "unknown"
    if bu in UNKNOWN:
        return "key_unknown"
    return "letter"


def compare(cand, keyx, all_headers=False):
    out = {}
    g1, g2 = cand["grid"], keyx["grid"]
    h1, w1 = len(g1), max((len(r) for r in g1), default=0)
    h2, w2 = len(g2), max((len(r) for r in g2), default=0)
    classes = {"letter": [], "unknown": [], "key_unknown": [], "shape": [], "block_kind": []}
    for r in range(max(h1, h2)):
        for c in range(max(w1, w2)):
            a = g1[r][c] if r < h1 and c < len(g1[r]) else None
            b = g2[r][c] if r < h2 and c < len(g2[r]) else None
            k = cell_class(a, b)
            if k:
                classes[k].append({"r": r + 1, "c": c + 1, "candidate": a, "key": b})
    key_letters = sum(1 for row in g2 for ch in row if ch not in NONSQUARE and ch not in UNKNOWN)
    out["grid"] = {"candidate_size": f"{w1}x{h1}", "key_size": f"{w2}x{h2}",
                   "same_size": (w1, h1) == (w2, h2), "key_letter_squares": key_letters,
                   "counts": {k: len(v) for k, v in classes.items()}, "cells": classes}

    c1, c2 = cand["clues"], keyx["clues"]
    unclued = {k for k, v in c2.items() if norm(v[0]) in ("", "missing")}
    missing = sorted((k for k in c2 if k not in c1 and k not in unclued), key=sortkey)
    extra = sorted((k for k in c1 if k not in c2), key=sortkey)
    both = sorted((k for k in c1 if k in c2), key=sortkey)
    counts = {"exact": 0, "minor": 0, "words": 0, "key_has_no_text": 0}
    words, minor, keyless = [], [], []
    ans_diff = []
    for k in both:
        t1, a1, _ = c1[k]
        t2, a2, _ = c2[k]
        if k in unclued:
            counts["key_has_no_text"] += 1
            keyless.append({"clue": label(k), "candidate": t1})
            cl = None
        else:
            cl = classify(t1, t2)
            counts[cl] += 1
        if cl == "words":
            words.append({"clue": label(k), "candidate": t1, "key": t2})
        elif cl == "minor":
            minor.append({"clue": label(k), "candidate": t1, "key": t2})
        if a1 and a2 and norm(a1) != norm(a2):
            ans_diff.append({"clue": label(k), "candidate": a1, "key": a2})
    out["clues"] = {
        "key_clues": len(c2), "key_clued": len(c2) - len(unclued), "candidate_clues": len(c1),
        "in_both": len(both), "missing": [label(k) for k in missing],
        "extra": [label(k) for k in extra], "classes": counts, "differs_in_words": words,
        "differs_minor": minor, "key_has_no_text": keyless,
        "key_unclued_not_scored": sorted((label(k) for k in unclued if k not in c1)),
        "answers_differ": ans_diff,
    }

    hk1 = {k.lower(): v for k, v in cand["headers"].items()}
    hk2 = {k.lower(): v for k, v in keyx["headers"].items()}
    hd = []
    skipped = sorted(k for k in set(hk1) | set(hk2) if k not in CONTENT_HEADERS)
    for k in sorted(set(hk1) | set(hk2)):
        if k not in CONTENT_HEADERS and not all_headers:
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
          + ("" if g["same_size"] else "  (SIZES DIFFER)") + f"  key letter squares {g['key_letter_squares']}")
    n = g["counts"]
    print(f"  letters that differ: {n['letter']}   left unknown by candidate: {n['unknown']}"
          f"   shape (letter vs no square): {n['shape']}   '#' vs '_' only: {n['block_kind']}"
          + (f"   key unknown: {n['key_unknown']}" if n["key_unknown"] else ""))
    for k in ("letter", "unknown", "shape", "block_kind", "key_unknown"):
        cells = g["cells"][k]
        if cells:
            print(f"  {k}: " + " ".join(f"r{d['r']}c{d['c']}:{d['candidate'] or '-'}/{d['key'] or '-'}"
                                        for d in cells[:300]) + (" ..." if len(cells) > 300 else ""))
    c = res["clues"]
    print(f"\nCLUES  key {c['key_clues']} ({c['key_clued']} with text)  candidate {c['candidate_clues']}  in both {c['in_both']}")
    print(f"  exact {c['classes']['exact']}   whitespace/punctuation/case/quotes only {c['classes']['minor']}"
          f"   differs in words {c['classes']['words']}")
    if c["key_has_no_text"] or c["key_unclued_not_scored"]:
        print(f"  unclued in the key, not scored: "
              + "; ".join([f"{d['clue']}: {d['candidate']}" for d in c["key_has_no_text"]] + c["key_unclued_not_scored"]))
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
        print(f"  (not compared: {', '.join(h['not_compared'])}; --all-headers to include)")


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
