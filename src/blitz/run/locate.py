"""Locate, slice-1 form: write puzzle.json for a puzzle the old pipeline already located, from its records.

The new harvest (design/rethink.md section 2b) is slice 3. Until then a puzzle's pages come from the old
run's proof packet (ocr.json `stages.pages` and `answer_page`), and the areas from milestones already
recorded: the grid finder's quad on the grid page (the extract stage's output, by its record in the
publication's pipeline/ia/<scan>.json) and the key finder's outline on the solution page (the packet's
answer_page.key_outline). Nothing is read from a scan.
"""
from __future__ import annotations

import gzip
import json
from pathlib import Path

from . import folder as F

ROLE_OF = {"page.jpg": "grid", "clue_page.jpg": "clues", "continued_page.jpg": "continuation"}


def extract_record(records: Path, store: Path, scan: str, leaf: int) -> tuple[dict | None, str]:
    """The extract stage's output for a page, and its record's version and hash, or (None, why)."""
    f = records / f"{scan}.json"
    if not f.exists():
        return None, f"no record file {f.name}"
    rec = json.loads(f.read_text(encoding="utf-8")).get(f"ia:{scan}/{leaf:04d}", {}).get("extract")
    if not rec:
        return None, "no extract record for the page"
    h = rec["output"].split(":", 1)[1]
    p = store / "extract" / h[:2] / f"{h}.json.gz"
    if not p.exists():
        return None, f"extract output {h[:12]} not in the store"
    return json.loads(gzip.decompress(p.read_bytes())), f"{rec['version']} {h[:12]}"


def _l(x):
    """A list in the extract output's encoding ({'$l': [...]}), or a plain list."""
    return x.get("$l", []) if isinstance(x, dict) else (x or [])


def _nd(x):
    """An array in the extract output's encoding ({'$nd': [dtype, shape, flat]}) as nested lists."""
    if not isinstance(x, dict) or "$nd" not in x:
        return x
    _, shape, flat = x["$nd"]
    if len(shape) == 1:
        return flat
    rows, cols = shape[0], int(len(flat) / shape[0])
    return [flat[r * cols:(r + 1) * cols] for r in range(rows)]


def grids_of(extract: dict) -> list[dict]:
    """[{kind: puzzle|solution, rows, cols, cells, quad, homography, col_edges, row_edges, warp}] on a page."""
    out = []
    for kind, items, field in (("puzzle", extract.get("puzzles"), "puzzle_grid"), ("solution", extract.get("solutions"), None),
                               ("rejected", extract.get("rejected"), None)):
        for it in _l(items):
            why = ""
            if kind == "rejected":  # (grid, why) pairs: grid-like shapes the finder did not take as a crossword
                pair = it.get("$t") or _l(it)
                g, why = (pair[0], pair[1] if len(pair) > 1 else "") if pair else (None, "")
            else:
                g = it.get(field) if field else (it.get("grid") or it)
            if not isinstance(g, dict) or "rows" not in g:
                continue
            out.append({"kind": kind, "why": why if isinstance(why, str) else "", "rows": g["rows"], "cols": g["cols"],
                        "cells": ["".join(r) for r in (_l(row) for row in _l(g["cells"]))],
                        "quad": _nd(g.get("quad")), "homography": _nd(g.get("homography")),
                        "col_edges": _nd(g.get("col_edges")), "row_edges": _nd(g.get("row_edges")),
                        "warp": _nd(g.get("warp")), "offset": g.get("offset")})
    return out


def blacks(rows: list[str]) -> set[tuple[int, int]]:
    return {(r, c) for r, row in enumerate(rows) for c, ch in enumerate(row) if ch in "#_"}


def best_grid(grids: list[dict], pattern: list[str], kind: str | None = None) -> tuple[dict | None, float]:
    """The grid of the same size whose black squares fit the pattern best, and the share of squares that agree.
    A grid the finder rejected (its why recorded) counts too: the finder saw the lattice, and only judged it."""
    h, w = len(pattern), len(pattern[0]) if pattern else 0
    best, score = None, -1.0
    for g in grids:
        if (kind and g["kind"] not in (kind, "rejected")) or (g["rows"], g["cols"]) != (h, w):
            continue
        b1, b2 = blacks(g["cells"]), blacks(pattern)
        s = 1 - len(b1 ^ b2) / (h * w)
        if s > score:
            best, score = g, s
    return best, max(score, 0.0)


def bbox(points) -> list[int]:
    xs, ys = [p[0] for p in points], [p[1] for p in points]
    return [round(min(xs)), round(min(ys)), round(max(xs)), round(max(ys))]


def from_packet(packet: Path, pid: str, pub: str, records: Path, store: Path, batch: str) -> dict:
    """puzzle.json for a puzzle the old pipeline located (see the module's docstring)."""
    ocr = json.loads((packet / "ocr.json").read_text(encoding="utf-8"))
    pages_rec = ocr.get("stages", {}).get("pages", {})
    pattern = ocr.get("grid") or []
    grid_scan = pages_rec.get("page.jpg", [None])[0]
    pages, seen = [], set()
    order = sorted(pages_rec, key=lambda n: (n != "page.jpg", n != "clue_page.jpg", n != "continued_page.jpg", n))
    for name in order:
        scan, leaf = pages_rec[name]
        role = ROLE_OF.get(name, "clues")
        if leaf in seen and scan != grid_scan:
            continue  # the same leaf recorded from the issue's other scan: the grid page's scan is kept
        if any(p["leaf"] == leaf and p["scan"] == scan for p in pages):
            continue
        seen.add(leaf)
        how = f"the old run's proof packet {packet.parent.name}/{packet.name}: ocr.json stages.pages[{name}]"
        page = {"source": f"ia:{scan}", "scan": scan, "leaf": leaf, "role": role, "area": None, "how": how}
        if role == "grid":
            ex, ver = extract_record(records, store, scan, leaf)
            g, s = best_grid(grids_of(ex), pattern, "puzzle") if ex else (None, 0)
            if g and g.get("quad"):
                page["area"] = bbox(g["quad"])
                page["area_from"] = (f"the grid finder (extract stage {ver}): its quad, black squares {s:.0%} as recorded"
                                     + (f"; the finder rejected it as a crossword ({g['why']})" if g["kind"] == "rejected" else ""))
            else:
                page["area_from"] = f"not recorded ({ver if not ex else 'no grid of the size found'})"
        pages.append(page)
    ans = ocr.get("answer_page") or {}
    if ans.get("scan"):
        page = {"source": f"ia:{ans['scan']}", "scan": ans["scan"], "leaf": int(ans["leaf"]), "role": "solution",
                "area": None, "how": f"the old run's proof packet {packet.parent.name}/{packet.name}: ocr.json answer_page"}
        if ans.get("key_outline") and ans.get("scale"):
            page["area"] = bbox([(x / ans["scale"], y / ans["scale"]) for x, y in ans["key_outline"]])
            page["area_from"] = "the key finder's outline of the matched key (packet answer_page.key_outline, at full scan size)"
        pages.append(page)
    h, w = len(pattern), len(pattern[0]) if pattern else 0
    p = {"format": F.FORMAT, "id": pid, "publication": pub, "issue": ocr.get("issue_date") or "",
         "kind": "crossword", "grid_size": {"cols": w, "rows": h}, "pages": pages,
         "located_by": {"how": "slice-1 locate from the old pipeline's records (blitz puzzle locate --packet)",
                        "packet": f"{packet.parent.name}/{packet.name}", "packet_ocr": F.sha(packet / "ocr.json")},
         "batches": [batch] if batch else [], "state": "located", "log": []}
    missing = [r for r in ("grid", "solution") if not any(pg["role"] == r for pg in pages)]
    p["log"].append({"at": F.now(), "step": "locate", "tool": F.TOOL, "state": "located",
                     "says": f"{len(pages)} pages from the old run's packet" + (f"; no {', '.join(missing)} page recorded" if missing else "")})
    return p
