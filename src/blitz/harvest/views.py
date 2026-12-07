"""Data for the count page (src/blitz/count.html) and the harvest results page (src/blitz/results.html), served
by `blitz puzzle serve --harvest <repo>`. Both draw only what milestones recorded: pages.json, count.json,
census-candidates.json (the old run's census, copied in), the owner's marks (marks.jsonl, written here) and
results.json (blitz harvest results). Nothing is worked out for the page.

The count page is where the owner counts what an issue printed: a contact sheet of every page of the issue's
main scan; on each page, the number of crosswords whose grid is printed there (a diagramless one where its
clues are). Each mark is a line of `issues/<issue>/marks.jsonl` in the publication repo: who, when, the page,
the number, and that it came from this page. The latest mark on a page stands.
"""
from __future__ import annotations

import io
import json
from datetime import datetime, timezone
from pathlib import Path

from ..run import folder as F

MARKS = "marks.jsonl"


def count_issues(repo: Path) -> list[str]:
    r = json.loads((Path(repo) / "rules" / "harvest.json").read_text(encoding="utf-8"))
    return list(r.get("count_issues") or [])


def marks(repo: Path, issue: str) -> list[dict]:
    f = Path(repo) / "issues" / issue / MARKS
    if not f.exists():
        return []
    return [json.loads(l) for l in f.read_text(encoding="utf-8").splitlines() if l.strip()]


def latest_marks(rows: list[dict]) -> dict[str, dict]:
    out = {}
    for r in rows:
        out[r["page"]] = r
    return out


def add_mark(repo: Path, issue: str, row: dict) -> dict:
    """Append one mark: {page, crosswords (0.. or null for not sure), by, note}. Checked against pages.json."""
    pg = F.load(Path(repo) / "issues" / issue, "pages.json")
    if pg is None or issue not in count_issues(repo):
        raise ValueError(f"{issue} is not an issue to count here")
    ids = {p["id"] for p in pg["pages"] if p["s"] == 0}
    pages = row.get("pages") or [row.get("page")]
    if not pages or any(p not in ids for p in pages):
        raise ValueError("a mark names a page of the issue's main scan")
    n = row.get("crosswords")
    if n is not None and not (isinstance(n, int) and 0 <= n <= 20):
        raise ValueError("crosswords: a number 0-20, or null for not sure")
    if not (row.get("by") or "").strip():
        raise ValueError("a mark needs a name (by)")
    at = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    out = []
    f = Path(repo) / "issues" / issue / MARKS
    with f.open("a", encoding="utf-8", newline="\n") as fh:
        for p in pages:
            rec = {"at": at, "issue": issue, "page": p, "crosswords": n, "by": row["by"].strip(),
                   "source": "the count page (blitz puzzle serve --harvest)" + (", for every page not yet marked" if row.get("bulk") else ""),
                   **({"note": row["note"]} if row.get("note") else {})}
            fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
            out.append(rec)
    return {"added": len(out)}


def count_data(repo: Path, issue: str) -> dict:
    idir = Path(repo) / "issues" / issue
    pg, ct = F.load(idir, "pages.json"), F.load(idir, "count.json")
    old = F.load(idir, "census-candidates.json") or {}
    if pg is None:
        return {"issue": issue, "error": "no pages.json for this issue yet"}
    found: dict[str, list] = {}
    for z in (ct or {}).get("puzzles", []):
        found.setdefault(z["page"], []).append({"pid": z["pid"], "kind": z["kind"], "title": z["title"], "state": z["state"],
                                                "grid": z["grid"]})
    pages = []
    for p in pg["pages"]:
        if p["s"] != 0:
            continue
        pages.append({"id": p["id"], "scan": p["scan"], "leaf": p["leaf"], "folio": p["folio"], "size": p["size"],
                      "grids": [{"id": g["id"], "box": g["box"], "filled": g["filled"], "size": f"{g['rows']}x{g['cols']}"}
                                for g in p["grids"]],
                      "harvest": found.get(p["id"], []),
                      "census": [c for c in old.get("candidates", []) if c.get("leaf") == p["leaf"] and c.get("scan") == p["scan"]]})
    return {"issue": issue, "scan": pg["scans"][0]["scan"], "pages": pages, "marks": latest_marks(marks(repo, issue)),
            "census_from": old.get("from"), "count_made": (ct or {}).get("made")}


def thumb(cache: Path, scan: str, leaf: int, width: int = 360) -> bytes | None:
    from PIL import Image
    f = Path(cache) / scan / f"leaf{leaf:04d}.jpg"
    if not f.exists():
        return None
    im = Image.open(f).convert("RGB")
    w, h = im.size
    im = im.resize((width, round(h * width / w)), Image.LANCZOS)
    b = io.BytesIO()
    im.save(b, "JPEG", quality=80)
    return b.getvalue()


def results(repos: list[Path]) -> dict:
    out = []
    for r in repos:
        f = Path(r) / "harvest" / "results.json"
        if f.exists():
            out.append(json.loads(f.read_text(encoding="utf-8")))
    return {"results": out}
