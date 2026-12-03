"""The edition check: mechanical checks over every published edition of a publication, as one pass.

Per-puzzle review judges one puzzle against its own OCR. This reads the editions themselves (edition/<xdid>.xd, as
shipped.tsv lists them) for what shows only in the file or across the set: squares still unknown though a key was
matched, clue numbers that don't fit the grid, clues with no text, answers no other puzzle in gxd has (a rebus or a
digit read as a letter: "ROUTEGG"), garbled notes, and headers that are outliers in the batch (one constructor spelled
three ways, an Author that is more than a name). GAMES, 2026-12-03: three gimmick puzzles and a run of header faults
passed review and the ship gate and were found by gxd's import review.

Its output is pipeline/edition-check.json (formats/edition-check.md), kept in the publication's repo. `blitz ship`
reads it (ship.edition_check) and puts each finding on its puzzle in the ship record with its proof page row; the
batch page's "Edition check" list draws that. Nothing here reads a scan or changes a puzzle: a finding says where to
look.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

FORMAT = "edition-check/1"
FILE = ("pipeline", "edition-check.json")
WORDS_FORMAT = "gxd-answers/1"
SMALL = 6  # an answer this short that no gxd puzzle has is a doubt; a longer one is as likely a theme entry
UNSEEN_MIN = 2  # how many such answers make a finding: one alone is common in a sound puzzle (TRACS, HONDOS)
MAX_LISTED = 12  # labels or words named in one finding's sentence
USUAL_OPENING = (5, 0.1)  # a Byline's opening is the publication's own way when this many puzzles, and this share, have it
CHECKS = {  # code: (level, what it looks for), in the order the format's document lists them
    "unknown-squares": ("error", "squares still unknown in a grid whose answer key was matched"),
    "not-letters": ("warning", "squares that are not letters, which no Rebus header explains"),
    "numbering": ("error", "clue numbers that don't fit the grid: an answer with no clue, a clue with no answer, a number twice, a line among the clues that is not a clue"),
    "answer-differs": ("error", "a clue's answer that is not the grid's"),
    "short-answers": ("warning", "answers under three letters"),
    "asymmetric": ("warning", "black squares that are not symmetric"),
    "no-clue-text": ("warning", "clues with no text"),
    "odd-clue": ("warning", "a clue that is one or two characters, or has characters a printed clue rarely has"),
    "unseen-answers": ("warning", f"{UNSEEN_MIN} or more answers of {SMALL} letters or fewer that no puzzle in gxd has"),
    "garbled-notes": ("warning", "a line of the notes that reads as broken OCR"),
    "notes-twice": ("warning", "a line of the notes that is there twice"),
    "clues-in-notes": ("warning", "a line of the notes that reads as clues run together"),
    "no-title": ("error", "no Title"),
    "title-form": ("warning", "a Title that ends in marks or carries a byline"),
    "no-author": ("warning", "no Author"),
    "author-form": ("warning", "an Author that is more than a name, initials only, or all in capitals"),
    "author-variant": ("warning", "an Author spelled another way on more of the publication's puzzles"),
    "byline-form": ("warning", "a Byline that carries marks, or opens as few of the publication's do"),
}


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _git(repo: Path, *args: str) -> str:
    try:
        return subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, timeout=30).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return ""


# ---- the answers gxd has: made once from a gxd checkout, reused until gxd moves ----------------

def grid_answers(rows: list[str]) -> list[str]:
    """Every run of squares between blocks, across and down, of a grid's rows."""
    return [w for line in rows + ["".join(c) for c in zip(*rows)] for w in re.split(r"[#_]", line) if w]


def make_words(gxd: Path, exclude: str, out: Path) -> dict:
    """Write the answers file: {format, made, gxd_commit, exclude, puzzles, answers: {ANSWER: how many puzzles}} from
    every .xd under a gxd checkout but the publication's own shelf (its puzzles would vouch for themselves)."""
    n, files = Counter(), 0
    for d in sorted(os.listdir(gxd)):
        if d.startswith(".") or d == exclude or not (gxd / d).is_dir():
            continue
        for root, _, names in os.walk(gxd / d):
            for name in names:
                if not name.endswith(".xd"):
                    continue
                try:
                    text = open(os.path.join(root, name), encoding="utf-8", errors="replace").read()
                except OSError:
                    continue
                parts = re.split(r"\n{3,}", text.replace("\r\n", "\n").strip())
                rows = [r for r in parts[1].split("\n") if r] if len(parts) > 1 else []
                if not rows or len({len(r) for r in rows}) != 1:
                    continue
                files += 1
                n.update({w for w in grid_answers(rows) if len(w) >= 3 and w.isalpha() and w.isupper()})
    d = {"format": WORDS_FORMAT, "made": _now(), "gxd_commit": _git(gxd, "rev-parse", "HEAD"), "exclude": exclude,
         "puzzles": files, "answers": dict(n)}
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(d), encoding="utf-8")
    return d


def read_words(path: Path) -> dict:
    d = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(d, dict) or d.get("format") != WORDS_FORMAT or not isinstance(d.get("answers"), dict):
        raise ValueError(f"{path} is not {WORDS_FORMAT}")
    return d


# ---- one edition ----------------

_CLUE = re.compile(r"([AD])(\d+)\. (.*) ~ (.*)$")  # the last " ~ ": a clue can have one of its own
_SET = re.compile(r"([AD])(\d+) \^([A-Za-z][\w-]*): ?(.*)$")
_NO_TEXT = re.compile(r"^\s*(\[missing\]|\[XXX\])?\s*$")
_ODD = re.compile(r"[|{}\\<>`^~¹²³§¶]")
_ELLIPSIS = re.compile(r"\.(?:\s\.){2,}")  # ". . ." as printed, which is not garbling
_COMMON = {"a", "i", "am", "an", "as", "at", "be", "by", "do", "go", "he", "if", "in", "is", "it", "me", "my", "no", "of",
           "on", "or", "so", "to", "up", "us", "we"}
_CLUE_RUN = re.compile(r"(?<!\d)\d{1,3} [A-Z\"“][a-z]")  # a clue's number and its first word; three in a line: "47 Aggregate 48 Boot part 49 German pronouns"
BLACK = "#_"  # a black square, and a square outside the puzzle's shape
_STARS = re.compile(r"[*★☆]\s*$")
_NOTE_HEAD = re.compile(r"^[A-Z][^\n]{0,60}:$")


def parse(text: str) -> dict | None:
    """{headers, grid, clues: [(dir, num, set, text, answer)], stray: [lines among the clues that are not clues],
    notes: [lines]} of an edition in the blank-line form; None for one in the sectioned form (not checked here)."""
    text = text.replace("\r\n", "\n").strip()
    if text.startswith("## "):
        return None
    parts = re.split(r"\n{3,}", text)
    if len(parts) < 2:
        return None
    clues, stray = [], []
    for ln in parts[2].split("\n") if len(parts) > 2 else []:
        m, s = _CLUE.match(ln), _SET.match(ln)
        if m:
            clues.append((m[1], int(m[2]), "", m[3], m[4]))
        elif s:
            clues.append((s[1], int(s[2]), s[3], s[4], ""))
        elif ln.strip():
            stray.append(ln)
    headers = dict(ln.split(": ", 1) for ln in parts[0].split("\n") if ": " in ln)
    return {"headers": headers, "rebus": dict(kv.split("=", 1) for kv in headers.get("Rebus", "").split() if "=" in kv),
            "grid": [r for r in parts[1].split("\n") if r], "clues": clues, "stray": stray,
            "notes": [ln for part in parts[3:] for ln in part.split("\n") if ln.strip()]}


def slots(grid: list[str]) -> dict[tuple[str, int], tuple[str, int, int]]:
    """{(dir, number): (the answer as the grid has it, row, col)} by the usual numbering; row and col from 1."""
    h, w = len(grid), len(grid[0])
    blk = lambda r, c: r < 0 or c < 0 or r >= h or c >= w or grid[r][c] in BLACK
    out, n = {}, 0
    for r in range(h):
        for c in range(w):
            if blk(r, c):
                continue
            across, down = blk(r, c - 1) and not blk(r, c + 1), blk(r - 1, c) and not blk(r + 1, c)
            n += across or down
            if across:
                e = next(i for i in range(c, w + 1) if blk(r, i))
                out[("A", n)] = (grid[r][c:e], r + 1, c + 1)
            if down:
                e = next(i for i in range(r, h + 1) if blk(i, c))
                out[("D", n)] = ("".join(grid[i][c] for i in range(r, e)), r + 1, c + 1)
    return out


def _garbled(ln: str) -> bool:
    """A line of the notes that reads as broken OCR: stray punctuation, wide gaps, or a run of one- and two-letter
    scraps that are not words. A printed ". . ." and a run of small words ("if it is up to us") are neither."""
    ln = _ELLIPSIS.sub("…", ln)
    if re.search(r"[,.;]\s+[,.;]\s|\S\s{2,}\S.*\S\s{2,}\S", ln):
        return True
    run = 0
    for t in ln.split():
        scrap = len(t) <= 2 and t.isalpha() and t.lower() not in _COMMON
        run = run + 1 if len(t) <= 2 and t.isalpha() else 0
        if run >= 5 and scrap:
            return True
    return False


def opening(byline: str) -> str:
    """How a Byline opens: its first two words, letters only, any case ("Submitted by", "The above")."""
    return " ".join(re.sub(r"[^a-z]", "", t.lower()) for t in byline.split()[:2])


def _named(items: list[str]) -> str:
    return ", ".join(items[:MAX_LISTED]) + (f" and {len(items) - MAX_LISTED} more" if len(items) > MAX_LISTED else "")


def check_one(text: str, answers: dict | None, usual: frozenset | set = frozenset()) -> list[dict] | None:
    """The findings of one edition's own text: [{code, level, says, where}]; None when it is in a form not checked.
    answers: gxd's (read_words()["answers"]), or None to leave the unseen-answers check out. usual: the Byline openings
    that are the publication's own way (run() counts them), beside "by" and its like."""
    x = parse(text)
    if x is None:
        return None
    out = []
    add = lambda code, says, where="": out.append({"code": code, "level": CHECKS[code][0], "says": says, "where": where})
    hdr, grid, rebus, lab = x["headers"], x["grid"], x["rebus"], lambda k: f"{k[0]}{k[1]}"
    full = lambda s: "".join(rebus.get(c, c) for c in s).upper()  # an answer as its clue's line has it: rebus squares spelled out, a marked (lowercase) square as its letter
    if not grid or len({len(r) for r in grid}) != 1:
        add("numbering", "the grid's rows are not one length", "grid")
        return out
    cells = "".join(grid)
    unknown, letters = cells.count("."), sum(c.isalpha() for c in cells)
    if unknown and hdr.get("Solution", "").startswith("matched"):
        r, c = next((i + 1, row.index(".") + 1) for i, row in enumerate(grid) if "." in row)
        add("unknown-squares", f"{unknown} square(s) unknown of {unknown + letters}, though the answer key was matched (Solution: {hdr['Solution']})", f"cell:r{r}c{c}")
    odd = sorted({c for c in cells if not (c.isalpha() or c in BLACK + "." or c in rebus)})
    if odd:
        r, c = next((i + 1, j + 1) for i, row in enumerate(grid) for j, ch in enumerate(row) if ch in odd)
        add("not-letters", f"square(s) that are not letters ({' '.join(odd)}) and " + ("that the Rebus header does not name" if rebus else "no Rebus header"), f"cell:r{r}c{c}")
    h, w = len(grid), len(grid[0])
    asym = sum((grid[r][c] in BLACK) != (grid[h - 1 - r][w - 1 - c] in BLACK) for r in range(h) for c in range(w)) // 2
    if asym:
        add("asymmetric", f"{asym} pair(s) of squares where a black square has no partner opposite: a grid read wrong, or a puzzle that breaks the rule", "grid")
    sl = slots(grid)
    main = [c for c in x["clues"] if not c[2]]
    # the printed clues, then each further set ("^Easier") on its own: a set, once begun, has a clue for every answer
    says, first = [], None
    for name in dict.fromkeys(c[2] for c in [("", 0, "")] + x["clues"]):
        have = Counter((d, n) for d, n, s, *_ in x["clues"] if s == name)
        tag = lambda k: lab(k) + (f"^{name}" if name else "")
        no_clue, no_place, twice = sorted(set(sl) - set(have), key=lambda k: (k[0], k[1])), sorted(set(have) - set(sl)), sorted(k for k, v in have.items() if v > 1)
        says += [s for s in (no_clue and f"no {'^' + name + ' ' if name else ''}clue for {_named([lab(k) for k in no_clue])}",
                             no_place and f"no place in the grid for {_named([tag(k) for k in no_place])}",
                             twice and f"given twice: {_named([tag(k) for k in twice])}") if s]
        if first is None and (no_place or twice):
            first = f"clue:{tag((no_place or twice)[0])}"
    if x["stray"]:
        says.append(f"{len(x['stray'])} line(s) among the clues that are not clues")
    if says:
        add("numbering", "; ".join(says), first or "grid")
    differs = [(d, n) for d, n, _, _, a in main if (d, n) in sl and a.upper() != full(sl[(d, n)][0])]
    if differs:
        add("answer-differs", f"the answer on the clue's line is not the grid's at {_named([lab(k) for k in differs])}", f"clue:{lab(differs[0])}")
    short = [k for k, v in sl.items() if len(v[0]) < 3]
    if short:
        add("short-answers", f"{len(short)} answer(s) under three letters: {_named([lab(k) for k in short])}", f"cell:r{sl[short[0]][1]}c{sl[short[0]][2]}")
    blank = [(d, n, s) for d, n, s, t, _ in x["clues"] if _NO_TEXT.match(t)]
    if blank:
        add("no-clue-text", f"{len(blank)} clue(s) with no text: {_named([lab(k) + ('^' + k[2] if k[2] else '') for k in blank])}",
            f"clue:{lab(blank[0])}" + (f"^{blank[0][2]}" if blank[0][2] else ""))
    for d, n, s, t, _ in [c for c in x["clues"] if not _NO_TEXT.match(c[3]) and (len(c[3].strip()) < 3 or _ODD.search(c[3]))][:5]:
        add("odd-clue", f"{d}{n}{'^' + s if s else ''} reads “{t.strip()[:80]}”", f"clue:{d}{n}" + (f"^{s}" if s else ""))
    if answers is not None:
        unseen = [(k, full(v[0])) for k, v in sl.items() if 3 <= len(full(v[0])) <= SMALL and full(v[0]).isalpha() and full(v[0]) not in answers]
        if len(unseen) >= UNSEEN_MIN:
            add("unseen-answers", f"{len(unseen)} answer(s) of {SMALL} letters or fewer that no puzzle in gxd has: {_named([f'{v} ({lab(k)})' for k, v in unseen])}: "
                "letters read wrong, or squares that hold more than a letter", f"clue:{lab(unseen[0][0])}")
    # the notes by their block's heading: the edition's own "Puzzle notes:" block repeats the printed lines it picked
    # (edition.NOTES_HEAD), so it is read for garbling and left out of the count of lines there twice
    head, blocks = "", []
    for ln in (ln.strip() for ln in x["notes"]):
        if _NOTE_HEAD.match(ln):
            head = ln
        elif not re.match(r"[AD]\d+", ln):
            blocks.append((head, ln))
    notes = [ln for _, ln in blocks]
    garbled = [ln for ln in dict.fromkeys(notes) if len(ln) > 40 and _garbled(ln)]
    if garbled:
        add("garbled-notes", f"{len(garbled)} line(s) of the notes read as broken OCR, the first: “{garbled[0][:120]}”", "header:Notes")
    twice = [ln for ln, v in Counter(ln for hd, ln in blocks if len(ln) > 40 and hd != "Puzzle notes:").items() if v > 1]
    if twice:
        add("notes-twice", f"{len(twice)} line(s) of the notes are there twice, the first: “{twice[0][:80]}”", "header:Notes")
    run = [ln for ln in dict.fromkeys(notes) if len(_CLUE_RUN.findall(ln)) >= 3 and not ln.startswith("Note:")]
    if run:
        add("clues-in-notes", f"{len(run)} line(s) of the notes read as clues run together, the first: “{run[0][:120]}”", "header:Notes")
    title, author, byline = (hdr.get(k, "").strip() for k in ("Title", "Author", "Byline"))
    if not title:
        add("no-title", "no Title", "header:Title")
    elif _STARS.search(title) or re.search(r"\s[Bb]y\s+[A-Z]", title):
        add("title-form", f"the Title “{title}” " + ("ends in marks" if _STARS.search(title) else "carries a byline"), "header:Title")
    if not author:
        add("no-author", "no Author", "header:Author")
    elif "," in author or len(author.split()) > 5 or re.search(r"(?i)\b(clues|editor|puzzle|crossword)\b|[*★☆]", author):
        add("author-form", f"the Author “{author[:100]}” is more than a name", "header:Author")
    elif not re.search(r"[A-Za-z]{2}", author):
        add("author-form", f"the Author “{author}” is initials only", "header:Author")
    elif author.isupper():
        add("author-form", f"the Author “{author}” is all in capitals", "header:Author")
    if byline and re.search(r"[*★☆]", byline):
        add("byline-form", f"the Byline “{byline[:100]}” carries marks", "header:Byline")
    elif byline and not re.match(r"(?i)(by|edited by|constructed by)\b", byline) and opening(byline) not in usual:
        add("byline-form", f"the Byline “{byline[:100]}” opens as few of the publication's do: more than the credit?", "header:Byline")
    return out


# ---- the publication ----------------

def _name_key(author: str) -> str:
    """A name as its spellings share it: its first and last words, letters only, any case ("Merl H. Reagle", "MERL
    REAGLE" and "Merl Reagle" are one)."""
    words = [w for w in (re.sub(r"[^a-z]", "", t.lower()) for t in author.split()) if len(w) > 1]
    return f"{words[0]} {words[-1]}" if len(words) > 1 else ""


def author_variants(authors: dict[str, str]) -> tuple[dict[str, dict], list[dict]]:
    """({xdid: a finding} for each puzzle whose Author is spelled another way on more of the puzzles, [policy lines]),
    from {xdid: Author}. The spelling most puzzles have is taken as the name's; a tie goes to the mixed-case one."""
    groups: dict[str, Counter] = {}
    for a in authors.values():
        if _name_key(a):
            groups.setdefault(_name_key(a), Counter())[a] += 1
    found, policy = {}, []
    for key, c in sorted(groups.items()):
        if len(c) < 2:
            continue
        usual = max(c, key=lambda a: (c[a], not a.isupper(), a))
        odd = sorted(x for x, a in authors.items() if _name_key(a) == key and a != usual)
        for x in odd:
            found[x] = {"code": "author-variant", "level": CHECKS["author-variant"][0], "where": "header:Author",
                        "says": f"the Author “{authors[x]}” is “{usual}” on {c[usual]} other puzzle(s) of the publication"}
        policy.append({"code": "author-variant", "says": f"“{usual}” ({c[usual]}) is also spelled " + ", ".join(f"“{a}” ({n})" for a, n in sorted(c.items()) if a != usual), "xdids": odd})
    return found, policy


def run(repo: Path, pub: str, words: Path | None = None) -> dict:
    """The check of every published edition in the publication's manifest, as the file's dict (not written)."""
    from . import edition

    if not (Path(repo) / edition.MANIFEST).is_file():
        raise ValueError(f"{Path(repo) / edition.MANIFEST} is not there: is {repo} the publication's checkout?")
    rows = [r for r in edition.read_manifest(repo).values() if r.get("status") == "published" and r.get("edition")]
    w = read_words(words) if words else None
    texts, skipped = {}, []
    for r in rows:
        try:  # an edition with no file, or one that is not text, is counted as not read; the rest are still checked
            texts[r["xdid"]] = (repo / r["edition"]).read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            skipped.append(r["xdid"])
    parsed = {x: parse(t) for x, t in texts.items()}
    openings = Counter(opening(p["headers"].get("Byline", "").strip()) for p in parsed.values() if p and p["headers"].get("Byline", "").strip())
    usual = {o for o, n in openings.items() if n >= USUAL_OPENING[0] and n >= USUAL_OPENING[1] * sum(openings.values())}
    puzzles, authors = {}, {}
    for x, text in texts.items():
        got = check_one(text, w["answers"] if w else None, usual)
        if got is None:
            skipped.append(x)
            continue
        # the fingerprint of the text that was read, not the manifest's word for it
        puzzles[x] = {"xdid": x, "edition_sha256": edition.sha256(text), "findings": got}
        a = (parsed[x]["headers"].get("Author") or "").strip()
        if a:
            authors[x] = a
    variants, policy = author_variants(authors)
    for x, finding in variants.items():
        puzzles[x]["findings"].append(finding)
    listed = [p for p in puzzles.values() if p["findings"]]
    for p in listed:
        p["outcome"] = "error" if any(f["level"] == "error" for f in p["findings"]) else "warning"
    ran = [c for c in CHECKS if c != "unseen-answers" or w]
    return {"format": FORMAT, "made": _now(), "by": "blitz edition-check", "pubid": pub,
            "commit": _git(repo, "rev-parse", "HEAD"),
            "counts": {"published": len(rows), "checked": len(puzzles), "clean": len(puzzles) - len(listed),
                       "error": sum(p["outcome"] == "error" for p in listed), "warning": sum(p["outcome"] == "warning" for p in listed),
                       "skipped": len(skipped)},
            "checks": [{"code": c, "level": CHECKS[c][0], "looks_for": CHECKS[c][1], "ran": c in ran,
                        "found": sum(any(f["code"] == c for f in p["findings"]) for p in listed)} for c in CHECKS],
            **({"answers": {"gxd_commit": w.get("gxd_commit", ""), "made": w.get("made", ""), "puzzles": w.get("puzzles", 0),
                            "exclude": w.get("exclude", ""), "sha256": _sha(words)}} if w else {}),
            "skipped": sorted(skipped), "policy": policy, "puzzles": sorted(listed, key=lambda p: p["xdid"])}


def write(repo: Path, d: dict) -> Path:
    f = repo.joinpath(*FILE)
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps(d, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    return f
