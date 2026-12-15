"""Squares to settle (formats/settle-squares.md): the answer-key squares across a batch where two blind readers agree
on the printed letter and something else says another letter, each a person's call. The owner's decision (2026-12-14,
"yes go ahead with the three-part solution for conflicts") is one of three per square:

- `print`: the print is right; keep the letter the readers read;
- `misprint`: the print is a misprint; correct it to another letter and note it (his rule: a misprinted key letter is
  corrected and noted, blitz design/ship.md, "edit records", case 3);
- `cannot tell`: leave the puzzle held.

`build` is the stage that records the list (settle-squares.json): it reads only what the packets and the publication
repo record (review.json's `supplied['cell:..']` reads and `findings`, the published edition), and names the record
each letter came from. The page (src/blitz/settle.html, /review/settle/) draws that list and nothing else.

A decision is a row of the site's `square_calls` table (site/schema-12-square-calls.sql); on the local server, a line
of a local file standing in for it. `take_in` appends each row not yet taken to the publication's ledger
(fixes/decisions.jsonl) as a `square:<pid>:<cell>` record, with who, when, the account and the read it was made on.
Whose it is goes by `whose`: anyone signed in may answer, and the owner's answer, from one of the ship rule's
`owner_ids` (his signed-in account, never a typed name), is the one that settles (`standing`). Take-in refuses an
answer that is not one of the square's own buttons (`choices`). Applying a settled square to its packet and re-shipping is the next slice
(design/settle-squares.md).
"""
from __future__ import annotations

import csv
import hashlib
import json
import re
from datetime import datetime, timezone
from pathlib import Path

from .work import Stop

FORMAT = "settle-squares/1"
ANSWERS = ("print", "misprint", "cannot tell", "undecided")  # undecided: an answer taken back
ID = "square:"  # the ledger record's id: square:<pid>:<cell>
LETTER = re.compile(r"[A-Z0-9]")  # an answer's letter here: one letter or a digit; never # (that would make a letter
# square black, a grid change no answer on this page may make)
CELL = re.compile(r"r(\d+)c(\d+)")
PROOF_PAGE = "https://blitz.xwordapp.com/review/?p="
LOCAL_TEST = "local test"  # the via of a row taken in from the local server's file: nobody's decision
SOURCES = ("blind readers", "key reader", "AI review", "proof review", "gxd", "before the read", "published")


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _load(f: Path):
    return json.loads(f.read_text(encoding="utf-8")) if f.exists() else None


def _shipped(repo: Path) -> dict[str, dict]:
    """shipped.tsv's rows by the packet they were shipped from (the proof link's p=), shipped or published only."""
    f = Path(repo) / "shipped.tsv"
    if not f.exists():
        return {}
    out = {}
    for r in csv.DictReader(f.open(encoding="utf-8", newline=""), delimiter="\t"):
        m = re.search(r"[?&]p=([^&]+)", r.get("proof_url") or "")
        if m and r.get("status") in ("shipped", "published") and r.get("edition"):
            out[m[1]] = r
    return out


def _as_shipped(repo: Path, row: dict, pid: str, cell: str) -> dict | None:
    """The shipped letter as the batch's ship record holds it (pipeline/ship/<batch>/as-shipped/<pid>.json): the last
    edit recorded on the square, the packet's then the reviewers' (`edits.packet`, `edits.records`), its `after`; the
    same rule as the proof page's mark (blitz #225, readMarks). None when the file records no edit on the square."""
    f = Path(repo) / "pipeline" / "ship" / (row.get("batch") or "") / "as-shipped" / f"{pid}.json"
    a = _load(f) if row.get("batch") else None
    if not a:
        return None
    eds = [e for e in [*((a.get("edits") or {}).get("packet") or []), *((a.get("edits") or {}).get("records") or [])]
           if e.get("key") == f"cell:{cell}"]
    if not eds or not str(eds[-1].get("after") or "").strip():
        return None
    e = eds[-1]
    who = e.get("by") or e.get("stage") or "a recorder not named"
    mis = e.get("misprint") or {}
    return {"letter": str(e["after"]).strip().upper(), "source": "published",
            "cites": f"pipeline/ship/{row['batch']}/as-shipped/{pid}.json edits",
            "short": f"shipped {row.get('shipped_at', '')}: the edit by {who}"
                     + (f" (printed {mis.get('printed')}, corrected to {mis.get('meant')})" if mis else ""),
            "detail": f"{row['status']} {row.get('shipped_at', '')}; as-shipped record {a.get('at', '')}: {e.get('note') or e.get('why') or ''}"}


def _published(repo: Path, row: dict | None, r: int, c: int, pid: str = "", cell: str = "") -> dict | None:
    """The published letter at (r, c): the ship record's last edit on the square (_as_shipped), else the published
    edition's letter, citing the file and its sha256 as shipped.tsv records it. A file that is not the one shipped.tsv
    records is not cited: no letter, with the mismatch said."""
    if not row:
        return None
    got = _as_shipped(repo, row, pid, cell) if pid else None
    if got:
        return got
    f = Path(repo) / row["edition"]
    if not f.exists():
        return {"letter": "", "source": "published", "short": "not recorded", "detail": f"{row['edition']}: not in the repo",
                "cites": row["edition"]}
    raw = f.read_bytes()
    if row.get("edition_sha256") and hashlib.sha256(raw).hexdigest() != row["edition_sha256"]:
        return {"letter": "", "source": "published", "cites": row["edition"], "short": "not recorded",
                "detail": f"{row['edition']} differs from the copy shipped.tsv records (sha256): not recorded"}
    from .squares import parse_xd
    g = parse_xd(raw.decode("utf-8"))["grid"]
    ch = g[r][c].upper() if r < len(g) and c < len(g[r]) else ""
    return {"letter": ch, "source": "published", "cites": row["edition"],
            "short": f"in the edition {row['status']} {row.get('shipped_at', '')}",
            "detail": f"{row['status']} {row.get('shipped_at', '')}, {row['edition']} (sha256 {row.get('edition_sha256', '')[:12]})"}


def _ai(findings: list, labels: dict, r: int, c: int, cell: str) -> list[dict]:
    """The AI review's key-misread findings through the square (review.json `findings`): its suggested letter there,
    from the finding's own `cells` where it names the square, else from its suggested answer, letter by letter, when
    the answer runs through the square and is as long as the suggestion."""
    out = []
    for f in findings or []:
        if f.get("kind") != "key-misread" or not f.get("suggest"):
            continue
        letter = next((str(x.get("suggest") or "").upper() for x in f.get("cells") or [] if x.get("cell") == cell), None)
        if letter is None:
            sq = (labels.get(f.get("target")) or ((), "", ""))[0]
            if (r, c) not in sq or len(f["suggest"]) != len(sq):
                continue
            letter = f["suggest"][sq.index((r, c))].upper()
        if letter:
            out.append({"letter": letter, "source": "AI review", "cites": f"review.json findings n={f.get('n')}",
                        "short": f"{f.get('target')} {f['suggest']}: {f.get('why', '')}",
                        "detail": f"{f.get('target')} {f.get('read', '')} -> {f['suggest']}: {f.get('why', '')}"
                                  + (f" ({f['status']})" if f.get("status") else "")})
    return out


def _side(labels: dict, at: dict, d: str, r: int, c: int) -> dict | None:
    lab = at.get(d)
    if not lab:
        return None
    sq, ans, clue = labels[lab]
    return {"label": lab, "answer": ans, "clue": clue, "i": sq.index((r, c)), "n": len(sq)}


def _proof_review(ai: dict | None, cell: str) -> list[dict]:
    """The AI proof review's edit on the square (the packet's ai_review.json, review.edits), applied at ship."""
    v = str((((ai or {}).get("review") or {}).get("edits") or {}).get(f"cell:{cell}") or "").strip().upper()
    if not v:
        return []
    return [{"letter": v, "source": "proof review", "cites": "ai_review.json review.edits",
             "short": f"the AI proof reviewer's edit ({ai.get('by') or 'by: not recorded'}"
                      + (f", {str(ai['at'])[:10]}" if ai.get("at") else "") + ")",
             "detail": f"ai_review.json: {ai.get('by', '')} {ai.get('record', '')} {ai.get('at', '')}: edits cell:{cell} = {v}"}]


def _gxd(g: dict, labels: dict, r: int, c: int) -> list[dict]:
    """gxd's near answer for an answer through the square (triage's gxdcheck.json, key_near and text_key_near): the
    letter its answer has there, when it is as long as ours."""
    out, seen = [], set()
    for k in ("key_near", "text_key_near"):
        for x in g.get(k) or []:
            sq = (labels.get(x.get("label")) or ((), "", ""))[0]
            ans = str(x.get("gxd") or "")
            if (r, c) not in sq or len(ans) != len(sq) or (x.get("label"), ans) in seen:
                continue
            seen.add((x.get("label"), ans))
            out.append({"letter": ans[sq.index((r, c))].upper(), "source": "gxd", "cites": f"triage gxdcheck.json {k}",
                        "short": f"{x['label']} {ans} in gxd ({x.get('n', '?')} times) for '{x.get('clue', '')}'",
                        "detail": f"{x['label']}: ours {x.get('ours', '')}, gxd {ans}, {x.get('n', '?')} times, distance {x.get('dist', '?')}"})
    return out


KINDS = ("two readers", "one reader", "illegible")  # a square's kind on the list (formats/settle-squares.md)
LETTER_READ = re.compile(r"[A-Z#]")  # a reading that is a letter (or a black square), not "?"


def _settled(v: dict) -> tuple[str, list[dict], str]:
    """(the settled letter, the readings that read it, why not) for a `supplied` cell row: two readers the same, or two
    of three (`decided: "2 of 3"`, xword-ocr #117, the letter in `text`). Every reading of the settled letter must be
    in the square itself; '' and the reason when the row is no square to settle."""
    reads = v.get("readings") or []
    up = lambda x: str(x.get("text") or "").strip().upper()
    if v.get("decided"):
        letter = str(v.get("text") or "").strip().upper()
        agree = [x for x in reads if up(x) == letter]
        if not letter or len(agree) < 2:
            return "", [], "the readers did not agree"
    else:
        letters = {up(x) for x in reads}
        if len(reads) < 2 or len(letters) != 1 or not v.get("agree"):
            return "", [], "the readers did not agree"
        letter, agree = letters.pop(), reads
    if any(x.get("how") != "square" for x in agree):
        return "", [], "read from the word by a reader (inferred), not in the square"
    return letter, agree, ""


def choices_of(kind: str, read: str, printed: list[str], others: list[str]) -> list[dict]:
    """What a person may answer on a square (besides can't tell), recorded on the list so the page only draws them:
    - two readers (the print read): the print is right (keep it), or a misprint corrected to each other letter;
    - one reader, illegible: the print reads each letter a reader saw in the square (keep it), or that letter as a
      misprint corrected to each letter something else gives; or the print reads a letter something else gives (the
      readers could not make it out)."""
    out, seen = [], set()

    def add(answer, letter, correction=""):
        if not LETTER.fullmatch(letter) or (correction and not LETTER.fullmatch(correction)):
            return  # a black square (#) or "?" is no answer here (take-in refuses it)
        if (answer, letter, correction) not in seen and letter != correction:
            seen.add((answer, letter, correction))
            out.append({"answer": answer, "letter": letter, **({"correction": correction} if correction else {})})
    if kind == "two readers":
        add("print", read)
        for q in others:
            add("misprint", read, q)
        return out
    for p in printed:
        add("print", p)
        for q in others:
            add("misprint", p, q)
    for q in others:
        add("print", q)
    return out


def squares_of(d: Path, repo: Path, shipped: dict, gxd: dict | None = None) -> tuple[list[dict], list[str]]:
    """(the squares to settle in one packet, notes on reads left out and why). Three kinds (the PM, 2026-12-14):
    - two readers: two (or two of three) blind readers read one letter in the square, and another source says another;
    - one reader: an illegible square (review.json `illegible`, xword-ocr #117) where one reader read a letter in the
      square and the letter the crossing words give is another: a contradiction, not an inference;
    - illegible: an illegible square the crossing words give no one letter for (held; "can't tell" is an answer)."""
    from .squares import label_clues, parse_xd
    rev = _load(d / "review.json") or {}
    gxd = gxd or {}
    cells = {k[5:]: ("supplied", v) for k, v in (rev.get("supplied") or {}).items() if k.startswith("cell:")}
    cells.update({k[5:]: ("illegible", v) for k, v in (rev.get("illegible") or {}).items() if k.startswith("cell:")})
    if not cells or not (d / "puzzle.xd").exists():
        return [], []
    xd = parse_xd((d / "puzzle.xd").read_text(encoding="utf-8"))
    labels, _ = label_clues(xd)
    pos = {}
    for lab, (sq, _, _) in labels.items():
        for rc in sq:
            pos.setdefault(rc, {})[lab[0]] = lab
    changes = rev.get("cell_changes") or []
    ai = _load(d / "ai_review.json")
    out, notes = [], []
    for cell, (where, v) in sorted(cells.items(), key=lambda kv: tuple(map(int, CELL.fullmatch(kv[0]).groups()))):
        m = CELL.fullmatch(cell)
        r, c = int(m[1]) - 1, int(m[2]) - 1
        reads = v.get("readings") or []
        up = lambda x: str(x.get("text") or "").strip().upper()
        cand: dict[str, list] = {}
        printed: list[str] = []
        if where == "supplied":
            read, agree, why = _settled(v)
            if not read:
                notes.append(f"{d.name} {cell}: {why}: not a square to settle here")
                continue
            kind = "two readers"
            printed = [read]
            cand.setdefault(read, []).append({
                "source": "blind readers", "cites": f"review.json supplied.cell:{cell}",
                "short": f"{'both' if len(agree) == len(reads) else v.get('decided') or len(agree)} read {read}, in the square itself",
                "detail": "; ".join(f"{x.get('by', '')}: {x.get('text', '')} ({x.get('how', '')})" for x in reads)})
        else:
            # the letter the words give: `letter` when it went in the xd inferred; `word_letter` when a reader's letter
            # in the square stood against it (xword-ocr #117 feef361: `letter: null`, `against`); '' when none
            read = str(v.get("letter") or v.get("word_letter") or "").strip().upper()
            for x in reads:
                if x.get("how") == "square" and LETTER_READ.fullmatch(up(x)) and up(x) not in printed:
                    printed.append(up(x))
            # the record's own `against` (#117 feef361: the in-square readings that stand against the words' letter)
            # decides, where recorded; else a reader's letter in the square other than the words'
            against = ([str(x.get("text") or "").strip().upper() for x in v["against"] or []] if "against" in v
                       else [p for p in printed if p != read])
            if not read:
                kind = "illegible"
            elif against:
                kind = "one reader"
            else:
                notes.append(f"{d.name} {cell}: illegible, {read} inferred from the words, and no reader saw another "
                             "letter in the square: not a square to settle here")
                continue
            for p in printed:
                cand.setdefault(p, []).append({
                    "source": "blind readers", "cites": f"review.json illegible.cell:{cell}",
                    "short": f"{sum(up(x) == p and x.get('how') == 'square' for x in reads)} of {len(reads)} read {p} in the square",
                    "detail": "; ".join(f"{x.get('by', '')}: {x.get('text', '')} ({x.get('how', '')})" for x in reads)})
            words = v.get("words") or {}
            for f in ([read] if read else []) + [x.upper() for x in v.get("fits") or [] if x.upper() != read]:
                cand.setdefault(f, []).append({
                    "source": "crossing words",
                    "cites": f"review.json illegible.cell:{cell} " + ("letter" if f == read and v.get("letter") else "word_letter" if f == read else "fits"),
                    "short": (f"the words give {f}: " if f == read else f"{f} fits the words: ") + ", ".join(f"{k} {w}" for k, w in words.items()),
                    "detail": v.get("note", "")})
        others = _ai(rev.get("findings"), labels, r, c, cell)
        others += _proof_review(ai, cell)
        others += _gxd(gxd.get(d.name) or {}, labels, r, c)
        was = str(v.get("was") or "").upper()
        if where == "supplied" and was and was not in (read, str(v.get("key_read") or "").upper()):
            by = next((x.get("by", "") for x in reversed(changes) if x.get("cell") == cell and str(x.get("now", "")).upper() == was), "")
            others.append({"letter": was, "source": "before the read", "cites": "review.json supplied.was",
                           "short": f"our xd had {was}" + (f", set by {by}" if by else ""),
                           "detail": f"the xd's letter before the read{f', by {by}' if by else ' (who set it: not recorded)'}"})
        pub = _published(repo, shipped.get(d.name), r, c, d.name, cell)
        if pub:
            others.append(pub)
        notes += [f"{d.name} {cell}: {o['detail']}" for o in others if not o["letter"]]
        if kind == "two readers" and not any(o["letter"] and o["letter"] != read for o in others):
            continue
        kr = str(v.get("key_read") or "").upper()
        if kr and LETTER_READ.fullmatch(kr):
            cand.setdefault(kr, []).append({"source": "key reader", "cites": f"review.json {where}.cell:{cell} key_read (ocr.json answers)",
                                            "short": f"the OCR read {kr}", "detail": "the key reader (OCR) read " + kr})
        for o in others:
            if o["letter"]:
                cand.setdefault(o["letter"], []).append({k: o[k] for k in ("source", "short", "cites", "detail")})
        lp = pos.get((r, c), {})
        sides = [x for x in (_side(labels, lp, "A", r, c), _side(labels, lp, "D", r, c)) if x]
        # each letter as it would stand in the answers through the square: our xd's answers with that letter there
        words_for = lambda L, sides=sides: {w["label"]: w["answer"][:w["i"]] + L + w["answer"][w["i"] + 1:] for w in sides}
        # the letters something other than the readers (and the OCR, which the reads were there to check) gives
        given = [k for k, src in cand.items() if any(f["source"] not in ("blind readers", "key reader") for f in src)]
        out.append({
            "pid": d.name, "cell": cell, "kind": kind, "xd": rev.get("xd_fp", ""),
            "title": xd["head"].get("Title", ""), "date": xd["head"].get("Date", ""),
            "read": {"letter": read if kind == "two readers" else "", "at": v.get("at", ""), "by": v.get("by", ""),
                     "readings": reads, "context": v.get("context", "") or v.get("note", ""), "kind": v.get("kind", where),
                     **({"decided": v["decided"]} if v.get("decided") else {})},
            "image": v.get("image") or "answers.png", "box": v.get("box"), "square": v.get("square"),
            "now": xd["grid"][r][c].upper() if r < len(xd["grid"]) and c < len(xd["grid"][r]) else "",
            "candidates": [{"letter": k, "words": words_for(k), "from": src} for k, src in cand.items()],
            "choices": choices_of(kind, read, printed, [g for g in given if g != (read if kind == "two readers" else None)]),
            "across": _side(labels, lp, "A", r, c), "down": _side(labels, lp, "D", r, c),
            "published": bool(pub and pub["letter"]),
            "proof": f"{PROOF_PAGE}{d.name}&k=cell:{cell}"})
    return out, notes


def build(packets: Path, pub: str, repo: Path, batch: str = "", pids: list[str] | None = None,
          out: Path | None = None) -> dict:
    """The list for a folder of proof packets: writes settle-squares.json (to `out`, else into the folder)."""
    from .ship import rule_of
    packets, repo = Path(packets), Path(repo)
    dirs = [d for d in sorted(packets.iterdir()) if d.is_dir() and d.name.startswith(pub) and (not pids or d.name in pids)]
    if not dirs:
        raise Stop(f"No {pub} packets in {packets}.")
    shipped = _shipped(repo)
    # triage's gxd check for this run, where it sits beside the run's packets (<harvest>/triage/<run>/gxdcheck.json)
    gxd = _load(packets.parent.parent / "triage" / packets.name / "gxdcheck.json") or {}
    squares, notes = [], []
    for d in dirs:
        s, n = squares_of(d, repo, shipped, gxd)
        squares += s
        notes += n
    ledger = records(repo)
    rule = rule_of(repo, batch)
    for s in squares:
        s["decisions"] = decisions_of(ledger, s, rule)
    res = {"format": FORMAT, "pub": pub, "batch": batch, "made": _now(), "packets": str(packets),
           "repo_commit": _commit(repo), "owner_ids": list(rule.owner_ids), "squares": squares,
           "counts": {"squares": len(squares), "puzzles": len({s["pid"] for s in squares}),
                      "published": sum(s["published"] for s in squares)},
           "left_out": notes}
    f = Path(out) if out else packets / "settle-squares.json"
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    return res


def _commit(repo: Path) -> str:
    import subprocess
    try:
        return subprocess.run(["git", "-C", str(repo), "rev-parse", "--short=12", "HEAD"], capture_output=True,
                              text=True, timeout=30, check=False).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return ""


# ---- the decisions: the site's rows into the ledger -------------------------------------------------------------

def records(repo: Path) -> list[dict]:
    f = Path(repo) / "fixes" / "decisions.jsonl"
    if not f.exists():
        return []
    return [r for r in (json.loads(ln) for ln in f.read_text(encoding="utf-8").splitlines() if ln.strip())
            if str(r.get("id", "")).startswith(ID)]


def current(rec: dict, sq: dict) -> bool:
    """Whether a decision was made on this read of the square (the same letter read, at the same time): a square
    read again is a new question, and an answer on the old read no longer settles it."""
    s = rec.get("square") or {}
    return s.get("read") == sq["read"]["letter"] and s.get("read_at") == sq["read"]["at"]


def whose(rec: dict, rule) -> str:
    """Whose answer a square: record is. From the review site, the owner's only from one of the ship rule's
    `owner_ids` (the site's signed-in account, as the edition button counts: edition.counts_as_owners), never by the
    name typed on the page, which anyone signed in can type; any other account's is a helper's. Otherwise as
    ship.kind_of (a blitz cli run, an agent on the owner's quoted word; a local test is nobody's)."""
    from .ship import SITE, kind_of
    if rec.get("via") == SITE:
        acct = rec.get("account") or ""
        return "owner" if acct and acct in rule.owner_ids else "helper"
    return kind_of(rec, rule)


def decisions_of(ledger: list[dict], sq: dict, rule) -> list[dict]:
    """The ledger's answers on a square, each person's latest, with whose it is (`whose`) and whether it was made
    on the current read."""
    latest = {}
    for r in ledger:
        if r.get("id") == f"{ID}{sq['pid']}:{sq['cell']}":
            latest[r.get("account") or r.get("by", "")] = r
    return [{"answer": r.get("answer"), "correction": r.get("correction", ""), "note": r.get("note", ""),
             "by": r.get("by", ""), "at": r.get("at", ""), "kind": whose(r, rule), "current": current(r, sq),
             "site_row": (r.get("site") or {}).get("row")}
            for r in latest.values()]


def standing(ledger: list[dict], sq: dict, rule) -> dict | None:
    """The owner's latest answer on the square's current read, or None: the one that settles it. An `undecided`
    (taken back) settles nothing. Anyone else's answer is a proposal, shown, and settles nothing."""
    own = [d for d in decisions_of(ledger, sq, rule) if d["kind"] == "owner" and d["current"]]
    last = max(own, key=lambda d: d["at"], default=None)
    return last if last and last["answer"] != "undecided" else None


def to_record(row: dict, sq: dict, source: str) -> tuple[dict | None, str]:
    """(the ledger record for a site row, '') or (None, why it is refused)."""
    from .ship import SITE
    ans = row.get("answer")
    if ans not in ANSWERS:
        return None, f"answer {ans!r} is not one of {', '.join(ANSWERS)}"
    shown = row.get("shown") or {}
    if shown.get("read") != sq["read"]["letter"] or shown.get("read_at") != sq["read"]["at"]:
        return None, "made on another read of the square than the list's (read again since): answer it again"
    corr = str(row.get("correction") or "").strip().upper()
    # the printed letter the answer is about: on a two-reader square, the one they read; on one read by one reader
    # or illegible, the one the person says the print has (a column of its own, `letter`)
    two = sq.get("kind", "two readers") == "two readers"
    letter = sq["read"]["letter"] if two else str(row.get("letter") or "").strip().upper()
    if ans in ("print", "misprint"):
        if two and str(row.get("letter") or letter).strip().upper() != letter:
            return None, f"the readers read {letter} there: an answer on another printed letter is not one of this square's"
        if not LETTER.fullmatch(letter):
            return None, "say which letter the print has"
    else:
        letter = sq["read"]["letter"]
    if ans == "misprint" and (not LETTER.fullmatch(corr) or corr == letter):
        return None, "a misprint needs the letter it should be, other than the printed one"
    # only what the page offers (the site lets any signed-in account insert any row): one of the square's buttons
    # (the list's `choices`), or the page's one typed field, kept as `typed`: on a two-reader square, the read letter a
    # misprint for another; on the others, the print read from the crop as a letter no source gives
    typed = False
    if ans in ("print", "misprint"):
        want = {"answer": ans, "letter": letter, **({"correction": corr} if ans == "misprint" else {})}
        if want not in (sq.get("choices") or []):
            typed = (ans == "misprint") if two else (ans == "print")
            if not typed:
                say = f"{letter}" + (f" → {corr}" if ans == "misprint" else "")
                return None, f"{ans} {say} is not one of this square's answers"
    who, local = str(row.get("who") or "").strip(), source.startswith("local:")
    if not who:
        return None, "no name given on the page"
    rec = {"id": f"{ID}{sq['pid']}:{sq['cell']}", "answer": ans, "letter": letter, "kind": sq.get("kind", "two readers"),
           **({"correction": corr} if ans == "misprint" else {}), **({"typed": True} if typed else {}), "note": str(row.get("note") or "")[:500],
           # a local file's rows are tests (the local server): kept, and counted as nobody's (ship.kind_of)
           "by": f"{who} ({LOCAL_TEST if local else SITE})", "via": LOCAL_TEST if local else SITE, "at": row.get("at") or _now(), "account": row.get("user_id", ""),
           "site": {"source": source, "table": "square_calls", "row": row.get("id")},
           "square": {"pid": sq["pid"], "cell": sq["cell"], "xd": sq["xd"], "read": sq["read"]["letter"],
                      "read_at": sq["read"]["at"], "shown": shown.get("letters") or []}}
    return rec, ""


def take_in(repo: Path, lst: dict, rows: list[dict], source: str, write: bool = False) -> dict:
    """Each site row not yet in the ledger (by its source and id), as a square: record. Dry run unless
    `write`. Returns {taken: [records], already: n, refused: [(square, why)]}."""
    from .edition import append_ledger
    by_sq = {(s["pid"], s["cell"]): s for s in lst["squares"]}
    have = {((r.get("site") or {}).get("source"), (r.get("site") or {}).get("row")) for r in records(repo)}
    out = {"taken": [], "already": 0, "refused": []}
    for row in sorted(rows, key=lambda r: (str(r.get("at") or ""), r.get("id") or 0)):
        if (source, row.get("id")) in have:
            out["already"] += 1
            continue
        key = (row.get("pid"), row.get("cell"))
        sq = by_sq.get(key)
        if not sq:
            out["refused"].append((f"{key[0]} {key[1]}", "not a square on this list"))
            continue
        rec, why = to_record(row, sq, source)
        if not rec:
            out["refused"].append((f"{key[0]} {key[1]}", why))
        else:
            out["taken"].append(rec)
            have.add((source, row.get("id")))
    if write and out["taken"]:
        append_ledger(repo, out["taken"])
    return out


def site_rows(pub: str) -> tuple[list[dict], str]:
    """The live table's rows for one publication, and the source's name."""
    from urllib.parse import urlparse

    from .site import _env, _rest_all
    url = _env("SUPABASE_URL")[0]
    return (_rest_all(f"square_calls?select=*&pub=eq.{pub}&order=id"),
            "supabase:" + (urlparse(url).hostname or url).split(".")[0])


def list_key(lst: dict) -> str:
    """Where the list goes on R2: <pub>/settle/<batch>.json, which the page opens with ?pub=<pub>&batch=<batch>."""
    if not re.fullmatch(r"[\w.-]+", lst.get("batch") or ""):
        raise Stop("the list has no batch name (build it with --batch): the page finds it by pub and batch")
    return f"{lst['pub']}/settle/{lst['batch']}.json"


def publish(lst_file: Path, packets: Path, dry_run: bool = True) -> list[str]:
    """The list and the key images its squares crop onto R2 (the packets' own place, <pub>/<pid>/answers.png, where
    site-publish puts them; skipped where the bucket already has them byte for byte). The answers go to square_calls
    (site/schema-12-square-calls.sql). Returns the keys."""
    from . import r2
    from .site import _env
    lst = json.loads(Path(lst_file).read_text(encoding="utf-8"))
    puts = [r2.Put(list_key(lst), src=Path(lst_file), cache="no-cache", type="application/json")]
    for pid, image in sorted({(q["pid"], q["image"]) for q in lst["squares"]}):
        f = Path(packets) / pid / image
        if not f.exists():
            raise Stop(f"{f} is not there: the page could not show that square's crop")
        puts.append(r2.Put(f"{lst['pub']}/{pid}/{image}", src=f))
    if dry_run:
        return [p.key for p in puts]
    account, key_id, secret, bucket = _env("R2_ACCOUNT_ID", "R2_ACCESS_KEY_ID", "R2_SECRET_ACCESS_KEY", "R2_BUCKET")
    s3 = r2.client(account, key_id, secret)
    remote = r2.listing(s3, bucket, lst["pub"] + "/")
    print(r2.summary(r2.sync(s3, bucket, puts, remote)))
    return [p.key for p in puts]


# ---- the local server: the page over the packets, a local file for the table ----------------------------------

PAGE = Path(__file__).resolve().parent / "settle.html"
LOCAL_ROWS = Path.home() / ".blitz-local" / "square_calls.jsonl"


class LocalRows:
    """A local file standing in for the site's square_calls table: append-only, one line per answer, numbered from 1
    as the table's ids are; a person's latest answer on a square is the one that stands."""

    def __init__(self, path: Path):
        self.path = Path(path)

    def rows(self) -> list[dict]:
        if not self.path.exists():
            return []
        lines = [ln for ln in self.path.read_text(encoding="utf-8").splitlines() if ln.strip()]
        return [{**json.loads(ln), "id": i} for i, ln in enumerate(lines, 1)]

    def insert(self, row: dict) -> dict:
        r = {k: row.get(k) for k in ("pub", "batch", "pid", "cell", "answer", "letter", "correction", "note", "who", "shown")}
        if r["answer"] not in ANSWERS:
            raise ValueError(f"answer is one of {', '.join(ANSWERS)}")
        if not CELL.fullmatch(str(r["cell"] or "")):
            raise ValueError("cell is r<row>c<col>")
        r["user_id"] = "local:" + str(row.get("who") or "").strip()
        r["at"] = _now()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.path.open("a", encoding="utf-8", newline="\n") as fh:
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")
        return {**r, "id": len(self.rows())}


def serve(lst: Path, packets: Path, rows_file: Path, port: int = 8766) -> None:
    """The page on http://localhost:<port>/: read from src/blitz/settle.html on every request (an edit shows on
    reload), the list as built, the packets' key images, and /api/square_calls on the local file. Nothing here writes
    to a packet or a ledger."""
    import mimetypes
    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
    from urllib.parse import unquote, urlparse

    store, packets, lst = LocalRows(rows_file), Path(packets), Path(lst)

    class H(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def send(self, code: int, body: bytes, ctype: str = "application/json; charset=utf-8") -> None:
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            p = unquote(urlparse(self.path).path)
            if p in ("/", "/index.html"):
                page = PAGE.read_text(encoding="utf-8").replace("<!--LOCAL-->", "<script>window.LOCAL = true;</script>")
                return self.send(200, page.encode("utf-8"), "text/html; charset=utf-8")
            if p == "/settle-squares.json":
                return self.send(200, lst.read_bytes())
            if p == "/api/square_calls":
                return self.send(200, json.dumps(store.rows()).encode("utf-8"))
            m = re.fullmatch(r"/p/([\w.-]+)/(answers\.png|grid\.png|answer_page\.jpg|page\.jpg)", p)
            if m and (packets / m[1] / m[2]).exists():
                return self.send(200, (packets / m[1] / m[2]).read_bytes(), mimetypes.guess_type(m[2])[0] or "image/png")
            self.send(404, b'{"error": "not found"}')

        def do_POST(self):
            if urlparse(self.path).path != "/api/square_calls":
                return self.send(404, b'{"error": "not found"}')
            try:
                row = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)) or b"{}")
                if not str(row.get("who") or "").strip():
                    raise ValueError("give your name first")
                self.send(200, json.dumps(store.insert(row)).encode("utf-8"))
            except (ValueError, KeyError) as e:
                self.send(400, json.dumps({"error": str(e)}).encode("utf-8"))

    srv = ThreadingHTTPServer(("127.0.0.1", port), H)
    print(f"Squares to settle: http://localhost:{port}/  (rows: {rows_file})")
    srv.serve_forever()
