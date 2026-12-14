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
import os
import json
from datetime import datetime, timezone
from pathlib import Path

from ..run import folder as F

MARKS = "marks.jsonl"
DECISIONS = "decisions.jsonl"  # confirmations: issues/<issue>/ (outs and not-puzzles), harvest/ (truth corrections)


def all_issues(repo: Path) -> list[str]:
    """Every issue the harvest has counted (count.json), and the issues to count."""
    d = Path(repo) / "issues"
    have = sorted(p.parent.name for p in d.glob("*/count.json")) if d.exists() else []
    return sorted(set(have) | set(count_issues(repo)))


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


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def decisions(repo: Path, issue: str | None = None) -> list[dict]:
    f = Path(repo) / ("issues/" + issue if issue else "harvest") / DECISIONS
    if not f.exists():
        return []
    return [json.loads(l) for l in f.read_text(encoding="utf-8").splitlines() if l.strip()]


def exclusions(repo: Path, issue: str) -> list[dict]:
    """What count.json leaves out of the count: puzzles out of scope (by the publication's scope rule) and grids
    the map called no puzzle. Each with its page, its grid's box, the map's kind and the reason, and whether a
    person has confirmed it (a decision naming this item with this kind). Until confirmed, each is a doubt."""
    idir = Path(repo) / "issues" / issue
    pg, ct = F.load(idir, "pages.json"), F.load(idir, "count.json")
    if pg is None or ct is None:
        return []
    pages = {p["id"]: p for p in pg["pages"]}
    boxes = {g["id"]: g["box"] for p in pg["pages"] for g in p["grids"]}
    done = {(i["id"], i["kind"]) for d in decisions(repo, issue) if d.get("what") == "exclusions confirmed" for i in d["items"]}
    out = []
    for z in ct.get("puzzles", []):
        if z["state"] == "out":
            out.append({"id": z["pid"], "kind": z["kind"], "why": z.get("scope_why") or "out of scope", "title": z.get("title", ""),
                        "notes": z.get("notes", ""), "page": z["page"], "box": boxes.get(z["grid"]), "as": "out of scope"})
    for z in ct.get("not_puzzles", []):
        out.append({"id": z["id"], "kind": z["kind"], "why": "the map called this grid no puzzle", "title": "",
                    "notes": z.get("notes", ""), "page": z["page"], "box": z.get("box"), "as": "not a puzzle"})
    for x in out:
        p = pages.get(x["page"]) or {}
        x.update(scan=p.get("scan"), leaf=p.get("leaf"), folio=p.get("folio"), confirmed=(x["id"], x["kind"]) in done)
    return out


def confirm_exclusions(repo: Path, issue: str, row: dict) -> dict:
    """Record that a person looked at an issue's outs and not-puzzles and agrees: one decision naming each item
    and the kind it was left out as (a later map that changes the kind needs confirming again)."""
    if not (row.get("by") or "").strip():
        raise ValueError("a confirmation needs a name (by)")
    have = {(x["id"], x["kind"]) for x in exclusions(repo, issue)}
    items = [{"id": i.get("id"), "kind": i.get("kind")} for i in row.get("items") or []]
    if not items or any((i["id"], i["kind"]) not in have for i in items):
        raise ValueError("confirm only items count.json leaves out, with the kind it gives them")
    rec = {"at": _now(), "issue": issue, "what": "exclusions confirmed", "items": items, "by": row["by"].strip(),
           "source": "the count page (blitz puzzle serve --harvest), outs and not-puzzles",
           "count_json": F.text_sha(Path(repo) / "issues" / issue / "count.json")}
    _append(Path(repo) / "issues" / issue / DECISIONS, rec)
    return {"added": len(items)}


def confirm_correction(repo: Path, row: dict) -> dict:
    """Record that a person checked a truth correction on the puzzle's proof page (harvest/decisions.jsonl)."""
    if not (row.get("by") or "").strip():
        raise ValueError("a confirmation needs a name (by)")
    if not row.get("pid") or not row.get("field"):
        raise ValueError("a correction is named by pid and field")
    rec = {"at": _now(), "what": "truth correction confirmed", "pid": row["pid"], "field": row["field"],
           "value": row.get("value"), "by": row["by"].strip(), "agree": bool(row.get("agree", True)),
           "source": "the results page (blitz puzzle serve --harvest), after the puzzle's proof page",
           **({"note": row["note"]} if row.get("note") else {})}
    _append(Path(repo) / "harvest" / DECISIONS, rec)
    return {"added": 1}


def confirmed_repeats(repo: Path, issue: str) -> dict[str, dict]:
    """{grid: the latest decision on it} for the repeats a person confirmed (or refused: agree false) in this issue."""
    out = {}
    for d in decisions(repo, issue):
        if d.get("what") == "repeat confirmed":
            out[d["grid"]] = d
    return out


def reprint_check(repo: Path, issue: str, z: dict, same: str) -> dict:
    """A reprint: a puzzle printed again in a later issue (the Richmond Planet's 1924-10-25 reprints 10-18's under its
    answer). `same` is "<issue>/<grid>", a grid count counted as a puzzle in that issue. The check is the black squares
    of the two grids as pages.json read them: the same size, and how many squares differ. It is the evidence recorded
    with the person's decision, not a gate (a grey half-tone can read white); a grid of another size is no reprint.
    {error} when the grid named is not a counted puzzle there."""
    oi, og = same.split("/", 1)
    ct = F.load(Path(repo) / "issues" / oi, "count.json") or {}
    other = next((x for x in ct.get("puzzles", []) if x.get("grid") == og), None)
    if other is None or oi >= issue:
        return {"error": f"{same} is not a puzzle count counted in an earlier issue than {issue}"}

    def cells(issue, grid):
        pg = F.load(Path(repo) / "issues" / issue, "pages.json") or {}
        return next((g for p in pg.get("pages", []) for g in p["grids"] if g["id"] == grid), {})
    a, b = cells(issue, z["grid"]), cells(oi, og)
    if (a.get("rows"), a.get("cols")) != (b.get("rows"), b.get("cols")):
        return {"error": f"{same} is {b.get('rows')}x{b.get('cols')}, this grid {a.get('rows')}x{a.get('cols')}: not a reprint"}
    from .map import repeat_limit
    differ = sum(x != y for ra, rb in zip(a.get("cells") or [], b.get("cells") or []) for x, y in zip(ra, rb))
    lim = repeat_limit(a["rows"], a["cols"])
    return {"same_pid": other["pid"], "size": f"{a['rows']}x{a['cols']}", "squares_differ": differ, "limit": lim,
            "ok": differ <= lim,
            "says": f"{differ} of {a['rows'] * a['cols']} squares differ (pages.json, both read from pixels; at most {lim} "
                    f"for the same grid, as map's repeat check): " + ("the same pattern" if differ <= lim else
                    "more than a repeat may differ: the person's decision stands on other evidence (say it in the note)")}


OUTSIDE = ("gxd",)   # outside sources a reprint may name (same_as "<source>:<id>")


def outside(same: str) -> bool:
    """A same_as naming a puzzle outside this publication's issues: "gxd:<xdid>", a puzzle in the gxd corpus (GAMES
    1988-11's FUN's Word-Cross Puzzle is Arthur Wynne's of the New York World, 1913-12-21: gxd nyw1913-12-21)."""
    src, _, ident = (same or "").partition(":")
    return src in OUTSIDE and bool(ident) and not any(ch in ident for ch in "/\\*?[]")


def gxd_root() -> Path:
    """The gxd corpus checkout: $GXD, else ~/Projects/gxd."""
    return Path(os.environ.get("GXD") or Path.home() / "Projects" / "gxd")


def outside_check(repo: Path, issue: str, z: dict, same: str, root: Path | None = None) -> dict:
    """A reprint of a puzzle outside the publication: the grid's shape as pages.json read it against the gxd file's.
    Two numbers, evidence with the decision as reprint_check's, not a gate: `shape_differ`, squares inside the grid in
    one and outside it in the other (`_` in xd), and `black_differ`, squares inside both that are black in one only
    (a reprint may shade squares the original left white: GAMES's Word-Cross reads its numbered border squares black).
    Another size is no reprint ({error}), and so is an xdid the corpus does not hold (a typo: {error}). Only the corpus
    not on this machine is recorded as not checked (ok None): count keeps the puzzle counted, with a doubt, until the
    decision is made again where the corpus is."""
    import re
    xdid = same.partition(":")[2]
    root = Path(root) if root else gxd_root()
    if not root.is_dir() or next(root.glob("*/*/*.xd"), None) is None:   # (an empty folder is no corpus either)
        return {"source": "gxd", "xdid": xdid, "ok": None,
                "says": f"not checked: no gxd corpus at {root} on this machine (set $GXD to its checkout)"}
    found = sorted(root.glob(f"*/*/{xdid}.xd"))
    if not found:
        return {"error": f"no such xdid in gxd: no {xdid}.xd under {root} (a typo?)"}
    text = found[0].read_text(encoding="utf-8").replace("\r", "")
    parts = re.split(r"\n\s*\n\s*\n", text.strip())
    xgrid = parts[1].splitlines() if len(parts) > 1 else []
    title = next((l.split(":", 1)[1].strip() for l in parts[0].splitlines() if l.lower().startswith("title:")), "")
    pg = F.load(Path(repo) / "issues" / issue, "pages.json") or {}
    a = next((g for p in pg.get("pages", []) for g in p["grids"] if g["id"] == z["grid"]), {})
    if (a.get("rows"), a.get("cols")) != (len(xgrid), len(xgrid[0]) if xgrid else 0):
        return {"error": f"{same} is {len(xgrid)}x{len(xgrid[0]) if xgrid else 0}, this grid {a.get('rows')}x{a.get('cols')}: not a reprint"}
    from .map import repeat_limit
    pairs = [(x, y) for ra, rb in zip(a.get("cells") or [], xgrid) for x, y in zip(ra, rb)]
    shape = sum((x == "_") != (y == "_") for x, y in pairs)
    black = sum(x != "_" and y != "_" and (x == "#") != (y == "#") for x, y in pairs)
    lim = repeat_limit(a["rows"], a["cols"])
    return {"source": "gxd", "xdid": xdid, "file": found[0].relative_to(root).as_posix(), "title": title,
            "size": f"{a['rows']}x{a['cols']}", "shape_differ": shape, "black_differ": black, "limit": lim, "ok": shape <= lim,
            "says": f"{shape} of {a['rows'] * a['cols']} squares differ in or out of the grid, and {black} inside it differ "
                    f"black or white (pages.json read from pixels, against gxd {found[0].relative_to(root).as_posix()}; at most "
                    f"{lim} for the same shape): " + ("the same shape" if shape <= lim else
                    "more than a repeat may differ: the person's decision stands on other evidence (say it in the note)")}


def confirm_repeat(repo: Path, row: dict) -> dict:
    """Record that a person looked at a grid the map said repeats another, whose check did not pass (an insert over
    the page, a photo at another angle), and agrees it is the same printed page (or not: agree false). Count then
    treats it as a repeat (count.build) and the counted folder goes out at the next `blitz harvest count`.
    Reversible: a later decision on the same grid (agree false, the results page's Undo) is appended, never a deletion;
    the latest decision on a grid stands, and count puts the folder back at the next count."""
    if not (row.get("by") or "").strip():
        raise ValueError("a confirmation needs a name (by)")
    issue, grid, same = row.get("issue", ""), row.get("grid", ""), row.get("same_as", "")
    ct = F.load(Path(repo) / "issues" / issue, "count.json")
    z = next((z for z in (ct or {}).get("puzzles", []) if z.get("grid") == grid), None)
    named = z is not None and any(d.startswith("repeat unchecked") and f"repeats {same};" in d for d in z.get("doubts") or [])
    if same.partition(":")[0] in OUTSIDE and not outside(same):
        raise ValueError(f"{same!r} names no puzzle: an outside reprint is gxd:<xdid>, an xdid as gxd files it (no / or * ? [ ])")
    before = confirmed_repeats(repo, issue).get(grid)   # a grid decided before (count no longer lists a confirmed repeat)
    check = (reprint_check(repo, issue, z, same) if "/" in same else
             outside_check(repo, issue, z, same, row.get("gxd")) if outside(same) else None) if z is not None else None
    if check is not None and "error" in check:
        raise ValueError(check["error"])
    carried = z is None and check is None and before and before.get("same_as") == same and before.get("reprint")
    if carried:   # decided again on a grid already out: count no longer lists it, so keep the check made before
        check = {**before["reprint"], "carried_from": before["at"]}
    if check is not None and check.get("ok") is False and row.get("agree", True) and not (row.get("note") or "").strip():
        raise ValueError(f"the reprint check did not pass ({check.get('says', '')}): a decision over it needs a note "
                         "saying what other evidence it stands on (--note)")
    if not named and check is None and not (before and before.get("same_as") == same):
        raise ValueError("decide only a grid count.json counted with a repeat the map named and its check did not pass, "
                         "a reprint of another issue's grid (same_as <issue>/<grid>) or of an outside puzzle (same_as "
                         "gxd:<xdid>), or one decided before")
    rec = {"at": _now(), "issue": issue, "what": "repeat confirmed", "grid": grid, "same_as": same,
           "pid": z["pid"] if z else before["pid"], **({"reprint": check} if check else {}),
           **({"undoes": before["at"]} if before and not row.get("agree", True) and before.get("agree", True) else {}),
           "agree": bool(row.get("agree", True)), "by": row["by"].strip(),
           "source": (row.get("source") or "").strip() or "the results page (blitz puzzle serve --harvest), what waits: counted, not located",
           "count_json": F.text_sha(Path(repo) / "issues" / issue / "count.json"),
           **({"note": row["note"]} if row.get("note") else {})}
    _append(Path(repo) / "issues" / issue / DECISIONS, rec)
    return {"added": 1}


def confirmed_links(repo: Path, issue: str) -> dict[str, dict]:
    """{grid: the latest decision on it} for grids whose clue link a person confirmed over failed checks (or took
    back: agree false)."""
    out = {}
    for d in decisions(repo, issue):
        if d.get("what") == "link confirmed":
            out[d["grid"]] = d
    return out


def confirm_link(repo: Path, row: dict) -> dict:
    """Record that a person looked at a counted puzzle whose clue-link checks failed and says the map's link is right
    (the grid and the clue blocks it names are this puzzle's): count then locates it, its failed checks kept as
    doubts beside the decision. For printing the checks cannot judge (the Afro-American's home-made grids of
    1924-25: their own numbering, or none, and clue lists the OCR merged with the page). Reversible: a later
    decision on the same grid is appended, the latest stands."""
    if not (row.get("by") or "").strip():
        raise ValueError("a confirmation needs a name (by)")
    issue, grid = row.get("issue", ""), row.get("grid", "")
    ct = F.load(Path(repo) / "issues" / issue, "count.json")
    zs = {z.get("grid"): z for z in (ct or {}).get("puzzles", [])}
    before = confirmed_links(repo, issue).get(grid)
    if grid not in zs and not before:
        raise ValueError("confirm only a grid count.json counted, or one decided before")
    rec = {"at": _now(), "issue": issue, "what": "link confirmed", "grid": grid,
           "pid": zs[grid]["pid"] if grid in zs else before["pid"],
           **({"undoes": before["at"]} if before and not row.get("agree", True) and before.get("agree", True) else {}),
           "agree": bool(row.get("agree", True)), "by": row["by"].strip(),
           "source": (row.get("source") or "").strip() or "the results page (blitz puzzle serve --harvest)",
           "count_json": F.text_sha(Path(repo) / "issues" / issue / "count.json"),
           **({"note": row["note"]} if row.get("note") else {})}
    _append(Path(repo) / "issues" / issue / DECISIONS, rec)
    return {"added": 1}


def confirmed_kinds(repo: Path, issue: str) -> dict[str, dict]:
    """{grid: the latest decision on it} for grids whose kind a person (or an agent, named) said the map got wrong."""
    out = {}
    for d in decisions(repo, issue):
        if d.get("what") == "kind confirmed":
            out[d["grid"]] = d
    return out


def confirm_kind(repo: Path, row: dict) -> dict:
    """Record that a grid count counted is another kind of puzzle than the map said: a diagramless printed with a
    blank grid that a map made under map rules before v4 called `crossword` (GAMES 1988's six 19x19 diagramlesses,
    whose map notes say "Diagramless"). Count takes the kind from the decision (count.build), and the decision and its
    source show as the puzzle's `kind_from`. Reversible: a later decision on the same grid (agree false) is appended,
    the latest stands. Only a puzzle kind (count.PUZZLE_KINDS), and only a grid count.json counted or one decided
    before."""
    from .count import PUZZLE_KINDS
    if not (row.get("by") or "").strip():
        raise ValueError("a decision needs a name (by)")
    issue, grid, kind = row.get("issue", ""), row.get("grid", ""), row.get("kind", "")
    if kind not in PUZZLE_KINDS:
        raise ValueError(f"kind {kind!r}: one of {', '.join(PUZZLE_KINDS)}")
    ct = F.load(Path(repo) / "issues" / issue, "count.json")
    zs = {z.get("grid"): z for z in (ct or {}).get("puzzles", [])}
    before = confirmed_kinds(repo, issue).get(grid)
    if grid not in zs and not before:
        raise ValueError("decide only a grid count.json counted, or one decided before")
    rec = {"at": _now(), "issue": issue, "what": "kind confirmed", "grid": grid, "kind": kind,
           "map_kind": zs[grid]["map_kind"] if grid in zs and zs[grid].get("map_kind") else (zs[grid]["kind"] if grid in zs else before.get("map_kind", "")),
           "pid": zs[grid]["pid"] if grid in zs else before["pid"],
           **({"undoes": before["at"]} if before and not row.get("agree", True) and before.get("agree", True) else {}),
           "agree": bool(row.get("agree", True)), "by": row["by"].strip(),
           "source": (row.get("source") or "").strip() or "the results page (blitz puzzle serve --harvest)",
           "count_json": F.text_sha(Path(repo) / "issues" / issue / "count.json"),
           **({"note": row["note"]} if row.get("note") else {})}
    _append(Path(repo) / "issues" / issue / DECISIONS, rec)
    return {"added": 1}


def confirmed_parts(repo: Path, issue: str) -> dict[str, dict]:
    """{grid: the latest decision on it} for grids a person said are part of another grid of the same printed puzzle
    (the grid finder split one grid in two), or not (agree false)."""
    out = {}
    for d in decisions(repo, issue):
        if d.get("what") == "part confirmed":
            out[d["grid"]] = d
    return out


def confirm_part(repo: Path, row: dict) -> dict:
    """Record that a person looked at two grids count counted as two puzzles and agrees one is a part of the other: the
    grid finder split one printed grid in two, so the part is no puzzle of its own (or not: agree false). Count then
    leaves the part out (count.build) and its folder goes out at the next `blitz harvest count`. Reversible like a
    repeat: a later decision on the same grid is appended, the latest stands. Both grids must be counted on the same
    page, or the part decided before."""
    if not (row.get("by") or "").strip():
        raise ValueError("a confirmation needs a name (by)")
    issue, grid, whole = row.get("issue", ""), row.get("grid", ""), row.get("part_of", "")
    ct = F.load(Path(repo) / "issues" / issue, "count.json")
    zs = {z.get("grid"): z for z in (ct or {}).get("puzzles", [])}
    before = confirmed_parts(repo, issue).get(grid)
    named = grid in zs and whole in zs and grid != whole and zs[grid].get("page") == zs[whole].get("page")
    if not named and not (before and before.get("part_of") == whole):
        raise ValueError("decide only two grids count.json counted on the same page, or a part decided before")
    rec = {"at": _now(), "issue": issue, "what": "part confirmed", "grid": grid, "part_of": whole,
           "pid": zs[grid]["pid"] if grid in zs else before["pid"],
           "whole_pid": zs[whole]["pid"] if whole in zs else before.get("whole_pid", ""),
           **({"undoes": before["at"]} if before and not row.get("agree", True) and before.get("agree", True) else {}),
           "agree": bool(row.get("agree", True)), "by": row["by"].strip(),
           "source": (row.get("source") or "").strip() or "the results page (blitz puzzle serve --harvest), split grids",
           "count_json": F.text_sha(Path(repo) / "issues" / issue / "count.json"),
           **({"note": row["note"]} if row.get("note") else {})}
    _append(Path(repo) / "issues" / issue / DECISIONS, rec)
    return {"added": 1}


def _append(f: Path, rec: dict) -> None:
    f.parent.mkdir(parents=True, exist_ok=True)
    with f.open("a", encoding="utf-8", newline="\n") as fh:
        fh.write(json.dumps(rec, ensure_ascii=False) + "\n")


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
    mk = latest_marks(marks(repo, issue))
    to_count = issue in count_issues(repo)
    full = bool(pages) and all(p["id"] in mk for p in pages)
    shown = not to_count or full
    if not shown:  # an issue to count: what the harvest found is not sent until every page is marked
        for p in pages:
            p["grids"], p["harvest"] = [], []
    return {"issue": issue, "scan": pg["scans"][0]["scan"], "pages": pages, "marks": mk,
            "to_count": to_count, "fully_marked": full, "harvest_shown": shown,
            "exclusions": exclusions(repo, issue) if shown else [],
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


def crop(cache: Path, scan: str, leaf: int, box: list[int], width: int = 260) -> bytes | None:
    """A grid's box on its page (the box the grid finder recorded in pages.json), with a little margin."""
    from PIL import Image
    f = Path(cache) / scan / f"leaf{leaf:04d}.jpg"
    if not f.exists():
        return None
    im = Image.open(f).convert("RGB")
    x0, y0, x1, y1 = box
    m = max(8, (x1 - x0) // 20)
    im = im.crop((max(0, x0 - m), max(0, y0 - m), min(im.width, x1 + m), min(im.height, y1 + m)))
    if im.width > width:
        im = im.resize((width, max(1, round(im.height * width / im.width))), Image.LANCZOS)
    b = io.BytesIO()
    im.save(b, "JPEG", quality=82)
    return b.getvalue()


def results(repos: list[Path]) -> dict:
    """Each repo's results.json, and the confirmations recorded since (drawn beside the items they name)."""
    out = []
    for r in repos:
        f = Path(r) / "harvest" / "results.json"
        if f.exists():
            res = json.loads(f.read_text(encoding="utf-8"))
            res["decisions"] = decisions(Path(r))
            out.append(res)
    return {"results": out}
