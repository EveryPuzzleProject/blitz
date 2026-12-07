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
HEADERS = ("Title", "Feature", "Difficulty", "Author", "Byline")


def now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def sha(path_or_bytes) -> str:
    b = path_or_bytes if isinstance(path_or_bytes, bytes) else Path(path_or_bytes).read_bytes()
    return "sha256:" + hashlib.sha256(b).hexdigest()


def text_sha(path: Path) -> str:
    """sha256 of a text file with its line ends made LF: the same on Windows and in git."""
    return sha(Path(path).read_bytes().replace(b"\r\n", b"\n"))


def rules_version(path: Path) -> str:
    """'reader-rules/1 sha256:…': the version line of a rules file and the hash of its text."""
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
    f.write_text(json.dumps(data, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    return f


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
    while i < len(lines) and lines[i].strip():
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


def doubt_where(where: str) -> str:
    """A doubt's `where` as compare's value ids: header:Title, clue:A12^Easier, cell:r3c4, grid, shape."""
    w = where.strip()
    m = re.fullmatch(r"cell\s*(r\d+c\d+)", w, re.I)
    if m:
        return f"cell:{m.group(1).lower()}"
    if re.fullmatch(r"[AD]\d+(\s*\^\s*[A-Za-z][\w-]*)?", w):
        return "clue:" + w.replace(" ", "")
    if w.lower() in ("grid", "shape"):
        return w.lower()
    return f"header:{w}"
