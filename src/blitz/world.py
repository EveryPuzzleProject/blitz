"""The New York World's FUN puzzles (1913-1917) into the run: World-only code (design/world-run.md).

The World has no harvest. Its pages are newspaper clippings in `newyorkworld-scans` (a page folder: pages.tsv), and
the newyorkworld repo already says, by hand, which page is which World puzzle (printings.tsv) and which page answers
which (printings.tsv `solution_of`, links.tsv). This module turns those records into puzzle folders, so the shared run
(read, settle, adjudicate, ship) takes them from there:

    blitz world locate <repo> --numbers 35-52 --batch nyw-1914-s2   puzzles/<pid>/puzzle.json and the batch file
    blitz world pages <repo> --batch nyw-1914-s2                    the page OCR for those pages (rules ocr.tiles)
    blitz world read-tasks <repo> --batch nyw-1914-s2               the blind readers' task folders, with WORLD.md
    blitz world keys <repo>                                         which puzzles' keys are linked, found or missing

then `blitz drive <repo> --issues <the World dates> --batch nyw-1914-s2 --stages read settle adjudicate ship results`.

- **Pages.** A page's place is its issue key and leaf in the page folder, as xword-ocr's folder source numbers them
  (`xword_ocr.sources.folder.read_folder`, run with the pinned toolset's code: this module never numbers leaves itself).
  The page OCR (`xword-ocr pages --folder`) is the harvest's scan step, run once for the issues the puzzles use.
- **The key.** Taken in this order, and each page entry says which: a page printings.tsv records as this puzzle's
  solution (`solution_of`); a links.tsv row checked `yes`; else the printed pointer: the next Sunday's page of the same
  paper (14 days at most) whose solution box printings.tsv records ("Solution to last week's cross-word puzzle"), then
  another paper's. A pointer pairing is checked by the readers, who are told to say when the key is not this puzzle's.
- **The readers** get READ.md unchanged and the World's notes, `rules/read-world.md` in the publication repo
  (WORLD.md in the task folder): clues are labelled by square pairs ("1-2."), written as A/D lines with
  `^Printed: 1-2` beside each.
- **The shipped form** is EPP's field form (design/xd-fields.md), as Nos. 1-33 shipped: field_form() below, which
  run/ship.py calls when rules/run.json says `"xd_form": "world"`.
"""
from __future__ import annotations

import csv
import json
import re
import secrets
import shutil
import subprocess
import sys
from datetime import date
from pathlib import Path

from . import toolset
from .run import folder as F

VERSION = "world/1"
SERIES_TITLE = "FUN's Cross-Word Puzzle"   # the owner's series title for the World's puzzles (nyw-1914-s1, 2026-11-25)
PREFER = ("milwaukee-sentinel", "minneapolis-journal")
# a solution_label that says the page has no solution figure ("text only (no solution grid)", "none: no previous solution
# printed", "No crossword solution; ..."): not a key, whatever the page
NOT_A_BOX = re.compile(r"\bno (crossword )?solution|\btext only|^none\b|\bno previous solution", re.I)   # the Sentinel carried FUN on the World's own Sundays
READER_NOTES = "rules/read-world.md"


def _tsv(path: Path) -> list[dict]:
    with open(path, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f, delimiter="\t"))


def numbers_arg(s: str) -> list[int]:
    """'35-52' or '35,37,40-42' as a list of World numbers."""
    out = []
    for part in s.split(","):
        a, _, b = part.strip().partition("-")
        out += list(range(int(a), int(b or a) + 1))
    return out


# ---- the page folder: which leaf is which file ---------------------------------------------------------------------

def leaves(scans: Path, xword_ocr: Path | None = None) -> dict[str, tuple[str, int]]:
    """{file as pages.tsv names it: (issue key, leaf)}, by xword-ocr's own folder source (the pinned toolset)."""
    xo = toolset.pinned(xword_ocr)
    code = ("import json,sys;from pathlib import Path;from xword_ocr.sources.folder import read_folder;"
            "root=Path(sys.argv[1]).resolve();out={}\n"
            "for i in read_folder(root):\n"
            " for p in i['pages']:\n"
            "  out[Path(p['file']).resolve().relative_to(root).as_posix()]=[i['identifier'],p['leaf']]\n"
            "print(json.dumps(out))")
    p = subprocess.run(["uv", "run", "--project", str(xo), "python", "-c", code, str(scans)], capture_output=True,
                       text=True, encoding="utf-8", errors="replace")
    if p.returncode:
        raise RuntimeError(f"xword-ocr's folder source failed: {p.stderr[-1500:]}")
    return {k: (v[0], int(v[1])) for k, v in json.loads(p.stdout.strip().splitlines()[-1]).items()}


# ---- which pages a World puzzle uses -------------------------------------------------------------------------------

class Tables:
    """newyorkworld's records: printings.tsv, links.tsv, status.tsv, papers.tsv; and the scans' pages.tsv."""

    def __init__(self, repo: Path, scans: Path):
        self.repo, self.scans = Path(repo), Path(scans)
        self.printings = _tsv(self.repo / "printings.tsv")
        self.links = _tsv(self.repo / "links.tsv")
        self.status = {r["world_no"]: r for r in _tsv(self.repo / "status.tsv")}
        self.papers = {r["id"]: r for r in _tsv(self.repo / "papers.tsv")}
        self.pages = {Path(r["file"]).as_posix(): r for r in _tsv(self.scans / "pages.tsv")}
        self.by_file = {p["file"]: p for p in self.printings}
        # links.tsv rows checked `no`: that page's solution does not answer that puzzle page (a person's check, or
        # both blind readers' "Key used: none", recorded by `blitz world rejections`)
        self.rejected: dict[str, set[str]] = {}
        for ln in self.links:
            if ln.get("verdict") == "no":
                self.rejected.setdefault(ln["puzzle_page"], set()).add(ln["solution_page"])

    def path_of(self, file: str) -> str:
        """pages.tsv's name for a printings.tsv file (printings name the file alone; pages.tsv under pages/ or other/)."""
        for k in self.pages:
            if Path(k).name == file:
                return k
        return ""

    def copies(self, n: int) -> list[dict]:
        """The printings of World No. n we have a page for, the preferred paper first, then by date."""
        rows = [p for p in self.printings if p["world_no"] == str(n) and self.path_of(p["file"])]
        rank = lambda p: (PREFER.index(p["paper"]) if p["paper"] in PREFER else len(PREFER), p["date"])
        return sorted(rows, key=rank)

    def solution(self, n: int, copies: list[dict]) -> tuple[dict | None, str]:
        """(the printing that carries No. n's solution, how it was found) or (None, why none)."""
        mine = {c["paper"] for c in copies}
        # a page checked `no` for any printing of No. n is not its key, whichever copy points at it
        no = set().union(*(self.rejected.get(c["file"], set()) for c in copies)) if copies else set()
        passed = f" (passed over: {', '.join(sorted(no))}, which links.tsv says does not answer it)" if no else ""
        recorded = [p for p in self.printings if p["solution_of"].strip() in (str(n), f"no-{n}") and self.path_of(p["file"])
                    and p["file"] not in no]
        if recorded:
            recorded.sort(key=lambda p: (p["paper"] not in mine, PREFER.index(p["paper"]) if p["paper"] in PREFER else 9))
            return recorded[0], f"printings.tsv records {recorded[0]['file']} as the solution to No. {n} (solution_of){passed}"
        for c in copies:
            for ln in self.links:
                if ln["puzzle_page"] == c["file"] and ln["verdict"] == "yes" and ln["solution_page"] in self.by_file \
                        and self.path_of(ln["solution_page"]) and ln["solution_page"] not in no:
                    return self.by_file[ln["solution_page"]], (f"links.tsv: {ln['solution_page']} answers {c['file']} "
                                                                 f"({ln['kind']}, checked by {ln['checked_by']}){passed}")
        for same_paper in (True, False):
            for c in copies:
                later = sorted((p for p in self.printings if (p["paper"] == c["paper"]) == same_paper and p["date"] > c["date"]
                                and self.path_of(p["file"]) and p["solution_label"].strip()
                                and not NOT_A_BOX.search(p["solution_label"])
                                and (date.fromisoformat(p["date"]) - date.fromisoformat(c["date"])).days <= 14
                                and not p["solution_of"].strip() and p["file"] not in no),
                               key=lambda p: p["date"])
                if later:
                    q = later[0]
                    return q, (f"the printed pointer: {q['file']}, {q['paper']} {q['date']}, carries a solution box "
                               f"(printings.tsv solution_label “{q['solution_label'][:80]}”), the next Sunday after "
                               f"{c['file']}; not yet linked in links.tsv (the readers check it is this puzzle's){passed}")
        return None, "no page with this puzzle's solution: no printing records it, no link, no next-Sunday solution box saved" + passed


def page_entry(t: Tables, where: dict[str, tuple[str, int]], printing: dict, role: str, how: str) -> dict:
    path = t.path_of(printing["file"])
    issue, leaf = where[path]
    pr = t.pages.get(path, {})
    return {"source": f"folder:{issue}", "scan": issue, "leaf": leaf, "role": role, "area": None,
            "file": path, "paper": printing["paper"], "date": printing["date"],
            "page": printing.get("page") or pr.get("page", ""), "url": printing.get("url") or pr.get("url", ""), "how": how}


def puzzle_json(t: Tables, where: dict, n: int, batch: str) -> dict | None:
    copies = t.copies(n)
    st = t.status.get(str(n)) or {}
    if not copies or not st.get("sunday_inferred"):
        return None
    grid = copies[0]
    sol, sol_how = t.solution(n, copies)
    world_date = st["sunday_inferred"]
    pages = [page_entry(t, where, grid, "grid",
                        f"printings.tsv: {grid['file']} is World No. {n} ({grid['match'] or 'grid number ' + (grid['world_no_printed'] or 'not printed')})"
                        + (f"; also printed in {', '.join(c['paper'] + ' ' + c['date'] for c in copies[1:])}" if copies[1:] else ""))]
    if sol:
        pages.append(page_entry(t, where, sol, "solution", sol_how))
    pid = f"nyw{world_date}"
    p = {"format": F.FORMAT, "id": pid, "publication": "nyw", "issue": world_date, "kind": "crossword",
         "grid_size": None, "pages": pages,
         "world": {"number": n, "date_inferred": world_date, "number_printed": grid["world_no_printed"],
                   "heading": grid["heading"], "credit": grid["credit"], "copyright_line": grid["copyright_line"],
                   "shape": grid["shape"], "copies": [c["file"] for c in copies],
                   "solution": sol["file"] if sol else None, "solution_how": sol_how},
         "located_by": {"how": f"blitz world locate ({VERSION}): newyorkworld's printings.tsv and links.tsv, the page folder's "
                               "pages.tsv (leaves by xword-ocr's folder source)", "printings": F.text_sha(t.repo / "printings.tsv"),
                        "links": F.text_sha(t.repo / "links.tsv")},
         "batches": [batch] if batch else [], "state": "located", "log": []}
    p["log"].append({"at": F.now(), "step": "locate", "tool": F.TOOL, "state": "located",
                     "says": f"World No. {n}: grid {grid['file']}" + (f", key {sol['file']}" if sol else ", no key found")})
    return p


def locate(repo: Path, scans: Path, numbers: list[int], batch: str, xword_ocr: Path | None = None,
           force: bool = False) -> list[dict]:
    """Write puzzles/<pid>/puzzle.json for each World number (a folder already past `located` is left alone), and
    add them to batches/<batch>.tsv. Returns [{n, pid, status, why}]."""
    repo = Path(repo)
    t = Tables(repo, scans)
    where = leaves(scans, xword_ocr)
    out = []
    for n in numbers:
        p = puzzle_json(t, where, n, batch)
        if p is None:
            out.append({"n": n, "pid": "", "status": "skipped", "why": "no page saved (status.tsv / printings.tsv)"})
            continue
        d = repo / "puzzles" / p["id"]
        old = F.load(d, "puzzle.json")
        if old and (old.get("state") != "located" or not force):
            out.append({"n": n, "pid": p["id"], "status": "kept", "why": f"folder exists (state {old.get('state')})"})
            continue
        F.save(d, "puzzle.json", p)
        out.append({"n": n, "pid": p["id"], "status": "written", "why": p["world"]["solution_how"] if p["world"]["solution"] else "no key"})
    f = repo / "batches" / f"{batch}.tsv"
    have = {r["pid"] for r in _tsv(f)} if f.exists() else set()
    new = [r for r in out if r["pid"] and r["pid"] not in have]
    if new:
        f.parent.mkdir(exist_ok=True)
        with f.open("a", encoding="utf-8", newline="\n") as w:
            if not have:
                w.write("pid\tadded\tby\tnote\n")
            for r in new:
                w.write(f"{r['pid']}\t{date.today().isoformat()}\tblitz world locate\tWorld No. {r['n']}\n")
    return out


# ---- the readers' task folders -------------------------------------------------------------------------------------

def read_tasks(repo: Path, batch: str, run_root: Path, cache: Path) -> list[tuple[str, int, str]]:
    """Two blind task folders per located puzzle of the batch, as blitz drive's read stage would make them
    (run/read.py prepare), with the World's reader notes added as WORLD.md and named in task.txt. Each is listed in
    <run>/read/<batch>-tasks.tsv, so the drive runs and collects it. A puzzle already listed is left alone."""
    from .run import read as RD
    repo, run_root = Path(repo), Path(run_root)
    notes = repo / READER_NOTES
    if not notes.exists():
        raise FileNotFoundError(f"{notes}: the World's reader notes")
    tsv = run_root / "read" / f"{batch}-tasks.tsv"
    given = {(r[0], int(r[1])) for r in (l.split("\t") for l in tsv.read_text(encoding="utf-8").splitlines() if l.strip())} \
        if tsv.exists() else set()
    pids = [r["pid"] for r in _tsv(repo / "batches" / f"{batch}.tsv")]
    made = []
    for pid in pids:
        d = repo / "puzzles" / pid
        p = F.load(d, "puzzle.json") or {}
        if p.get("state") != "located":
            continue
        from .run.read import stale
        have = set(F.readings(d))
        redo = stale(d, cache) if len(F.voting(d)) >= 2 else []
        # a puzzle located again from other pages (a key linked anew): each voting reading is read again in its place,
        # numbered after the last, as blitz drive's read stage would (it collects these with --supersedes)
        want = [n for n in (1, 2) if n not in have] if not redo else [max(have) + k + 1 for k in range(len(redo))]
        for n in want:
            if (pid, n) in given or n in have:
                continue
            tok = secrets.token_hex(4)
            task = run_root / "read" / batch / tok
            info = RD.prepare(d, task, cache)
            shutil.copyfile(notes, task / "WORLD.md")
            txt = (task / "task.txt").read_text(encoding="utf-8")
            (task / "task.txt").write_text(
                "This puzzle is from the New York World's FUN (1913-1917): read WORLD.md in this folder too. It says how to "
                "write this paper's clue labels and grid; where it is more specific than READ.md, it governs.\n\n" + txt,
                encoding="utf-8")
            info["rules"] = info["rules"] + " + " + F.rules_version(notes)
            (task / ".task.json").write_text(json.dumps(info, indent=1), encoding="utf-8")
            tsv.parent.mkdir(parents=True, exist_ok=True)
            with tsv.open("a", encoding="utf-8", newline="\n") as w:
                w.write(f"{pid}\t{n}\t{tok}\n")
            made.append((pid, n, tok))
    return made


# ---- the readers' verdict on a key, back into locate --------------------------------------------------------------

KEY_NONE = re.compile(r"^\s*key used:?\s*none\b:?\s*(.*)$", re.I | re.M)


def reader_rejection(puzzle: Path) -> str | None:
    """Why both voting readers took no key from the solution page they were given ("Key used: none: <why>" in
    their notes, read-world.md), or None when either used it or there was no solution page."""
    p = F.load(puzzle, "puzzle.json") or {}
    if not any(g["role"] == "solution" for g in p.get("pages", [])):
        return None
    why = []
    for n in F.voting(puzzle):
        m = KEY_NONE.search((F.load(puzzle, f"readings/{n}.json") or {}).get("notes") or "")
        if not m:
            return None
        why.append(m.group(1).strip())
    return why[0] if len(why) >= 2 else None


def record_rejections(repo: Path, batch: str, today: str | None = None) -> list[dict]:
    """links.tsv rows checked `no` for each puzzle of the batch whose two blind readers both found that the linked
    key page holds another puzzle's solution. The pointer then passes that page over (Tables.solution). A pair
    already in links.tsv is left as it is. Returns the rows added."""
    repo = Path(repo)
    f = repo / "links.tsv"
    have = {(r["puzzle_page"], r["solution_page"]) for r in _tsv(f)}
    cols = f.read_text(encoding="utf-8").splitlines()[0].split("\t")
    added = []
    for r in _tsv(repo / "batches" / f"{batch}.tsv"):
        d = repo / "puzzles" / r["pid"]
        why = reader_rejection(d)
        if why is None:
            continue
        p = F.load(d, "puzzle.json")
        grid = next(g for g in p["pages"] if g["role"] == "grid")
        sol = next(g for g in p["pages"] if g["role"] == "solution")
        pair = (Path(grid["file"]).name, Path(sol["file"]).name)
        if pair in have:
            continue
        row = {"puzzle_page": pair[0], "solution_page": pair[1], "next_page": "", "kind": "grid", "verdict": "no",
               "checked_by": f"both blind readers of {r['pid']}, {today or date.today().isoformat()} (blitz world rejections)",
               "note": re.sub(r"\s+", " ", why)[:300]}
        with f.open("a", encoding="utf-8", newline="\n") as w:
            w.write("\t".join(row.get(c, "") for c in cols) + "\n")
        have.add(pair)
        added.append({"pid": r["pid"], **row})
    return added


def relink(repo: Path, scans: Path, batch: str, xword_ocr: Path | None = None) -> list[dict]:
    """Locate each puzzle of the batch's key again from the records as they are now (links.tsv's `no` rows taken in),
    and point the folder at it when it changed. A puzzle not held goes back to `located`: its readings, made with the
    old key, are read again in their place by blitz drive (read.stale sees the new page). A held puzzle keeps its state
    and readings (held for its shape; read again once that is settled). Returns [{pid, status, why}]."""
    repo = Path(repo)
    t = Tables(repo, scans)
    where = leaves(scans, xword_ocr)
    out = []
    for r in _tsv(repo / "batches" / f"{batch}.tsv"):
        d = repo / "puzzles" / r["pid"]
        old = F.load(d, "puzzle.json")
        if not old or "world" not in old:
            continue
        new = puzzle_json(t, where, int(old["world"]["number"]), batch)
        if new is None:
            continue
        was = old["world"].get("solution")
        now = new["world"].get("solution")
        if was == now:
            continue
        old["pages"] = [g for g in old["pages"] if g["role"] != "solution"] + [g for g in new["pages"] if g["role"] == "solution"]
        old["world"]["solution"], old["world"]["solution_how"] = now, new["world"]["solution_how"]
        old["located_by"] = new["located_by"]
        F.save(d, "puzzle.json", old)
        says = (f"key linked anew: {was or 'none'} → {now or 'none'} ({new['world']['solution_how'][:200]})")
        if old.get("state") == "held":
            F.log(d, "locate", says + "; held for its shape, so its readings (made with the old key) stand until that is settled")
            out.append({"pid": r["pid"], "status": "relinked, held", "why": says})
        else:
            F.log(d, "locate", says + "; its readings were made with the old key: read again", state="located")
            out.append({"pid": r["pid"], "status": "relinked, to read again", "why": says})
    return out


# ---- the shipped form (design/xd-fields.md), as Nos. 1-33 shipped ----------------------------------------------------

def cite(t_papers: dict, page: dict) -> str:
    """'Milwaukee Sentinel, 1914-08-23, p. 85' (the paper's name without a leading 'The')."""
    name = re.sub(r"^The ", "", (t_papers.get(page.get("paper", "")) or {}).get("name") or page.get("paper", ""))
    return f"{name}, {page.get('date', '')}" + (f", p. {page['page']}" if page.get("page") else "")


def field_form(transcription: str, puzzle: dict, repo: Path) -> tuple[str, list[dict]]:
    """The World's shipped xd (EPP's field form) from decide's transcription and the folder's puzzle.json, and the
    headers it adds with where each came from. The puzzle as printed (grid, clues with their ^Printed pairs) is the
    transcription's, unchanged; the paper's other words the readers wrote (heading, credit) go to ## Printed; the
    series title, number, date and sources come from the World's records, each named in the headers' `from`."""
    x = F.parse_xd(transcription)
    papers = {r["id"]: r for r in _tsv(Path(repo) / "papers.tsv")}
    w = puzzle.get("world") or {}
    grid = next((g for g in puzzle["pages"] if g["role"] == "grid"), None)
    sol = next((g for g in puzzle["pages"] if g["role"] == "solution"), None)
    hd = x["headers"]
    added = [{"header": "Title", "value": SERIES_TITLE, "from": "the series title the owner chose for the World's puzzles (nyw-1914-s1, 2026-11-25); the printed heading is under ## Printed"}]
    if hd.get("Author"):
        added.append({"header": "Author", "value": hd["Author"], "from": "the readers' Author"})
    added.append({"header": "Copyright", "value": "New York World", "from": "the series (FUN, the New York World's Sunday supplement)"})
    added.append({"header": "Date", "value": w.get("date_inferred") or puzzle["issue"], "from": "status.tsv sunday_inferred (the World's date, inferred from the number: newyorkworld README, The dating rule)"})
    added.append({"header": "Number", "value": str(w.get("number", "")), "from": "printings.tsv world_no (the World's series number)"})
    if w.get("shape"):
        desc = w["shape"][:1].upper() + w["shape"][1:]
        frm = "printings.tsv shape (hand-indexed from the page)"
        if any("_" in row for row in x["grid"]):
            desc += "; the squares shown as _ are not part of the puzzle (the outside of the figure, and any open panel in it)"
            frm += ", and the grid's _ squares"
        added.append({"header": "Description", "value": desc + ".", "from": frm})
    if grid:
        added.append({"header": "Source", "value": cite(papers, grid), "from": f"puzzle.json pages: the grid page ({grid['file']})"})
    # a key is cited only when the grid has its letters: a linked page whose key the readers found to be another
    # puzzle's (they wrote no letters) is not this puzzle's Solution-Source (review of newyorkworld #42)
    lettered = any(ch.isalpha() for ch in "".join(x["grid"]))
    gaps, why = [], []
    if sol and lettered:
        added.append({"header": "Solution-Source", "value": cite(papers, sol), "from": f"puzzle.json pages: the solution page ({sol['file']})"})
    elif sol:
        gaps.append(f"no printed answer key found (the page linked as its key, {cite(papers, sol)}, prints another puzzle's)")
        why.append(f"the solution page ({sol['file']}) is linked, but the grid has no letters: the readers found no key for this puzzle there")
    else:
        gaps.append("no printed answer key found")
        why.append("puzzle.json pages: no solution page")
    unread = [f"{c['dir']}{c['num']}" + (f" ^{c['set']}" if c["set"] else "") for k, c in x["clues"].items() if "[unreadable]" in c["text"]]
    if unread:
        gaps.append(f"part of {', '.join(unread)} can't be read on the page (shown as [unreadable])")
        why.append("the transcription's [unreadable] clue text (graded incomplete)")
    if gaps:
        added.append({"header": "Incomplete", "value": "; ".join(gaps), "from": "; ".join(why)})
    printed = []
    if hd.get("Title"):
        printed.append(f"heading: {hd['Title']}")
    if hd.get("Feature"):
        printed.append(f"feature: {hd['Feature']}")
    if hd.get("Byline"):
        printed.append(f"credit: {hd['Byline']}")
    out = ["## Metadata"] + [f"{h['header']}: {h['value']}" for h in added]
    if printed:
        out += ["", "", "## Printed"] + printed
    out += ["", "", "## Grid"] + x["grid"] + ["", "", "## Clues"]
    # a key letter a reader set from sense over a printed shape that reads as another (decide key_letters_from_sense):
    # the grid has the letter that fits; each clue through the square says what the key prints (review of newyorkworld #42)
    noted = {}
    if x["grid"] and len({len(r) for r in x["grid"]}) == 1:
        from .check import slots
        for kl in (puzzle.get("decision") or {}).get("key_letters_from_sense") or []:
            m = re.fullmatch(r"cell:r(\d+)c(\d+)", kl.get("value", ""))
            if not m:
                continue
            r, c = int(m[1]), int(m[2])
            for (d, n), (ans, r0, c0) in slots(x["grid"]).items():
                if (d == "A" and r == r0 and c0 <= c < c0 + len(ans)) or (d == "D" and c == c0 and r0 <= r < r0 + len(ans)):
                    noted.setdefault((d, n), []).append(
                        f"the answer key's letter at row {r}, column {c} reads like {kl['printed']}; {kl['meant']} fits its words "
                        f"and is in the grid (read from sense by a reader; no person has confirmed it)")
    last = None
    for k in x["order"]:
        c = x["clues"][k]
        if last and c["dir"] != last:
            out.append("")
        last = c["dir"]
        if c["set"]:
            out.append(f"{c['dir']}{c['num']} ^{c['set']}: {c['text']}")
        else:
            out.append(f"{c['dir']}{c['num']}. {c['text']}" + (f" ~ {c['answer']}" if c.get("answer") else ""))
            out += [f"{c['dir']}{c['num']} ^Note: {t}" for t in noted.get((c["dir"], int(c["num"])), [])]
    return "\n".join(out) + "\n", added


# ---- keys: linked, found, missing (the report) ---------------------------------------------------------------------

def keys_report(repo: Path, scans: Path, years: tuple[str, ...] = ("1914", "1915", "1916", "1917")) -> dict:
    """For each World puzzle of the years: page or not; its key linked (printings solution_of, links.tsv), found by
    the pointer (the next Sunday's saved page has a solution box, not yet linked), or missing (no such page saved)."""
    t = Tables(repo, scans)
    rows, counts = [], {}
    for n_s, st in t.status.items():
        y = (st.get("sunday_inferred") or "")[:4]
        if y not in years:
            continue
        n = int(n_s)
        copies = t.copies(n)
        if not copies:
            elsewhere = [p for p in t.printings if p["world_no"] == n_s]
            kind, f = ("page in another scans folder", "") if elsewhere else ("no page", "")
            how = (f"printed in {', '.join(sorted({p['paper'] for p in elsewhere}))}, whose pages are not in this page folder"
                   if elsewhere else "no page saved")
        else:
            sol, how = t.solution(n, copies)
            f = sol["file"] if sol else ""
            kind = ("missing" if not sol else "found, not linked" if how.startswith("the printed pointer") else "linked")
        counts.setdefault(y, {}).setdefault(kind, 0)
        counts[y][kind] += 1
        rows.append({"world_no": n, "date": st["sunday_inferred"], "key": kind, "solution_page": f, "how": how})
    return {"counts": counts, "rows": rows}


# ---- the page OCR: the harvest's scan step, for the pages a batch uses -------------------------------------------

def ocr_tiles(repo: Path) -> int:
    """rules/harvest.json `ocr.tiles`: how many tiles a side the page OCR reads the page in as well as whole. The
    World's clue lists are small newspaper type the detector misses on a whole page (nyw-1914-s2: 157-420 lines on
    some Minneapolis Journal pages against about 800 on others of the same size, and those puzzles' clues then had no
    box); xword-ocr 1.0.1 reads it from XWORD_OCR_TILES, and the setting is in the ocr record, so changing it re-reads."""
    rules = repo / "rules" / "harvest.json"
    if not rules.exists():
        return 1
    return int((json.loads(rules.read_text(encoding="utf-8")).get("ocr") or {}).get("tiles", 1) or 1)


def page_ocr(repo: Path, batch: str, scans: Path, run_root: Path, cache: Path, xword_ocr: Path | None = None) -> list[str]:
    """Run the pinned xword-ocr's `pages` over the issues the batch's puzzle folders name (their grid and solution
    pages), with the publication's OCR tiles, writing records into <repo>/pipeline. Returns the issue keys."""
    import os
    pids = [r["pid"] for r in _tsv(repo / "batches" / f"{batch}.tsv")]
    keys = sorted({pg["scan"] for pid in pids
                   for pg in json.loads((repo / "puzzles" / pid / "puzzle.json").read_text(encoding="utf-8"))["pages"]})
    xo = toolset.pinned(xword_ocr)
    env = toolset.grid_env(toolset.repo_rules(repo),   # and the World's grid settings (grid.shaded_blocks)
                           {**os.environ, "XWORD_OCR_TILES": str(ocr_tiles(repo)), "PYTHONUTF8": "1"})
    cmd = ["uv", "run", "--project", str(xo), "xword-ocr", "--records", str(repo / "pipeline"), "pages", *keys,
           "--out", str(run_root / "pages" / batch), "--cache", str(cache), "--folder", str(scans), "--pub", "nyw"]
    p = subprocess.run(cmd, env=env)
    if p.returncode:
        raise RuntimeError(f"xword-ocr pages failed ({p.returncode})")
    # `pages` keeps an ocr record made with other settings (xword-ocr stages._current: a settings change is redone only
    # on purpose); the tiles are that purpose, so the batch's own pages whose record differs are read again, once
    tiles = ocr_tiles(repo)
    units = sorted({(pg["scan"], int(pg["leaf"])) for pid in pids
                    for pg in json.loads((repo / "puzzles" / pid / "puzzle.json").read_text(encoding="utf-8"))["pages"]})
    stale = []
    for scan, leaf in units:
        f = repo / "pipeline" / "scan" / f"{scan}.json"
        rec = (json.loads(f.read_text(encoding="utf-8")).get(f"scan:{scan}/{leaf:04d}") or {}).get("ocr") if f.exists() else None
        # out of date on the tiles alone (the record writes no tiles key for 1): the pinned code's other settings
        # are its own, and a newer pin that changed them must not read every page again on every run
        if not rec or int((rec.get("settings") or {}).get("tiles", 1)) != tiles:
            stale.append([scan, leaf])
    if stale:
        code = ("import json,sys;from pathlib import Path;from xword_ocr.sources import folder;from xword_ocr import stages\n"
                "cache,records,units=Path(sys.argv[1]),Path(sys.argv[2]),json.loads(sys.argv[3]);folder.load(cache)\n"
                "ctx=stages.open_ctx(cache,records,'nyw',fresh={'ocr'})\n"
                "for s,l in units:\n"
                " print(s,l,len(stages.ocr(ctx,s,l)),'lines',flush=True)\n"
                "print('records written back:',len(ctx.index.writeback()))")
        p = subprocess.run(["uv", "run", "--project", str(xo), "python", "-c", code, str(cache), str(repo / "pipeline"),
                            json.dumps(stale)], env=env)
        if p.returncode:
            raise RuntimeError(f"the page OCR with tiles {tiles} failed ({p.returncode})")
    return keys


# ---- the command ---------------------------------------------------------------------------------------------------

def add_parser(sub, fn) -> None:
    q = sub.add_parser("world", help="the New York World's FUN puzzles into the run: puzzle folders from newyorkworld's "
                                     "records, reader tasks with the World's notes, a key report (src/blitz/world.py)")
    q.add_argument("step", choices=["locate", "pages", "read-tasks", "keys", "rejections", "relink"],
                   help="rejections: links.tsv `no` rows for keys both readers rejected (--batch); relink: point the "
                        "batch's puzzles at their keys as the records now give them")
    q.add_argument("repo", help="the newyorkworld repo")
    q.add_argument("--scans", default=str(Path.home() / "Projects" / "newyorkworld-scans"), help="the page folder (pages.tsv)")
    q.add_argument("--numbers", help="World numbers: 35-52, or 35,37,40-42 (locate)")
    q.add_argument("--batch", help="the batch (locate, read-tasks)")
    q.add_argument("--xword-ocr", help="the pinned xword-ocr checkout")
    q.add_argument("--run-root", help="the run folder (default $EPP_RUNS, else ~/Projects/blitz-work/runs)")
    q.add_argument("--cache", default=str(Path.home() / "Projects" / "xword-ocr" / ".cache" / "ia"), help="the page-image cache")
    q.add_argument("--force", action="store_true", help="locate: rewrite a folder still in state located")
    q.add_argument("--out", help="keys: write the rows as TSV here")
    q.set_defaults(fn=fn)


def main(a) -> int:
    import os
    if a.step == "locate":
        if not (a.numbers and a.batch):
            raise SystemExit("locate needs --numbers and --batch")
        for r in locate(Path(a.repo), Path(a.scans), numbers_arg(a.numbers), a.batch, a.xword_ocr, a.force):
            print(f"No. {r['n']}: {r['pid'] or '-'} {r['status']}: {r['why']}")
    elif a.step == "rejections":
        if not a.batch:
            raise SystemExit("rejections needs --batch")
        for r in record_rejections(Path(a.repo), a.batch):
            print(f"{r['pid']}: links.tsv no: {r['puzzle_page']} -> {r['solution_page']}: {r['note'][:120]}")
    elif a.step == "relink":
        if not a.batch:
            raise SystemExit("relink needs --batch")
        for r in relink(Path(a.repo), Path(a.scans), a.batch, a.xword_ocr):
            print(f"{r['pid']}: {r['status']}: {r['why']}")
    elif a.step in ("pages", "read-tasks"):
        if not a.batch:
            raise SystemExit(f"{a.step} needs --batch")
        root = Path(a.run_root) if a.run_root else (Path(os.environ["EPP_RUNS"]) if os.environ.get("EPP_RUNS")
                                                    else Path.home() / "Projects" / "blitz-work" / "runs")
        if a.step == "pages":
            keys = page_ocr(Path(a.repo), a.batch, Path(a.scans), root, Path(a.cache), a.xword_ocr)
            print(f"page OCR for {len(keys)} issue(s), tiles {ocr_tiles(Path(a.repo))}")
            return 0
        made = read_tasks(Path(a.repo), a.batch, root, Path(a.cache))
        print(f"{len(made)} task folder(s) under {root / 'read' / a.batch}")
    else:
        rep = keys_report(Path(a.repo), Path(a.scans))
        for y, c in sorted(rep["counts"].items()):
            print(y, ", ".join(f"{k} {v}" for k, v in sorted(c.items())))
        if a.out:
            with open(a.out, "w", encoding="utf-8", newline="\n") as f:
                f.write("world_no\tdate\tkey\tsolution_page\thow\n")
                for r in rep["rows"]:
                    f.write(f"{r['world_no']}\t{r['date']}\t{r['key']}\t{r['solution_page']}\t{r['how']}\n")
    return 0
