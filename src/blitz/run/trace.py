"""Trace: a box on the page for every clue, header and square of the readings. Writes trace.json.

The boxes are xword-ocr's `trace` tool (moved there from here in rethink slice 4; xword-ocr src/xword_ocr/trace.py
has the method, the B§4c aligner, and the tightness rules: tight, loose, page). This step builds the tool's
request from the folder (the voting readings' clues and headers in printed order, the puzzle's text pages, its
grid and its grid and solution pages), runs the pinned release (toolset.py), and writes trace.json: the tool's
values and squares, with what they were made from (inputs), the counts, and the toolset that made them.

A new toolset (another stamp) traces again, but trace.json is written only when what it records about the page
(OUTPUT: values, squares, pages, counts) or what it was made from (MADE_FROM, inputs) differs. When they are the same,
trace.json stays byte for byte and trace_recheck.json records the newer toolset's look (which toolset, when), with a
log line, so checks and decide, which read trace.json, stay standing (settled puzzles too), and that toolset is not
run on the puzzle again (made_by()).

Difficulty (trace/3): the marks (★★★) are printed on the title line, after the title, and are not text the OCR reads
as letters (it reads them as `*`, or not at all). So Difficulty is asked for `within` the Title, as Author is within
Byline. When the tool gives it no box of its own, this step gives it the Title's box (difficulty()), and says so in
the value's `from`: `tight` when the Title's OCR line holds marks after the title's own text, else `loose` (the marks
are near the title but were not seen in its line). Never nothing, while the Title has a box.

The key's place (trace/4): a solution page with no area recorded (puzzle.json pages[].area: the World's keys, printed a
week later in another paper, are located by page, not by box) gets the key finder's pattern fit (xword-ocr fit-keys:
the readings' black squares fitted onto the whole page). A fit within the finder's near-miss limit is given to the
tool as the page's area, so the key's squares get boxes (loose: the area divided evenly), and trace.json's
squares.solution records the fit (its box, the squares it gets wrong, the limit, the record). A fit beyond the limit, or
none, is recorded with why, and the squares stay page only: the page shows the whole solution page then.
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

VERSION = "trace/4"  # 4: a solution page with no area gets the key finder's pattern fit (key_fit()).
# 3: 3: Difficulty asked within the Title, with the Title's box when it has none. Not bumped for ^Printed labels
# (traced with their clue and given its box): a request without them is unchanged, so no earlier trace is stale. The tool's own
# version string is in trace.json's `version`; this one is `request`
CARRIED = ("trace/3",)  # earlier requests a trace/4 is carried on from, unrun, when it needs no key fit (carry())
KEY_FIT = "key_fit.json"  # a person's (or a session's) look at the key fit, in the puzzle folder: {"rejected": {...}}
RECHECK = "trace_recheck.json"  # a newer toolset's re-trace that found the page's boxes the same (recheck())
# what trace.json records about the page: a re-trace by a newer toolset that gives these the same, from the same
# request, readings, inputs and grid settings (MADE_FROM), keeps the standing trace.json. Not compared: the stamps
# (toolset, version, made, seconds, tool) and carried_from, which say what made the file, not what the page holds.
OUTPUT = ("values", "squares", "pages", "counts")
MADE_FROM = ("request", "readings", "grid_settings")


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


def pattern(grid: list[str]) -> list[str]:
    """A reading's grid as fit-keys takes it: '#' for a black square, '.' for any other (a letter, '?', or a square
    outside the shape: a World diamond's corners are blank paper, as a white square's is in the fit)."""
    return ["".join("#" if ch == "#" else "." for ch in row) for row in grid]


FIT_PITCH = (12, 80)   # the cell sizes, in full-scan pixels, the fit tries (xword-ocr fit-keys' own defaults), unless the
# publication's run rules say its keys' squares are smaller (rules/run.json key_fit.pitch: a fit at another size is
# some other figure, a cartoon or a heading)


def needs_fit(req: dict) -> bool:
    """Whether the request has a solution page with no area and a grid to fit: the only case trace/4 differs from 3."""
    pg = next((x for x in req["squares"]["pages"] if x["role"] == "solution"), None)
    return bool(pg and not pg.get("area") and pattern(req["squares"]["grid"]))


def rejection(puzzle: Path, rec: dict) -> dict | None:
    """The puzzle's recorded rejection of its key fit (key_fit.json), when it names this fit's record."""
    r = (F.load(puzzle, KEY_FIT) or {}).get("rejected")
    return r if r and r.get("record") == rec.get("record") else None


def key_fit(req: dict, records: Path, cache: Path, xword_ocr: Path, fit=None, pitch=FIT_PITCH, puzzle: Path | None = None,
            grid: dict | None = None) -> dict:
    """The pattern fit for the request's solution page when it has no area, in place: the page gets the fit's box as
    its area when the fit is within the limit. Returns {"solution": the fit as recorded}, or {} when there is nothing
    to fit (no solution page, an area already, no black square to fit). fit: stands in for run_fit (tests). grid: the
    publication's grid settings run() worked out (grid_settings), the fit's environment."""
    pg = next((x for x in req["squares"]["pages"] if x["role"] == "solution"), None)
    cells = pattern(req["squares"]["grid"])
    if not pg or pg.get("area") or not cells:
        return {}
    if not any("#" in r for r in cells):   # the World's shapes drawn by squares left out: nothing black to fit
        return {"solution": {"found": False, "squares": sum(len(r) for r in cells),
                             "why": "the readings' grid has no black squares (its shape is made by squares left out, "
                                    "'_'), and the key finder's pattern fit places black squares: not fitted"}}
    job = {"id": "solution", "item": pg["scan"], "leaf": pg["leaf"], "cells": cells,
           "min_pitch": pitch[0], "max_pitch": pitch[1]}
    f = (fit or (lambda *a: run_fit(*a, grid=grid)))([job], records, cache, xword_ocr)["solution"]
    rec = {k: f.get(k) for k in ("found", "mismatches", "near_limit", "box", "pitch", "lettered", "record", "version")
           if f.get(k) is not None}
    rec["squares"], rec["pitch_tried"] = sum(len(r) for r in cells), list(pitch)
    if f.get("error"):
        rec["why"] = f"the fit failed: {f['error']}"
    elif not f.get("found"):
        rec["why"] = "the fit placed the black squares nowhere on the page"
    elif f["mismatches"] > f["near_limit"]:
        rec["why"] = (f"the best place the fit found gets {f['mismatches']} of {rec['squares']} squares wrong, more than "
                      f"the finder's limit of {f['near_limit']}: not the key")
    elif puzzle is not None and (r := rejection(puzzle, rec)):
        rec["rejected"] = r
        rec["why"] = (f"the fit was rejected by eye by {r.get('by', 'someone')}, {r.get('when', '')}"
                      + (f": {r['why']}" if r.get("why") else ""))
    else:
        pg["area"] = list(f["box"])
        rec["used"] = True
    return {"solution": rec}


def grid_settings(puzzle: Path) -> dict:
    """The publication's grid settings (rules/harvest.json `grid`, toolset.grid_settings) of the repo a puzzle folder is
    in (resolved: a name relative to puzzles/ works). run() works it out once and passes that one value to the tools:
    what trace's tools were run with (toolset.grid_env), recorded in trace.json as `grid_settings` ({} not written), so
    a changed rule (the World's grid.shaded_blocks turned on) traces again. Only those settings, not the whole rules
    file: an edit to another harvest rule leaves the trace standing."""
    return toolset.grid_settings(toolset.repo_rules(Path(puzzle).resolve().parent.parent))


def carry(was: dict, inputs: dict, req: dict, ns: list[str], stamp: str, puzzle: Path | None = None,
          grid: dict | None = None) -> dict | None:
    """A trace made by an earlier request (CARRIED) carried on as this one, without running the tool, when nothing it
    read has changed and the new request adds nothing to it (no key fit needed): the squares get their bounds (bounds()),
    the only other change trace/4 makes. None when it must be traced again."""
    old = lambda d: {k: v for k, v in d.items() if k not in (F.RUN_RULES, KEY_FIT)}
    if not (was and was.get("request") in CARRIED and was.get("toolset") == stamp and was.get("readings") == ns
            and (was.get("grid_settings") or {}) == (grid or {})
            and (F.inputs_stand(puzzle, old(was.get("inputs") or {}), old(inputs)) if puzzle is not None
                 else old(was.get("inputs") or {}) == old(inputs)) and not needs_fit(req)):
        return None
    out = dict(was, request=VERSION, inputs=inputs, carried_from=was["request"])
    if puzzle is not None:
        pinned_from(out["squares"], F.load(puzzle, "puzzle.json") or {})
    bounds(out["squares"])
    return out


def made_by(puzzle: Path, was: dict | None) -> set:
    """The toolsets the standing trace.json stands for: the one that made it, and the latest one that traced it again
    and found the same boxes (RECHECK, while it is of this trace.json, the same text hash)."""
    if not was:
        return set()
    out = {was.get("toolset")}
    rc = F.load(puzzle, RECHECK)
    if rc and rc.get("trace") == F.input_sha(puzzle, "trace.json") and rc.get("rechecks"):
        out.add(rc["rechecks"][-1].get("toolset"))
    return out - {None}


def same_page(puzzle: Path, was: dict | None, out: dict) -> bool:
    """Whether a new trace says the same about the page as the standing one (OUTPUT), made from the same things
    (MADE_FROM, and inputs that stand): the stamps aside."""
    return bool(was) and all(was.get(k) == out.get(k) for k in OUTPUT + MADE_FROM) and F.inputs_stand(
        puzzle, was.get("inputs") or {}, out["inputs"])


def recheck(puzzle: Path, was: dict, out: dict) -> None:
    """Record that a newer toolset traced the puzzle again and found the same boxes: trace.json stays as it was, byte
    for byte (so checks and decide, which read it, stay standing, settled puzzles too), and RECHECK says which
    toolset looked and when, so that toolset does not trace it again (made_by)."""
    sha = F.input_sha(puzzle, "trace.json")
    rc = F.load(puzzle, RECHECK) or {}
    if rc.get("trace") != sha:
        rc = {}
    rc = {"format": "trace-recheck/1", "of": "trace.json", "trace": sha, "made_by": was.get("toolset"),
          "compared": list(OUTPUT), "rechecks": (rc.get("rechecks") or []) + [
              {"toolset": out["toolset"], "version": out["version"], "request": out["request"], "at": out["made"],
               "seconds": out["seconds"], "tool": F.TOOL}]}
    F.save(puzzle, RECHECK, rc)
    F.log(puzzle, "trace", f"traced again by {out['toolset']} ({out['version']}): the same boxes as "
          f"{was.get('toolset')} found (values, squares, pages), so trace.json stands as it was ({RECHECK})")


def tool_env(grid: dict | None, records: Path) -> dict:
    """The environment for trace's xword-ocr calls: the grid settings run() records in trace.json (grid), so what the
    tool ran with and what the trace says are one value; read from the repo of records only when none is given."""
    rules = {"grid": grid} if grid is not None else toolset.repo_rules(toolset.records_repo(records))
    return toolset.grid_env(rules, {**os.environ, "PYTHONIOENCODING": "utf-8"})


def run_fit(jobs: list[dict], records: Path, cache: Path, xword_ocr: Path, grid: dict | None = None) -> dict:
    """xword-ocr fit-keys over jobs with the pinned release's code, on a CUDA GPU when it has its gpu extra
    (harvest/pair.py): {job id: fit}. grid: the publication's grid settings (tool_env)."""
    from ..harvest.pair import gpu_extra
    xo = Path(xword_ocr) if xword_ocr else toolset.pinned(None)
    extra = ("--extra", "gpu") if gpu_extra(xo) else ()
    with tempfile.TemporaryDirectory() as td:
        jf, out = Path(td) / "jobs.json", Path(td) / "fits.json"
        jf.write_text(json.dumps(jobs), encoding="utf-8")
        args = toolset.command(xo, "--records", str(records), "fit-keys", str(jf), "--out", str(out), "--cache", str(cache),
                               extra=extra)
        for _ in range(2):   # once more on a failure: a GPU busy with another job fails the call now and then
            p = subprocess.run(args, check=False, capture_output=True, text=True, encoding="utf-8", errors="replace",
                               env=tool_env(grid, records))
            if p.returncode == 0 and out.exists():
                return {f["id"]: f for f in json.loads(out.read_text(encoding="utf-8"))["fits"]}
        raise RuntimeError(f"xword-ocr fit-keys failed (exit {p.returncode}): {(p.stderr or p.stdout)[-2000:]}")


def fitted(squares: dict, fits: dict) -> None:
    """Record each fit on its squares entry, in place: what the fit found, and, where its box was used, the area and
    where the squares' boxes came from (the tool names puzzle.json's area, which this was not). Where the tool found
    the grid itself (tight: the finder's lattice, every black square in place), its boxes stand and the fit is unused."""
    for role, f in fits.items():
        sq = squares.get(role)
        if sq is None:
            continue
        sq["fit"] = f
        said = (f"the key finder's pattern fit ({f.get('version', 'keyfit')}): the readings' black squares fitted onto the "
                f"page, {f.get('mismatches')} of {f.get('squares')} squares wrong (limit {f.get('near_limit')})")
        if f.get("used") and sq.get("tightness") == "tight":
            f["used"] = False
            f["why"] = "not needed: the grid finder's lattice fits the readings exactly, and its squares' boxes are used"
        elif f.get("used") and sq.get("tightness") == "loose":
            sq["area"] = f["box"]
            sq["from"] = said + "; its box divided evenly into squares"
        elif not f.get("used"):
            sq["why"] = (sq.get("why", "") + "; " if sq.get("why") else "") + f["why"]



FINDERS_OUTLINE = "the key finder's outline (puzzle.json pages[].area)"


def pinned_from(squares: dict, p: dict) -> None:
    """A key whose area a person pinned (rules/pins.tsv; pair's `area_from` "pinned in rules/pins.tsv") is traced in
    that area, in place. xword-ocr's trace takes any grid on the page whose black squares match the readings exactly
    before it looks at the area, so a twin grid elsewhere on the page (GAMES October 1992 leaf 44: the solver's
    handwritten grid under the printed key) would win over the pin. A finder grid stands only when its squares lie
    inside the pinned box; else the pinned box is divided evenly. Either way the words name the pin and say that the
    key's black squares were not compared with the grid's within that box (no key fit limited to a box exists yet: an
    xword-ocr feature), so a pin on the wrong key does not read as checked."""
    for role, sq in squares.items():
        pg = next((g for g in p.get("pages") or [] if g.get("role") == role), None)
        if not (pg and str(pg.get("area_from", "")).startswith("pinned") and pg.get("area") and isinstance(sq, dict)):
            continue
        area, cells = pg["area"], sq.get("cells") or {}
        if not cells:
            continue
        pin = f"the area pinned in rules/pins.tsv ({pg.get('how') or pg['area_from']})"
        said = str(sq.get("from", ""))
        if said.startswith(PINNED) or said.endswith(f"the grid lies inside {pin}"):
            continue   # already traced in its pin (a carried trace, or pinned_from run twice): its words stand
        if sq.get("tightness") == "tight" and inside(cells.values(), area):
            sq["from"] = f"{sq.get('from', '')}; the grid lies inside {pin}"
            continue
        rows = max(int(k[1:].split("c")[0]) for k in cells)
        cols = max(int(k.split("c")[1]) for k in cells)
        was = sq.get("from", "")
        sq.update({"tightness": "loose", "black_mismatches": None, "cells": even_boxes(area, rows, cols),
                   "from": f"{pin}, divided evenly; {PIN_UNCHECKED}"
                   + ("" if was.startswith(FINDERS_OUTLINE) else f" (not used, outside the pinned box: {was})")})
        sq.pop("area", None)
        sq.pop("bounds", None)


PINNED = "the area pinned in rules/pins.tsv"
PIN_UNCHECKED = ("its black squares were not compared with the grid's within the pinned box (no key fit limited to a box "
                 "yet), so a pin on the wrong key would not show here")


def inside(boxes, area: list[int], slack: float = 0.02) -> bool:
    """Every box lies within area, give or take a small share of the area's size."""
    x0, y0, x1, y1 = area
    dx, dy = (x1 - x0) * slack, (y1 - y0) * slack
    return all(b[0] >= x0 - dx and b[1] >= y0 - dy and b[2] <= x1 + dx and b[3] <= y1 + dy for b in boxes)


def even_boxes(area: list[int], rows: int, cols: int) -> dict[str, list[int]]:
    """xword-ocr trace's even division of an area into squares (xword_ocr.trace.even_boxes in 1.1.0): the same numbers."""
    x0, y0, x1, y1 = area
    cw, ch = (x1 - x0) / cols, (y1 - y0) / rows
    return {f"r{r + 1}c{c + 1}": [round(x0 + c * cw), round(y0 + r * ch), round(x0 + (c + 1) * cw), round(y0 + (r + 1) * ch)]
            for r in range(rows) for c in range(cols)}



def bounds(squares: dict) -> None:
    """Give each squares entry with boxes and no area the bounds of its squares' boxes, in place: the figure's box,
    which the page draws (it computes no box of its own)."""
    for sq in squares.values():
        cells = (sq or {}).get("cells") or {}
        if cells and not sq.get("area"):
            bs = list(cells.values())
            sq["area"] = [min(b[0] for b in bs), min(b[1] for b in bs), max(b[2] for b in bs), max(b[3] for b in bs)]
            sq["area_from"] = "the bounds of its squares' boxes"


def store_for(cache: Path, store: Path | str | None = None) -> Path:
    """xword-ocr's artifact store: the one given (--store), else the artifacts folder beside the image cache, xword-ocr's
    own default, where it keeps the artifacts of the stages run with --cache alone (harvest scan and pair). blitz drive
    and blitz puzzle both take it from here, so a run over another cache traces against the store its harvest wrote
    (the Tribune first look, 2026-12-14: a fixed ~/Projects/xword-ocr/.cache/artifacts found no page OCR)."""
    return Path(store) if store else Path(cache).parent / "artifacts"


def run_tool(req: dict, records: Path, store: Path, cache: Path, xword_ocr: Path | None = None,
             grid: dict | None = None) -> dict:
    """xword-ocr trace on a request, with the pinned release's code (xword_ocr: a checkout run() has pinned): its
    trace-result/1. grid: the publication's grid settings (tool_env)."""
    xo = Path(xword_ocr) if xword_ocr else toolset.pinned(None)
    with tempfile.TemporaryDirectory() as td:
        rq, out = Path(td) / "request.json", Path(td) / "result.json"
        rq.write_text(json.dumps(req, ensure_ascii=False), encoding="utf-8")
        args = toolset.command(xo, "--records", str(records), "trace", str(rq), "--out", str(out), "--cache", str(cache),
                               "--store", str(store))
        p = subprocess.run(args, check=False, capture_output=True, text=True, encoding="utf-8", errors="replace",
                           env=tool_env(grid, records))
        if p.returncode != 0 or not out.exists():
            raise RuntimeError(f"xword-ocr trace failed: {(p.stderr or p.stdout)[-2000:]}")
        return json.loads(out.read_text(encoding="utf-8"))


def run(puzzle: Path, records: Path, store: Path, legacy: Path, xword_ocr: Path | None = None, tool=None, fit=None) -> dict:
    """records: the publication repo's pipeline/ folder (its pipeline/ia is taken as it too). tool: stands in for
    run_tool, fit for run_fit (tests; with tool and no fit, no fit is run)."""
    t0 = time.perf_counter()
    records = Path(records)
    if records.name in ("ia", "scan"):
        records = records.parent
    req, order, ns = request(puzzle)
    inputs = F.inputs(puzzle, [f"readings/{n}.xd" for n in ns] + [F.PAGES, F.RUN_RULES]
                      + ([KEY_FIT] if (Path(puzzle) / KEY_FIT).exists() else []))
    was = F.load(puzzle, "trace.json")
    grid = grid_settings(puzzle)
    if tool is None:
        xo = toolset.pinned(xword_ocr)
        stamp = toolset.stamp_of(xo).get("stamp")
        # run once: the same readings and pages, traced by the same code, are not traced again
        if (was and stamp and stamp in made_by(puzzle, was) and F.inputs_stand(puzzle, was.get("inputs") or {}, inputs)
                and was.get("readings") == ns and (was.get("grid_settings") or {}) == grid
                and was.get("request") == VERSION):
            return was
        if (c := carry(was, inputs, req, ns, stamp, puzzle, grid)):
            F.save(puzzle, "trace.json", c)
            F.log(puzzle, "trace", f"carried on from {c['carried_from']} as {VERSION}: no key fit needed, nothing it read changed")
            return c
        xword_ocr = xo
    pitch = tuple((F.run_rules(puzzle).get("key_fit") or {}).get("pitch") or FIT_PITCH)
    fits = key_fit(req, records, legacy, xword_ocr, fit, pitch, puzzle, grid) if (fit or tool is None) else {}
    # the one grid value: the environment the tools run with is the one trace.json records
    res = (tool or (lambda *a: run_tool(*a, grid=grid)))(req, records, store, legacy, xword_ocr)
    values, squares = res["values"], res["squares"]
    fitted(squares, fits)
    pinned_from(squares, F.load(puzzle, "puzzle.json") or {})
    bounds(squares)
    difficulty(values)
    labels(values, puzzle, ns)
    clue_ids = [f"clue:{k}" for k in order]
    count = lambda ids: {t: sum(1 for i in ids if values[i]["tightness"] == t) for t in ("tight", "loose", "page")}
    out = {"format": "trace/1", "tool": F.TOOL, "toolset": res["tool"], "version": res["version"], "request": VERSION,
           "made": F.now(),
           "readings": ns, "inputs": inputs, **({"grid_settings": grid} if grid else {}),
           "pages": res["pages"], "counts": {"clues": count(clue_ids), "headers": count([i for i in values if i.startswith("header:")]),
                                             "squares": {k: v["tightness"] for k, v in squares.items()}},
           "seconds": round(time.perf_counter() - t0, 2), "values": values, "squares": squares}
    if same_page(puzzle, was, out):
        # traced again, and the page's boxes are the same: the file stays as it was, byte for byte. By another
        # toolset (a new stamp), the re-check is recorded beside it (recheck()), so nothing downstream goes stale.
        if (was.get("toolset"), was.get("version")) != (out["toolset"], out["version"]):
            recheck(puzzle, was, out)
        return was
    F.save(puzzle, "trace.json", out)
    (Path(puzzle) / RECHECK).unlink(missing_ok=True)   # of the trace.json just replaced
    c = out["counts"]["clues"]
    F.log(puzzle, "trace", f"clues tight {c['tight']}, loose {c['loose']}, page only {c['page']}; squares "
          + ", ".join(f"{k} {v}" for k, v in out["counts"]["squares"].items()) + f" ({res['tool']})")
    return out
