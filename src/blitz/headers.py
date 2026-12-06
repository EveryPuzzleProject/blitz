"""The header review: a model reads the headers of every published edition of a publication as one table and says
which values are unlike the rest.

Per-puzzle review judges one puzzle against its own OCR, and there an Author of "Mike Shenk Hard Clues" or a Title
with stars in it can pass: it is what the box held. Across the set it is plain. The edition check (check.py) looks
for the forms it was told of; this is the pass that can say "every other Author here is a person, and this one is a
job title". It is a diagnosis and nothing else: the reviewer changes no puzzle and types no value. A finding names
the puzzle and the header; the value shown with it is the edition's own, put there when the findings are collected.

Three steps, each kept in the publication's repo under pipeline/ (formats/header-review.md):
  table    the headers of every published edition, with each edition's fingerprint. pipeline/header-review/table.json
  findings one file, written by the reviewer. pipeline/header-review/findings.json
  collect  the findings that hold up (in the format, about the table as it is), per puzzle, as one file `blitz ship`
           reads (ship.header_review) and the batch page's "Header review" list draws. pipeline/header-review.json
"""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

from .check import _git, _now, parse

FORMAT = "header-review/1"
TABLE_FORMAT = "header-review-table/1"
FINDINGS_FORMAT = "header-review-findings/1"
DIR = ("pipeline", "header-review")
FILE = ("pipeline", "header-review.json")
SHIP_RECORDS = ("pipeline", "ship")
FIELDS = ("Title", "Author", "Editor", "Byline", "Feature", "Difficulty", "Number", "Date", "Clue sets")  # the headers read, in this order
CODES = {  # code: (level, what the reviewer saw)
    "not-a-name": ("error", "an Author or Editor that is not a person's name: a job title, a feature's name, words of the page"),
    "wrong-header": ("error", "a value that belongs under another header: a byline in the Title, a feature's name as the Title"),
    "run-on": ("error", "a value that runs on into other printed text"),
    "marks": ("warning", "a value that carries marks the others do not: stars, stray punctuation, a difficulty's symbols"),
    "name-variant": ("warning", "one person written more than one way"),
    "disagrees": ("warning", "two headers of one puzzle that do not agree: an Author that is not the Byline's"),
    "missing": ("warning", "no value where the publication's other puzzles of its kind have one"),
    "outlier": ("warning", "a value unlike the rest of the publication's in its form"),
    "other": ("warning", "something else about a header that a person should look at"),
}
LEVELS = ("error", "warning")  # gravest first
CUT = "\u2026"  # ends a value that was longer than the table keeps
MAX = {"says": 400, "findings": 200, "xdids": 60, "value": 300}


def _json(path: Path):
    try:
        return json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError, RecursionError):
        return None


def _value(v: str) -> str:
    """A header's value as the table keeps it: whole, or cut to size with a mark that says it was cut."""
    v = v.strip()
    return v if len(v) <= MAX["value"] else v[:MAX["value"] - 1] + CUT


def _fingerprint(headers: list[str], puzzles: list[dict]) -> str:
    """The table's fingerprint: its headers and each puzzle's id, edition and values, and nothing of when or where."""
    rows = [[p["xdid"], p["edition_sha256"], [p["headers"].get(h, "") for h in headers]] for p in puzzles]
    return hashlib.sha256(json.dumps([headers, rows], ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest()


def table(repo: Path, pub: str) -> dict:
    """The table (not written): every published edition's headers, as its file has them."""
    from . import edition

    repo = Path(repo)
    if not (repo / edition.MANIFEST).is_file():
        raise ValueError(f"{repo / edition.MANIFEST} is not there: is {repo} the publication's checkout?")
    pids = {}
    for f in sorted(repo.joinpath(*SHIP_RECORDS).glob("*.json")):
        d = _json(f) or {}
        for z in d.get("puzzles") or []:
            if isinstance(z, dict) and z.get("xdid") and z.get("pid"):
                pids[z["xdid"]] = (z["pid"], d.get("batch") or f.stem)
    puzzles, skipped = [], []
    for r in edition.read_manifest(repo).values():
        x = r.get("xdid") or ""
        if r.get("status") != "published" or not r.get("edition"):
            continue
        try:
            text = (repo / r["edition"]).read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            skipped.append(x)
            continue
        got = parse(text)
        if not got:  # a sectioned xd: not read here, and said
            skipped.append(x)
            continue
        grid = got["grid"]
        pid, batch = pids.get(x, ("", ""))
        puzzles.append({"xdid": x, "pid": pid, "batch": batch, "edition": r["edition"], "edition_sha256": edition.sha256(text),
                        "size": f"{max((len(g) for g in grid), default=0)}x{len(grid)}",
                        "headers": {h: _value(got["headers"][h]) for h in FIELDS if got["headers"].get(h, "").strip()}})
    puzzles.sort(key=lambda p: p["xdid"])
    headers = [h for h in FIELDS if any(h in p["headers"] for p in puzzles)]
    return {"format": TABLE_FORMAT, "made": _now(), "by": "blitz header-review --table", "pubid": pub, "commit": _git(repo, "rev-parse", "HEAD"),
            "headers": headers, "sha256": _fingerprint(headers, puzzles), "skipped": sorted(skipped), "puzzles": puzzles}


def _write(f: Path, d: dict) -> Path:
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps(d, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    return f


def write_table(repo: Path, d: dict) -> Path:
    return _write(Path(repo).joinpath(*DIR, "table.json"), d)


def read_table(repo: Path) -> dict | None:
    """The kept table when it is one and its fingerprint is its rows'; None otherwise."""
    t = _json(Path(repo).joinpath(*DIR, "table.json"))
    ok = lambda p: isinstance(p, dict) and all(isinstance(p.get(k), str) and p[k] for k in ("xdid", "edition", "edition_sha256")) \
        and re.fullmatch(r"[\w.-]+", p["xdid"]) and isinstance(p.get("headers"), dict) \
        and all(isinstance(k, str) and isinstance(v, str) for k, v in p["headers"].items())
    if not isinstance(t, dict) or t.get("format") != TABLE_FORMAT or not isinstance(t.get("puzzles"), list) or not all(ok(p) for p in t["puzzles"]):
        return None
    if not isinstance(t.get("skipped", []), list) or not all(isinstance(x, str) for x in t.get("skipped", [])):
        return None
    if not isinstance(t.get("headers"), list) or not all(isinstance(h, str) for h in t["headers"]) or t.get("sha256") != _fingerprint(t["headers"], t["puzzles"]):
        return None
    return t


def read_findings(v, t: dict) -> tuple[dict | None, str]:
    """({by, at, says, findings}, "") or (None, why the file is refused). Nothing in a reviewer's file is trusted for
    its type, its size or its sense: it must be about this table as it is, in the format, and every finding must name
    a header of the table and puzzles that are in it. The value a finding is about is never the reviewer's: it is
    taken from the table."""
    if not isinstance(v, dict) or v.get("format") != FINDINGS_FORMAT:
        return None, f"not {FINDINGS_FORMAT}"
    if v.get("table_sha256") != t["sha256"]:
        return None, "is about a table that has been made again since"
    text = lambda s, n=MAX["says"]: s.strip()[:n] if isinstance(s, str) else ""
    if not text(v.get("says")):
        return None, "does not say what was read and found"
    given = v.get("findings") if isinstance(v.get("findings"), list) else None
    if given is None:
        return None, "has no list of findings (an empty list says none were found)"
    if len(given) > MAX["findings"]:  # never cut: a finding past the cut would be lost
        return None, f"has more than {MAX['findings']} findings"
    values = {p["xdid"]: p["headers"] for p in t["puzzles"]}
    findings = []
    for f in given:
        if not isinstance(f, dict) or not isinstance(f.get("code"), str) or f["code"] not in CODES or not text(f.get("says")):
            return None, "a finding has no known code or no sentence"
        if not isinstance(f.get("header"), str) or f["header"] not in t["headers"]:
            return None, f"a finding names a header the table does not have ({str(f.get('header'))[:40]})"
        ids = f.get("xdids") if isinstance(f.get("xdids"), list) else []
        if not ids or len(ids) > MAX["xdids"] or len(set(map(str, ids))) != len(ids):
            return None, f"a finding names no puzzle, the same one twice, or more than {MAX['xdids']}"
        if not all(isinstance(x, str) and x in values for x in ids):
            return None, "a finding names a puzzle the table does not have"
        if f["code"] != "missing" and not any(values[x].get(f["header"]) for x in ids):
            return None, f"a finding is about a value no puzzle it names has ({f['header']})"
        if f["code"] == "missing" and any(values[x].get(f["header"]) for x in ids):
            return None, f"a finding says a puzzle has no {f['header']} and it has one"
        findings.append({"code": f["code"], "level": CODES[f["code"]][0], "header": f["header"], "says": text(f["says"]), "xdids": list(ids)})
    return {"by": text(v.get("by"), 80), "at": text(v.get("at"), 30), "says": text(v["says"]), "findings": findings}, ""


def collect(repo: Path, pub: str) -> dict:
    """The review as one file (not written): each puzzle a finding names, with the finding, the value it is about (the
    table's) and the other puzzles the finding names. With no findings file the review is waiting; with one that is
    refused, refused, with why."""
    from . import edition

    repo = Path(repo)
    t = read_table(repo)
    if not t:
        raise ValueError(f"{repo.joinpath(*DIR, 'table.json')} is not {TABLE_FORMAT}: make the table first (blitz header-review {pub} --table --write)")
    f = repo.joinpath(*DIR, "findings.json")
    got, why = read_findings(_json(f), t) if f.is_file() else (None, "")
    state = "reviewed" if got else "refused" if f.is_file() else "waiting"
    now = {r.get("xdid"): r for r in edition.read_manifest(repo).values()} if (repo / edition.MANIFEST).is_file() else {}
    in_table = {p["xdid"]: p for p in t["puzzles"]}
    # what the table does not hold as things are now: an edition remade, withdrawn or published since it was made
    remade = sorted(x for x, p in in_table.items() if (now.get(x) or {}).get("status") == "published" and now[x].get("edition_sha256") not in ("", None, p["edition_sha256"]))
    gone = sorted(x for x in in_table if (now.get(x) or {}).get("status", "published") != "published")
    new = sorted(x for x, r in now.items() if x and r.get("status") == "published" and r.get("edition") and x not in in_table and x not in t.get("skipped", []))
    by_puzzle: dict[str, list] = {}
    for g in (got or {}).get("findings", []):
        for x in g["xdids"]:
            by_puzzle.setdefault(x, []).append({"code": g["code"], "level": g["level"], "header": g["header"], "where": f"header:{g['header']}",
                                               "value": in_table[x]["headers"].get(g["header"], ""), "says": g["says"],
                                               "with": [y for y in g["xdids"] if y != x]})
    puzzles = [{"xdid": x, "level": next(l for l in LEVELS if any(z["level"] == l for z in fs)), "edition_sha256": in_table[x]["edition_sha256"], "findings": fs}
               for x, fs in sorted(by_puzzle.items())]
    return {"format": FORMAT, "made": _now(), "by": "blitz header-review", "pubid": pub, "commit": _git(repo, "rev-parse", "HEAD"),
            "state": state, **({"refused": why} if state == "refused" else {}),
            "table": {"made": t.get("made", ""), "commit": t.get("commit", ""), "sha256": t["sha256"], "headers": t["headers"], "puzzles": len(t["puzzles"]),
                      "skipped": len(t.get("skipped") or [])},
            **({"reviewer": {"by": got["by"], "at": got["at"], "says": got["says"]}} if got else {}),
            "codes": [{"code": k, "level": v[0], "looks_for": v[1], "found": sum(any(z["code"] == k for z in p["findings"]) for p in puzzles)} for k, v in CODES.items()],
            "counts": {"read": len(t["puzzles"]), "findings": len((got or {}).get("findings", [])), "named": len(puzzles),
                       "clean": len(t["puzzles"]) - len(puzzles) if got else 0, **{l: sum(p["level"] == l for p in puzzles) for l in LEVELS},
                       "remade": len(remade), "gone": len(gone), "new": len(new)},
            "remade": remade, "gone": gone, "new": new, "puzzles": puzzles}


def write(repo: Path, d: dict) -> Path:
    return _write(Path(repo).joinpath(*FILE), d)
