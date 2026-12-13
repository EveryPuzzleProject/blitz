"""The puzzle folder (formats/puzzle-folder.md): one puzzle's record, `puzzles/<pid>/` in the publication repo.

Every step reads and writes files here, names the tool and version that made them, and logs itself in
puzzle.json's state log. Nothing is overwritten that another step reads as evidence: a new reading is a
new number; compare, checks, trace and decide rewrite their own file from what is on disk.
"""
from __future__ import annotations

import hashlib
import json
import re
from datetime import datetime, timezone
from pathlib import Path

FORMAT = "puzzle-folder/1"
TOOL = "blitz 0.1.0"
STATES = ("counted", "located", "read", "settled", "shipped", "waiting", "held", "out")
ROLES = ("grid", "clues", "continuation", "solution")
HERE = Path(__file__).resolve().parent
READER_RULES = HERE / "READ.md"
ADJUDICATOR_RULES = HERE / "ADJUDICATE.md"
HEADERS = ("Title", "Feature", "Difficulty", "Author", "Byline")   # the printed headers (traced, audited)
# xd v3's form header (xdformat doc/xd-format.md): lower-case letter squares are circled or shaded, as it says. Not
# printed text: it is the grid's, so it is compared like a header but not traced or audited as one
SPECIAL = "Special"
SPECIAL_KINDS = ("circle", "shaded")


def now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def sha(path_or_bytes) -> str:
    b = path_or_bytes if isinstance(path_or_bytes, bytes) else Path(path_or_bytes).read_bytes()
    return "sha256:" + hashlib.sha256(b).hexdigest()


def text_sha(path: Path) -> str:
    """sha256 of a text file with its line ends made LF: the same on Windows and in git."""
    return sha(Path(path).read_bytes().replace(b"\r\n", b"\n"))


def rules_version(path: Path) -> str:
    """'read/1 sha256:…' (the file's stem, lower case): the version line of a rules file and the hash of its text."""
    text = path.read_text(encoding="utf-8")
    m = re.search(r"version (\d+)", text.splitlines()[0])
    return f"{path.stem.lower()}/{m.group(1) if m else '?'} {sha(text.replace(chr(13), '').encode())[:19]}"


def load(folder: Path, name: str, default=None):
    f = Path(folder) / name
    if not f.exists():
        return default
    return json.loads(f.read_text(encoding="utf-8"))


def save(folder: Path, name: str, data) -> Path:
    f = Path(folder) / name
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps(data, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    return f


# ---- what a step was made from ------------------------------------------------------------------

PAGES = "puzzle.json#pages"   # an input that is a part of a file: puzzle.json's pages (trace reads only them)
RUN_RULES = "../../rules/run.json"   # the publication's run rules (rules/run.json in its repo), seen from a puzzle folder
OPTIONAL = ("calls.jsonl", RUN_RULES)   # inputs that may not exist yet: recorded as null, stale once they appear


def run_rules(folder: Path) -> dict:
    """The publication's run rules (rules/run.json beside puzzles/): {} when it has none."""
    f = Path(folder) / RUN_RULES
    return json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}


PAGE_PROVENANCE = ("area_from", "how")   # a page's provenance text: what it says about where the page came from
PAGES_SINCE = "pages_provenance_only_since"   # puzzle.json: {whole-pages hash a provenance-only change replaced: the content hash then}


def pages_full_sha(pages) -> str:
    """puzzle.json's pages as canonical JSON, whole (the PAGES hash before provenance was left out)."""
    return sha(json.dumps(pages, sort_keys=True, ensure_ascii=False).encode("utf-8"))


def pages_sha(pages) -> str:
    """puzzle.json's pages without their provenance text (PAGE_PROVENANCE): what trace and checks read is the pages'
    scans, leaves and areas; a label's wording (relabel: 'drawn by a person' -> 'drawn by <by>') changes no output."""
    return pages_full_sha([{k: v for k, v in g.items() if k not in PAGE_PROVENANCE} if isinstance(g, dict) else g
                           for g in pages or []] if pages is not None else None)


def pages_fresh(folder: Path, stored: str) -> bool:
    """Whether a recorded PAGES hash still stands: the pages without provenance, the pages whole (a record made before
    provenance was left out), or a whole-pages hash a provenance-only change replaced (PAGES_SINCE, written by
    relabel)."""
    p = load(folder, "puzzle.json") or {}
    content = pages_sha(p.get("pages"))
    # a replaced whole-pages hash stands only while the pages' content is what it was then
    return stored in {content, pages_full_sha(p.get("pages"))} or (p.get(PAGES_SINCE) or {}).get(stored) == content


def input_sha(folder: Path, name: str) -> str | None:
    """The hash an input is recorded by: a text file's (LF), puzzle.json's pages without provenance (pages_sha), or
    None for an optional file not there."""
    if name == PAGES:
        return pages_sha((load(folder, "puzzle.json") or {}).get("pages"))
    f = Path(folder) / name
    if name in OPTIONAL and not f.exists():
        return None
    return text_sha(f)


def inputs(folder: Path, names: list[str]) -> dict[str, str | None]:
    """{name: text hash} of the files a step read, recorded in its output as `inputs`."""
    return {n: input_sha(folder, n) for n in names}


def inputs_stand(folder: Path, recorded: dict, now: dict) -> bool:
    """Whether recorded inputs are the same as inputs taken now: the same names and hashes, a recorded PAGES hash
    read by pages_fresh (a record made under the whole-pages hash still stands)."""
    return set(recorded) == set(now) and all(
        recorded[n] == h or (n == PAGES and recorded[n] is not None and pages_fresh(folder, recorded[n]))
        for n, h in now.items())


def stale(folder: Path, name: str, data: dict | None = None) -> list[str]:
    """The inputs a step's output recorded that are no longer the files on disk (missing ones included)."""
    data = load(folder, name) if data is None else data
    if data is None:
        return [f"{name}: missing"]
    if "inputs" not in data:
        return [f"{name}: records no inputs (made before they were recorded: re-run its step)"]
    return [f"{name}: {x}" for x in changed_inputs(folder, data["inputs"])]


def changed_inputs(folder: Path, recorded: dict) -> list[str]:
    """What changed among recorded inputs: '<n> is gone', '<n> appeared since', '<n> changed since it was made'."""
    out = []
    for n, h in recorded.items():
        f = Path(folder) / ("puzzle.json" if n == PAGES else n)
        if h is None:
            if f.exists():
                out.append(f"{n} appeared since it was made")
        elif not f.exists():
            out.append(f"{n} is gone")
        elif (not pages_fresh(folder, h)) if n == PAGES else input_sha(folder, n) != h:
            out.append(f"{n} changed since it was made")
    return out


def reading_stale(folder: Path, n: int) -> list[str]:
    """A reading's xd or doubts that changed since collect hashed them."""
    m = load(folder, f"readings/{n}.json") or {}
    out = []
    for key, fn in (("xd", f"readings/{n}.xd"), ("doubts", f"readings/{n}.doubts.tsv")):
        f = Path(folder) / fn
        if key not in m:
            out.append(f"readings/{n}.json: no {key} hash")
        elif not f.exists() or text_sha(f) != m[key]:
            out.append(f"{fn}: changed since it was collected")
    return out


def voting(folder: Path) -> list[int]:
    """The two readings that vote: puzzle.json's `voting` when a re-read set it, else the first two readers."""
    p = load(folder, "puzzle.json") or {}
    if p.get("voting"):
        return list(p["voting"])
    ns = readings(folder)
    return [n for n in ns if (load(folder, f"readings/{n}.json") or {}).get("role", "reader") == "reader"][:2]


def log(folder: Path, step: str, says: str, state: str | None = None, **extra) -> dict:
    """Add a line to puzzle.json's state log (and set the state when given)."""
    p = load(folder, "puzzle.json")
    if p is None:
        raise FileNotFoundError(f"{folder}: no puzzle.json (run locate first)")
    if state:
        if state not in STATES:
            raise ValueError(state)
        p["state"] = state
    p.setdefault("log", []).append({"at": now(), "step": step, "tool": TOOL, "says": says,
                                    **({"state": state} if state else {}), **extra})
    save(folder, "puzzle.json", p)
    return p


def readings(folder: Path) -> list[int]:
    return sorted(int(f.stem) for f in (Path(folder) / "readings").glob("*.xd") if f.stem.isdigit())


# ---- the reader's xd: headers, grid, clues ------------------------------------------------------

CLUE = re.compile(r"^([AD])(\d+)\.\s+(.*?)(?:\s+~\s+(\S*))?\s*$")
ALT = re.compile(r"^([AD])(\d+)\s*\^\s*([A-Za-z][\w-]*):\s*(.*?)\s*$")


def clue_key(d: str, n: int, s: str = "") -> str:
    return f"{d}{n}" + (f"^{s}" if s else "")


def parse_xd(text: str) -> dict:
    """{headers: {name: value}, grid: [rows], clues: {label: {dir, num, set, text, answer}}, order: [labels],
    stray: [lines among the clues that are not clues], twice: [labels given twice]}."""
    lines = text.replace("\r\n", "\n").replace("﻿", "").split("\n")
    i, headers = 0, {}
    while i < len(lines) and not lines[i].strip():
        i += 1
    first = []
    while i + len(first) < len(lines) and lines[i + len(first)].strip():
        first.append(lines[i + len(first)])
    if first and (not any(":" in s for s in first) or any(CLUE.match(s.strip()) or ALT.match(s.strip()) for s in first)):
        first = []  # no header block: the reading starts with its grid (a puzzle printed with no heading) or its clues
    for _ in first:
        k, sep, v = lines[i].partition(":")
        if sep:
            headers[k.strip()] = v.strip()
        i += 1
    while i < len(lines) and not lines[i].strip():
        i += 1
    grid = []
    while i < len(lines) and lines[i].strip():
        s = lines[i].strip()
        if CLUE.match(s) or ALT.match(s):
            break
        grid.append(s)
        i += 1
    clues, order, stray, twice = {}, [], [], []
    for ln in lines[i:]:
        s = ln.strip()
        if not s:
            continue
        m, a = CLUE.match(s), ALT.match(s)
        if m:
            d, n, t, ans = m.groups()
            key, item = clue_key(d, int(n)), {"dir": d, "num": int(n), "set": "", "text": t.strip(), "answer": ans or ""}
        elif a:
            d, n, cs, t = a.groups()
            key, item = clue_key(d, int(n), cs), {"dir": d, "num": int(n), "set": cs, "text": t.strip(), "answer": ""}
        else:
            stray.append(s)
            continue
        if key in clues:
            twice.append(key)
            continue
        clues[key] = item
        order.append(key)
    return {"headers": headers, "grid": grid, "clues": clues, "order": order, "stray": stray, "twice": twice}


def write_xd(headers: dict, grid: list[str], clues: dict, order: list[str], notes: list[str] | None = None) -> str:
    """The xd in the readers' blank-line form; notes (if any) after the clues, as a block of their own."""
    out = [f"{k}: {v}" for k, v in headers.items() if v]
    out += ["", ""] + grid + ["", ""]
    last = None
    for key in order:
        c = clues[key]
        if last and c["dir"] != last:
            out.append("")
        last = c["dir"]
        if c["set"]:
            out.append(f"{c['dir']}{c['num']} ^{c['set']}: {c['text']}")
        else:
            out.append(f"{c['dir']}{c['num']}. {c['text']}" + (f" ~ {c['answer']}" if c.get("answer") else ""))
    if notes:
        out += ["", ""] + notes
    return "\n".join(out) + "\n"


def read_doubts(path: Path) -> list[dict]:
    if not Path(path).exists():
        return []
    rows = Path(path).read_text(encoding="utf-8").replace("\r\n", "\n").split("\n")
    if not rows or not rows[0].strip():
        return []
    head = [h.strip() for h in rows[0].split("\t")]
    out = []
    for ln in rows[1:]:
        if not ln.strip():
            continue
        cells = ln.split("\t")
        out.append({h: (cells[k].strip() if k < len(cells) else "") for k, h in enumerate(head)})
    return out


DOUBT_COLUMNS = ("where", "wrote", "confidence", "how", "alternative", "why")


def doubt_where(where: str) -> str | None:
    """A doubt's `where` as compare's value ids: header:Title, clue:A12^Easier, cell:r3c4, grid, shape;
    None when it is none of the forms READ.md gives."""
    w = where.strip()
    m = re.fullmatch(r"cell\s*(r\d+c\d+)", w, re.I)
    if m:
        return f"cell:{m.group(1).lower()}"
    if re.fullmatch(r"[AD]\d+(\s*\^\s*[A-Za-z][\w-]*)?", w):
        return "clue:" + w.replace(" ", "")
    if w.lower() in ("grid", "shape"):
        return w.lower()
    if re.fullmatch(r"[A-Za-z][\w-]*", w):
        return f"header:{w}"
    return None


CONFIDENCE, HOW = ("likely", "guess"), ("sight", "context")


def doubt_problems(x: dict, doubts: list[dict]) -> list[str]:
    """Doubts that do not name a value of the reading x (parsed xd) or use a confidence or how the rules lack."""
    have = {f"header:{h}" for h in list(HEADERS) + list(x["headers"])} | {f"clue:{k}" for k in x["clues"]} | {"grid", "shape"}
    have |= {f"cell:r{r + 1}c{c + 1}" for r, row in enumerate(x["grid"]) for c in range(len(row))}
    out = []
    for i, d in enumerate(doubts, 2):
        w = doubt_where(d.get("where", ""))
        if w is None or w not in have:
            out.append(f"line {i}: where “{d.get('where', '')}” is not a value of this reading")
        if d.get("confidence", "").strip().lower() not in CONFIDENCE:
            out.append(f"line {i}: confidence “{d.get('confidence', '')}” is not likely or guess")
        if d.get("how", "").strip().lower() not in HOW:
            out.append(f"line {i}: how “{d.get('how', '')}” is not sight or context")
    return out
