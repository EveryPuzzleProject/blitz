"""The GAMES 1980-82 link truth for slice 3: the old run's links after xword-ocr #88, one record a puzzle.

Sources: the old run's proof packets (xword-ocr harvests/games-8082/proof/run1-handsoff/<pid>/ocr.json:
`stages.pages` names the grid page, the clue page and the continued page; `answer_page` the key's page) and the
ship record (games pipeline/ship/games-1980-82.json: status and grade, e.g. deferred for cryptics,
not-a-crossword). Then games-truth-corrections.tsv: the known wrong links corrected first (an Easy Across shipped
as Hard, mixed or unlinked clue sets), and links found wrong while scoring, each with why and how it was seen.

There is no count of what was printed: recall is the owner's count of four issues (the count page).
"""
from __future__ import annotations

import csv
import json
from pathlib import Path

PROOF = Path.home() / "Projects" / "xword-ocr" / "harvests" / "games-8082" / "proof" / "run1-handsoff"
SHIP = Path.home() / "Projects" / "games" / "pipeline" / "ship" / "games-1980-82.json"
HERE = Path(__file__).resolve().parent
CORR = HERE / "games-truth-corrections.tsv"


def truth() -> dict[str, dict]:
    ship = {p["pid"]: p for p in json.loads(SHIP.read_text(encoding="utf-8"))["puzzles"]}
    out = {}
    for d in sorted(PROOF.iterdir()):
        f = d / "ocr.json"
        if not f.exists():
            continue
        o = json.loads(f.read_text(encoding="utf-8"))
        pg = o.get("stages", {}).get("pages", {})
        grid = pg.get("page.jpg")
        clue_pages = {tuple(grid)}
        for name in ("clue_page.jpg", "continued_page.jpg"):
            if name in pg:
                clue_pages.add(tuple(pg[name]))
        ans = o.get("answer_page") or {}
        s = ship.get(d.name, {})
        g = o.get("grid") or []
        out[d.name] = {"pid": d.name, "issue": o.get("issue_date"), "title": o.get("title", ""),
                       "size": f"{len(g)}x{len(g[0])}" if g else None, "grid": list(grid) if grid else None,
                       "clue_pages": sorted(map(list, clue_pages)), "clue_pages_raw": sorted(map(list, clue_pages)),
                       "solution": [ans["scan"], int(ans["leaf"])] if ans.get("scan") else None,
                       "status": s.get("status"), "grade": s.get("grade"), "corrections": []}
    if CORR.exists():
        with open(CORR, encoding="utf-8") as fh:
            for r in csv.DictReader(fh, delimiter="\t"):
                t = out.get(r["pid"])
                if t is None:
                    continue
                val = json.loads(r["value"]) if r["value"] else None
                if r["field"] == "clue_pages+":
                    t["clue_pages"] = sorted(set(map(tuple, t["clue_pages"])) | {tuple(val)})
                    t["clue_pages"] = [list(x) for x in t["clue_pages"]]
                elif r["field"] == "clue_pages-":
                    t["clue_pages"] = [x for x in t["clue_pages"] if x != val]
                else:
                    t[r["field"]] = val
                t["corrections"].append({k: r[k] for k in ("field", "value", "why", "seen")})
    return out


if __name__ == "__main__":
    import collections
    t = truth()
    print(len(t), collections.Counter(x["grade"] for x in t.values()))
    print(sum(1 for x in t.values() if x["solution"]), "with a solution page;",
          sum(1 for x in t.values() if len(x["clue_pages"]) > 1), "with clues on another page")
