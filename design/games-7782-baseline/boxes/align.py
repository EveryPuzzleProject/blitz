"""Feasibility test: box each clue of a transcription (.xd) on the page by aligning
its text to the page OCR already recorded by xword-ocr (stage "ocr": RapidOCR text
lines with boxes, in full-scan pixels).

Inputs only: h2h/out/NN.xd, h2h/key/map.tsv (which scan leaves), and the recorded
OCR (games/pipeline/ia/<item>.json "ocr" record -> xword-ocr/.cache/artifacts/ocr,
falling back to the legacy leafNNNN.ocr.json it was adopted from). No regions,
parts or assembly records are read.

Method (no per-puzzle tuning):
  - normalize both sides to [a-z0-9] (drops punctuation, spaces, blanks, hyphens,
    so hyphenated line breaks join);
  - target = printed number + clue text;
  - start boxes: OCR lines whose text begins like the target (or contains its first
    6 chars); walk forward through "next" boxes: the box to the right on the same
    row (blank gaps split OCR lines) or the box starting the next row below the
    row's first box (hanging indents allowed), extending while each box matches the
    next stretch of the target; keep the prefix path with the best similarity;
  - if a path covers only a prefix, look for the remainder anywhere on the
    puzzle's pages (column / page continuation);
  - global greedy assignment by score, a box used by one clue only.

Thresholds (fixed before looking at results):
  high     score >= 0.85 and margin >= 0.05 over the clue's best alternative
           candidate starting at a different box
  doubtful 0.60 <= score < 0.85, or high score with margin < 0.05
  none     score < 0.60 or no candidate
"""
from __future__ import annotations

import csv
import difflib
import gzip
import json
import re
import sys
import time
import unicodedata
from pathlib import Path

H = Path(r"~\AppData\Local\Temp\claude\a74ffadd4c979236\145498fb-e36e-4424-8a5e-e499c1eb2b63\scratchpad\h2h")
OUT = Path(__file__).resolve().parent
XO = Path(r"~\Projects\xword-ocr")
RECORDS = Path(r"~\Projects\games\pipeline")

HIGH, LOW, MARGIN = 0.85, 0.60, 0.05


def norm(s: str) -> str:
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]", "", s)


def ratio(a: str, b: str) -> float:
    if not a and not b:
        return 1.0
    return difflib.SequenceMatcher(None, a, b, autojunk=False).ratio()


# -- inputs

def parse_xd(path: Path) -> list[dict]:
    clues, seen = [], set()
    for line in path.read_text(encoding="utf-8").splitlines():
        m = re.match(r"^([AD])(\d+)\. (.*?) ~ (\S*)\s*$", line)
        if m:
            d, n, text, ans = m.groups()
            label, cset = f"{d}{n}", "main"
        else:
            m = re.match(r"^([AD])(\d+) \^([A-Za-z]+): (.*)$", line)
            if not m:
                continue
            d, n, cset, text = m.groups()
            label = f"{d}{n}^{cset}"
            ans = ""
        if label in seen:
            continue
        seen.add(label)
        clues.append({"label": label, "num": n, "set": cset, "text": text, "answer": ans})
    return clues


def puzzle_pages(nn: str) -> list[tuple[str, str, int]]:
    """[(page, item, leaf)] for the puzzle's pages (not the answer page)."""
    for row in csv.DictReader((H / "key" / "map.tsv").open(encoding="utf-8"), delimiter="\t"):
        if row["nn"] == nn:
            pages = row["puzzle_pages"].split("+")
            leaves = row["source_leaves"].split(";")
            out = []
            for p, lv in zip(pages, leaves):
                item, _, leaf = lv.partition(":leaf")
                out.append((f"p{int(p):03d}", item, int(leaf)))
            return out
    raise KeyError(nn)


def load_ocr(item: str, leaf: int) -> tuple[list[dict], str]:
    unit = f"ia:{item}/{leaf:04d}"
    rec_file = RECORDS / "ia" / f"{item}.json"
    if rec_file.exists():
        rec = json.loads(rec_file.read_text(encoding="utf-8")).get(unit, {}).get("ocr")
        if rec:
            h = rec["output"].split(":", 1)[1]
            p = XO / ".cache" / "artifacts" / "ocr" / h[:2] / f"{h}.json.gz"
            if p.exists():
                return json.loads(gzip.decompress(p.read_bytes())), f"record {rec['version']} {h[:12]}"
    p = XO / ".cache" / "ia" / item / f"leaf{leaf:04d}.ocr.json"
    return json.loads(p.read_text(encoding="utf-8")), "legacy ocr.json"


# -- the box graph

SPLIT = True    # fix 1: split an OCR line that runs across a column gutter
CONTEXT = True  # fix 2: settle ambiguous repeats by the clue's neighbours in its set


def split_line(x: dict) -> list[dict]:
    """'91 Work of fiction: 135 Before Pearl' -> two boxes, x shared out by characters.
    A split point is a 1-3 digit token after the first token, followed by a word that
    starts with a capital, a quote or a blank (not '2 wds.'). A wrong split is harmless:
    the walk joins the right-hand piece back on."""
    text = x["text"]
    toks = list(re.finditer(r"\S+", text))
    cuts = []
    for k in range(1, len(toks) - 1):
        if re.fullmatch(r"\d{1,3}", toks[k].group()) and re.match(r"[A-Z\"'_(“]", toks[k + 1].group()):
            cuts.append(toks[k].start())
    if not cuts:
        return [x]
    out, edges = [], [0] + cuts + [len(text)]
    w = x["x1"] - x["x0"]
    for a, b in zip(edges, edges[1:]):
        out.append({**x, "text": text[a:b].strip(), "x0": x["x0"] + w * a / len(text),
                    "x1": x["x0"] + w * b / len(text)})
    return out


class Page:
    def __init__(self, name, boxes):
        self.name = name
        self.b = []
        if SPLIT:
            boxes = [p for x in boxes for p in split_line(x)]
        for i, x in enumerate(boxes):
            t = norm(x["text"])
            if not t:
                continue
            self.b.append({"i": len(self.b), "text": x["text"], "n": t, "x0": x["x0"], "y0": x["y0"],
                           "x1": x["x1"], "y1": x["y1"], "h": x["y1"] - x["y0"], "page": name})
        for b in self.b:
            b["right"] = self._right(b)
            b["down"] = self._down(b)

    def _right(self, b):
        best = None
        for c in self.b:
            if c is b:
                continue
            ov = min(b["y1"], c["y1"]) - max(b["y0"], c["y0"])
            if ov < 0.5 * min(b["h"], c["h"]):
                continue
            gap = c["x0"] - b["x1"]
            if -0.2 * b["h"] < gap < 4 * b["h"] and (best is None or c["x0"] < best["x0"]):
                best = c
        return best

    def _down(self, b):
        best = None
        for c in self.b:
            if c is b or c["y0"] < b["y0"] + 0.4 * b["h"]:
                continue
            if c["y0"] - b["y1"] > 0.8 * b["h"]:
                continue
            if not (b["x0"] - 1.0 * b["h"] <= c["x0"] <= b["x0"] + 3 * b["h"]):
                continue
            key = (round(c["y0"] / (0.3 * b["h"])), abs(c["x0"] - b["x0"]))
            if best is None or key < best[0]:
                best = (key, c)
        return best[1] if best else None


def walk(start, offset, target, maxlen=8):
    """Best path from start (its text from offset) along right/down edges."""
    first = start["n"][offset:]
    best = (ratio(target, first), [start], first)
    stack = [([start], first, start)]
    while stack:
        path, got, rowstart = stack.pop()
        if len(path) >= maxlen or len(got) >= len(target) + 3:
            continue
        last = path[-1]
        for c, rs in ((last["right"], rowstart), (rowstart["down"], None)):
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
                L2 = min(len(t) - off, len(target))
                starts.append((s0, b, off, s0 * min(L2, 12)))
    # Rank by agreement times length matched, so a lone grid number ("24") does not
    # crowd out the clue line that starts the same way.
    starts.sort(key=lambda x: -x[3])
    out = []
    for s0, b, off, _ in starts[:k]:
        s, path, got = walk(b, off, target)
        out.append({"score": s, "path": path, "got": got, "offset": off})
    return out


def extend_remainder(cand, target, pages):
    """Column/page continuation: the path matched a prefix; find the rest elsewhere."""
    got = cand["got"]
    if cand["score"] >= HIGH or len(got) < 4 or len(target) - len(got) < 4:
        return cand
    if ratio(got, target[:len(got)]) < 0.8:
        return cand
    rest = target[len(got):]
    best = cand
    for c in candidates(rest, pages, k=5, exclude_numbered=True):
        if any(b in cand["path"] for b in c["path"]):
            continue
        g2 = got + c["got"]
        s = ratio(target, g2)
        if s > best["score"]:
            best = {"score": s, "path": cand["path"] + c["path"], "got": g2, "offset": cand["offset"],
                    "split": len(cand["path"])}
    return best


def segments(cand):
    """Boxes per page/column: break where the remainder search jumped."""
    path = cand["path"]
    cut = cand.get("split")
    parts = [path[:cut], path[cut:]] if cut else [path]
    out = []
    for part in parts:
        if not part:
            continue
        out.append({"page": part[0]["page"],
                    "box": [round(min(b["x0"] for b in part)), round(min(b["y0"] for b in part)),
                            round(max(b["x1"] for b in part)), round(max(b["y1"] for b in part))]})
    return out


def run(nn: str) -> dict:
    t0 = time.perf_counter()
    clues = parse_xd(H / "out" / f"{nn}.xd")
    pages, src = [], {}
    for name, item, leaf in puzzle_pages(nn):
        boxes, how = load_ocr(item, leaf)
        src[name] = f"{item} leaf{leaf} ({how})"
        pages.append(Page(name, boxes))
    t1 = time.perf_counter()
    allc = []
    for cl in clues:
        target = norm(cl["num"] + cl["text"])
        cl["target"] = target
        cs = []
        for c in candidates(target, pages):
            e = extend_remainder(c, target, pages)
            cs.append(e)
            if e is not c:
                cs.append(c)  # keep the unextended path too, in case the remainder's box is taken
        cs.sort(key=lambda c: -c["score"])
        cl["cands"] = cs
        for c in cs:
            allc.append((c["score"], cl["label"], c))
    allc.sort(key=lambda x: -x[0])
    if CONTEXT:
        # Pass 1: clues with one clear best candidate fix the places of their sets.
        anchor = {}
        for cl in clues:
            cs = cl["cands"]
            if cs and cs[0]["score"] >= HIGH:
                s0 = cs[0]["path"][0]
                alts = [a["score"] for a in cs[1:] if a["path"][0] is not s0]
                if not alts or cs[0]["score"] - max(alts) >= MARGIN:
                    anchor[cl["label"]] = s0
        order = {}
        for idx, cl in enumerate(clues):
            order.setdefault((cl["label"][0], cl["set"]), []).append(idx)

        def nearness(cl, c):
            """Distance from the candidate's start to the nearest anchored neighbours
            (previous and next clue of the same direction and set), page-aware."""
            seq = order[(cl["label"][0], cl["set"])]
            pos = seq.index(clues.index(cl))
            b, d = c["path"][0], 0.0
            for step in (-1, 1):
                j = pos + step
                while 0 <= j < len(seq) and clues[seq[j]]["label"] not in anchor:
                    j += step
                if not (0 <= j < len(seq)):
                    continue
                a = anchor[clues[seq[j]]["label"]]
                d += 1e6 if a["page"] != b["page"] else abs(a["x0"] - b["x0"]) + abs(a["y0"] - b["y0"])
            return d

        byl = {cl["label"]: cl for cl in clues}
        # Within a score tie (margin < MARGIN), the candidate nearer its neighbours goes first.
        allc = sorted(allc, key=lambda x: (-round(x[0] / MARGIN), nearness(byl[x[1]], x[2])))
    used, chosen = set(), {}
    for s, label, c in allc:
        if label in chosen:
            continue
        ids = {(b["page"], b["i"]) for b in c["path"]}
        if ids & used:
            continue
        used |= ids
        chosen[label] = c
    results = []
    for cl in clues:
        c = chosen.get(cl["label"])
        r = {"label": cl["label"], "set": cl["set"], "text": cl["text"]}
        if c is None:
            r.update(status="none", score=0.0, boxes=[], ocr="", margin=None)
        else:
            start = (c["path"][0]["page"], c["path"][0]["i"])
            alts = [a["score"] for a in cl["cands"] if (a["path"][0]["page"], a["path"][0]["i"]) != start]
            margin = c["score"] - max(alts) if alts else 1.0
            st = ("high" if c["score"] >= HIGH and margin >= MARGIN else
                  "doubtful" if c["score"] >= LOW else "none")
            ocr_text = " | ".join(b["text"] for b in c["path"])
            numm = re.match(r"\d+", c["got"])
            r.update(status=st, score=round(c["score"], 3), margin=round(margin, 3), boxes=segments(c),
                     ocr=ocr_text, ocr_norm=c["got"], target_norm=cl["target"], ocr_number=numm.group(0) if numm else None,
                     mid_box_start=c["offset"] > 0)
            if st == "none":
                r["boxes"] = []
        results.append(r)
    t2 = time.perf_counter()
    return {"nn": nn, "pages": src, "seconds_load": round(t1 - t0, 2), "seconds_align": round(t2 - t1, 2),
            "thresholds": {"high": HIGH, "low": LOW, "margin": MARGIN},
            "fixes": {"split_gutter_lines": SPLIT, "context_tiebreak": CONTEXT}, "clues": results}


if __name__ == "__main__":
    args = sys.argv[1:]
    out = OUT
    if "--v1" in args:  # the baseline: no line splitting, no context tie-break
        args.remove("--v1")
        SPLIT = CONTEXT = False
        out = OUT / "v1"
        out.mkdir(exist_ok=True)
    nns = args or [f"{i:02d}" for i in range(1, 13)]
    for nn in nns:
        res = run(nn)
        (out / f"{nn}.boxes.json").write_text(json.dumps(res, indent=1, ensure_ascii=False), encoding="utf-8")
        cnt = {k: sum(1 for c in res["clues"] if c["status"] == k) for k in ("high", "doubtful", "none")}
        print(nn, len(res["clues"]), cnt, res["seconds_load"], res["seconds_align"], flush=True)
