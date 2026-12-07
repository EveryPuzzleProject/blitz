"""Calls: a choice on one value of a puzzle, by a model adjudicator (adjudicate.py) or a person (the call page on
the review site, design/rethink.md section 4). calls.jsonl is only appended to; the latest call on a value is the
one that stands, and a person's call stands over a model's.

A person's choices (the call page's buttons):

- `reading`: reading A or B as written (`picked_reading` names it; `chosen` is its value);
- `typed`: a value the person typed while looking at the crop, recorded as typed by hand;
- `cannot tell`: the value stays unreadable (`[unreadable]` for a clue or header, `?` for a square);
- `misprint`: the value as printed (a reading or typed) with a proposed correction for the edition step;
- `wrong`: the check mode's and a bug report's mark: the value is wrong, with a note; it settles nothing, and
  the puzzle waits on that value until a later call settles it.

The site records a call as a row of its `calls` table (site/schema-9-calls.sql); `take_in` appends each row not
yet taken to its puzzle's calls.jsonl with who and when, and the puzzle is then remade (`blitz puzzle decide`).
On the local server (`blitz puzzle serve`) the same rows go to a local file standing in for the table.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

from . import folder as F

CHOICES = ("reading", "typed", "cannot tell", "misprint", "wrong")
UNREADABLE = "[unreadable]"
VALUE_ID = re.compile(r"(header:[A-Za-z][\w-]*|grid|cell:r\d+c\d+|clue:[AD]\d+(\^[A-Za-z][\w-]*)?)")


def read(puzzle: Path) -> list[dict]:
    f = Path(puzzle) / "calls.jsonl"
    if not f.exists():
        return []
    return [json.loads(ln) for ln in f.read_text(encoding="utf-8").splitlines() if ln.strip()]


def standing(puzzle: Path) -> dict[str, dict]:
    """{value id: the person's call that stands on it}: each value's latest call by a person."""
    out: dict[str, dict] = {}
    for c in read(puzzle):
        if (c.get("who") or {}).get("kind") == "person":
            out[c["value"]] = c
    return out


def model_settle_has_call(puzzle: Path, vid: str, settled: dict) -> bool:
    """A model's settle in compare.json counts only with its line in calls.jsonl: same value, same chosen value."""
    return any((c.get("who") or {}).get("kind") == "model" and c.get("value") == vid and c.get("settles") is True
               and c.get("chosen") == settled.get("value") for c in read(puzzle))


def value_of(c: dict):
    """(True, the value) a person's call makes the value, or (False, None) when it sets none (`wrong`)."""
    ch = c.get("choice")
    if ch in ("reading", "typed", "misprint"):
        return True, c.get("chosen")
    if ch == "cannot tell":
        return True, "?" if c["value"].startswith("cell:") else UNREADABLE
    return False, None


# ---- taking in the site's rows ------------------------------------------------------------------------------

def _values(puzzle: Path) -> dict[int, dict]:
    from .compare import values
    return {n: values(F.parse_xd((puzzle / "readings" / f"{n}.xd").read_text(encoding="utf-8"))) for n in F.voting(puzzle)}


def to_line(puzzle: Path, row: dict, taken_at: str) -> tuple[dict | None, str]:
    """(the calls.jsonl line for a site row, '') or (None, why it is refused)."""
    vid, ch = str(row.get("value") or ""), row.get("choice")
    if not VALUE_ID.fullmatch(vid):
        return None, f"value {vid!r} is not a value id"
    if ch not in CHOICES:
        return None, f"choice {ch!r} is not one of {', '.join(CHOICES)}"
    vals = _values(puzzle)
    a, b = F.voting(puzzle)
    if vid == "grid" and ch not in ("reading", "wrong"):
        return None, "the grid's shape takes only a reading or a wrong mark"
    if not any(vid in v for v in vals.values()) and vid != "grid":
        return None, f"{vid} is a value of neither reading"
    pick, chosen = None, None
    typed = (row.get("typed") or "").strip()
    if ch == "reading" or (ch == "misprint" and row.get("reading") is not None and not typed):
        try:
            pick = int(row.get("reading"))
        except (TypeError, ValueError):
            return None, "a reading call names no reading"
        if pick not in (a, b):
            return None, f"reading {pick} is not one of the voting pair {a} and {b}"
        chosen = vals[pick].get(vid)
        shown = (row.get("shown") or {}).get("chosen", chosen)
        if shown != chosen:
            return None, f"the page showed reading {pick} as {shown!r}; the folder now has {chosen!r}: make the call again"
    elif ch in ("typed", "misprint"):
        if not typed:
            return None, f"a {ch} call with nothing typed"
        if vid.startswith("cell:") and not re.fullmatch(r"[A-Z]", typed.upper()):
            return None, "a square takes one letter"
        chosen = typed.upper() if vid.startswith("cell:") else typed
    if ch == "misprint" and not (row.get("correction") or "").strip():
        return None, "a misprint call proposes no correction"
    who = (row.get("who") or "").strip() or "a helper"
    line = {"at": row.get("at") or taken_at, "value": vid,
            "readings": {str(n): vals[n].get(vid) for n in (a, b)}, "choice": ch, "picked_reading": pick, "chosen": chosen,
            **({"typed": True} if ch == "typed" or (ch == "misprint" and typed) else {}),
            **({"correction": row["correction"].strip()} if ch == "misprint" else {}),
            "seen": None, "who": {"kind": "person", "name": who[:40], **({"account": row["user_id"]} if row.get("user_id") else {})},
            "how": "sight", "crop": {"tightness": (row.get("shown") or {}).get("tightness") or "not shown"},
            "why": (row.get("note") or "").strip(), "settles": ch != "wrong",
            **({"waits": f"marked wrong by {who}" + (f": {row['note'].strip()}" if (row.get("note") or "").strip() else "")}
               if ch == "wrong" else {}),
            "site": {"table": "calls", "id": row.get("id")}, "taken_in": taken_at,
            **({"shown": {"transcription": row["shown"]["transcription"]}} if (row.get("shown") or {}).get("transcription") else {})}
    return line, ""


def take_in(puzzles: Path, rows: list[dict]) -> dict:
    """Append each site row not yet taken (by its site id) to its puzzle's calls.jsonl. Returns
    {"taken": {pid: n}, "already": n, "refused": [(pid, id, why)], "no_folder": [pid]}."""
    taken, refused, no_folder, already = {}, [], [], 0
    now = F.now()
    for pid in sorted({r.get("pid") for r in rows if r.get("pid")}):
        d = Path(puzzles) / pid
        if not (d / "puzzle.json").exists():
            no_folder.append(pid)
            continue
        have = {(c.get("site") or {}).get("id") for c in read(d)} - {None}
        lines = []
        for r in sorted((r for r in rows if r.get("pid") == pid), key=lambda r: (r.get("at") or "", r.get("id") or 0)):
            if r.get("id") in have:
                already += 1
                continue
            line, why = to_line(d, r, now)
            if line is None:
                refused.append((pid, r.get("id"), why))
                continue
            lines.append(line)
        if lines:
            with (d / "calls.jsonl").open("a", encoding="utf-8", newline="\n") as f:
                for ln in lines:
                    f.write(json.dumps(ln, ensure_ascii=False) + "\n")
            F.log(d, "calls", f"{len(lines)} call(s) taken in from the site: "
                  + ", ".join(f"{ln['value'].split(':', 1)[-1]} {ln['choice']} by {ln['who']['name']}" for ln in lines[:8]))
            taken[pid] = len(lines)
    return {"taken": taken, "already": already, "refused": refused, "no_folder": no_folder}


def local_rows(path: Path) -> list[dict]:
    """The local stand-in for the site's calls table: one row a line (blitz puzzle serve writes it)."""
    p = Path(path)
    if not p.exists():
        return []
    return [json.loads(ln) for ln in p.read_text(encoding="utf-8").splitlines() if ln.strip()]


def site_rows() -> list[dict]:
    """Every row of the site's calls table (needs SUPABASE_URL and SUPABASE_SERVICE_KEY)."""
    from ..site import _rest_all
    return _rest_all("calls?select=*&order=id")
