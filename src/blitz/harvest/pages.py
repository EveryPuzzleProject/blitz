"""Tier one of the issue map, by code: `issues/<issue>/pages.json` (formats/issue-folder.md).

From xword-ocr's page scans (`xword-ocr pages`, one page-scan/1 JSON a scan: every page's OCR lines and grids)
this records, for every page of every scan of the issue: its folio (printed page number), its grids (box, size,
black squares, filled or empty), its text blocks (OCR lines grouped into columns, so the model can name an area
by number and code can check it), and the pointer strings its OCR holds ("Answers on page 62", "continued on
page 47", "Answers in tomorrow's classifieds"), each quoted with its box and the leaves it names. A grid of a
second scan with the same black squares on the same folio as one of the main scan is marked as its duplicate.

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
VERSION = "issue-pages/2"  # 2: text blocks from the lines outside the grids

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
HEADING = re.compile(r"^\s*(across|down)\b", re.I)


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


def blocks(lines: list[list]) -> list[dict]:
    """OCR lines grouped into blocks: lines that overlap in x and follow each other closely in y. Numbered in
    reading order (left column first, then down). Each: box, the lines' indexes, how many look like clue lines,
    whether one is an ACROSS or DOWN heading."""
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
        nums = sorted({int(m.group(1)) for i in g if (m := CLUE_NUM.match(lines[i][0]))})
        out.append({"box": box, "lines": g, "clue_lines": sum(1 for i in g if CLUE_LINE.match(lines[i][0])),
                    "numbers": nums, "first": lines[g[0]][0].strip()[:60],
                    "heading": next((lines[i][0].strip().upper()[:5] for i in g if HEADING.match(lines[i][0])), None)})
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


def build(rules: dict, issue: str, scans_dir: Path) -> dict:
    """issues/<issue>/pages.json from the scans' page-scan JSONs (see the module doc)."""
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
            # text blocks from the lines outside the grids (a grid's printed numbers are OCR lines too)
            boxes = [g["box"] for g in p["grids"]]
            outside = [l for l in p["lines"] if not any(b[0] <= (l[1] + l[3]) / 2 <= b[2] and b[1] <= (l[2] + l[4]) / 2 <= b[3]
                                                        for b in boxes)]
            bl = blocks(outside)
            grids = [{"id": grid_id(s, p["leaf"], g["k"]), "box": g["box"], "quad": g["quad"], "rows": g["rows"],
                      "cols": g["cols"], "filled": g["filled"], "cells": g["cells"], "pitch": g["pitch"],
                      "from": g["from"]} for g in p["grids"]]
            pages.append({"id": page_id(s, p["leaf"]), "scan": sc["scan"], "s": s, "leaf": p["leaf"],
                          "folio": fol.get(p["leaf"]), "size": p["size"], "records": p["records"],
                          "grids": grids, "lines": len(p["lines"]),
                          "blocks": [{k: b[k] for k in ("id", "box", "clue_lines", "heading", "numbers", "first")} | {"n": len(b["lines"])}
                                     for b in bl],
                          "pointers": pointers(p, extra)})
    # duplicates: a grid of another scan with the main scan's black squares on the same folio (or a leaf within
    # 3 when either has no folio)
    main = [p for p in pages if p["s"] == 0]
    dups = []
    for p in pages:
        if p["s"] == 0:
            continue
        for g in p["grids"]:
            for q in main:
                if p["folio"] is not None and q["folio"] is not None:
                    if p["folio"] != q["folio"]:
                        continue
                elif abs(p["leaf"] - q["leaf"]) > 3:
                    continue
                twin = next((h for h in q["grids"] if h["filled"] == g["filled"] and same_pattern(g, h)), None)
                if twin:
                    g["same_as"] = twin["id"]
                    dups.append([g["id"], twin["id"]])
                    break
    # where each pointer's folios are, per scan
    by_folio: dict[tuple[int, int], list[int]] = {}
    for p in pages:
        if p["folio"] is not None:
            by_folio.setdefault((p["s"], p["folio"]), []).append(p["leaf"])
    for p in pages:
        for ptr in p["pointers"]:
            ptr["leaves"] = sorted({lf for n in ptr["folios"] for lf in by_folio.get((p["s"], n), [])})
    return {"format": FORMAT, "version": VERSION, "issue": issue, "publication": rules["publication"],
            "made": F.now(), "tool": F.TOOL, "scans": out_scans, "pages": pages, "duplicates": dups,
            "counts": {"pages": len(pages), "grids": sum(len(p["grids"]) for p in pages),
                       "filled": sum(1 for p in pages for g in p["grids"] if g["filled"]),
                       "pointers": sum(len(p["pointers"]) for p in pages), "duplicates": len(dups)}}


def lines_of(scans_dir: Path, scan: str, leaf: int) -> list[list]:
    """A page's OCR lines, from its page scan (the milestone; never recomputed here)."""
    data = json.loads((Path(scans_dir) / f"{scan}.json").read_text(encoding="utf-8"))
    for p in data["pages"]:
        if p["leaf"] == leaf:
            return p["lines"]
    return []
