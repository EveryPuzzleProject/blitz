"""Grids a person drew: `rules/grids.tsv` in a publication repo, for grids the grid finder cannot see.

One row a grid: issue, scan, leaf, corners (JSON: [[x, y] top-left, top-right, bottom-right, bottom-left] in page
pixels), rows, cols, by, at, note. `by` names who drew it: a person, or an agent for one (e.g. "Claude for the
owner"); `at` when (an older file without the column still reads, with `at` empty). The drawer gives only where the
grid is and how many squares it has; its black squares come from the pixels, by xword-ocr's own
`grid_from_corners` (the pinned toolset), never typed. The pages step adds each drawn grid to its page like a found
one, with `from` naming the row (`drawn by <by>`), so every view says who drew it, when and why.

Made for the Afro-American's hand-ruled grids of 1924-25 (broken rules, no lattice for either of the finder's
passes); the owner chose to draw them rather than teach the finder (2026-12-13).
"""
from __future__ import annotations

import csv
import json
import os
import subprocess
import tempfile
from pathlib import Path

from ..run import folder as F

COLUMNS = ("issue", "scan", "leaf", "corners", "rows", "cols", "by", "at", "note")

# Run by the pinned xword-ocr's python: the cells of each drawn grid, from the pixels.
_CELLS = r"""
import json, sys
import numpy as np
from xword_ocr.grid import grid_from_corners
jobs = json.load(open(sys.argv[1], encoding="utf-8"))
out = {}
for j in jobs:
    g = grid_from_corners(j["image"], j["corners"], j["rows"], j["cols"])
    q = np.asarray(g.quad, dtype=float)
    out[j["key"]] = {"rows": int(g.rows), "cols": int(g.cols),
                     "quad": [[round(float(x), 1), round(float(y), 1)] for x, y in q],
                     "box": [round(float(q[:, 0].min())), round(float(q[:, 1].min())),
                             round(float(q[:, 0].max())), round(float(q[:, 1].max()))],
                     "cells": ["".join(r) for r in g.cells], "filled": bool(g.has_letters),
                     "pitch": round(float(g.pitch), 1)}
json.dump(out, open(sys.argv[2], "w", encoding="utf-8"))
"""


def rows_of(repo: Path) -> list[dict]:
    """rules/grids.tsv's rows ([] with no file)."""
    f = Path(repo) / "rules" / "grids.tsv"
    if not f.exists():
        return []
    with open(f, encoding="utf-8") as fh:
        out = []
        for r in csv.DictReader(fh, delimiter="\t"):
            out.append({**r, "leaf": int(r["leaf"]), "rows": int(r["rows"]), "cols": int(r["cols"]),
                        "corners": json.loads(r["corners"]), "by": (r.get("by") or "").strip(), "at": (r.get("at") or "").strip()})
        return out


def key(r: dict) -> str:
    return f"{r['scan']}/{r['leaf']}/{json.dumps(r['corners'])}/{r['rows']}x{r['cols']}"


def image_of(folder: Path, scan: str, leaf: int) -> Path:
    """A page folder's image for a scan (its pages.tsv: file, issue): leaf n is the scan's n-th row."""
    with open(Path(folder) / "pages.tsv", encoding="utf-8") as fh:
        files = [r["file"] for r in csv.DictReader(fh, delimiter="\t") if r["issue"] == scan]
    if leaf >= len(files):
        raise FileNotFoundError(f"{folder}/pages.tsv: no leaf {leaf} for {scan}")
    return Path(folder) / files[leaf]


def code_of(xword_ocr: Path) -> str:
    """The xword-ocr code that reads a drawn grid's squares: its stamp (`xword-ocr==1.1.0`, or with `+g<sha>` for a
    checkout that is not the release), else its version."""
    from .. import toolset
    st = toolset.stamp_of(Path(xword_ocr))
    return st.get("stamp") or f"xword-ocr=={toolset.version_of(Path(xword_ocr))}"


def cells(repo: Path, run: Path, folder: Path | None, xword_ocr: Path, code: str | None = None) -> dict[str, dict]:
    """{key: grid} for every drawn row, from run/pages/drawn.json where it stands (same row, same image, read by the
    same xword-ocr code and the same grid settings), else made by the pinned xword-ocr and kept there with the code
    and the publication's grid settings (rules/harvest.json `grid`, toolset.grid_settings) that made it. A new
    release, or a changed setting, reads its squares again (an entry from before `code` was recorded is read again
    once)."""
    from .. import toolset
    rules = toolset.repo_rules(repo)
    settings = toolset.grid_settings(rules)
    rows = rows_of(repo)
    if not rows:
        return {}
    if folder is None:
        raise SystemExit("rules/grids.tsv: drawn grids need the page folder (rules scans.folder or --folder)")
    store = Path(run) / "pages" / "drawn.json"
    code = code or code_of(xword_ocr)
    have = json.loads(store.read_text(encoding="utf-8")) if store.exists() else {}
    jobs, out = [], {}
    for r in rows:
        img = image_of(folder, r["scan"], r["leaf"])
        k, sha = key(r), F.sha(img)
        if k in have and have[k].get("image") == sha and have[k].get("code") == code \
                and (have[k].get("settings") or {}) == settings:
            out[k] = have[k]
            continue
        jobs.append({"key": k, "image": str(img), "corners": r["corners"], "rows": r["rows"], "cols": r["cols"], "sha": sha})
    if jobs:
        with tempfile.TemporaryDirectory() as td:
            jf, of, sf = Path(td) / "jobs.json", Path(td) / "out.json", Path(td) / "cells.py"
            jf.write_text(json.dumps(jobs), encoding="utf-8")
            sf.write_text(_CELLS, encoding="utf-8")
            subprocess.run(["uv", "run", "--project", str(xword_ocr), "python", str(sf), str(jf), str(of)], check=True,
                           env=toolset.grid_env(rules, {**os.environ, "PYTHONUTF8": "1"}))
            made = json.loads(of.read_text(encoding="utf-8"))
        for j in jobs:
            out[j["key"]] = {**made[j["key"]], "image": j["sha"], "code": code, **({"settings": settings} if settings else {})}
        store.parent.mkdir(parents=True, exist_ok=True)
        store.write_text(json.dumps({**have, **out}, indent=1), encoding="utf-8", newline="\n")
    return out


def drawn_from(r: dict) -> str:
    """A drawn grid's `from`: who drew it (the row's `by`, never assumed to be a person), when, and the row's note."""
    when = f", {r['at']}" if r.get("at") else ""
    return f"drawn by {r.get('by') or 'someone not named'} (rules/grids.tsv{when}: {r.get('note', '')})"


def for_page(rows: list[dict], made: dict[str, dict], scan: str, leaf: int) -> list[dict]:
    """The drawn grids of one page, as page-scan grid records (`from` names the row)."""
    out = []
    for r in rows:
        if r["scan"] != scan or r["leaf"] != leaf or key(r) not in made:
            continue
        g = made[key(r)]
        out.append({**{k: g[k] for k in ("rows", "cols", "quad", "box", "cells", "filled", "pitch")}, "offset": None,
                    "from": drawn_from(r)})
    return out
