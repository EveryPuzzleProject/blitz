"""Trace: a box on the page for every clue, header and square of the readings. Writes trace.json.

The boxes are xword-ocr's `trace` tool (moved there from here in rethink slice 4; xword-ocr src/xword_ocr/trace.py
has the method, the B§4c aligner, and the tightness rules: tight, loose, page). This step builds the tool's
request from the folder (the voting readings' clues and headers in printed order, the puzzle's text pages, its
grid and its grid and solution pages), runs the pinned release (toolset.py), and writes trace.json: the tool's
values and squares, with what they were made from (inputs), the counts, and the toolset that made them.

Difficulty (trace/3): the marks (★★★) are printed on the title line, after the title, and are not text the OCR reads
as letters (it reads them as `*`, or not at all). So Difficulty is asked for `within` the Title, as Author is within
Byline. When the tool gives it no box of its own, this step gives it the Title's box (difficulty()), and says so in
the value's `from`: `tight` when the Title's OCR line holds marks after the title's own text, else `loose` (the marks
are near the title but were not seen in its line). Never nothing, while the Title has a box.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import tempfile
import time
from pathlib import Path

from .. import toolset
from . import folder as F

VERSION = "trace/3"  # 3: Difficulty asked within the Title, with the Title's box when it has none. Not bumped for ^Printed labels
# (traced with their clue and given its box): a request without them is unchanged, so no earlier trace is stale. The tool's own
# version string is in trace.json's `version`; this one is `request`


def request(puzzle: Path) -> tuple[dict, list[str], dict]:
    """The tool's trace-request/1 for a folder, the clue ids in printed order, and the voting readings."""
    p = F.load(puzzle, "puzzle.json")
    ns = F.voting(puzzle)
    xs = {n: F.parse_xd((puzzle / "readings" / f"{n}.xd").read_text(encoding="utf-8")) for n in ns}
    order, texts, groups = [], {}, {}
    for n in ns:
        for k in xs[n]["order"]:
            c = xs[n]["clues"][k]
            if c["set"] == LABEL:
                continue   # a printed label is not a line of its own: it is traced as the start of its clue's line
            if k not in texts:
                order.append(k)
                texts[k], groups[k] = [], f"{c['dir']}^{c['set']}"
            label = (xs[n]["clues"].get(F.clue_key(c["dir"], c["num"], LABEL)) or {}).get("text") if not c["set"] else None
            t = f"{label or c['num']} {c['text']}"
            if t not in texts[k]:
                texts[k].append(t)
    items = [{"id": f"clue:{k}", "group": groups[k], "texts": texts[k]} for k in order]
    for h in F.HEADERS:
        vals = [xs[n]["headers"][h] for n in ns if xs[n]["headers"].get(h)]
        if vals:
            it = {"id": f"header:{h}", "group": f"header:{h}", "texts": list(dict.fromkeys(vals))}
            if h == "Author":
                it["within"] = "header:Byline"  # an Author printed inside the Byline shares its box
            if h == "Difficulty":
                it["within"] = "header:Title"  # the marks are printed on the title line, after the title
            items.append(it)
    pages = [{"scan": pg["scan"], "leaf": pg["leaf"]} for pg in p["pages"] if pg["role"] in ("grid", "clues", "continuation")]
    grid = next((xs[n]["grid"] for n in ns if xs[n]["grid"]), [])
    sq = [{k: pg[k] for k in ("role", "scan", "leaf", "area") if k in pg} for pg in p["pages"] if pg["role"] in ("grid", "solution")]
    return {"format": "trace-request/1", "items": items, "pages": pages, "squares": {"grid": grid, "pages": sq}}, order, ns


LABEL = "Printed"   # a clue's label as printed, where the paper numbered otherwise (design/xd-fields.md: the World's "1-2")


def labels(values: dict, puzzle: Path, ns: list[int]) -> None:
    """Give each `^Printed` label (design/xd-fields.md) its clue's box, in place: the label is printed at the start of
    the clue's line, and the clue was traced with it (request()). A puzzle with no such labels is left as it is."""
    for n in ns:
        x = F.parse_xd((puzzle / "readings" / f"{n}.xd").read_text(encoding="utf-8"))
        for k, c in x["clues"].items():
            vid, of = f"clue:{k}", f"clue:{F.clue_key(c['dir'], c['num'])}"
            if c["set"] != LABEL or vid in values or of not in values:
                continue
            values[vid] = {**{a: b for a, b in values[of].items() if a != "from"}, "within": of,
                           "from": f"the line of {of.split(':', 1)[1]}: the printed label is at its start"}


MARKS = re.compile(r"[*★☆✩✪✫✬✭✮✯]")


def difficulty(values: dict) -> None:
    """Give header:Difficulty the Title's box when the tool found none for it (the module's doc), in place."""
    d, t = values.get("header:Difficulty"), values.get("header:Title")
    if not d or d.get("tightness") in ("tight", "loose") or not t or not t.get("boxes"):
        return
    ocr, said = t.get("ocr") or "", t.get("aligned_text") or ""
    # the marks the OCR read on the title's line, after the title's own text (the text it was aligned to)
    tail = ocr.replace(" | ", " ")
    k = _end_of(tail, said)
    marks = "".join(MARKS.findall(tail[k:])) if k is not None else ""
    seen = bool(marks)
    d.pop("pages", None)
    d.update(tightness=t["tightness"] if seen else "loose", boxes=[dict(b) for b in t["boxes"]], ocr=ocr,
             score=t.get("score"), within="header:Title",
             **{"from": (f"the Title's box: its OCR line has the marks “{marks}” after the title" if seen else
                         "the Title's box: the marks are printed on the title line, but its OCR did not read them")})


def _end_of(text: str, said: str) -> int | None:
    """Where the title's own text ends in its OCR line (letters and digits matched in order, case aside)."""
    want = [c.lower() for c in said if c.isalnum()]
    if not want:
        return None
    i = 0
    for k, c in enumerate(text):
        if c.isalnum() and c.lower() == want[i]:
            i += 1
            if i == len(want):
                return k + 1
    return None


def run_tool(req: dict, records: Path, store: Path, cache: Path, xword_ocr: Path | None = None) -> dict:
    """xword-ocr trace on a request, with the pinned release's code (xword_ocr: a checkout run() has pinned): its
    trace-result/1."""
    xo = Path(xword_ocr) if xword_ocr else toolset.pinned(None)
    with tempfile.TemporaryDirectory() as td:
        rq, out = Path(td) / "request.json", Path(td) / "result.json"
        rq.write_text(json.dumps(req, ensure_ascii=False), encoding="utf-8")
        args = toolset.command(xo, "--records", str(records), "trace", str(rq), "--out", str(out), "--cache", str(cache),
                               "--store", str(store))
        p = subprocess.run(args, check=False, capture_output=True, text=True, encoding="utf-8", errors="replace",
                           env={**os.environ, "PYTHONIOENCODING": "utf-8"})
        if p.returncode != 0 or not out.exists():
            raise RuntimeError(f"xword-ocr trace failed: {(p.stderr or p.stdout)[-2000:]}")
        return json.loads(out.read_text(encoding="utf-8"))


def run(puzzle: Path, records: Path, store: Path, legacy: Path, xword_ocr: Path | None = None, tool=None) -> dict:
    """records: the publication repo's pipeline/ folder (its pipeline/ia is taken as it too). tool: stands in for
    run_tool (tests)."""
    t0 = time.perf_counter()
    records = Path(records)
    if records.name in ("ia", "scan"):
        records = records.parent
    req, order, ns = request(puzzle)
    inputs = F.inputs(puzzle, [f"readings/{n}.xd" for n in ns] + [F.PAGES])
    was = F.load(puzzle, "trace.json")
    if tool is None:
        xo = toolset.pinned(xword_ocr)
        stamp = toolset.stamp_of(xo).get("stamp")
        # run once: the same readings and pages, traced by the same code, are not traced again
        if (was and stamp and was.get("toolset") == stamp and was.get("inputs") == inputs and was.get("readings") == ns
                and was.get("request") == VERSION):
            return was
        xword_ocr = xo
    res = (tool or run_tool)(req, records, store, legacy, xword_ocr)
    values, squares = res["values"], res["squares"]
    difficulty(values)
    labels(values, puzzle, ns)
    clue_ids = [f"clue:{k}" for k in order]
    count = lambda ids: {t: sum(1 for i in ids if values[i]["tightness"] == t) for t in ("tight", "loose", "page")}
    out = {"format": "trace/1", "tool": F.TOOL, "toolset": res["tool"], "version": res["version"], "request": VERSION,
           "made": F.now(),
           "readings": ns, "inputs": inputs,
           "pages": res["pages"], "counts": {"clues": count(clue_ids), "headers": count([i for i in values if i.startswith("header:")]),
                                             "squares": {k: v["tightness"] for k, v in squares.items()}},
           "seconds": round(time.perf_counter() - t0, 2), "values": values, "squares": squares}
    same = lambda d: {k: v for k, v in d.items() if k not in ("made", "seconds")}
    if was and same(was) == same(out):
        return was  # traced again (no stamp to go by), and nothing changed: the file stays as it was
    F.save(puzzle, "trace.json", out)
    c = out["counts"]["clues"]
    F.log(puzzle, "trace", f"clues tight {c['tight']}, loose {c['loose']}, page only {c['page']}; squares "
          + ", ".join(f"{k} {v}" for k, v in out["counts"]["squares"].items()) + f" ({res['tool']})")
    return out
