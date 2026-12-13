"""A publication's harvest rules: `rules/harvest.json` in its repo (formats/issue-folder.md, "Rules").

What holds for the publication as a rule, so the code stays general: which scans an issue has, how a puzzle's
id is made, where keys ran by era (the order candidates are tried in), how far the key window reaches, which
kinds are in scope, extra pointer phrasings, and a note for the model that maps an issue.
"""
from __future__ import annotations

import csv
import json
import re
from pathlib import Path

FORMAT = "harvest-rules/1"
WHERE = ("same issue", "next issue", "later issue", "earlier issue")
KINDS = ("crossword", "cryptic", "variety", "diagramless", "arrowword", "answer grid", "advertisement", "other")
# kinds a publication rule may give a feature (rules `features`), and the ones count holds for shape when in scope:
# an arrow-word prints its clues inside the grid's squares, which no reader rule or trace holds yet
SHAPE_HELD = {"arrowword": "shape: an arrow-word (its clues are printed inside the grid's squares, no clue lists): no reader "
                           "rule or trace holds it yet; counted, a new stage decides its form"}


class RulesError(ValueError):
    pass


def load(repo: Path) -> dict:
    f = Path(repo) / "rules" / "harvest.json"
    if not f.exists():
        raise RulesError(f"{f}: no harvest rules (formats/issue-folder.md, Rules)")
    r = json.loads(f.read_text(encoding="utf-8"))
    problems = check(r)
    if problems:
        raise RulesError(f"{f}: " + "; ".join(problems))
    r["_repo"] = str(Path(repo).resolve())
    return r


def check(r: dict) -> list[str]:
    out = []
    if r.get("format") != FORMAT:
        out.append(f"format is {r.get('format')!r}, not {FORMAT}")
    for k in ("publication", "scans", "pid", "keys", "scope"):
        if k not in r:
            out.append(f"no {k}")
    for e in r.get("keys", []):
        bad = [w for w in e.get("where", []) if w not in WHERE]
        if bad or not e.get("where"):
            out.append(f"keys entry {e}: where must be a list of {WHERE}")
    for kind in r.get("scope", {}):
        if kind not in KINDS:
            out.append(f"scope names an unknown kind {kind!r}")
    for p in r.get("pointers", []):
        try:
            re.compile(p["pattern"])
        except (re.error, KeyError) as e:
            out.append(f"pointer {p}: {e}")
    for ft in r.get("features", []):
        if not (ft.get("title") or "").strip() or ft.get("kind") not in KINDS or ft.get("kind") == "answer grid":
            out.append(f"features entry {ft}: a title and a puzzle kind")
    if r.get("pattern_fit", True) not in (True, False, "named", "window"):
        out.append(f"pattern_fit is {r.get('pattern_fit')!r}: true, false, \"named\" or \"window\"")
    return out


def scans(r: dict, issue: str) -> list[dict]:
    """The issue's scans, main first: [{scan, role, source}]."""
    s = r["scans"]
    repo = Path(r["_repo"])
    if s.get("from") == "sources.tsv":
        with open(repo / "sources.tsv", encoding="utf-8") as f:
            rows = [x for x in csv.DictReader(f, delimiter="\t") if x["date"] == issue]
        rows.sort(key=lambda x: x["role"] != "main")
        return [{"scan": x["identifier"], "role": x["role"], "source": "ia"} for x in rows]
    if s.get("from") == "folder":
        return [{"scan": s["key"].format(issue=issue), "role": "main", "source": "folder"}]
    raise RulesError(f"scans.from {s.get('from')!r}: sources.tsv or folder")


def pid(r: dict, issue: str, leaf: int, nth: int = 0) -> str:
    """The puzzle's id: the rules' pattern on the issue and the grid page's leaf in the main scan; a second
    grid on the same leaf gets b, c, ... (as the old ids did)."""
    base = r["pid"].format(pub=r["publication"], issue=issue, leaf=leaf)
    return base + ("" if nth == 0 else "bcdefghijklmnop"[nth - 1])


def key_rule(r: dict, issue: str) -> dict:
    """The keys entry in force for the issue's date: {where: [...], window: issues after, note}."""
    for e in r["keys"]:
        if e.get("from", "0000") <= issue <= e.get("to", "9999"):
            return e
    return {"where": ["same issue", "later issue"], "window": 4, "note": "no rule for this date: the default"}


def _norm(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", (s or "").lower()).strip()


def feature(r: dict, title: str) -> dict | None:
    """The publication's rule for a recurring feature by its printed title (rules `features`: [{title, kind, why}]),
    when one names this title: the feature's kind, whatever the map said of one issue's printing (GAMES's Pencil
    Pointers: crossword in three 1988 issues, variety in three)."""
    t = _norm(title)
    return next((ft for ft in r.get("features", []) if t and _norm(ft["title"]) == t), None) if t else None


def scope(r: dict, kind: str) -> tuple[bool, str]:
    """(in scope, why) for a kind of puzzle."""
    s = r["scope"].get(kind)
    if s is None:
        return False, f"{kind}: not named in the publication's scope rule"
    if isinstance(s, str):
        return s.startswith("in"), s
    return bool(s.get("in")), s.get("why", "")
