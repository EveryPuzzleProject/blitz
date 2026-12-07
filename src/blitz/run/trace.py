"""Trace: a box on the page for every clue, header and square of the readings, from milestones already
recorded. Writes trace.json.

Clues and headers are aligned to the page OCR the harvest recorded (the ocr stage's RapidOCR lines, in
full-scan pixels), by the GAMES baseline's aligner (blitz design/games-7782-baseline/boxes/align.py, B§4c),
ported here unchanged in method and thresholds; it moves to xword-ocr as `trace` in slice 4. Squares come
from the grid finder's recorded lattice (the extract stage) on the grid page and the solution page; where
the solution page has no recorded grid, from the key finder's outline in puzzle.json, divided evenly.

Tightness, per value:
  tight  the OCR lines the text was aligned to, with confidence (score >= 0.85, margin >= 0.05); for a
         square, the grid finder's cell
  loose  an alignment below that (score >= 0.60: its own box), or none, between the nearest tight
         neighbours of its list in one column (the span between them); for a square, an even division
         of the key's outline
  page   only the page and its role
"""
from __future__ import annotations

import difflib
import gzip
import json
import re
import time
import unicodedata
from pathlib import Path

from . import folder as F
from .locate import best_grid, extract_record, grids_of

VERSION = "trace/2 (the B§4c aligner: split gutter lines, context tie-break; high 0.85, low 0.60, margin 0.05; squares tight only on an exact black pattern)"
HIGH, LOW, MARGIN = 0.85, 0.60, 0.05


def norm(s: str) -> str:
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]", "", s)


def ratio(a: str, b: str) -> float:
    if not a and not b:
        return 1.0
    return difflib.SequenceMatcher(None, a, b, autojunk=False).ratio()


# ---- the page OCR, as recorded -------------------------------------------------------------------

def load_ocr(records: Path, store: Path, legacy: Path, scan: str, leaf: int) -> tuple[list[dict] | None, str]:
    unit = f"ia:{scan}/{leaf:04d}"
    f = records / f"{scan}.json"
    if f.exists():
        rec = json.loads(f.read_text(encoding="utf-8")).get(unit, {}).get("ocr")
        if rec:
            h = rec["output"].split(":", 1)[1]
            p = store / "ocr" / h[:2] / f"{h}.json.gz"
            if p.exists():
                return json.loads(gzip.decompress(p.read_bytes())), f"ocr record {rec['version']} {h[:12]}"
    p = legacy / scan / f"leaf{leaf:04d}.ocr.json"
    if p.exists():
        return json.loads(p.read_text(encoding="utf-8")), f"legacy {p.name} {F.sha(p)[7:19]}"
    return None, "no page OCR recorded"


def split_line(x: dict) -> list[dict]:
    """'91 Work of fiction: 135 Before Pearl' -> two boxes, x shared out by characters (B§4c fix 1)."""
    text = x["text"]
    toks = list(re.finditer(r"\S+", text))
    cuts = [toks[k].start() for k in range(1, len(toks) - 1)
            if re.fullmatch(r"\d{1,3}", toks[k].group()) and re.match(r"[A-Z\"'_(“]", toks[k + 1].group())]
    if not cuts:
        return [x]
    out, edges, w = [], [0] + cuts + [len(text)], x["x1"] - x["x0"]
    for a, b in zip(edges, edges[1:]):
        out.append({**x, "text": text[a:b].strip(), "x0": x["x0"] + w * a / len(text), "x1": x["x0"] + w * b / len(text)})
    return out


class Page:
    def __init__(self, name: str, boxes: list[dict]):
        self.name, self.b = name, []
        for x in (p for x in boxes for p in split_line(x)):
            t = norm(x["text"])
            if t:
                self.b.append({"i": len(self.b), "text": x["text"], "n": t, "x0": x["x0"], "y0": x["y0"], "x1": x["x1"],
                               "y1": x["y1"], "h": x["y1"] - x["y0"], "page": name})
        for b in self.b:
            b["right"], b["down"] = self._right(b), self._down(b)

    def _right(self, b):
        best = None
        for c in self.b:
            if c is b or min(b["y1"], c["y1"]) - max(b["y0"], c["y0"]) < 0.5 * min(b["h"], c["h"]):
                continue
            gap = c["x0"] - b["x1"]
            if -0.2 * b["h"] < gap < 4 * b["h"] and (best is None or c["x0"] < best["x0"]):
                best = c
        return best

    def _down(self, b):
        best = None
        for c in self.b:
            if c is b or c["y0"] < b["y0"] + 0.4 * b["h"] or c["y0"] - b["y1"] > 0.8 * b["h"]:
                continue
            if not (b["x0"] - 1.0 * b["h"] <= c["x0"] <= b["x0"] + 3 * b["h"]):
                continue
            key = (round(c["y0"] / (0.3 * b["h"])), abs(c["x0"] - b["x0"]))
            if best is None or key < best[0]:
                best = (key, c)
        return best[1] if best else None


def walk(start, offset, target, maxlen=8):
    first = start["n"][offset:]
    best = (ratio(target, first), [start], first)
    stack = [([start], first, start)]
    while stack:
        path, got, rowstart = stack.pop()
        if len(path) >= maxlen or len(got) >= len(target) + 3:
            continue
        for c, rs in ((path[-1]["right"], rowstart), (rowstart["down"], None)):
            if c is None or c in path:
                continue
            rs = rs or c
            seg = target[len(got):len(got) + len(c["n"])]
            if not seg or ratio(c["n"], seg) < 0.5:
                continue
            g2 = got + c["n"]
            s = ratio(target, g2)
            if s > best[0]:
                best = (s, path + [c], g2)
            stack.append((path + [c], g2, rs))
    return best


def candidates(target, pages, k=8, exclude_numbered=False):
    starts = []
    for pg in pages:
        for b in pg.b:
            t = b["n"]
            L = min(len(t), len(target))
            s0 = ratio(t[:L], target[:L]) if L else 0
            off = 0
            if s0 < 0.6 and len(target) >= 6:
                j = t.find(target[:6])
                if j > 0:
                    off, s0 = j, 0.9
            if s0 >= 0.6:
                if exclude_numbered and re.match(r"\d", t[off:]):
                    continue
                starts.append((s0, b, off, s0 * min(len(t) - off, len(target), 12)))
    starts.sort(key=lambda x: -x[3])
    out = []
    for s0, b, off, _ in starts[:k]:
        s, path, got = walk(b, off, target)
        out.append({"score": s, "path": path, "got": got, "offset": off})
    return out


def extend_remainder(cand, target, pages):
    got = cand["got"]
    if cand["score"] >= HIGH or len(got) < 4 or len(target) - len(got) < 4 or ratio(got, target[:len(got)]) < 0.8:
        return cand
    best = cand
    for c in candidates(target[len(got):], pages, k=5, exclude_numbered=True):
        if any(b in cand["path"] for b in c["path"]):
            continue
        s = ratio(target, got + c["got"])
        if s > best["score"]:
            best = {"score": s, "path": cand["path"] + c["path"], "got": got + c["got"], "offset": cand["offset"],
                    "split": len(cand["path"])}
    return best


def segments(cand):
    path, cut = cand["path"], cand.get("split")
    out = []
    for part in ([path[:cut], path[cut:]] if cut else [path]):
        if part:
            out.append({"page": part[0]["page"], "box": [round(min(b["x0"] for b in part)), round(min(b["y0"] for b in part)),
                                                          round(max(b["x1"] for b in part)), round(max(b["y1"] for b in part))]})
    return out


def align(items: list[dict], pages: list[Page]) -> dict[str, dict]:
    """items: [{id, group, text(s)}] in printed order. {id: {status, score, margin, boxes, ocr, text}} by the
    B§4c method: best paths per text, context tie-break by anchored neighbours, global greedy assignment."""
    allc = []
    for it in items:
        cs = []
        for txt in it["texts"]:
            target = norm(txt)
            for c in candidates(target, pages):
                e = extend_remainder(c, target, pages)
                cs.append({**e, "text": txt})
                if e is not c:
                    cs.append({**c, "text": txt})
        cs.sort(key=lambda c: -c["score"])
        it["cands"] = cs
        allc += [(c["score"], it["id"], c) for c in cs]
    anchor = {}
    for it in items:
        cs = it["cands"]
        if cs and cs[0]["score"] >= HIGH:
            s0 = cs[0]["path"][0]
            alts = [a["score"] for a in cs[1:] if a["path"][0] is not s0]
            if not alts or cs[0]["score"] - max(alts) >= MARGIN:
                anchor[it["id"]] = s0
    order: dict[str, list[int]] = {}
    for idx, it in enumerate(items):
        order.setdefault(it["group"], []).append(idx)
    pos = {it["id"]: k for k, it in enumerate(items)}

    def nearness(it, c):
        seq = order[it["group"]]
        at = seq.index(pos[it["id"]])
        b, d = c["path"][0], 0.0
        for step in (-1, 1):
            j = at + step
            while 0 <= j < len(seq) and items[seq[j]]["id"] not in anchor:
                j += step
            if 0 <= j < len(seq):
                a = anchor[items[seq[j]]["id"]]
                d += 1e6 if a["page"] != b["page"] else abs(a["x0"] - b["x0"]) + abs(a["y0"] - b["y0"])
        return d

    byid = {it["id"]: it for it in items}
    allc.sort(key=lambda x: (-round(x[0] / MARGIN), nearness(byid[x[1]], x[2])))
    used, chosen = set(), {}
    for s, i, c in allc:
        if i in chosen:
            continue
        ids = {(b["page"], b["i"]) for b in c["path"]}
        if ids & used:
            continue
        used |= ids
        chosen[i] = c
    out = {}
    for it in items:
        c = chosen.get(it["id"])
        if c is None:
            out[it["id"]] = {"status": "none", "score": 0.0, "boxes": [], "ocr": ""}
            continue
        start = (c["path"][0]["page"], c["path"][0]["i"])
        alts = [a["score"] for a in it["cands"] if (a["path"][0]["page"], a["path"][0]["i"]) != start]
        margin = c["score"] - max(alts) if alts else 1.0
        st = "high" if c["score"] >= HIGH and margin >= MARGIN else "doubtful" if c["score"] >= LOW else "none"
        out[it["id"]] = {"status": st, "score": round(c["score"], 3), "margin": round(margin, 3),
                         "boxes": segments(c) if st != "none" else [], "ocr": " | ".join(b["text"] for b in c["path"]),
                         "aligned_text": c["text"]}
    return out


# ---- squares -------------------------------------------------------------------------------------

def map_point(g: dict, u: float, v: float) -> tuple[float, float]:
    cols, rows = g["cols"], g["rows"]
    if g.get("offset"):
        off = g["offset"]["$l"] if isinstance(g["offset"], dict) else g["offset"]
        c0, r0, cols, rows = off
        u, v = u + c0, v + r0
    H = g["homography"]
    w = H[2][0] * u + H[2][1] * v + H[2][2]
    x, y = (H[0][0] * u + H[0][1] * v + H[0][2]) / w, (H[1][0] * u + H[1][1] * v + H[1][2]) / w
    if g.get("warp"):
        a, b = u / cols, v / rows
        terms = [a ** i * b ** j for i in range(4) for j in range(4 - i)]
        x += sum(t * k for t, k in zip(terms, g["warp"][0]))
        y += sum(t * k for t, k in zip(terms, g["warp"][1]))
    return x, y


def cell_boxes(g: dict) -> dict[str, list[int]]:
    out = {}
    for r in range(g["rows"]):
        for c in range(g["cols"]):
            pts = [map_point(g, c + du, r + dv) for du, dv in ((0, 0), (1, 0), (1, 1), (0, 1))]
            out[f"r{r + 1}c{c + 1}"] = [round(min(p[0] for p in pts)), round(min(p[1] for p in pts)),
                                       round(max(p[0] for p in pts)), round(max(p[1] for p in pts))]
    return out


def even_boxes(area: list[int], rows: int, cols: int) -> dict[str, list[int]]:
    x0, y0, x1, y1 = area
    cw, ch = (x1 - x0) / cols, (y1 - y0) / rows
    return {f"r{r + 1}c{c + 1}": [round(x0 + c * cw), round(y0 + r * ch), round(x0 + (c + 1) * cw), round(y0 + (r + 1) * ch)]
            for r in range(rows) for c in range(cols)}


def trace_squares(p: dict, grid: list[str], records: Path, store: Path) -> dict:
    out = {}
    rows, cols = len(grid), len(grid[0]) if grid else 0
    for role, kind in (("grid", "puzzle"), ("solution", "solution")):
        pg = next((x for x in p["pages"] if x["role"] == role), None)
        if not pg or not rows:
            out[role] = {"tightness": "none", "why": "no page" if not pg else "no grid in the readings"}
            continue
        ex, ver = extract_record(records, store, pg["scan"], pg["leaf"])
        g, s = best_grid(grids_of(ex), grid, kind) if ex else (None, 0.0)
        page = {"scan": pg["scan"], "leaf": pg["leaf"]}
        off = round((1 - s) * rows * cols) if g else None  # squares black in one and not the other
        if g and g.get("homography") and off == 0:
            out[role] = {"tightness": "tight", "page": page, "black_mismatches": 0,
                         "from": f"the grid finder (extract stage {ver}): {g['kind']} grid "
                         f"{g['cols']}x{g['rows']}, every black square where the readings have one"
                         + (f" (rejected as a crossword: {g['why']})" if g["kind"] == "rejected" else ""), "cells": cell_boxes(g)}
        elif pg.get("area") and role == "solution":
            out[role] = {"tightness": "loose", "page": page, "black_mismatches": off,
                         "from": "the key finder's outline (puzzle.json pages[].area), divided evenly"
                         + (f"; the finder's {cols}x{rows} lattice has {off} square(s) black where the readings' are not, or not where they are" if off else "")
                         + ("" if ex else f"; {ver}"), "cells": even_boxes(pg["area"], rows, cols)}
        elif pg.get("area"):
            out[role] = {"tightness": "loose", "page": page, "black_mismatches": off,
                         "from": "the grid's area in puzzle.json, divided evenly"
                         + (f"; the finder's {cols}x{rows} lattice has {off} square(s) black where the readings' are not, or not where they are" if off
                            else f"; no {kind} grid of {cols}x{rows} in {ver}" if ex else f"; {ver}"),
                         "cells": even_boxes(pg["area"], rows, cols)}
        else:
            out[role] = {"tightness": "page", "page": page, "why": f"no grid recorded on the page ({ver})"}
    return out


# ---- the step ------------------------------------------------------------------------------------

def loose_between(order: list[str], res: dict, i: str) -> dict | None:
    """The span between i's nearest tight neighbours in its list, when both are on one page and one column."""
    k = order.index(i)
    prev = next((res[order[j]] for j in range(k - 1, -1, -1) if res[order[j]].get("tightness") == "tight"), None)
    nxt = next((res[order[j]] for j in range(k + 1, len(order)) if res[order[j]].get("tightness") == "tight"), None)
    if not prev or not nxt:
        return None
    a, b = prev["boxes"][-1], nxt["boxes"][0]
    if a["page"] != b["page"]:
        return None
    (ax0, ay0, ax1, ay1), (bx0, by0, bx1, by1) = a["box"], b["box"]
    lh = max(10, ay1 - ay0)
    if by0 >= ay1 - lh * 0.5 and abs(ax0 - bx0) < 4 * lh:
        return {"page": a["page"], "box": [min(ax0, bx0), ay1, max(ax1, bx1), max(by0, ay1 + lh)]}
    return None


def run(puzzle: Path, records: Path, store: Path, legacy: Path) -> dict:
    t0 = time.perf_counter()
    p = F.load(puzzle, "puzzle.json")
    ns = F.voting(puzzle)
    xs = {n: F.parse_xd((puzzle / "readings" / f"{n}.xd").read_text(encoding="utf-8")) for n in ns}
    pages, src = [], {}
    names = {}
    for pg in p["pages"]:
        if pg["role"] not in ("grid", "clues", "continuation"):
            continue
        name = f"{pg['scan']}/{pg['leaf']}"
        boxes, how = load_ocr(records, store, legacy, pg["scan"], pg["leaf"])
        src[name] = how
        names[name] = {"scan": pg["scan"], "leaf": pg["leaf"]}
        if boxes:
            pages.append(Page(name, boxes))
    order, texts, groups = [], {}, {}
    for n in ns:
        for k in xs[n]["order"]:
            c = xs[n]["clues"][k]
            if k not in texts:
                order.append(k)
                texts[k], groups[k] = [], f"{c['dir']}^{c['set']}"
            t = f"{c['num']} {c['text']}"
            if t not in texts[k]:
                texts[k].append(t)
    items = [{"id": f"clue:{k}", "group": groups[k], "texts": texts[k]} for k in order]
    for h in F.HEADERS:
        vals = [xs[n]["headers"][h] for n in ns if xs[n]["headers"].get(h)]
        if h != "Difficulty" and vals:
            items.append({"id": f"header:{h}", "group": f"header:{h}", "texts": list(dict.fromkeys(vals))})
    res = align(items, pages) if pages else {it["id"]: {"status": "none", "score": 0.0, "boxes": [], "ocr": ""} for it in items}
    for i, r in res.items():
        r["tightness"] = {"high": "tight", "doubtful": "loose"}.get(r["status"], "none")
    for g in set(groups.values()):
        ids = [f"clue:{k}" for k in order if groups[k] == g]
        for i in ids:
            if res[i]["tightness"] == "none":
                span = loose_between(ids, res, i)
                if span:
                    res[i].update(tightness="loose", boxes=[span], loose_from="the span between its nearest tight neighbours")
    au, by = res.get("header:Author"), res.get("header:Byline")
    if au and by and au["tightness"] == "none" and by["tightness"] != "none":
        names_ = [norm(v) for it in items if it["id"] == "header:Author" for v in it["texts"]]
        if names_ and all(n and n in norm(by.get("aligned_text", "")) for n in names_):
            # one OCR box is given to one value: the Author printed inside the Byline shares the Byline's box
            au.update(tightness=by["tightness"], boxes=[dict(b) for b in by["boxes"]], ocr=by["ocr"], score=by["score"],
                      within="header:Byline")
    for i, r in res.items():
        if r["tightness"] == "none":
            r["tightness"] = "page"
            r["pages"] = list(names.values())
        for b in r.get("boxes", []):
            b.update(names.get(b["page"], {}))
    grid = next((xs[n]["grid"] for n in ns if xs[n]["grid"]), [])
    squares = trace_squares(p, grid, records, store)
    clue_ids = [f"clue:{k}" for k in order]
    count = lambda ids: {t: sum(1 for i in ids if res[i]["tightness"] == t) for t in ("tight", "loose", "page")}
    out = {"format": "trace/1", "tool": F.TOOL, "version": VERSION, "made": F.now(), "readings": ns,
           "inputs": F.inputs(puzzle, [f"readings/{n}.xd" for n in ns] + [F.PAGES]),
           "pages": src, "counts": {"clues": count(clue_ids), "headers": count([i for i in res if i.startswith("header:")]),
                                    "squares": {k: v["tightness"] for k, v in squares.items()}},
           "seconds": round(time.perf_counter() - t0, 2),
           "values": res, "squares": squares}
    F.save(puzzle, "trace.json", out)
    c = out["counts"]["clues"]
    F.log(puzzle, "trace", f"clues tight {c['tight']}, loose {c['loose']}, page only {c['page']}; squares "
          + ", ".join(f"{k} {v}" for k, v in out["counts"]["squares"].items()))
    return out
