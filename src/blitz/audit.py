"""The scan audit: a model looks at the scan of a sample of the published editions and says whether each grid is what
was printed.

The edition check (check.py) reads the files and never a scan, so it cannot see a wrong letter that still makes a
word, or a square that printed a symbol and was read as a letter ("$" as S). This is the pass that can. It is a
diagnosis and nothing else: the auditor compares the edition's grid with the packet's crop of the printed answer key
(and the printed grid, for squares that are marked or shaped), and writes where they differ. It changes no puzzle and
types none of one: what it saw goes into a finding's sentence, never into an xd.

Three steps, each kept in the publication's repo under pipeline/ (formats/scan-audit.md):
  plan     which puzzles, and why: every one the edition check doubts for its squares (TARGETS), and a fixed sample of
           the rest by their ids. pipeline/scan-audit/plan.json
  verdicts one file per puzzle, written by the auditor. pipeline/scan-audit/<xdid>.json
  collect  the verdicts that hold up (in the format, about the edition as it is now), as one file `blitz ship` reads
           (ship.scan_audit) and the batch page's "Scan audit" list draws. pipeline/scan-audit.json
"""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

from .check import _git, _now, parse

FORMAT = "scan-audit/1"
PLAN_FORMAT = "scan-audit-plan/1"
VERDICT_FORMAT = "scan-audit-verdict/1"
DIR = ("pipeline", "scan-audit")
FILE = ("pipeline", "scan-audit.json")
EDITION_CHECK = ("pipeline", "edition-check.json")
SHIP_RECORDS = ("pipeline", "ship")
TARGETS = ("unseen-answers", "not-letters", "asymmetric")  # the edition check's doubts about a puzzle's squares
ONE_IN = 8  # of the rest, about this share, fixed by the puzzle's id
IMAGES = ("answers.png", "grid.png", "answer_page.jpg", "page.jpg")  # a packet's crops and pages, nearest first
VERDICTS = {  # verdict: what it means
    "agrees": "every square of the edition's grid is what the scan prints",
    "differs": "at least one square is not what the scan prints",
    "cannot-tell": "the scan could not be read well enough to say",
}
CODES = {  # code: (level, what the auditor saw)
    "square-differs": ("error", "a square whose letter is not the one the answer key prints"),
    "square-not-a-letter": ("error", "a square the scan prints as a symbol, a number or several letters, which the edition has as one letter"),
    "shape-differs": ("error", "a black square, or the grid's shape, that is not as printed"),
    "square-marked": ("warning", "a square the scan prints circled, shaded or otherwise marked, which the edition does not show"),
    "key-unreadable": ("warning", "a part of the answer key that could not be read"),
    "other": ("warning", "something else about the grid that a person should look at"),
}
MAX = {"says": 400, "findings": 40, "looked_at": 8}


def sampled(xdid: str, one_in: int = ONE_IN) -> bool:
    """Whether a puzzle is in the fixed sample: by its id's hash, so the same puzzles every run."""
    return int(hashlib.sha256(xdid.encode("utf-8")).hexdigest()[:8], 16) % one_in == 0


def _json(path: Path):
    try:
        return json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError, RecursionError):
        return None


def plan(repo: Path, pub: str, proofs: list[Path], one_in: int = ONE_IN) -> dict:
    """The plan (not written): every published edition the edition check doubts for its squares, and the fixed sample
    of the rest. proofs: the proof folders that hold the packets (one folder per puzzle id), for the images."""
    from . import edition

    repo = Path(repo)
    if not (repo / edition.MANIFEST).is_file():
        raise ValueError(f"{repo / edition.MANIFEST} is not there: is {repo} the publication's checkout?")
    ck = _json(repo.joinpath(*EDITION_CHECK)) or {}
    found = {p.get("xdid"): [f for f in p.get("findings") or [] if isinstance(f, dict) and f.get("code") in TARGETS]
             for p in ck.get("puzzles") or [] if isinstance(p, dict)}
    doubts = {x: [f["code"] for f in fs] for x, fs in found.items()}
    pids = {}
    for f in sorted(repo.joinpath(*SHIP_RECORDS).glob("*.json")):
        d = _json(f) or {}
        for z in d.get("puzzles") or []:
            if isinstance(z, dict) and z.get("xdid") and z.get("pid"):
                pids[z["xdid"]] = (z["pid"], d.get("batch") or f.stem)
    items = []
    for r in edition.read_manifest(repo).values():
        x = r.get("xdid") or ""
        if r.get("status") != "published" or not r.get("edition"):
            continue
        why = [f"edition check: {c}" for c in doubts.get(x) or []] or (["sample"] if sampled(x, one_in) else [])
        if not why:
            continue
        try:
            text = (repo / r["edition"]).read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        pid, batch = pids.get(x, ("", ""))
        packet = next((p / pid for p in proofs if pid and (p / pid).is_dir()), None)
        items.append({"xdid": x, "pid": pid, "batch": batch, "why": why,
                      # the edition check's own words, so the auditor can say whether the scan bears the doubt out
                      "doubts": [str(f.get("says") or "")[:MAX["says"]] for f in found.get(x) or []], "edition": r["edition"], "edition_sha256": edition.sha256(text),
                      "images": [n for n in IMAGES if packet and (packet / n).is_file()], "_packet": str(packet) if packet else ""})
    return {"format": PLAN_FORMAT, "made": _now(), "by": "blitz scan-audit --plan", "pubid": pub, "commit": _git(repo, "rev-parse", "HEAD"),
            "rule": {"targets": list(TARGETS), "one_in": one_in,
                     "edition_check": {"made": ck.get("made", ""), "commit": ck.get("commit", "")} if ck else None},
            "puzzles": sorted(items, key=lambda i: i["xdid"])}


def write_plan(repo: Path, d: dict) -> Path:
    """Keep the plan, without the packets' places on this machine (a plan is the same wherever it is read)."""
    f = Path(repo).joinpath(*DIR, "plan.json")
    f.parent.mkdir(parents=True, exist_ok=True)
    kept = {**d, "puzzles": [{k: v for k, v in i.items() if not k.startswith("_")} for i in d["puzzles"]]}
    f.write_text(json.dumps(kept, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    return f


def _where_ok(where: str, grid: list[str]) -> bool:
    m = re.fullmatch(r"cell:r(\d+)c(\d+)", where)
    if m:
        return 1 <= int(m[1]) <= len(grid) and 1 <= int(m[2]) <= len(grid[0])
    return where in ("grid", "") or bool(re.fullmatch(r"clue:[AD]\d+", where))


def read_verdict(v, item: dict, grid: list[str]) -> tuple[dict | None, str]:
    """(the verdict as the collected file carries it, "") or (None, why it is refused). Nothing in an auditor's file
    is trusted for its type, its size or its sense: a verdict must be about this edition as it is, in the format, and
    say where."""
    if not isinstance(v, dict) or v.get("format") != VERDICT_FORMAT:
        return None, f"not {VERDICT_FORMAT}"
    if v.get("xdid") != item["xdid"]:
        return None, "names another puzzle"
    if v.get("edition_sha256") != item["edition_sha256"]:
        return None, "is about an edition that has been remade since"
    if v.get("verdict") not in VERDICTS:
        return None, "its verdict is not one of " + ", ".join(VERDICTS)
    text = lambda s, n=MAX["says"]: s.strip()[:n] if isinstance(s, str) else ""
    looked = [n for n in (v.get("looked_at") if isinstance(v.get("looked_at"), list) else [])[:MAX["looked_at"]] if n in IMAGES]
    if not looked:
        return None, "does not say which of the packet's images it looked at"
    findings = []
    for f in (v.get("findings") if isinstance(v.get("findings"), list) else [])[:MAX["findings"]]:
        if not isinstance(f, dict) or f.get("code") not in CODES or not text(f.get("says")):
            return None, "a finding has no known code or no sentence"
        if not isinstance(f.get("where"), str) or not _where_ok(f["where"], grid):
            return None, f"a finding points outside the grid ({str(f.get('where'))[:40]})"
        findings.append({"code": f["code"], "level": CODES[f["code"]][0], "says": text(f["says"]), "where": f["where"]})
    errors = sum(f["level"] == "error" for f in findings)
    if v["verdict"] == "differs" and not errors:
        return None, "says the grid differs and names no square"
    if v["verdict"] == "agrees" and errors:
        return None, "says the grid agrees and names a square that does not"
    return {"xdid": item["xdid"], "why": item["why"], "verdict": v["verdict"], "says": text(v.get("says")), "by": text(v.get("by"), 80),
            "at": text(v.get("at"), 30), "looked_at": looked, "edition_sha256": item["edition_sha256"], "findings": findings}, ""


def collect(repo: Path, pub: str) -> dict:
    """The audit as one file (not written): each planned puzzle's verdict where one is there and holds up, the ones
    still waiting, and the ones refused with why. A planned puzzle whose edition has been remade since is waiting
    again: its old verdict is refused."""
    from . import edition

    repo = Path(repo)
    p = _json(repo.joinpath(*DIR, "plan.json"))
    if not isinstance(p, dict) or p.get("format") != PLAN_FORMAT or not isinstance(p.get("puzzles"), list):
        raise ValueError(f"{repo.joinpath(*DIR, 'plan.json')} is not {PLAN_FORMAT}: make the plan first (blitz scan-audit {pub} --plan)")
    puzzles, waiting, refused = [], [], []
    for item in p["puzzles"]:
        f = repo.joinpath(*DIR, f"{item['xdid']}.json")
        if not f.is_file():
            waiting.append(item["xdid"])
            continue
        try:
            text = (repo / item["edition"]).read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            refused.append({"xdid": item["xdid"], "why": "its edition could not be read"})
            continue
        x = parse(text)
        now = {**item, "edition_sha256": edition.sha256(text)}
        got, why = read_verdict(_json(f), now, x["grid"] if x and x["grid"] else [""])
        if got:
            puzzles.append(got)
        else:
            refused.append({"xdid": item["xdid"], "why": why})
    return {"format": FORMAT, "made": _now(), "by": "blitz scan-audit", "pubid": pub, "commit": _git(repo, "rev-parse", "HEAD"),
            "rule": p.get("rule") or {}, "verdicts": [{"verdict": k, "means": v} for k, v in VERDICTS.items()],
            "counts": {"planned": len(p["puzzles"]), "audited": len(puzzles), "waiting": len(waiting), "refused": len(refused),
                       **{k: sum(z["verdict"] == k for z in puzzles) for k in VERDICTS}},
            "waiting": waiting, "refused": refused, "puzzles": puzzles}


def write(repo: Path, d: dict) -> Path:
    f = Path(repo).joinpath(*FILE)
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps(d, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    return f
