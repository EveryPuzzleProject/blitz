"""Tier one of the issue map, by code: `issues/<issue>/pages.json` (formats/issue-folder.md).

From xword-ocr's page scans (`xword-ocr pages`, one page-scan/1 JSON a scan: every page's OCR lines and grids)
this records, for every page of every scan of the issue: its folio (printed page number), its grids (box, size,
black squares, filled or empty; a grid the finder split in two, joined: `join_split`), its text blocks (OCR lines grouped into columns, so the model can name an area
by number and code can check it), and the pointer strings its OCR holds ("Answers on page 62", "continued on
page 47", "Answers in tomorrow's classifieds"), each quoted with its box and the leaves it names. A grid of a
second scan with the same black squares as one of the main scan is marked as its duplicate (`duplicates`): on the
same folio, or, where the folios disagree or are missing, where the two scans line up (`align`).

Nothing here decides what a grid is or which text belongs to it: that is the model's (map.py).
"""
from __future__ import annotations

import json
import re
from collections import Counter
from pathlib import Path

from ..run import folder as F
from . import rules as R

FORMAT = "issue-pages/1"
VERSION = "issue-pages/5"  # 2: text blocks from the lines outside the grids; 3: a blank grid split in two is joined; 4: a filled key too
# 5: duplicates by aligning the scans too, so a wrong or missing folio map no longer counts a crossword twice

# Pointer phrasings, general to printed puzzles (no publication's own headings; those go in the rules).
_NUMS = r"(\d{1,3}(?:\s*(?:,|and|&|-)\s*\d{1,3})*)"
POINTERS = [
    ("answers-at", re.compile(r"\b(?:answers?|solutions?|solved|keys?)\b[^.\n\d]{0,40}?\b(?:pages?|pp?\.)\s*" + _NUMS, re.I)),
    ("answers-elsewhere", re.compile(r"\b(?:answers?|solutions?)\b[^.\n]{0,40}?\b(?:tomorrow'?s?|next (?:week|issue|month)'?s?|"
                                     r"(?:the )?classifieds?|following issue|next issue)\b", re.I)),
    ("answer-heading", re.compile(r"\b(?:answers?|solutions?)\s+(?:to|for)\b[^.\n]{0,40}?\b(?:yesterday'?s?|last (?:week|issue|month)'?s?|"
                                  r"puzzles?|crosswords?|previous)\b", re.I)),
    ("continued-on", re.compile(r"\b(?:continued|cont'?d\.?|con'?t\.?)\s+(?:on|to)\s+(?:pages?|pp?\.)\s*(\d{1,3})", re.I)),
    ("continued-from", re.compile(r"\b(?:continued|cont'?d\.?|con'?t\.?)\s+from\s+(?:pages?|pp?\.)\s*(\d{1,3})", re.I)),
    ("continued", re.compile(r"\((?:continued|cont'?d\.?|con'?t\.?)\)|\b(?:continued|cont'?d)\s*$", re.I)),
    ("page-cite", re.compile(r"\(\s*(?:pages?|pp?\.)\s*(\d{1,3})\s*\)", re.I)),
]
CLUE_LINE = re.compile(r"^\s*\d{1,3}\s*[.,:)]?\s+\S")
CLUE_NUM = re.compile(r"^\s*(\d{1,3})\s*[.,:)]?\s+\S")
# rules/harvest.json `clue_number_dash`: a clue's number joined to its text by a dash, "1-The end", "12—To explore"
# (1920s newspapers: the Afro-American's bought-in puzzles of 1925). A publication rule, not the default: on GAMES
# pages 1,351 lines on 516 pages read so ("3-D glasses", page furniture), and their maps were made without them
CLUE_NUM_DASH = re.compile(r"^\s*(\d{1,3})\s*(?:[.,:)]?\s+\S|[-\u2013\u2014]+\s*[A-Za-z])")
HEADING = re.compile(r"^\s*(across|down)\b", re.I)
# rules/harvest.json `clue_headings`: more words that head a clue list, as printed ("HORIZONTAL", "VERTICAL" in 1920s
# newspapers). A publication rule: the default stays ACROSS/DOWN, so the maps already made are not changed
NUMBER_ONLY = re.compile(r"^\s*\d{1,3}\s*[.,:)]?\s*$")


def heading_re(words: list[str] | None = None) -> re.Pattern:
    if not words:
        return HEADING
    return re.compile(r"^\s*(" + "|".join(["across", "down"] + [re.escape(w) for w in words]) + r")\b", re.I)


def join_number_column(lines: list[list]) -> list[list]:
    """rules/harvest.json `clue_number_column`: clue numbers set in a column of their own, which the page OCR reads as
    lines apart from their text ('18' and 'Afternoon repast'; the Richmond Planet, 1924-25). A line that is only a
    number is joined to the line that starts just right of it on the same baseline: its text 'n text', its box both.
    A number with no such line stays as it is. The lines' order is kept, the joined text lines dropped."""
    if not lines:
        return lines
    hs = sorted(l[4] - l[2] for l in lines)
    lh = max(8.0, hs[len(hs) // 2])
    used: set[int] = set()
    joined: dict[int, list] = {}
    texts = [j for j, l in enumerate(lines) if not NUMBER_ONLY.match(l[0])]
    for i, l in enumerate(lines):
        if not NUMBER_ONLY.match(l[0]):
            continue
        best = None
        for j in texts:
            if j in used:
                continue
            t = lines[j]
            gap = t[1] - l[3]
            if gap < -0.5 * lh or gap > 2.5 * lh:
                continue
            ov = min(l[4], t[4]) - max(l[2], t[2])
            if ov < 0.4 * min(l[4] - l[2], t[4] - t[2]):
                continue
            if best is None or gap < best[0]:
                best = (gap, j)
        if best is not None:
            j = best[1]
            used.add(j)
            t = lines[j]
            joined[i] = [f"{l[0].strip()} {t[0].strip()}", min(l[1], t[1]), min(l[2], t[2]), max(l[3], t[3]), max(l[4], t[4]),
                         *l[5:6]]
    return [joined.get(i, l) for i, l in enumerate(lines) if i not in used]


def numbers(s: str) -> list[int]:
    out = []
    for part in re.split(r"\s*(?:,|and|&)\s*", s or ""):
        m = re.fullmatch(r"\s*(\d+)\s*-\s*(\d+)\s*", part)
        if m:
            a, b = int(m[1]), int(m[2])
            out += list(range(a, b + 1)) if 0 <= b - a <= 4 else [a, b]
        elif re.fullmatch(r"[0-9]+", part.strip()):
            out.append(int(part))
    return out


# ---- text blocks ------------------------------------------------------------------------------------


def blocks(lines: list[list], dash: bool = False, headings: list[str] | None = None) -> list[dict]:
    """OCR lines grouped into blocks: lines that overlap in x and follow each other closely in y. Numbered in
    reading order (left column first, then down). Each: box, the lines' indexes, how many look like clue lines
    (dash: a number and a dash count too, CLUE_NUM_DASH), whether one is an ACROSS or DOWN heading."""
    num = CLUE_NUM_DASH if dash else CLUE_NUM
    head = heading_re(headings)
    n = len(lines)
    if not n:
        return []
    hs = sorted(l[4] - l[2] for l in lines)
    lh = max(8.0, hs[len(hs) // 2])
    parent = list(range(n))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    order = sorted(range(n), key=lambda i: lines[i][2])
    for a_i, i in enumerate(order):
        x0, y0, x1, y1 = lines[i][1:5]
        for j in order[a_i + 1:]:
            u0, v0, u1, v1 = lines[j][1:5]
            if v0 - y1 > 1.6 * lh:
                break
            ov = min(x1, u1) - max(x0, u0)
            if ov > 0.5 * min(x1 - x0, u1 - u0) or (abs(x0 - u0) < 1.5 * lh and v0 - y1 < 1.2 * lh):
                parent[find(j)] = find(i)
    groups: dict[int, list[int]] = {}
    for i in range(n):
        groups.setdefault(find(i), []).append(i)
    out = []
    for g in groups.values():
        g.sort(key=lambda i: (lines[i][2], lines[i][1]))
        box = [min(lines[i][1] for i in g), min(lines[i][2] for i in g), max(lines[i][3] for i in g), max(lines[i][4] for i in g)]
        nums = sorted({int(m.group(1)) for i in g if (m := num.match(lines[i][0]))})
        out.append({"box": box, "lines": g, "clue_lines": sum(1 for i in g if num.match(lines[i][0])),
                    "numbers": nums, "first": lines[g[0]][0].strip()[:60],
                    "heading": next((lines[i][0].strip().upper()[:5] for i in g if head.match(lines[i][0])), None)})
    colw = max(40.0, 12 * lh)
    out.sort(key=lambda b: (round(b["box"][0] / colw), b["box"][1]))
    for k, b in enumerate(out, 1):
        b["id"] = f"b{k}"
    return out


# ---- folios ---------------------------------------------------------------------------------------


def folio_votes(page: dict) -> set[int]:
    """Short numbers alone in the page's top or bottom band: its folio, maybe."""
    w, h = page["size"]
    out = set()
    for t, x0, y0, x1, y1, *_ in page["lines"]:
        t = t.strip().strip(".")
        if re.fullmatch(r"[0-9]{1,3}", t) and (y1 < 0.07 * h or y0 > 0.93 * h):
            out.add(int(t))
    return out


def folios(scan: dict, source_pages: dict[int, str] | None = None) -> tuple[dict[int, int], str]:
    """{leaf: folio} for a scan and how: the source's page numbers (archive.org's map) when it has at least three,
    else folios read in the page bands (an offset leaf - folio kept where three pages agree; each leaf takes the
    agreeing offset nearest it), else none."""
    src = {int(k): int(v) for k, v in (scan.get("page_numbers") or {}).items() if re.fullmatch(r"[0-9]+", str(v))}
    if len(src) >= 3:
        return src, "the source's page numbers (archive.org page map)"
    votes = {p["leaf"]: {p["leaf"] - n for n in folio_votes(p)} for p in scan["pages"]}
    count = Counter(o for v in votes.values() for o in v)
    good = {o for o, c in count.items() if c >= 3}
    seen = sorted((leaf, o) for leaf, v in votes.items() for o in v if o in good)
    if seen:
        out = {}
        for p in scan["pages"]:
            near = min(seen, key=lambda t: (abs(t[0] - p["leaf"]), -count[t[1]]))
            if p["leaf"] - near[1] > 0:
                out[p["leaf"]] = p["leaf"] - near[1]
        return out, "folios read in the page bands (an offset three or more pages agree on)"
    if source_pages:
        return {int(k): int(v) for k, v in source_pages.items() if re.fullmatch(r"[0-9]+", str(v))}, "the page folder's page column"
    return {}, "none found"


# ---- pointers ---------------------------------------------------------------------------------------


def pointers(page: dict, extra: list[dict] = ()) -> list[dict]:
    """Every pointer phrase on the page: {kind, quote, box, folios} (folios: the printed pages it names)."""
    lines = page["lines"]
    pats = POINTERS + [(p["kind"], re.compile(p["pattern"], re.I)) for p in extra]
    # a line, and a line with the one after it in the same column (a phrase broken over two lines)
    cands = [(l[0], [l[1], l[2], l[3], l[4]]) for l in lines]
    srt = sorted(range(len(lines)), key=lambda i: (lines[i][2], lines[i][1]))
    for a, i in enumerate(srt):
        x0, y0, x1, y1 = lines[i][1:5]
        for j in srt[a + 1:a + 6]:
            u0, v0, u1, v1 = lines[j][1:5]
            if 0 <= v0 - y1 < (y1 - y0) and min(x1, u1) - max(x0, u0) > 0.3 * (x1 - x0):
                cands.append((lines[i][0] + " " + lines[j][0], [min(x0, u0), y0, max(x1, u1), v1]))
                break
    out, seen = [], set()
    for text, box in cands:
        for kind, rx in pats:
            for m in rx.finditer(text):
                q = m.group(0).strip()
                key = (kind, q.lower(), round(box[1] / 20))
                if key in seen:
                    continue
                seen.add(key)
                fol = numbers(m.group(1)) if m.groups() and m.group(1) else []
                out.append({"kind": kind, "quote": q, "line": text.strip()[:200], "box": [round(v) for v in box], "folios": fol})
    # a single-line find is kept over the two-line one that holds it
    keep = []
    for p in out:
        if any(o is not p and o["kind"] == p["kind"] and o["quote"] == p["quote"] and len(o["line"]) < len(p["line"])
               for o in out):
            continue
        keep.append(p)
    return keep


# ---- the issue's pages -------------------------------------------------------------------------------


JOIN_GAP = 0.3    # two halves of a split grid are at most this many squares apart (or overlap by at most JOIN_OVERLAP):
#   "R-r-r-rip!" 0.13-0.18 apart; four 7x7 game grids printed apart (1983-05-01 leaf 49) 0.38-0.49
JOIN_OVERLAP = 0.25
JOIN_EDGE = 0.5   # and their top and bottom (left and right) edges within this many squares of each other
JOIN_PITCH = 0.1  # and their squares the same size, within this share
JOIN_KEY_SIDE = 13  # filled halves join only into a square key at least this wide (see _joinable)


def _joinable(a: dict, b: dict) -> str | None:
    """'side' or 'stacked' when two grids on one page are two halves of one printed grid: the same rows (or
    columns), the same square size, edges in line and no gap a square wide between them. GAMES 1984 "R-r-r-rip!"
    (15 rows, 10 + 5 columns, 0.18 squares apart): the finder split one 15x15 at a heavy rule. Filled grids (answer
    keys) are often printed edge to edge, so two of them join only when neither is square and together they make a
    square key at least JOIN_KEY_SIDE wide (GAMES 1985-11 leaf 85: 6x15 over 9x15, the key of a 15x15); two whole keys
    side by side never do, each being square already."""
    if a["filled"] != b["filled"] or not a.get("pitch") or not b.get("pitch"):
        return None
    how = _lined_up(a, b)
    if how and a["filled"]:
        rows, cols = (a["rows"], a["cols"] + b["cols"]) if how == "side" else (a["rows"] + b["rows"], a["cols"])
        if a["rows"] == a["cols"] or b["rows"] == b["cols"] or rows != cols or rows < JOIN_KEY_SIDE:
            return None
    return how


def _lined_up(a: dict, b: dict) -> str | None:
    pitch = (a["pitch"] + b["pitch"]) / 2
    if abs(a["pitch"] - b["pitch"]) > JOIN_PITCH * pitch:
        return None
    (ax0, ay0, ax1, ay1), (bx0, by0, bx1, by1) = a["box"], b["box"]
    if a["rows"] == b["rows"] and abs(ay0 - by0) <= JOIN_EDGE * pitch and abs(ay1 - by1) <= JOIN_EDGE * pitch:
        gap = (bx0 - ax1) if ax0 <= bx0 else (ax0 - bx1)
        if -JOIN_OVERLAP * pitch <= gap <= JOIN_GAP * pitch:
            return "side"
    if a["cols"] == b["cols"] and abs(ax0 - bx0) <= JOIN_EDGE * pitch and abs(ax1 - bx1) <= JOIN_EDGE * pitch:
        gap = (by0 - ay1) if ay0 <= by0 else (ay0 - by1)
        if -JOIN_OVERLAP * pitch <= gap <= JOIN_GAP * pitch:
            return "stacked"
    return None


PROVENANCE = ("made", "version", "tool", "provenance_only_since")   # a pages.json's own provenance, top level


def content_sha(rec: dict) -> str:
    """A pages.json record's hash without its provenance: when and by what it was made (PROVENANCE) and each grid's
    `from` (where it came from, who drew it). What a map is made from is the content; a wording change in `from`
    (blitz #181: "drawn by a person" became "drawn by <by>") must reach the views without re-mapping anything."""
    body = {k: v for k, v in rec.items() if k not in PROVENANCE}
    body["pages"] = [{**p, "grids": [{k: v for k, v in g.items() if k != "from"} for g in p.get("grids", [])]}
                     for p in rec.get("pages", [])]
    return F.sha(json.dumps(body, sort_keys=True, ensure_ascii=False).encode("utf-8"))


def pages_sha(path: Path) -> str:
    """content_sha of an issue's pages.json file: what map tasks, maps and counts record as made from it."""
    return content_sha(json.loads(Path(path).read_text(encoding="utf-8")))


def pages_fresh(stored: str | None, path: Path) -> bool:
    """Whether a record made from a pages.json (its stored hash) still stands for the file now: the same content
    (pages_sha), the same text (a record from before content hashes), or a text this file replaced with a change of
    provenance only (`provenance_only_since`, written by the pages step)."""
    if not stored or not Path(path).exists():
        return False
    rec = json.loads(Path(path).read_text(encoding="utf-8"))
    return stored in {content_sha(rec), F.text_sha(path), *rec.get("provenance_only_since", [])}


def pages_hash(stored: str | None, path: Path) -> str:
    """The pages.json hash a record made from it writes now: the hash it stored before while that still stands for the
    file (pages_fresh: the old text hash of the same file, or a provenance-only change), else pages_sha. A record made
    under the text hash is not rewritten just because the hash's format changed (blitz #183: the first run would
    otherwise write every count.json again and pair every issue again)."""
    return stored if pages_fresh(stored, path) else pages_sha(path)


def covered_by_drawn(found: list[dict], drawn: list[dict], share: float = 0.8) -> tuple[list[dict], list[dict]]:
    """(the finder's grids a drawn grid does not cover, a record of those it does). A grid is drawn where the finder
    missed it or found it only in part (a row short, split in pieces); the drawn grid stands for the printed grid,
    so a finder grid that is a piece of it is dropped, not kept beside it as a second copy (the Richmond Planet,
    1924-25: 30 grids found a row short or split, each drawn whole). A piece: at least `share` (0.8) of its box
    inside the drawn grid's box; two printed grids never overlap that much, so a different grid that merely
    touches or overlaps a drawn box stays. Its rows, columns and pitch are not compared: they are the finder's
    misreading of the very lattice that was drawn (the Planet's 1925-02-28 "1925" figure, drawn 13x13, was found
    as 14x20; 12-06 as 13x14; pieces of 02-07 and 04-18 with another pitch), and a size check kept 9 of the
    Planet's duplicates. The record keeps what was dropped (box, size, which drawn grid) for the page's views."""
    def inside(a, b):
        w = max(0, min(a[2], b[2]) - max(a[0], b[0]))
        h = max(0, min(a[3], b[3]) - max(a[1], b[1]))
        area = max(1, (a[2] - a[0]) * (a[3] - a[1]))
        return w * h / area

    def piece(g, d):
        return inside(g["box"], d["box"]) >= share

    kept, covered = [], []
    for g in found:
        by = [j for j, d in enumerate(drawn) if piece(g, d)]
        if by:
            covered.append({"k": g["k"], "box": g["box"], "rows": g["rows"], "cols": g["cols"], "from": g.get("from"),
                            "drawn": by[0], "share": round(inside(g["box"], drawn[by[0]]["box"]), 3)})
        else:
            kept.append(g)
    return kept, covered


def join_split(grids: list[dict]) -> list[dict]:
    """The page's grids with each grid the finder split in two joined into one (see _joinable): the first
    (left or top) half's id, the union of the boxes, a quad from the outer corners, the cells side by side or one
    above the other. The joined grid records the other half's id and why (`joined`)."""
    grids = list(grids)
    while True:
        pair = next(((i, j, how) for i, a in enumerate(grids) for j, b in enumerate(grids) if i < j
                     for how in [_joinable(a, b)] if how), None)
        if pair is None:
            return grids
        i, j, how = pair
        a, b = grids[i], grids[j]
        first, second = (a, b) if (a["box"][0] <= b["box"][0] if how == "side" else a["box"][1] <= b["box"][1]) else (b, a)
        f, s2 = first["box"], second["box"]
        q1, q2 = first.get("quad"), second.get("quad")
        quad = ([q1[0], q2[1], q2[2], q1[3]] if how == "side" else [q1[0], q1[1], q2[2], q2[3]]) if q1 and q2 else None
        cells = ([r1 + r2 for r1, r2 in zip(first["cells"], second["cells"])] if how == "side"
                 else first["cells"] + second["cells"])
        gap = (s2[0] - f[2]) if how == "side" else (s2[1] - f[3])
        joined = {**first, "box": [min(f[0], s2[0]), min(f[1], s2[1]), max(f[2], s2[2]), max(f[3], s2[3])], "quad": quad,
                  "rows": len(cells), "cols": len(cells[0]) if cells else 0, "cells": cells,
                  "pitch": round((first["pitch"] + second["pitch"]) / 2, 1), "from": f"{first['from']}, joined",
                  "joined": {"with": second["id"], "how": how,
                             "why": f"two {'filled' if first['filled'] else 'blank'} grids {'side by side' if how == 'side' else 'one above the other'}, "
                                    f"{first['rows']}x{first['cols']} and {second['rows']}x{second['cols']}, the same square size, "
                                    f"{gap / ((first['pitch'] + second['pitch']) / 2):.2f} squares apart: one printed grid the finder split"}}
        grids = [g for k, g in enumerate(grids) if k not in (i, j)] + [joined]
        grids.sort(key=lambda g: g["id"])


def grid_id(s: int, leaf: int, k: int) -> str:
    return f"s{s}-L{leaf:03d}-g{k + 1}"


def page_id(s: int, leaf: int) -> str:
    return f"s{s}-L{leaf:03d}"


def same_pattern(a: dict, b: dict, need: float = 0.97) -> bool:
    if (a["rows"], a["cols"]) != (b["rows"], b["cols"]):
        return False
    tot = a["rows"] * a["cols"]
    same = sum(1 for ra, rb in zip(a["cells"], b["cells"]) for x, y in zip(ra, rb) if (x == "#") == (y == "#"))
    return same / tot >= need


ALIGN_CELLS = 100   # an aligned match (folios not agreeing) needs a grid this big (10x10) ...
ALIGN_BLACKS = 8    # ... with this many black squares, so a blank or near-blank grid never matches every grid its size
                    # (so a blockless or barred grid never aligns: two scans of one still count twice unless the folio
                    # rule pairs them, and the drive lists a waiting copy of a shipped puzzle)
ANCHOR_LEAVES = 8   # a blank-and-filled pair needs a pair of the chain this near, at the same leaf offset


def blacks_of(g: dict) -> int:
    return sum(row.count("#") for row in g["cells"])


def duplicates(pages: list[dict]) -> list[list[str]]:
    """The grids of a second scan that are the main scan's grids photographed again: [[second's id, main's id], ...];
    each such grid gets `same_as` (and `same_by`: how it was matched).

    - **folio**: the same black squares on the same folio (or a leaf within 3 when either has no folio), both blank or
      both filled. This was the only rule up to issue-pages/4.
    - **align**: where the folios disagree or are missing (a scan's page map that goes wrong mid-issue, GAMES 1986-01's
      backup; or a scan with no folios read, 1986-02's main). Any grid pair with the same black squares, both at least
      ALIGN_CELLS squares with ALIGN_BLACKS black, filled or not (the finder's filled flag can differ between two
      photographs of one dense grid), is a candidate. The chosen pairs keep both scans' order (leaf, then top to bottom
      and left to right on the page): the heaviest such chain, where a pair the folio rule also allows weighs most. Leaves drift between scans
      (an insert one scan lacks), but the order holds, so a puzzle and its own answer key, printed pages later in both
      scans, are not chained where both scans have both. A blank grid paired with a filled one (the finder's flag misread, or a puzzle and its
      own key) is taken only where the chain's pairs nearby share its leaf offset: a puzzle whose page one scan lacks is
      never taken for a copy of its key."""
    def place(p: dict, g: dict) -> tuple:
        """A grid's place in its scan: the leaf, then its band on the page (tenths of the height, so two grids side by
        side share one), then left to right."""
        h = (p.get("size") or [0, 0])[1] or 1
        return (p["leaf"], int(10 * g["box"][1] / h), g["box"][0] / ((p.get("size") or [1])[0] or 1))

    by_s: dict[int, list[tuple[dict, dict]]] = {}
    for p in pages:
        for g in p["grids"]:
            by_s.setdefault(p["s"], []).append((p, g))
    main = by_s.get(0, [])
    dups = []
    for s, others in sorted(by_s.items()):
        if s == 0:
            continue
        cands = []   # (other's place, main's place, weight, other grid, main grid, how)
        for p, g in others:
            for q, h in main:
                if not same_pattern(g, h):
                    continue
                if p["folio"] is not None and q["folio"] is not None:
                    near = p["folio"] == q["folio"]
                else:
                    near = abs(p["leaf"] - q["leaf"]) <= 3
                folio = near and g["filled"] == h["filled"]
                big = g["rows"] * g["cols"] >= ALIGN_CELLS and blacks_of(g) >= ALIGN_BLACKS and blacks_of(h) >= ALIGN_BLACKS
                if not (folio or big):
                    continue
                pa, pb = place(p, g), place(q, h)
                w = 1.0 + (2.0 if folio else 0.0) + (0.5 if g["filled"] == h["filled"] else 0.0) \
                    + (0.25 if pa[1] == pb[1] and abs(pa[2] - pb[2]) < 0.15 else 0.0)   # the same place on the page
                # a grid's place: its leaf, then top to bottom and left to right on the page (the finder's own order
                # of two grids on a page can differ between scans)
                cands.append((pa, pb, w, g, h, "folio" if folio else "align"))
        # an align pair whose filled flags differ (a blank grid and a filled one) may be a puzzle and its own answer
        # key, which have the same black squares; kept apart from the chain and taken only where anchored (below)
        mixed = [c for c in cands if c[5] == "align" and c[3]["filled"] != c[4]["filled"]
                 and abs(c[0][0] - c[1][0]) > 3]
        cands = [c for c in cands if not any(c is m for m in mixed)]
        # the heaviest chain increasing in both scans' places
        cands.sort(key=lambda c: (c[0], c[1]))
        best = [c[2] for c in cands]
        prev = [-1] * len(cands)
        for i, ci in enumerate(cands):
            for j in range(i):
                cj = cands[j]
                if cj[0] < ci[0] and cj[1] < ci[1] and best[j] + ci[2] > best[i]:
                    best[i], prev[i] = best[j] + ci[2], j
        chain = []
        i = max(range(len(cands)), key=lambda k: best[k]) if cands else -1
        while i >= 0:
            chain.append(cands[i])
            i = prev[i]
        # a blank-and-filled pair (the finder calls one photograph of a dense grid filled: GAMES 1986-01's "His and
        # Hers") joins the chain only where the chain's pairs nearby (within ANCHOR_LEAVES of the second scan's leaf)
        # show the same leaf offset, within 2, and it crosses none of them. A puzzle and its key, printed pages apart,
        # never have that, so the only copy of a puzzle is never taken for a copy of its key
        for c in sorted(mixed, key=lambda c: -c[2]):
            taken = {id(x[3]) for x in chain} | {id(x[4]) for x in chain}
            if id(c[3]) in taken or id(c[4]) in taken:
                continue
            off = c[1][0] - c[0][0]
            anchored = any(abs(x[0][0] - c[0][0]) <= ANCHOR_LEAVES and abs((x[1][0] - x[0][0]) - off) <= 2
                           for x in chain)
            crosses = any((x[0] < c[0]) != (x[1] < c[1]) for x in chain)
            if anchored and not crosses:
                chain.append(c)
        # the folio rule's own pairs off the chain stand, as before issue-pages/5: a second scan's grid with no twin yet
        # takes one the rule allows, even a main grid already taken (a page the second scan photographed twice,
        # GAMES 1983-05's backup leaves 32 and 34)
        used = {id(c[3]) for c in chain}
        for c in sorted(cands, key=lambda c: -c[2]):
            if c[5] == "folio" and id(c[3]) not in used:
                chain.append(c)
                used.add(id(c[3]))
        for c in sorted(chain, key=lambda c: c[0]):
            g, h = c[3], c[4]
            g["same_as"], g["same_by"] = h["id"], c[5]
            dups.append([g["id"], h["id"]])
    return dups


def build(rules: dict, issue: str, scans_dir: Path, drawn: dict | None = None) -> dict:
    """issues/<issue>/pages.json from the scans' page-scan JSONs (see the module doc). drawn: {(scan, leaf): [grid
    record]} a person drew (drawn.py), added to their pages' grids after the finder's."""
    scans = R.scans(rules, issue)
    out_scans, pages = [], []
    extra = rules.get("pointers", [])
    for s, sc in enumerate(scans):
        f = Path(scans_dir) / f"{sc['scan']}.json"
        if not f.exists():
            raise FileNotFoundError(f"{f}: no page scan for {sc['scan']} (run `xword-ocr pages {sc['scan']}`)")
        data = json.loads(f.read_text(encoding="utf-8"))
        fol, how = folios(data, sc.get("page_numbers"))
        out_scans.append({"n": s, "scan": sc["scan"], "role": sc["role"], "source": data.get("source"),
                          "pages_total": data["pages_total"], "pages_read": len(data["pages"]),
                          "failed": data.get("failed", []), "folios_from": how, "page_scan": F.sha(f),
                          "versions": data.get("versions")})
        for p in data["pages"]:
            extra_g = (drawn or {}).get((sc["scan"], p["leaf"]), [])
            covered = []
            if extra_g:
                n = len(p["grids"])
                kept, covered = covered_by_drawn(p["grids"], extra_g)
                p = {**p, "grids": kept + [{**g, "k": n + j} for j, g in enumerate(extra_g)]}
            # text blocks from the lines outside the grids (a grid's printed numbers are OCR lines too)
            boxes = [g["box"] for g in p["grids"]]
            outside = [l for l in p["lines"] if not any(b[0] <= (l[1] + l[3]) / 2 <= b[2] and b[1] <= (l[2] + l[4]) / 2 <= b[3]
                                                        for b in boxes)]
            if rules.get("clue_number_column"):
                outside = join_number_column(outside)
            bl = blocks(outside, dash=bool(rules.get("clue_number_dash")), headings=rules.get("clue_headings"))
            grids = join_split([{"id": grid_id(s, p["leaf"], g["k"]), "box": g["box"], "quad": g["quad"], "rows": g["rows"],
                                 "cols": g["cols"], "filled": g["filled"], "cells": g["cells"], "pitch": g["pitch"],
                                 "from": g["from"]} for g in p["grids"]])
            pages.append({"id": page_id(s, p["leaf"]), "scan": sc["scan"], "s": s, "leaf": p["leaf"],
                          "folio": fol.get(p["leaf"]), "size": p["size"], "records": p["records"],
                          "grids": grids, "lines": len(p["lines"]),
                          "blocks": [{k: b[k] for k in ("id", "box", "clue_lines", "heading", "numbers", "first")} | {"n": len(b["lines"])}
                                     for b in bl],
                          "pointers": pointers(p, extra),
                          **({"covered_by_drawn": covered} if covered else {})})
    dups = duplicates(pages)
    # where each pointer's folios are, per scan
    by_folio: dict[tuple[int, int], list[int]] = {}
    for p in pages:
        if p["folio"] is not None:
            by_folio.setdefault((p["s"], p["folio"]), []).append(p["leaf"])
    for p in pages:
        for ptr in p["pointers"]:
            ptr["leaves"] = sorted({lf for n in ptr["folios"] for lf in by_folio.get((p["s"], n), [])})
    return {"format": FORMAT, "version": VERSION, "issue": issue, "publication": rules["publication"],
            "made": F.now(), "tool": F.TOOL, **({"clue_number_dash": True} if rules.get("clue_number_dash") else {}),
            **({"clue_number_column": True} if rules.get("clue_number_column") else {}),
            **({"clue_headings": rules["clue_headings"]} if rules.get("clue_headings") else {}),
            "scans": out_scans, "pages": pages, "duplicates": dups,
            "counts": {"pages": len(pages), "grids": sum(len(p["grids"]) for p in pages),
                       "filled": sum(1 for p in pages for g in p["grids"] if g["filled"]),
                       "joined": sum(1 for p in pages for g in p["grids"] if g.get("joined")),
                       "pointers": sum(len(p["pointers"]) for p in pages), "duplicates": len(dups)}}


def lines_of(scans_dir: Path, scan: str, leaf: int) -> list[list]:
    """A page's OCR lines, from its page scan (the milestone; never recomputed here)."""
    data = json.loads((Path(scans_dir) / f"{scan}.json").read_text(encoding="utf-8"))
    for p in data["pages"]:
        if p["leaf"] == leaf:
            return p["lines"]
    return []
