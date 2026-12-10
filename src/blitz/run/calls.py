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
A row is known by its source and id (`site: {source, id}`): the live table (`supabase:<project ref>`) and a local
file (`local:<file name>`) both count ids from 1.

On the local server (`blitz puzzle serve`) the same rows go to a local file standing in for the table. Those rows
are tests, not a person's word: take_in refuses them unless told `local_ok`, and then records them as
`kind: "local test"`, or as `kind: "agent"` when an agent made them (`agent`). Only a person's call stands
(`standing`): a local test's or an agent's is kept in calls.jsonl and shown, and settles nothing.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

from . import folder as F

CHOICES = ("reading", "typed", "cannot tell", "misprint", "wrong", "right")
# How the page asked: the call (a value opened), check mode (the audit: a person checks values against the scan and
# marks each right or wrong), or a bug report. `right` is an audit mark only: it settles and changes nothing, and is
# never a standing call; the results page counts right and wrong marks made in check mode as the audited sample.
VIA = ("call", "check", "report")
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
        if (c.get("who") or {}).get("kind") == "person" and c.get("choice") != "right":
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

def _slot_clues(puzzle: Path) -> set[str]:
    """`clue:` ids whose slot is in the merged grid: a clue both readers missed can still be called (typed)."""
    from ..check import slots
    from .checks import merge
    try:
        g = merge(puzzle)["grid"]
    except Exception:
        return set()
    if not g or len({len(r) for r in g}) != 1:
        return set()
    return {f"clue:{d}{n}" for d, n in slots(g)}


def _transcribed(puzzle: Path) -> dict:
    from .compare import values
    t = Path(puzzle) / "transcription.xd"
    return values(F.parse_xd(t.read_text(encoding="utf-8"))) if t.exists() else {}


def _values(puzzle: Path) -> dict[int, dict]:
    from .compare import values
    return {n: values(F.parse_xd((puzzle / "readings" / f"{n}.xd").read_text(encoding="utf-8"))) for n in F.voting(puzzle)}


def to_line(puzzle: Path, row: dict, taken_at: str, source: str = "", kind: str = "person",
            agent: str = "") -> tuple[dict | None, str]:
    """(the calls.jsonl line for a site row, '') or (None, why it is refused). Every row must say which value of
    the transcription the page showed (`shown.value`); a row made on another version of it is refused."""
    vid, ch = str(row.get("value") or ""), row.get("choice")
    if not VALUE_ID.fullmatch(vid):
        return None, f"value {vid!r} is not a value id"
    if ch not in CHOICES:
        return None, f"choice {ch!r} is not one of {', '.join(CHOICES)}"
    vals = _values(puzzle)
    a, b = F.voting(puzzle)
    via = row.get("via") or "call"
    if via not in VIA:
        return None, f"via {via!r} is not one of {', '.join(VIA)}"
    if ch == "right" and via != "check":
        return None, "a right mark is made in check mode (the audit)"
    if vid == "grid" and ch not in ("reading", "wrong", "right"):
        return None, "the grid's shape takes only a reading or a wrong mark"
    shown_all = row.get("shown") or {}
    if "value" not in shown_all:
        return None, "the row does not say what value the page showed: make the call again"
    now_value = _transcribed(puzzle).get(vid)
    if shown_all["value"] != now_value:
        return None, (f"the page showed {vid} as {shown_all['value']!r}; the transcription now has {now_value!r}: "
                      "make the call again")
    in_reading = any(vid in v for v in vals.values())
    if not in_reading and vid != "grid":
        if not (vid in _slot_clues(puzzle) and ch in ("typed", "wrong", "cannot tell", "right")):
            return None, (f"{vid} is a value of neither reading" + (" (a clue neither reader wrote can be typed)"
                                                                     if vid in _slot_clues(puzzle) else ""))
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
            "seen": None, "who": ({"kind": "agent", "name": agent} if kind == "agent" else
                                  {"kind": kind, "name": who[:40], **({"account": row["user_id"]} if row.get("user_id") else {})}),
            # a call relayed from chat was not made looking at a crop: say so, not "sight"
            **({"how": "relayed", "crop": {"tightness": "none: relayed from chat, no crop shown"}}
               if source.startswith(RELAYED) else
               {"how": "sight", "crop": {"tightness": (row.get("shown") or {}).get("tightness") or "not shown"}}),
            "why": (row.get("note") or "").strip(), "settles": ch not in ("wrong", "right") and kind == "person", "via": via,
            **({} if ch == "right" else {"waits": f"marked wrong by {who}" + (f": {row['note'].strip()}" if (row.get("note") or "").strip() else "")}
               if ch == "wrong" else {"waits": f"{'an agent' if kind == 'agent' else 'a local test'}'s call settles nothing: a person's is needed"} if kind != "person" else {}),
            "site": {"source": source, "id": row.get("id")}, "taken_in": taken_at,
            "shown": {"value": shown_all["value"], **({"transcription": shown_all["transcription"]} if shown_all.get("transcription") else {})}}
    return line, ""


def taken(puzzle: Path) -> set[tuple[str, object]]:
    """The (source, id) of every site row already in calls.jsonl."""
    return {((c.get("site") or {}).get("source", ""), (c.get("site") or {}).get("id")) for c in read(puzzle) if c.get("site")}


def take_in(puzzles: Path, rows: list[dict], source: str, local_ok: bool = False, agent: str = "", person: str = "") -> dict:
    """Append each row of `source` not yet taken (by source and id) to its puzzle's calls.jsonl, in id order.
    Rows from a local file (source `local:…`) are refused unless local_ok, whatever their user_id; then they are recorded as a local
    test's, or an agent's when agent names it, and settle nothing. Returns
    {"taken": {pid: n}, "already": n, "refused": [(pid, id, why)], "no_folder": [pid]}.
    `person` (with local_ok) names the person who made a local file's check-mode marks (`right` or `wrong`, via check:
    an audit run on the local server, rethink slice 6): those rows are recorded as that person's, with the source saying
    they came from the local file on the maintainer's word; every other local row stays a test's."""
    if not source:
        raise ValueError("take_in needs the rows' source (supabase:<ref> or local:<file>)")
    rows = attributed(rows)
    taken_, refused, no_folder, already, pending = {}, [], [], 0, []
    now = F.now()
    for pid in sorted({r.get("pid") for r in rows if r.get("pid")}):
        d = Path(puzzles) / pid
        if not (d / "puzzle.json").exists():
            no_folder.append(pid)
            continue
        have = taken(d)
        lines = []
        for r in sorted((r for r in rows if r.get("pid") == pid), key=lambda r: r.get("id") or 0):
            if (source, r.get("id")) in have:
                already += 1
                continue
            local = source.startswith("local:")   # every row of a local file is a test, whatever it says of itself
            if local and not local_ok:
                refused.append((pid, r.get("id"), "a row from the local stand-in: a test, not a person's call "
                                                  "(take it only with --local-ok, recorded as a test)"))
                continue
            kind = ("agent" if agent else "local test") if local else "person"
            # A local check mark (an audit mark) is credited to a person only when the row names them: --person's
            # name, or without --person the puzzle's audit auditor's; or a name the audit sample records as theirs
            # (blitz puzzle audit-name), or an attribute row's. Any other check mark is left pending, never taken as
            # a test: taken, it could never be credited later.
            audit_mark = local and r.get("via") == "check" and r.get("choice") in ("right", "wrong")
            alias = None
            if audit_mark:
                a = F.load(d, "audit.json") or {}
                target, said = person or a.get("auditor", ""), (r.get("who") or "").strip()
                if target and said != target and a.get("auditor") == target:
                    alias = next((n for n in a.get("names") or [] if n.get("name") == said), None)
                if not target or (said != target and alias is None):
                    pending.append((pid, r.get("id"), f"a check mark named {said or 'no one'}, not "
                                    + (f"{target} or a name the audit sample records as {target}'s (blitz puzzle audit-name)"
                                       if target else "credited: no --person, and the puzzle has no audit auditor")))
                    continue
                kind = "person"
                r = {**r, "who": target}
            line, why = to_line(d, r, now, source, kind, agent)
            if line is not None and source.startswith(RELAYED):
                line["site"]["attested"] = (f"{source[len(RELAYED):]}: the person's words relayed in chat, recorded by an "
                                            "agent as that person's call (blitz puzzle record-call); its `at` is when it "
                                            "was recorded, not when it was said")
            if line is not None and audit_mark:
                line["site"]["attested"] = (f"a local server's audit mark, recorded as {r['who']}'s "
                                            + ("on the maintainer's word" if person else "as the audit sample's auditor")
                                            + (f"; the row was unnamed and attributed by row {r['attributed']['by']}: "
                                               f"{r['attributed']['why']}" if r.get("attributed") else "")
                                            + (f"; made as {alias['name']}, a name the audit sample records as {r['who']}'s "
                                               f"({alias['source']})" if alias else ""))
            if line is None:
                refused.append((pid, r.get("id"), why))
                continue
            lines.append(line)
        if lines:
            with (d / "calls.jsonl").open("a", encoding="utf-8", newline="\n") as f:
                for ln in lines:
                    f.write(json.dumps(ln, ensure_ascii=False) + "\n")
            F.log(d, "calls", f"{len(lines)} call(s) taken in from {source}: "
                  + ", ".join(f"{ln['value'].split(':', 1)[-1]} {ln['choice']} by {ln['who']['name']} ({ln['who']['kind']})"
                              for ln in lines[:8]))
            taken_[pid] = len(lines)
    return {"taken": taken_, "already": already, "refused": refused, "no_folder": no_folder, "pending": pending}


ATTRIBUTE = "attribute"


def attributed(rows: list[dict]) -> list[dict]:
    """The rows with each attribute row applied and dropped. An attribute row (via "attribute") names a person and
    the ids of earlier rows of the same pid that were made with no name: those rows take that name, and say which row
    named them and why. It names only unnamed rows (a row that names someone keeps its name), and the file is only
    ever appended to, so the unnamed rows stay as they were made."""
    names = {}
    for r in rows:
        if r.get("via") == ATTRIBUTE and (r.get("who") or "").strip():
            for i in r.get("ids") or []:
                names[(r.get("pid"), i)] = r
    out = []
    for r in rows:
        if r.get("via") == ATTRIBUTE:
            continue
        a = names.get((r.get("pid"), r.get("id")))
        if a and not (r.get("who") or "").strip():
            r = {**r, "who": a["who"].strip(), "attributed": {"by": a.get("id"), "why": a.get("note") or ""}}
        out.append(r)
    return out


def attribute_local(path: Path, ids: list[int], person: str, why: str) -> list[dict]:
    """Name the person who made unnamed rows of the local stand-in, by appending one attribute row per puzzle (the
    file is never edited in place). Refuses an id that is not there or already names someone. Returns the rows added."""
    if not (person and why and ids):
        raise SystemExit("attribute needs --ids, --person and --why")
    rows = local_rows(path)
    by_id = {r.get("id"): r for r in rows}
    bad = [i for i in ids if i not in by_id or (by_id[i].get("who") or "").strip() or by_id[i].get("via") == ATTRIBUTE]
    if bad:
        raise SystemExit(f"attribute: rows {bad} are not unnamed rows of {path}")
    from datetime import datetime, timezone
    n, out = max([r.get("id", 0) for r in rows] + [0]), []
    for pid in sorted({by_id[i]["pid"] for i in ids}):
        n += 1
        out.append({"id": n, "pid": pid, "via": ATTRIBUTE, "who": person, "ids": sorted(i for i in ids if by_id[i]["pid"] == pid),
                    "note": why, "user_id": "local", "at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")})
    with Path(path).open("a", encoding="utf-8", newline="\n") as f:
        for r in out:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    return out


def local_rows(path: Path) -> list[dict]:
    """The local stand-in for the site's calls table: one row a line (blitz puzzle serve writes it)."""
    p = Path(path)
    if not p.exists():
        return []
    return [json.loads(ln) for ln in p.read_text(encoding="utf-8").splitlines() if ln.strip()]


def site_rows() -> tuple[list[dict], str]:
    """Every row of the site's calls table and its source, supabase:<project ref> (needs SUPABASE_URL and
    SUPABASE_SERVICE_KEY)."""
    from urllib.parse import urlparse
    from ..site import _env, _rest_all
    url, = _env("SUPABASE_URL")
    return _rest_all("calls?select=*&order=id"), "supabase:" + (urlparse(url).hostname or url).split(".")[0]


def local_source(path: Path) -> str:
    """local:<file name>@<hash of its absolute path>: two files of one name are two sources."""
    import hashlib
    return f"local:{Path(path).name}@" + hashlib.sha256(str(Path(path).resolve()).encode("utf-8")).hexdigest()[:8]


RELAYED = "relayed:"


def relay(puzzle: Path, value: str, choice: str, person: str, source: str, said: str, reading: int | None = None,
          typed: str = "") -> dict:
    """Record a person's call relayed from chat (the owner, in a chat with a PM session): the same line the call page
    makes, through to_line, in the same calls.jsonl, so the page shows it and a later call on the value replaces it.
    The person's words are its note; `site.source` is `relayed:<source>` and `site.attested` says an agent recorded it
    on the relayed word. A reading call needs no reading (the first of the voting pair: both are shown)."""
    puzzle = Path(puzzle)
    a, _ = F.voting(puzzle)
    vals = _values(puzzle)
    pick = int(reading) if reading is not None else a
    src = RELAYED + source
    n = sum(1 for c in read(puzzle) if (c.get("site") or {}).get("source") == src) + 1
    row = {"id": n, "pid": puzzle.name, "value": value, "choice": choice, "reading": pick, "who": person, "user_id": person,
           "note": said, "via": "call", **({"typed": typed} if typed else {}),
           "shown": {"value": _transcribed(puzzle).get(value), "chosen": vals[pick].get(value) if pick in vals else None}}
    return take_in(puzzle.parent, [row], src)
