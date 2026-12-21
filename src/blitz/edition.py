"""The edition: the last step of each publication's process, and the manifest that lists what it published (blitz
design/publishing-editions.md, design/ship.md "The edition").

EPP publishes two layers of every puzzle. The transcription is the puzzle as printed, what `blitz ship` writes to
`xd/` (reading fixes and key-letter corrections applied, with their note). The edition is derived from it by rule
and never edited by hand: the clue and header misprint corrections that count under the ship rule (less any the
owner declined) are applied where that is mechanical (the printed words present once), each with a note saying
what was printed, and the publication's Notes rule picks which printed lines are the puzzle's notes. A mark the
step can't place holds that puzzle's edition, with a code; it never guesses.

    edition/<xdid>.xd        the edition (no file while it is held)
    pipeline/edition.json    what each edition was made from, so it is made again only when that changes
    shipped.tsv              the manifest: one row per puzzle EPP has ever advertised, with its status

`blitz ship` runs it when it writes or records; `blitz edition <pub>` runs it alone (after a mark is declined, or
the owner's "Publish the edition" given). It never touches `xd/`.

Helpers it shares with ship are imported where they are used: ship imports this module at its top (corrected(),
the Notes rule), so this one can't import ship at its own.
"""
from __future__ import annotations

import hashlib
import json
import re
from datetime import date
from pathlib import Path

EDITION = "edition"  # edition/<xdid>.xd beside xd/
MANIFEST = "shipped.tsv"
RECORD = ("pipeline", "edition.json")
NOTED_NEEDS_EVIDENCE = True  # a mark whose words meant are already in the row gets its note only when a record shows the
#   printed words were there (the packet's text review, or an edit, swapped them); otherwise the edition is held
#   (mark-unplaced). The project manager's default of 2026-11-16, pending the owner's word: False writes the note anyway.
CODES = {  # triage codes the edition step publishes with a word in `why` (the edition's own list, not ship-export's)
    "cryptic-no-key": "a cryptic with no key grid: published with this code, pending the owner",
}
NOTES_HEAD = "Puzzle notes:"  # the printed lines the Notes rule takes: the puzzle's notes
FIXED_HEAD = "Misprints corrected:"  # one line per clue or header misprint the edition corrected, saying what was printed
# The edition's notes are the puzzle's own and EPP's editorial ones, close to gxd's editorial standard (the owner,
# 2026-12-14: "let's just assume something close to gxd's editorial standard. i'm assuming we could amend that decision
# and re-export, down the road"). A notes block is known by the start of its first line. The transcription in xd/
# keeps every block, so a later decision is a re-run of the edition step, nothing more.
EDITION_NOTES = (NOTES_HEAD, FIXED_HEAD, "Answer key corrected:", "Answer key illegible:",
                 "Clue sets:")  # kept: the printed notes the Notes rule takes, the corrections of the print, the two-clue-set decision
PIPELINE_NOTES = ("Assembly flags:", "OCR review flags", "Text step,", "Warnings")  # the pipeline's working notes: dropped
#   from the edition, and not shown on the record pages (records.py), which tell the process in their history instead
PRINTED_RAW = "Printed with puzzle:"  # every printed line the packet kept (ship.PRINTED_HEAD): dropped from the edition,
#   which has the Notes rule's choice of them as its Puzzle notes
COLS = ("xdid", "date", "number", "status", "why", "transcription", "transcription_sha256", "edition", "edition_sha256",
        "shipped_at", "batch", "published", "record_url", "proof_url", "updated_at", "form", "page_url")
# the columns a downstream reader (gxd-downloader) takes as a feed (the owner, 2026-11-25), at the end so a reader of the
# first fourteen is unchanged: updated_at, the date the row's file last changed (its edition, or its transcription while
# it has none); form, the file's shape (v1: the blank-line xd; v2: EPP's field form, blitz design/xd-fields.md); page_url,
# a page that resolves for the puzzle: its record page once one is published, its proof page until then
STATUSES = ("published", "held", "withdrawn")
# the ledger's publish-edition:<batch>: the owner's "Publish the edition" on the batch page, answer publish, or unpublish
# when taken back. Not the review site's "publish" (site-publish, ship --publish), which puts packets and records on the site.
PUBLISH = "publish-edition:"
NOTE_LABELS = ("intro", "instructions")  # the printed lines that are the puzzle's notes when the publication has no Notes rule
HOLDS = {  # an edition held: no file is written, and the manifest says why
    "mark-unplaced": "a misprint mark the edition can't place",
    "mark-invalid": "a misprint mark that can't be taken",
    "key-declined": "the owner declined a key-letter correction the transcription carries: ship it again first",
}


# ---- moved here from ship-export (2026-11-16): the correction of the print, and the Notes rule -----------------

def corrected(text: str, corrections: list[dict]) -> tuple[str, list[str], list[dict]]:
    """An xd with its corrections of the print (a clue's, a header's) applied: (the text, the editorial notes for
    the xd's notes, what became of each: [{key, printed, meant, by, done, note}]). done: applied (the printed word
    was there once, and the word meant is in its place), noted (the xd already had the word meant: the note alone),
    not applied (neither is there, or it can't be placed: nothing is changed, and nothing is said in the notes).
    The edition step and `blitz ship-export` both use it."""
    from .ship import HEADER, _TYPO_KEY, _count, _field, _label, _pairs, _read, _swap, apply_edits, mark_problem
    notes, rows = [], []
    for c in corrections or []:
        key, printed, meant = c.get("key") or "", c.get("printed") or "", c.get("meant") or ""
        heads, _, clues = _read(text)
        done, note = "not applied", ""
        cell = re.fullmatch(r"cell:r(\d+)c(\d+)", key)
        if cell and c.get("kind") == "a key letter read from sense":   # run/ship.py KEY_FROM_SENSE
            # the grid already has the letter that fits (decide wrote it): the note says what the key prints there
            _, grid, _ = _read(text)
            r, k = int(cell[1]) - 1, int(cell[2]) - 1
            if r < len(grid) and k < len(grid[r]) and grid[r][k] == meant:
                done = "applied"   # decide set the letter that fits; this note is the correction's record
                note = (f"The answer key's letter at row {r + 1}, column {k + 1} reads like '{printed}'; '{meant}' fits "
                        f"its words, so the grid has '{meant}' (read from sense by a reader; no person has confirmed it).")
        elif not mark_problem(c) and _TYPO_KEY.fullmatch(key) and not key.startswith("cell:"):
            cur = clues.get(key[5:]) if key.startswith("clue:") else heads.get(HEADER[_field(key)])
            if cur is not None and _count(cur, printed) == 1:  # the printed word, whole, once: the word meant takes its place
                ek = key if key.startswith("clue:") else f"meta:{_field(key)}"
                new, did = apply_edits(text, {ek: _swap(cur, printed, meant)})
                if ek in did:  # said to be applied only when it was (a linked-ends xd can refuse an edit)
                    text, done = new, "applied"
            elif cur is not None and not _count(cur, printed) and _count(cur, meant):
                done = "noted"
            note = f"{_label(key, _pairs(text))} is printed '{printed}'; corrected to '{meant}'." if done != "not applied" else ""
            if note and c.get("kind") == "proposed by a reader, unconfirmed":   # run/ship.py UNCONFIRMED
                note = note[:-1] + " (proposed by a reader; no person has confirmed it)."
        if note:
            notes.append(note)
        rows.append({"key": key, "printed": printed, "meant": meant, "by": c.get("by", ""), "done": done, "note": note,
                     **({"kind": c["kind"]} if c.get("kind") else {})})  # whose: the public copies name people by it
    return text, notes, rows


def notes_labels(repo: Path, pub: str, records: list[dict] | None = None) -> tuple[tuple, str]:
    """The line labels whose kept lines are the puzzle's notes: the owner's Notes rule in the ledger
    (notes-rule:<pubid>, set on the batch page), else NOTE_LABELS. Returns (labels, where it came from)."""
    from .ship import ledger
    rec = next((r for r in reversed(ledger(repo) if records is None else records) if r.get("id") == f"notes-rule:{pub}"), None)
    if rec and rec.get("answer") is not None:
        # the day: the owner's, where the record quotes him (owner_said.on), else the record's own (UTC: a rule given on
        # the owner's word in his evening of 2026-12-14 was recorded at 2026-12-15T00:58Z)
        on = (owner_said(rec) or {}).get("on") or rec.get("at", "")[:10]
        return tuple((rec.get("notes_rule") or {}).get("labels") or []), f"the Notes rule of {on} by {rec.get('by', '')}"
    return NOTE_LABELS, "no Notes rule recorded: the default (intro, instructions)"


# ---- one puzzle's edition: a pure function of its inputs ----------------------------------------------------------

def is_pipeline_note(block: str) -> bool:
    """A notes block (a paragraph of the xd's notes) that is the pipeline's working notes (PIPELINE_NOTES)."""
    return block.strip("\n").startswith(PIPELINE_NOTES)


def editorial_notes(text: str) -> tuple[str, list[str], list[str]]:
    """An unsectioned xd with only the notes blocks an edition keeps: the pipeline's working notes and the raw printed
    lines are taken out; a block that is neither those nor an EDITION_NOTES block stays and is listed, so a new kind is
    seen and decided, not lost. Returns (the text, the heads taken out, the heads of the blocks kept that are not known).
    The text is byte for byte the same when nothing is taken out."""
    body = text.replace("\r\n", "\n").rstrip("\n")
    secs = body.split("\n\n\n")
    if len(secs) <= 3:
        return text, [], []
    kept, dropped, other = [], [], []
    for block in re.split(r"\n\s*\n", "\n\n\n".join(secs[3:])):
        if not block.strip():
            continue
        first = block.strip("\n").split("\n", 1)[0]
        if is_pipeline_note(block) or first.startswith(PRINTED_RAW):
            dropped.append(first if first.endswith(":") else first.split(":", 1)[0] + ":")
            continue
        if not first.startswith(EDITION_NOTES):
            other.append(first if first.endswith(":") else first[:60])
        kept.append(block.strip("\n"))
    if not dropped:
        return text, [], other
    return "\n\n\n".join(secs[:3]) + ("\n\n\n" + "\n\n".join(kept) if kept else "") + "\n", dropped, other


def _mark(c: dict) -> tuple[str, str, str]:
    return (str(c.get("key", "")), str(c.get("printed", "")).strip(), str(c.get("meant", "")).strip())


def _one_block_line(text: str) -> str:
    """A printed line as one entry of a notes block: no blank line inside it (that would end the block)."""
    return re.sub(r"\n\s*\n", "\n", str(text).replace("\r\n", "\n")).strip()


def _one_line(text: str) -> str:
    """Words for one cell of the manifest: no tab or line break (shipped.tsv is tab-separated)."""
    return re.sub(r"\s+", " ", str(text)).strip()


def taken_out_why(records: list[dict], pid: str, rule) -> str:
    """Why a shipped puzzle was taken out, from the ledger: its latest drop or set-aside by a person (ship.by_person),
    as "set aside: <note> (the owner)". The person is named by role, as in the record's public copy: the manifest is
    public. "" when no such record stands (a file removed some other way)."""
    from .ship import by_person, kind_of
    latest = {}
    for r in records:
        if pid and r.get("id") in (f"drop:{pid}", f"setaside:{pid}"):
            latest[r["id"]] = r
    for rid, answer, word in ((f"drop:{pid}", "not-a-crossword", "not a crossword"), (f"setaside:{pid}", "set-aside", "set aside")):
        r = latest.get(rid) or {}
        if r.get("answer") == answer and by_person(r):
            who = {"owner": "the owner", "helper": "a helper"}.get(kind_of(r, rule), "not counted as anyone's")
            return _one_line(f"{word}: {r.get('note', '')} ({who})")
    return ""


def _norm(key: str) -> str:
    """A mark's or an edit's key, with a header under either name (ev:title, meta:title) as meta:<field>."""
    from .ship import _field
    return f"meta:{_field(key)}" if _field(key) else key


def evidenced(c: dict, evidence: list[dict]) -> bool:
    """Whether a record shows the mark's printed words were in its row and were swapped for the words meant: a change
    the packet's text review made, or an edit record, on the same row, whose before has the printed words and whose
    after has the words meant."""
    from .ship import _count
    k, printed, meant = _norm(c.get("key", "")), str(c.get("printed", "")), str(c.get("meant", ""))
    return any(_norm(e.get("key", "")) == k and _count(str(e.get("before", "")), printed) and _count(str(e.get("after", "")), meant)
               for e in evidence or [])


_TAIL = " \t*★☆·•|:;,-–—"  # what is left hanging at the end of a heading once its byline is cut: stars, separators


_STARS = re.compile(r"(?:(?<=\S)\s+|(?<=[^\s*★☆])(?=[*★☆]{2}|[★☆]))([*★☆](?:\s*[*★☆])*)\s*$")  # the difficulty marks GAMES prints after a puzzle's name


def difficulty(name: str) -> tuple[str, str]:
    """(the name without them, the marks) for a name that ends in the paper's difficulty marks ("Boo! ★★",
    "Cross Sets ★☆", "On the Rise *"); (the name, "") when it has none. The marks are set apart from the name by a
    space, or are two or more ("S.O.S.**"), or are a star itself ("Boo!★": never a footnote's), so a name ending in a
    single asterisk with no space ("Twinkle*", "Score: 3-0*": a footnote's, for all the code knows) is left alone, as
    is one with no letter or digit left before the marks ("* *"). A separator left hanging before the marks goes
    with them ("Hard: ★★" is "Hard"). In the
    marks an asterisk is the page OCR's reading of a star and is written as one ("** ★" is "★★★"); the hollow star
    is kept (GAMES's half step)."""
    t = (name or "").strip()
    m = _STARS.search(t)
    rest = t[: m.start()].rstrip(_TAIL).strip() if m else ""
    if not m or not re.search(r"\w", rest):
        return t, ""
    return rest, re.sub(r"\s+", "", m.group(1)).replace("*", "★")


_SETS = re.compile(r"[Tt]he (\w+) set \([^\"\n]*printed heading \"([^\"\n]*)\"\)")


def set_difficulty(text: str) -> dict | None:
    """The difficulty marks of a puzzle printed with two clue sets, each set's on its own printed heading ("Hard Clues
    ★★★", "Easier Clues ★": GAMES's World's Most Ornery Crossword), read from the xd's "Clue sets:" note, where
    assembly records each set's name and heading. {marks: "Hard: ★★★; Easier: ★" (the sets with marks, in the note's
    order), from: "clue sets", printed: the headings}, or None when the xd has no such note or no heading ends in
    marks. The owner, 2026-12-02: "make the Difficulty header have Hard: stars; Easy: stars"."""
    note = next((ln for ln in text.replace("\r\n", "\n").split("\n") if ln.startswith("Clue sets:")), "")
    got = [(name, difficulty(heading)[1], heading) for name, heading in _SETS.findall(note)]
    got = [g for g in got if g[1]]
    if not got:
        return None
    return {"marks": "; ".join(f"{n}: {m}" for n, m, _ in got), "from": "clue sets", "printed": "; ".join(h for _, _, h in got)}


def feature_title(text: str) -> dict | None:
    """The Title an edition takes when the transcription has none: the printed feature heading (the xd's Feature), which
    is the puzzle's name on the page when it has no other (the owner, 2026-12-02; gxd's EDITORIAL.md says the same of a
    series heading). A heading read together with its byline ("<heading> * by <Author>", the Author being the xd's own,
    and whatever was read on after it) is cut before the byline, when it is plainly one (the Author has more than one word, or a star or separator stands
    before "by"); stars and separators left at its end are dropped. An Author spelled another way than in the heading
    leaves the heading whole, byline and all: it is not guessed at. None when the xd has a Title, has no Feature, or
    nothing is left. Difficulty marks at the heading's end are returned apart (difficulty), for the edition's Difficulty
    header. A field-form xd (design/xd-fields.md) is not given one: its edition is its transcription. Returns {text, from: "feature", feature: the heading as the transcription has it}.
    The transcription keeps its Feature and stays without a Title: only the edition is given one."""
    from .ship import _header
    feature = _header(text, "Feature")
    if _header(text, "Title") or not feature:
        return None
    name, author = feature, _header(text, "Author")
    name, after = difficulty(name.strip())
    if author:
        # the byline wherever it stands: what follows it (the answers line read on, "Crossword by Mike Shenk Answers
        # in Wednesday's Collegian classifieds") is no more the name than the byline is (tidy_headers cuts the same)
        m = re.search(_by(author), name, re.I)
        # plainly a byline: a separator before "by" (a star, a dash), or an Author of more than one word. "Stand by Me"
        # with the Author "Me" is left whole
        if m and (len(author.split()) > 1 or name[:m.start()].rstrip()[-1:] in _TAIL.strip()):
            name = name[:m.start()]
    name, marks = difficulty(name.strip())
    marks = marks or after  # before the byline ("... * by A. Maker") or after it
    name = name.rstrip(_TAIL).strip()
    return {"text": name, "from": "feature", "feature": feature, **({"difficulty": marks} if marks else {})} if name else None


_ROLE = re.compile(r"\b(?:Editor|Editors)\b")  # a job title after an Author's name, in its byline


def _by(author: str) -> str:
    return r"\bby\s+" + re.escape(author) + r"(?!\w)"


def tidy_headers(text: str) -> list[dict]:
    """The headers of an xd that run on into other printed text, each with the value the edition gives it:
    [{header, text, printed, why}]. The box a heading is read from often holds the feature's name, the puzzle's
    name, its byline and a clue set's heading on one line, and the transcription keeps what was read. The edition
    cuts by what the xd's own other headers show, and never by a guess at the page:

    - Feature: cut before the puzzle's own Title, where the Title stands in it after other words and the byline
      ("by <the xd's Author>") follows it at once ("The World's Most Ornery Crossword Bits & Pieces By Henry Hook
      Hard Clues ***", Title "Bits & Pieces"); else before its byline (when it is plainly one: an Author of more
      than one word, or a star or separator before "by"). Stars and separators left at its end are dropped. A cut
      that would take difficulty marks out of an xd with no Difficulty header is not made: the marks would be lost.
    - Byline: one that ends "by <Author>" after the feature's name or the puzzle's (the Feature as cut, or the Title)
      begins at "by" ("Illustrated Crossword * by Jack Luzzatto").
    - Author: a name followed by a comma and a job title (", Crossword Puzzle Editor, The New York Times") is cut
      at the comma before the title, so what stands before it stays ("Sam Smith, Jr., Crossword Editor" is
      "Sam Smith, Jr."). The Byline keeps the title: it is the line as printed.

    Words of the page before a feature's name ("FOLD THIS PAGE The World's ...") are not covered: nothing in the xd
    says where the name begins. A field-form xd is left alone. [] when nothing runs on."""
    from .ship import _header, sectioned
    if sectioned(text):
        return []
    out = []
    title, author, feature, byline = (_header(text, h) for h in ("Title", "Author", "Feature", "Byline"))
    name = feature
    if feature:
        # the Title, whole, after other words, with the byline next: "<feature> <Title> by <Author> ..."
        m = re.search(r"(?<=\s)" + re.escape(title) + r"\s+" + _by(author), feature, re.I) if title and author else None
        if m and re.search(r"\w", feature[:m.start()]):
            name, why = feature[:m.start()], "cut before the puzzle's own Title"
        elif author:
            m = re.search(_by(author), feature, re.I)
            if m and m.start() and (len(author.split()) > 1 or feature[:m.start()].rstrip()[-1:] in _TAIL.strip()):
                name, why = feature[:m.start()], "cut before its byline"
        name = name.rstrip(_TAIL).strip() if name != feature else feature
        if name != feature and re.search(r"[*★☆]", feature[len(name):]) and not _header(text, "Difficulty"):
            name = feature  # the part cut has difficulty marks and the xd has no Difficulty header to hold them
        if name != feature and re.search(r"\w", name):
            out.append({"header": "Feature", "text": name, "printed": feature, "why": why})
        else:
            name = feature
    if byline and author:
        m = re.search(_by(author) + r"\s*$", byline, re.I)
        before = byline[:m.start()].rstrip(_TAIL).strip().lower() if m else ""
        if before and before in {name.lower(), title.lower()} - {""}:
            out.append({"header": "Byline", "text": byline[m.start():].strip(), "printed": byline,
                        "why": "begins at \"by\": the words before it are the feature's name or the puzzle's"})
    parts = author.split(",")
    at = next((i for i, p in enumerate(parts) if i and _ROLE.search(p)), 0)  # the first part after a comma that is a job title
    head = ",".join(parts[:at]).strip()
    if at and len(head.split()) > 1:
        out.append({"header": "Author", "text": head, "printed": author, "why": "the name alone: a job title follows the comma"})
    return out


def _with_header(text: str, header: str, value: str) -> str:
    """An unsectioned xd with one header's value changed, in its place (the first such line: the one _header reads)."""
    head, sep, rest = text.replace("\r\n", "\n").partition("\n\n\n")
    lines = head.split("\n")
    at = next((i for i, h in enumerate(lines) if h.startswith(header + ": ")), None)
    if at is not None:
        lines[at] = f"{header}: {value}"
    return "\n".join(lines) + sep + rest


def _with_title(text: str, title: str) -> str:
    """An unsectioned xd with Title as its first header (an empty Title line, if it had one, goes)."""
    head, sep, rest = text.replace("\r\n", "\n").partition("\n\n\n")
    return "\n".join([f"Title: {title}"] + [h for h in head.split("\n") if h.split(":")[0] != "Title"]) + sep + rest


def _with_difficulty(text: str, marks: str) -> str:
    """An unsectioned xd with a Difficulty header after its Title (after the first header, if it has no Title)."""
    head, sep, rest = text.replace("\r\n", "\n").partition("\n\n\n")
    lines = head.split("\n")
    at = next((i for i, h in enumerate(lines) if h.split(":")[0] == "Title"), 0)
    return "\n".join(lines[: at + 1] + [f"Difficulty: {marks}"] + lines[at + 1:]) + sep + rest


def make(text: str, marks: list[dict] = (), declines=(), labels=NOTE_LABELS, printed: list[dict] = (),
         records: list[dict] = (), evidence: list[dict] = ()) -> dict:
    """One puzzle's edition from its transcription (`text`, the file in xd/) and what ship recorded: `marks`, the
    corrections of the print that count under the ship rule (provenance's `corrections`); `declines`, the owner's
    "not a misprint" as (key, printed, meant); `labels`, the Notes rule; `printed`, the kept printed lines with their
    labels; `records`, the transcription's edit records (a key-letter correction the owner has since declined holds
    the edition: the transcription itself is wrong until it is shipped again); `evidence`, the changes that show a
    row's printed words were swapped before it shipped (the packet's text-review changes and the edit records: see
    NOTED_NEEDS_EVIDENCE). Marks are applied in a fixed order (key, printed, meant).

    A transcription with no Title and a Feature gets the feature heading as its edition's Title (feature_title),
    after the corrections, so a corrected Feature gives a corrected Title. Difficulty marks printed after the name
    (the Title's, or the feature heading's) leave the Title and go in a Difficulty header (the owner, 2026-12-02:
    "stars should be stripped from the title", in their own header). An xd that has a Difficulty header of its own is
    left as it is, Title and all: nothing is moved, so nothing changes unrecorded. A Feature, Byline or Author
    that runs on into other printed text is cut by what the xd's other headers show (tidy_headers), last, so the
    Title and the Difficulty are taken from the heading as it was read.

    Returns {text (None when held), held: [{code, why}], corrections: [{key, printed, meant, by, done, note}],
    declined: [{key, printed, meant, by}], notes: [the Puzzle notes lines], title: feature_title()'s, or None,
    notes_dropped and notes_other: editorial_notes()'s heads (the transcription's notes blocks the edition leaves out, and
    the ones it keeps without knowing them),
    difficulty: {marks, from: "title" or "feature", printed: that header as the transcription has it, before any
    correction}, or None; for a puzzle with two clue sets and no marks after its name, set_difficulty()'s;
    headers: tidy_headers()'s, [{header, text, printed, why}]}.
    Same inputs, same bytes."""
    from .ship import _TYPO_KEY, mark_problem, sectioned, with_notes
    if sectioned(text):
        # EPP's field form (blitz design/xd-fields.md): the paper's other words are in its ## Printed and each correction
        # is a field beside the print (^Correction, ^Answer-Correction), so the edition rewrites nothing and adds no
        # Puzzle notes block. A misprint mark from the review site has no place in the file until it is written into the
        # transcription as a field. It does not hold the edition (a held edition's file is removed, so one reviewer's mark
        # would take a published puzzle back): the edition stays the transcription, and the mark is listed, not applied
        no = {(k, p, m) for k, p, m in declines}
        key_note = "in the xd: a ^Note on each clue through the square says what the key prints (blitz world field_form)"
        rows = [{"key": k, "printed": pr, "meant": m, "by": c.get("by", ""),
                 **({"done": "noted", "note": key_note} if c.get("kind") == "a key letter read from sense" and "^Note: the answer key's letter" in text
                    else {"done": "not applied",
                          "note": "not in the xd yet: a field-form xd takes a correction as a field in its transcription (^Correction, <Header>-Correction)"}),
                 **({"kind": c["kind"]} if c.get("kind") else {})}
                for c in sorted(marks or [], key=_mark) for k, pr, m in [_mark(c)] if (k, pr, m) not in no]
        declined = [{k: c.get(k, "") for k in ("key", "printed", "meant", "by")} for c in marks or [] if _mark(c) in no]
        return {"text": text, "held": [], "corrections": rows, "declined": declined, "notes": [], "title": None, "difficulty": None, "headers": [],
                "notes_dropped": [], "notes_other": []}
    no = {(k, p, m) for k, p, m in declines}
    live = sorted((c for c in marks or [] if _mark(c) not in no), key=_mark)
    declined = [{k: c.get(k, "") for k in ("key", "printed", "meant", "by")} for c in marks or [] if _mark(c) in no]
    held = []
    undone = [e for e in records or [] if e.get("class") == "key correction" and e.get("misprint")
              and (e.get("key", ""), str(e["misprint"].get("printed", "")).strip(), str(e["misprint"].get("meant", "")).strip()) in no]
    if undone:
        held.append({"code": "key-declined", "why": "the owner declined the key correction(s) "
                     + ", ".join(f"{e['key'][5:]} {e['misprint'].get('printed')}->{e['misprint'].get('meant')}" for e in undone)
                     + " that the transcription carries: blitz ship --write ships it again with the letter as printed"})
    out, fixed, rows = corrected(text, live)
    for c, r in zip(live, rows):
        if r["done"] == "applied":
            continue
        if r["done"] == "noted":  # the row has the words meant, not the printed ones: an earlier step swapped them, if a record says so
            if not NOTED_NEEDS_EVIDENCE or evidenced(c, evidence):
                continue
            held.append({"code": "mark-unplaced", "why": f"{r['key']}: '{r['printed']}' -> '{r['meant']}': the row reads the words meant "
                         "and nothing records the printed words being there (no text-review change or edit swapped them)"})
            rows[rows.index(r)] = {**r, "done": "holds", "note": ""}  # its own state: the mark that holds the edition, no note
            continue
        bad = mark_problem(c) or not _TYPO_KEY.fullmatch(r["key"]) or r["key"].startswith("cell:")
        say = (f"{r['key']}: '{r['printed']}' -> '{r['meant']}': "
               + ("the mark is malformed or names no clue or header (" + (mark_problem(c) or "not a clue's or a header's key") + ")" if bad
                  else "neither the printed words (exactly once) nor the words meant are in the row"))
        held.append({"code": "mark-invalid" if bad else "mark-unplaced", "why": say})
    lines = [_one_block_line(p.get("text", "")) for p in printed or [] if p.get("label") in labels and str(p.get("text", "")).strip()]
    heads = [t for t in lines if {ln.strip() for ln in t.split("\n")} & {NOTES_HEAD, FIXED_HEAD}]
    if heads:  # a printed line that reads as one of the edition's block heads would split its notes wrongly
        held.append({"code": "notes-head", "why": f"a printed line the Notes rule takes reads as a block head of the edition: {heads[0][:80]!r}"})
    title = diff = None
    tidied = []
    if not held:
        from .ship import _header
        title = feature_title(out)
        if title:
            out = _with_title(out, title["text"])
            if title.get("difficulty") and not _header(out, "Difficulty"):
                diff = {"marks": title["difficulty"], "from": "feature", "printed": _header(text, "Feature")}
        elif not _header(out, "Difficulty"):  # an xd with its own Difficulty header keeps its Title whole
            name, stars = difficulty(_header(out, "Title"))
            if stars:
                out = _with_title(out, name)
                diff = {"marks": stars, "from": "title", "printed": _header(text, "Title")}
        if not diff and not _header(out, "Difficulty"):
            diff = set_difficulty(text)  # two clue sets, each with its own marks on its heading
        if diff:
            out = _with_difficulty(out, diff["marks"])
        tidied = tidy_headers(out)
        for h in tidied:
            out = _with_header(out, h["header"], h["text"])
        out, dropped, other = editorial_notes(out)
        out = with_notes(with_notes(out, lines, NOTES_HEAD), fixed, FIXED_HEAD)
    else:
        dropped, other = [], []
    return {"text": None if held else out, "held": held, "corrections": rows, "declined": declined, "notes": lines, "title": title,
            "difficulty": diff, "headers": tidied, "notes_dropped": dropped, "notes_other": other}


def sha256(data: str | bytes) -> str:
    """sha256 of text with LF line ends, so a fingerprint doesn't depend on a checkout's core.autocrlf."""
    b = data.encode("utf-8") if isinstance(data, str) else data
    return hashlib.sha256(b.replace(b"\r\n", b"\n")).hexdigest()


def code_version() -> str:
    """A fingerprint of the code that makes an edition's text, in place of a version bumped by hand: a change to any of
    it makes every edition again (run once, re-run only when invalidated)."""
    import inspect

    from . import ship
    parts = [inspect.getsource(f) for f in (make, editorial_notes, is_pipeline_note, feature_title, difficulty, set_difficulty, tidy_headers, _by, _with_header, _with_title, _with_difficulty, corrected, evidenced, _norm, _one_block_line, ship.with_notes, ship._swap, ship._word,
                                            ship._count, ship.apply_edits, ship.apply_linked, ship._header, ship.sectioned)]
    return sha256("\n".join(parts + [repr(EDITION_NOTES), repr(PIPELINE_NOTES), PRINTED_RAW, NOTES_HEAD, FIXED_HEAD, repr(NOTED_NEEDS_EVIDENCE), _TAIL, _STARS.pattern, _SETS.pattern, _ROLE.pattern]))[:16]


def kinds(transcription: str, ed: dict) -> list[str]:
    """How an edition differs from its transcription, for reports: title (its Title is the feature heading, the
    transcription having none), difficulty (the difficulty marks moved from the Title to their own header), headers (a
    Feature, Byline or Author that ran on, cut), misprint (a clue or header corrected), notes (the Notes rule's block),
    working-notes (the pipeline's notes blocks and the raw printed lines left out); [] when they are the same."""
    if not ed.get("text") or ed["text"] == transcription:
        return []
    return [k for k, on in (("title", bool(ed.get("title"))), ("difficulty", bool(ed.get("difficulty"))), ("headers", bool(ed.get("headers"))), ("misprint", any(r["done"] in ("applied", "noted") for r in ed["corrections"])), ("notes", bool(ed["notes"])), ("working-notes", bool(ed.get("notes_dropped")))) if on]


# ---- the mark that publishes the edition ---------------------------------------------------------------------------------------------

# Who recorded a publish-edition:<batch> record, besides the review site (`via: "review site"`, by account id):
CLI = "blitz cli"  # the owner's own run of `blitz edition-publish` (a shell with no agent in it): by "<owner> (blitz cli)"
FOR_OWNER = "agent for the owner"  # an agent's run of `blitz edition-publish` on the owner's word: by FOR_OWNER_BY, with
FOR_OWNER_BY = "Claude for the owner"  # the owner's words quoted verbatim and the day he said them (`owner_said`)
OWNERS_WORD = "owner's word"  # the older label of a record an agent wrote on the owner's word (the set-asides of 2026-12-02)
DAY = re.compile(r"\d{4}-\d{2}-\d{2}$")


def owner_said(r: dict) -> dict | None:
    """The owner's words a record made on his word carries: {quote, on} when both are there (the quote not blank, `on`
    a day YYYY-MM-DD), else None. With `asked` too when the record keeps the question he was answering (--asked; a
    short "Yes, publish" makes sense only beside it): shown after the quote, never required and never counted."""
    s = r.get("owner_said") if isinstance(r.get("owner_said"), dict) else {}
    quote, on = str(s.get("quote") or "").strip(), str(s.get("on") or "").strip()
    asked = str(s.get("asked") or "").strip()
    return {"quote": quote, "on": on, **({"asked": asked} if asked else {})} if quote and is_day(on) else None


def is_day(on: str) -> bool:
    """Whether `on` is a real day written YYYY-MM-DD (2026-02-31 is not)."""
    if not DAY.match(on or ""):
        return False
    try:
        date.fromisoformat(on)
    except ValueError:
        return False
    return True


def counts_as_owners(r: dict, rule) -> bool:
    """Whether a publish-edition:<batch> record is the owner's decision (design/ship.md, "Publishing the edition"). An
    allow list: a record counts only when it is one of these, its `via` matched exactly,
    - from the review site (`via: "review site"`), with an `account` (the site's user_id) among the ship rule's
      `owner_ids`; the name typed on the proof page is never enough, since anyone can type it;
    - the owner's own run of `blitz edition-publish` (`via: "blitz cli"`);
    - an agent's on the owner's word (`via: "agent for the owner"`, or the older "owner's word"), with the owner's
      words quoted and a real day he said them (`owner_said: {quote, on}`). This loosens the account-only gate of
      2026-11-16 (the button is tied to one browser, and the owner working from another device can't see it): the
      quote in the ledger is what an auditor checks it against.
    Anything else counts for nothing: no `via`, an AI reviewer's (`agent review`), any other label (`agent`, `call`,
    `watch`, `conversion`), or one cased or spaced differently; and an account on the rule's `ignore` list."""
    from .ship import SITE, _name
    if _name(r) in rule.ignore:
        return False
    via = r.get("via")
    if via == SITE:
        return bool(r.get("account")) and r.get("account") in rule.owner_ids
    if via == CLI:
        return True
    if via in (FOR_OWNER, OWNERS_WORD):
        return owner_said(r) is not None
    return False


def publications(records: list[dict], rule) -> dict[str, dict]:
    """{batch: {at, by[, said]}} for every batch whose edition the owner has published and not taken back: each
    batch's latest publish-edition:<batch> record that is the owner's (counts_as_owners), whose answer is publish.
    `said`: the owner's quoted words, for a record an agent made on his word. Anyone else's record does nothing."""
    latest = {}
    for r in records:
        rid = str(r.get("id", ""))
        if rid.startswith(PUBLISH) and counts_as_owners(r, rule):
            if r.get("at", "") >= latest.get(rid[len(PUBLISH):], {}).get("at", ""):
                latest[rid[len(PUBLISH):]] = r
    return {b: {"at": r.get("at", ""), "by": r.get("by", ""), **({"said": owner_said(r)} if owner_said(r) else {}),
                **({"editions": list(r["editions"])} if isinstance(r.get("editions"), list) else {})}
            for b, r in sorted(latest.items()) if r.get("answer") == "publish"}


def publish_plan(repo: Path, batches: list[str], take_back: bool = False) -> list[dict]:
    """What publishing (or taking back) each batch's edition would do, from the repo alone (the ledger and the manifest
    as the last `blitz edition` or `blitz ship` wrote it): per batch {batch, now: its current mark (publications) or
    None, change: whether a record would be written, rows: {status: n} in shipped.tsv, becomes: the xdids whose row
    would turn published (take back: held), stays: [(xdid, why)] the rows that stay held whatever the mark (their
    edition is held, or not yet made), record: the batch's ship record {at, shipped} or None, unshipped: [(xdid,
    why)] rows about to be published that the ship record doesn't count as shipped (they are published too)}. Raises ValueError for a batch the publication never shipped."""
    from .ship import ledger, provenance, rule_of
    repo = Path(repo)
    known = {r.get("batch", "") for r in provenance(repo)} - {""}
    bad = [b for b in batches if b not in known]
    if bad:
        raise ValueError(f"no puzzle of {repo.name} was shipped in {', '.join(bad)} (its batches: {', '.join(sorted(known)) or 'none'})")
    marks, man = publications(ledger(repo), rule_of(repo)), read_manifest(repo)
    out = []
    for b in batches:
        rows = [r for r in man.values() if r.get("batch") == b]
        counts = {s: sum(r["status"] == s for r in rows) for s in STATUSES}
        if take_back:
            becomes = [r["xdid"] for r in rows if r["status"] == "published"]
        else:
            becomes = [r["xdid"] for r in rows if r["status"] == "published"
                       or (r["status"] == "held" and r.get("why", "").startswith("not-published") and r.get("edition"))]
        stays = [(r["xdid"], r.get("why", "")) for r in rows if r["status"] == "held" and r["xdid"] not in becomes]
        # the batch's ship record (pipeline/ship/<batch>.json), where it has one: a row about to be published that the
        # record does not count as shipped (held there since, e.g. proof-stale), named so the person publishing sees it
        f = repo / "pipeline" / "ship" / f"{b}.json"
        rec = json.loads(f.read_text(encoding="utf-8")) if f.exists() else None
        unshipped = []
        if rec and not take_back:
            by_x = {p.get("xdid"): p for p in rec.get("puzzles") or [] if p.get("xdid")}
            for x in becomes:
                q = by_x.get(x)
                if not q:
                    unshipped.append((x, "not in the ship record"))
                elif q.get("status") != "shipped":
                    unshipped.append((x, f"{q.get('status', '')}: {q.get('reason', '')}" + (f" ({q['why']})" if q.get("why") else "")))
        now = marks.get(b)
        out.append({"batch": b, "now": now, "change": bool(now) == take_back, "rows": counts, "becomes": becomes, "stays": stays,
                    "record": {"at": rec.get("at", ""), "shipped": (rec.get("counts") or {}).get("shipped")} if rec else None,
                    "unshipped": unshipped})
    return out


def publish_record(batch: str, take_back: bool, by: str, via: str, at: str, said: dict | None = None, note: str = "",
                   editions: list[str] | None = None) -> dict:
    """The ledger's publish-edition:<batch> record `blitz edition-publish` writes. editions: the xdids whose editions
    this publishes (publish_plan's `becomes`), so the record says what the word covered: a puzzle shipped into the
    published edition later is not one of them (the ship record's edition_published.covers)."""
    return {"id": f"{PUBLISH}{batch}", "answer": "unpublish" if take_back else "publish", "by": by, "at": at, "via": via,
            "note": note or ("taken back" if take_back else "edition published") + " by blitz edition-publish",
            **({"owner_said": said} if said else {}),
            **({"editions": sorted(editions)} if editions is not None and not take_back else {})}


def covers(published: dict, rows: list[dict], editions: dict, shipped_at: dict[str, str]) -> dict | None:
    """What the batch's publish record covered, of the puzzles whose editions are published now (shipped, the edition
    made): {count, since: [xdid], how[, unknown: [xdid]]}. `since`: published now and not covered, shipped into the
    published edition later. From the record's own list (publish_record's editions) where it has one; else from the
    as-shipped files' times (shipped_at, pid: at): a puzzle shipped, or shipped again changed, after the record's `at`;
    `unknown`: a shipped puzzle with no as-shipped file to tell (shipped before they were kept), counted in neither.
    None when the edition is not published."""
    if not (published or {}).get("published"):
        return None
    now = {r["xdid"]: r["pid"] for r in rows if r.get("status") == "shipped" and r.get("xdid")
           and (editions.get(r["pid"]) or {}).get("status") == "made"}
    if isinstance(published.get("editions"), list):
        listed = set(published["editions"])
        since, how = sorted(x for x in now if x not in listed), "the publish record's list of the puzzles it published"
    else:
        at = published.get("at", "")
        unknown = sorted(x for x, pid in now.items() if not shipped_at.get(pid))
        since = sorted(x for x, pid in now.items() if shipped_at.get(pid) and shipped_at[pid] > at)
        how = ("not listed by the publish record (made before it listed them): from the as-shipped files' times, "
               "the puzzles shipped, or shipped again changed, after it")
        return {"count": len(now) - len(since) - len(unknown), "since": since, "how": how,
                **({"unknown": unknown} if unknown else {})}
    return {"count": len(now) - len(since), "since": since, "how": how}


def append_ledger(repo: Path, recs: list[dict]) -> None:
    f = Path(repo) / "fixes" / "decisions.jsonl"
    f.parent.mkdir(parents=True, exist_ok=True)
    with f.open("a", encoding="utf-8", newline="\n") as fh:
        fh.writelines(json.dumps(r, ensure_ascii=False) + "\n" for r in recs)


def owner_declines(records: list[dict], pid: str, rule) -> set:
    """ship.owner_declines over a given list of ledger records (the ledger and the review site's records not in it
    yet): (key, printed, meant) from each of the owner's accounts' latest proof record on the puzzle."""
    from .ship import _name, kind_of
    latest = {}
    for r in records:
        if r.get("id") == f"proof:{pid}" and kind_of(r, rule) == "owner" and _name(r) not in rule.ignore:
            latest[r.get("by", "")] = r
    return {(str(d.get("key", "")), str(d.get("printed", "")).strip(), str(d.get("meant", "")).strip())
            for r in latest.values() for d in ((r.get("proof") or {}).get("review") or {}).get("declines") or [] if isinstance(d, dict)}


# ---- a publication's editions and its manifest ----------------------------------------------------------------------

def _tsv(path: Path) -> list[dict]:
    from .ship import _tsv as read
    return read(path)


def _row_tsv(r: dict) -> str:
    from .ship import CONTROL
    return "\t".join(CONTROL.sub(" ", str(r.get(c, "") or "")) for c in COLS)


def read_manifest(repo: Path) -> dict[str, dict]:
    return {r["xdid"]: r for r in _tsv(Path(repo) / MANIFEST)}


def write_manifest(repo: Path, rows: dict[str, dict]) -> Path:
    """shipped.tsv: a header and one row per xdid in xdid order. A row the earlier manifest had and `rows` lacks is
    kept, as withdrawn: a row is never dropped."""
    f = Path(repo) / MANIFEST
    old = read_manifest(repo)
    for x, r in old.items():
        if x not in rows:
            rows[x] = {**r, "status": "withdrawn", "why": r["why"] if r.get("status") == "withdrawn" else "not advertised any more: not in xd/"}
    feed_columns(repo, rows, old)
    f.write_text("\t".join(COLS) + "\n" + "".join(_row_tsv(rows[x]) + "\n" for x in sorted(rows)), encoding="utf-8", newline="\n")
    return f


def feed_columns(repo: Path, rows: dict[str, dict], old: dict[str, dict], today: str = "") -> None:
    """Fill each row's updated_at, form and page_url (COLS, the feed's columns). updated_at moves only when the row's file
    changes (its edition_sha256, or its transcription_sha256 while it has no edition): a row the earlier manifest had with
    the same hash keeps its date (one written before the column existed takes its shipped_at), any other gets today."""
    from .ship import sectioned
    today = today or date.today().isoformat()
    for x, r in rows.items():
        was = old.get(x) or {}
        sha = r.get("edition_sha256") or r.get("transcription_sha256") or ""
        same = sha and sha == (was.get("edition_sha256") or was.get("transcription_sha256") or "")
        if not sha:  # no file to have changed (a row withdrawn before the hashes): the date it had, never a new one each run
            r["updated_at"] = was.get("updated_at") or r.get("shipped_at") or today
            same = True
        r["updated_at"] = (was.get("updated_at") or r.get("shipped_at") or today) if same else today
        t = Path(repo) / (r.get("transcription") or f"xd/{x}.xd")
        r["form"] = ("v2" if sectioned(t.read_text(encoding="utf-8")) else "v1") if t.exists() else (was.get("form") or "")
        r["page_url"] = r.get("record_url") or r.get("proof_url") or ""


def _record_pages(repo: Path) -> dict[str, str]:
    """{xdid: url} of the record pages the publication has published (pipeline/record-pages.tsv: xdid, url). A URL is
    never made up from the pattern: a page that isn't published would answer 404."""
    return {r["xdid"]: r["url"] for r in _tsv(Path(repo) / "pipeline" / "record-pages.tsv") if r.get("xdid") and r.get("url")}


def _as_shipped(repo: Path, row: dict) -> dict | None:
    f = Path(repo) / "pipeline" / "ship" / str(row.get("batch", "")) / "as-shipped" / f"{row.get('pid', '')}.json"
    try:
        return json.loads(f.read_text(encoding="utf-8")) if f.exists() else None
    except ValueError:
        return None


def inputs(repo: Path, row: dict, text: str, plan: dict | None = None) -> dict:
    """What a shipped puzzle's edition is made from, besides the transcription and the owner's declines: its marks,
    printed lines and edit records, from the freshest record of them that describes this very transcription: the
    ship plan being made (`blitz ship`), else the as-shipped file the last record left (pipeline/ship/<batch>/
    as-shipped/<pid>.json), else its provenance row (written when it shipped)."""
    from .ship import _printed, fingerprint
    fp = fingerprint(text)
    x = ((plan or {}).get("passing") or {}).get(row.get("pid", ""))
    from .ship import packet_edits
    if x and fingerprint(x["text"]) == fp:
        pk = plan["packs"][row["pid"]]
        return {"from": "the ship plan", "marks": x.get("corrections", []), "records": x.get("edit_records", []),
                "packet": packet_edits(pk["ocr"], pk["review"]),
                "printed": _printed(pk["ocr"], pk["review"], {k: v for k, v in (x.get("edit_values") or {}).items() if k in x["edits"]})}
    doc = _as_shipped(repo, row)
    if doc and doc.get("xd_fp") == fp:
        return {"from": "the as-shipped file", "marks": doc.get("corrections", []), "records": (doc.get("edits") or {}).get("records", []),
                "packet": (doc.get("edits") or {}).get("packet", []), "printed": doc.get("printed", [])}
    if row.get("xd") == fp:
        return {"from": "provenance.jsonl", "marks": row.get("corrections", []), "records": (row.get("edits") or {}).get("records", []),
                "packet": (row.get("edits") or {}).get("packet", []), "printed": row.get("printed", [])}
    return {"from": "", "marks": [], "records": [], "packet": [], "printed": []}  # nothing recorded describes this transcription


def _key(ins: dict) -> str:
    return sha256(json.dumps(ins, sort_keys=True, ensure_ascii=False))


def run(repo: Path, pub: str, plan: dict | None = None, today: str = "", only: set | frozenset | None = None) -> dict:
    """Every shipped puzzle's edition, the record of what each was made from, and the manifest, from the repo alone:
    xd/, provenance, the ledger (the publish mark, the owner's declines) and the as-shipped files. `plan`: the ship plan
    being made, whose marks are the freshest (blitz ship takes the review site's records into the ledger before it
    calls this, so nothing here rests on data the repo doesn't hold). `only`: the xdids to make (a puzzle shipped from
    its folder, src/blitz/run/ship.py): every other puzzle's edition, record entry and manifest row is kept exactly as it
    was. Returns a summary: {made, remade, unchanged, held, differ, kinds, holds, removed, sources, published_by_batch,
    rows}."""
    from .ship import PROOF_PAGE, _header, fingerprint, ledger, provenance, rule_of
    repo, today = Path(repo), today or date.today().isoformat()
    if not (repo / "provenance.jsonl").exists():
        raise ValueError(f"{repo} has no provenance.jsonl: nothing here was shipped by blitz ship. A publication that came by "
                         "the older path (Judge) gets its manifest from its own list of what it published: blitz edition <pub> --older-path")
    rule, records = rule_of(repo), ledger(repo)
    labels, labels_from = notes_labels(repo, pub, records)
    published = publications(records, rule)
    rec_file = repo.joinpath(*RECORD)
    old = json.loads(rec_file.read_text(encoding="utf-8")).get("puzzles", {}) if rec_file.exists() else {}
    prov = {r["xdid"]: r for r in provenance(repo)}
    pages = _record_pages(repo)
    files = {f.stem: f for f in sorted((repo / "xd").glob("*.xd"))}
    out_dir = repo / EDITION
    summary = {"made": 0, "remade": 0, "unchanged": 0, "held": 0, "differ": 0, "kinds": {}, "holds": {}, "puzzles": len(files),
               "notes_from": labels_from, "published": published, "removed": [], "sources": [], "published_by_batch": {}}
    made, rows, before = {}, {}, read_manifest(repo)
    version = code_version()
    for xdid in sorted(set(files) | set(prov)):
        if only is not None and xdid not in only:  # another puzzle: left exactly as the last run left it
            if xdid in before:
                rows[xdid] = before[xdid]
            if xdid in old:
                made[xdid] = old[xdid]
            continue
        row, f = prov.get(xdid), files.get(xdid)
        mrow = {"xdid": xdid, "batch": (row or {}).get("batch", ""), "shipped_at": ((row or {}).get("shipped") or {}).get("at", ""),
                "proof_url": (row.get("proof_url") or PROOF_PAGE + row["pid"]) if row and row.get("pid") else "", "record_url": pages.get(xdid, "")}
        if not f:  # withdrawn: the row keeps its last values; its edition file goes
            last = before.get(xdid) or {}
            said = taken_out_why(records, (row or {}).get("pid", ""), rule)  # from the ledger, so the repo alone gives it again
            rows[xdid] = {**mrow, **{k: v for k, v in last.items() if v}, "status": "withdrawn",
                          "why": "not in xd/: shipped, then taken out" + (f" ({said})" if said else "") if said or last.get("status") != "withdrawn"
                          else last["why"]}
            if (out_dir / f"{xdid}.xd").exists():
                (out_dir / f"{xdid}.xd").unlink()
                summary["removed"].append(xdid)
            continue
        text = f.read_text(encoding="utf-8")
        mrow.update(date=_header(text, "Date"), number=_header(text, "Number"), transcription=f"xd/{xdid}.xd",
                    transcription_sha256=sha256(f.read_bytes()))  # LF line ends
        if not row:
            rows[xdid] = {**mrow, "status": "held", "why": "no-provenance: in xd/ with no provenance row (not shipped by blitz ship)"}
            continue
        src = inputs(repo, row, text, plan)
        ev = [e for e in list(src["packet"] or []) + list(src["records"] or []) if str(e.get("before", "")) != str(e.get("after", ""))]
        ins = {"version": version, "transcription_sha256": mrow["transcription_sha256"],
               "marks": sorted(list(_mark(c)) for c in src["marks"] or []),  # who marked it isn't hashed: copies name people differently
               "evidence": sorted([_norm(e.get("key", "")), str(e.get("before", "")), str(e.get("after", ""))] for e in ev),
               "unrecorded": not src["from"],
               "declines": sorted(list(d) for d in owner_declines(records, row.get("pid", ""), rule)),
               "notes_rule": list(labels), "printed": [[p.get("label", ""), p.get("text", "")] for p in src["printed"] or []],
               "key_corrections": sorted([e.get("key", ""), str(e["misprint"].get("printed", "")).strip(), str(e["misprint"].get("meant", "")).strip()]
                                         for e in src["records"] or [] if e.get("class") == "key correction" and e.get("misprint"))}
        key, prior = _key(ins), old.get(xdid) or {}
        target = out_dir / f"{xdid}.xd"
        same = (prior.get("inputs_sha256") == key and
                (target.exists() and sha256(target.read_bytes()) == prior.get("edition_sha256") if prior.get("status") == "made"
                 else not target.exists()))
        if same:
            ed_entry = prior
            summary["unchanged"] += 1
        else:
            ed = make(text, src["marks"], {tuple(d) for d in ins["declines"]}, labels, src["printed"], src["records"], ev)
            if not src["from"]:
                ed = {**ed, "text": None, "held": [{"code": "marks-stale", "why": "no record of its marks describes this transcription "
                                                    "(the ship plan, its as-shipped file and its provenance row all have another fingerprint)"}]}
            if prior and prior.get("marks_from") != src["from"]:
                summary["sources"].append({"xdid": xdid, "was": prior.get("marks_from", ""), "now": src["from"] or "nothing"})
            ed_entry = {"status": "held" if ed["held"] else "made", "inputs_sha256": key, "inputs": ins, "marks_from": src["from"],
                        "notes_from": labels_from, "made_at": today, "held": ed["held"], "corrections": ed["corrections"],
                        "declined": ed["declined"], "notes": ed["notes"], "kinds": kinds(text, ed),
                        **({"title": ed["title"]} if ed.get("title") else {}),
                        **({"difficulty": ed["difficulty"]} if ed.get("difficulty") else {}),
                        **({"headers": ed["headers"]} if ed.get("headers") else {}),
                        **({"notes_dropped": ed["notes_dropped"]} if ed.get("notes_dropped") else {}),
                        **({"notes_other": ed["notes_other"]} if ed.get("notes_other") else {}),
                        "edition_sha256": sha256(ed["text"]) if ed["text"] is not None else ""}
            if ed["text"] is None:
                if target.exists():
                    target.unlink()
            else:
                out_dir.mkdir(exist_ok=True)
                target.write_text(ed["text"], encoding="utf-8", newline="\n")
            summary["remade" if prior else "made"] += 1
        made[xdid] = ed_entry
        for h in ed_entry.get("notes_other") or []:
            summary.setdefault("notes_other", {}).setdefault(h, []).append(xdid)
        for k in ed_entry.get("kinds") or []:
            summary["kinds"][k] = summary["kinds"].get(k, 0) + 1
        summary["differ"] += bool(ed_entry.get("kinds"))
        pub_mark = published.get(row.get("batch", ""))
        if ed_entry["status"] == "held":
            summary["held"] += 1
            for h in ed_entry["held"]:
                summary["holds"][h["code"]] = summary["holds"].get(h["code"], 0) + 1
            status, why = "held", "; ".join(f"{h['code']}: {h['why']}" for h in ed_entry["held"])
        elif not pub_mark:
            status, why = "held", f"not-published: the edition of the batch {row.get('batch', '')} has not been published"
        else:
            status, why = "published", "; ".join(f"{c}: {CODES[c]}" for c in row.get("codes") or [] if c in CODES)
            summary["published_by_batch"][row.get("batch", "")] = summary["published_by_batch"].get(row.get("batch", ""), 0) + 1
        rows[xdid] = {**mrow, "status": status, "why": why, "published": (pub_mark or {}).get("at", "")[:10] if status == "published" else "",
                      **({"edition": f"{EDITION}/{xdid}.xd", "edition_sha256": ed_entry["edition_sha256"]} if ed_entry["status"] == "made" else {})}
    rec_file.parent.mkdir(parents=True, exist_ok=True)
    rec_file.write_text(json.dumps({"_about": "blitz edition: what each puzzle's edition (edition/<xdid>.xd) was made from, so it is made "
                                              "again only when that changes. Format: blitz design/ship.md, \"The edition\".",
                                    "version": version, "puzzles": dict(sorted(made.items()))}, ensure_ascii=False, indent=1, sort_keys=False) + "\n",
                        encoding="utf-8", newline="\n")
    write_manifest(repo, rows)
    after = read_manifest(repo)
    summary["rows"] = {s: sum(r["status"] == s for r in after.values()) for s in STATUSES}
    summary["folders_refreshed"] = refresh_folders(repo, prov, after, made)
    return summary


def refresh_folders(repo: Path, prov: dict[str, dict], rows: dict[str, dict], made: dict[str, dict]) -> list[str]:
    """A puzzle shipped from its folder (src/blitz/run/ship.py) records in puzzle.json's `shipped` its edition and its
    manifest row as they stood at the ship. Publishing the edition (or taking it back), or making it again, changes them
    afterwards with no new ship, and the puzzle page draws them from puzzle.json, never from shipped.tsv: so bring each
    folder's two up to date with what this run wrote, and log the change. Returns the xdids whose folder changed."""
    from .run import folder as F
    done = []
    for xdid, row in prov.items():
        d = repo / row.get("folder", "") if row.get("run") == "puzzle folder" and row.get("folder") else None
        p = F.load(d, "puzzle.json") if d and d.is_dir() else None
        s = (p or {}).get("shipped")
        if not s or s.get("xdid") != xdid or xdid not in rows:
            continue
        m, e = rows[xdid], made.get(xdid) or {}
        man = {"status": m.get("status"), "why": m.get("why", ""), "updated_at": m.get("updated_at", "")}
        ed = {"status": e.get("status"), "path": m.get("edition", ""), "sha256": m.get("edition_sha256", ""),
              "held": e.get("held") or [], "kinds": e.get("kinds") or []}
        if s.get("manifest") == man and s.get("edition") == ed:
            continue
        was = s.get("manifest") or {}
        s["manifest"], s["edition"] = man, ed
        F.save(d, "puzzle.json", p)
        F.log(d, "edition", f"{xdid}: manifest {was.get('status')} → {man['status']}" + (f" ({man['why']})" if man["why"] else "")
              + f"; edition {ed['status']}")
        done.append(xdid)
    return done


def older_path(repo: Path) -> dict:
    """The one-off manifest of a publication shipped by the older path, before the edition step (Judge). Its xd/ files
    are transcriptions (they carry Source:, Provenance: and the OCR's flags), not editions: each row lists its
    transcription and no edition, held, with a `why` saying its edition went out by the older path and not through this
    manifest. The list the older path kept (gxd-exports.tsv) gives record_url and proof_url, and a row it lists that
    xd/ lacks is withdrawn. No edition/ is written."""
    from .ship import _header
    repo = Path(repo)
    if (repo / "provenance.jsonl").exists():
        raise ValueError(f"{repo} has provenance.jsonl: its manifest comes from blitz ship (blitz edition <pub>), not the older path")
    exp = {r["xdid"]: r for r in _tsv(repo / "gxd-exports.tsv")}
    if not exp:
        raise ValueError(f"{repo} has no gxd-exports.tsv rows: nothing says which puzzles the older path published")
    rows = {}
    for f in sorted((repo / "xd").glob("*.xd")):
        text, e = f.read_text(encoding="utf-8"), exp.get(f.stem) or {}
        rows[f.stem] = {"xdid": f.stem, "date": _header(text, "Date"), "number": _header(text, "Number"), "status": "held",
                        "why": "older-path: shipped before the edition step; its edition went out by the older path, not through "
                               "this manifest, which lists the transcription only",
                        "transcription": f"xd/{f.stem}.xd", "transcription_sha256": sha256(f.read_bytes()),
                        "record_url": e.get("record_url", ""), "proof_url": e.get("proof_url", "")}
    for x, e in exp.items():
        if x not in rows:
            rows[x] = {"xdid": x, "date": e.get("date", ""), "number": e.get("number", ""), "status": "withdrawn",
                       "why": "in the older path's list, not in xd/", "record_url": e.get("record_url", ""), "proof_url": e.get("proof_url", "")}
    write_manifest(repo, rows)
    return {s: sum(r["status"] == s for r in read_manifest(repo).values()) for s in STATUSES}


# ---- what the ship plan shows: each passing puzzle's edition, and whether the batch's edition is published ----------------------------

def preview(repo: Path, pub: str, p: dict, records: list[dict], rule) -> dict[str, dict]:
    """{pid: the edition of the xd as it will ship} for every puzzle the plan passes, made by make() from what the
    plan recorded, for the ship record and the as-shipped files: {status (made | held), path, xd (None when held),
    xd_fp, sha256, held, corrections, declined, notes, kinds, notes_from}. The step itself (run) writes the file."""
    from .ship import _printed, fingerprint, packet_edits
    labels, labels_from = notes_labels(repo, pub, records)
    out = {}
    for pid, x in sorted((p.get("passing") or {}).items()):
        pk = p["packs"][pid]
        printed = _printed(pk["ocr"], pk["review"], {k: v for k, v in (x.get("edit_values") or {}).items() if k in x["edits"]})
        ev = [e for e in packet_edits(pk["ocr"], pk["review"]) + list(x.get("edit_records", [])) if str(e.get("before", "")) != str(e.get("after", ""))]
        ed = make(x["text"], x.get("corrections", []), owner_declines(records, pid, rule), labels, printed, x.get("edit_records", []), ev)
        out[pid] = {"status": "held" if ed["held"] else "made", "path": f"{EDITION}/{x['xdid']}.xd", "xd": ed["text"],
                    "xd_fp": fingerprint(ed["text"]) if ed["text"] is not None else "", "sha256": sha256(ed["text"]) if ed["text"] is not None else "",
                    "held": ed["held"], "corrections": ed["corrections"], "declined": ed["declined"], "notes": ed["notes"],
                    "kinds": kinds(x["text"], ed), "notes_from": labels_from, **({"title": ed["title"]} if ed.get("title") else {}),
                    **({"difficulty": ed["difficulty"]} if ed.get("difficulty") else {}),
                    **({"headers": ed["headers"]} if ed.get("headers") else {})}
    return out


def published_of(records: list[dict], rule, batch: str) -> dict:
    """Whether the batch's edition is published, for the ship record: {published: bool, at, by[, said]} (by: the
    owner's record's by; said: the owner's quoted words when an agent recorded it on his word)."""
    r = publications(records, rule).get(batch)
    return {"published": True, **r} if r else {"published": False, "at": "", "by": ""}
