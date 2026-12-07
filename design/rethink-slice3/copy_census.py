"""Copy the old run's census candidates (xword-ocr harvests/games-8082/census/run1-handsoff/<issue>.json) into
<games>/issues/<issue>/census-candidates.json, the count page's starting point (rethink.md 2b: the count starts from
the census's candidates). A candidate in the other scan is placed on the main scan's page with the same folio
(pages.json); its own scan and leaf stay as `from_scan`, `from_leaf`. Nothing is judged here.

    uv run python design/rethink-slice3/copy_census.py <games repo> <issue> [<issue> ...]
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

OLD = Path.home() / "Projects" / "xword-ocr" / "harvests" / "games-8082" / "census" / "run1-handsoff"
KEEP = ("id", "kind", "label", "fate", "pid", "size", "why", "key_like", "box")


def copy(repo: Path, issue: str) -> int:
    old = json.loads((OLD / f"{issue}.json").read_text(encoding="utf-8"))
    pg = json.loads((repo / "issues" / issue / "pages.json").read_text(encoding="utf-8"))
    main = pg["scans"][0]["scan"]
    by_folio = {p["folio"]: p["leaf"] for p in pg["pages"] if p["s"] == 0 and p["folio"] is not None}
    folio = {(p["scan"], p["leaf"]): p["folio"] for p in pg["pages"]}
    titles = {z["pid"]: z.get("title", "") for z in old.get("puzzles", [])}
    out = []
    for c in old["candidates"]:
        r = {k: c[k] for k in KEEP if k in c}
        r["title"] = titles.get(c.get("pid"), "")
        if c["scan"] == main:
            r.update(scan=main, leaf=c["leaf"])
        else:
            f = folio.get((c["scan"], c["leaf"]))
            if f is None or f not in by_folio:
                r.update(scan=c["scan"], leaf=c["leaf"], placed="not on the main scan (no folio to match)")
            else:
                r.update(scan=main, leaf=by_folio[f], from_scan=c["scan"], from_leaf=c["leaf"],
                         placed=f"from the other scan, by folio {f}")
        out.append(r)
    rec = {"format": "census-candidates/1", "issue": issue,
           "from": f"the old run's census (xword-ocr harvests/games-8082/census/run1-handsoff/{issue}.json, made "
                   f"{old.get('made', {}).get('at', '')}, xword-ocr {old.get('made', {}).get('xword-ocr', '')}); boxes in that run's page pixels",
           "candidates": out}
    (repo / "issues" / issue / "census-candidates.json").write_text(json.dumps(rec, indent=1, ensure_ascii=False) + "\n",
                                                                   encoding="utf-8")
    return len(out)


if __name__ == "__main__":
    repo = Path(sys.argv[1])
    for i in sys.argv[2:]:
        print(i, copy(repo, i))
