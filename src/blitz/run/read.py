"""Read: prepare a blind reader's task folder for one puzzle, and collect what the reader wrote.

The reader is a model agent launched by whoever runs the step (a session, a script): it is given only the
task folder, whose path names no puzzle, and the reader rules (READ.md, copied in). `collect` copies its
out.xd, doubts.tsv and notes.md into readings/<n>.* and writes readings/<n>.json with the model, the rules'
version, the page hashes, tokens and seconds.
"""
from __future__ import annotations

import json
import shutil
from pathlib import Path

from PIL import Image, ImageDraw

from . import folder as F

LONG_SIDE = 2000


def page_name(p: dict, pages: list[dict]) -> str:
    """leaf0045, or s2-leaf0047 when two scans of the issue are used and this is not the first."""
    scans = list(dict.fromkeys(x["scan"] for x in pages))
    pre = "" if scans.index(p["scan"]) == 0 else f"s{scans.index(p['scan']) + 1}-"
    return f"{pre}leaf{p['leaf']:04d}"


def image_of(cache: Path, p: dict) -> Path:
    return cache / p["scan"] / f"leaf{p['leaf']:04d}.jpg"


ROLE_WORDS = {"grid": "the page with the puzzle's grid", "clues": "a page with clues of the puzzle",
              "continuation": "a page where the puzzle's clues continue",
              "solution": "the page with the printed solutions (this puzzle's answer key is among them)",
              "solution candidate": "a page with a printed answer key that may be this puzzle's (outlined in its _where image)"}


def candidates(p: dict) -> list[dict]:
    """The answer keys pairing left for the readers to choose among (located_by.solution_candidates), as pages with
    the role `solution candidate` and the key's box as their area; [] when a solution page is paired."""
    if any(pg["role"] == "solution" for pg in p["pages"]):
        return []
    return [{"scan": c["scan"], "leaf": c["leaf"], "role": "solution candidate", "area": c.get("box"),
             "mismatches": c.get("mismatches")} for c in (p.get("located_by") or {}).get("solution_candidates") or []]


def given(p: dict) -> set[str]:
    """The page images a reader of this puzzle is given now (prepare's names): leaf0048, s2-leaf0040, ..."""
    every = p["pages"] + candidates(p)
    return {page_name(pg, every) for pg in every}


REREAD = "read on another key"   # a hold pair writes when a pin moves a read puzzle's key (located_by.held)


def reread_hold(readings: list[int], key: dict) -> str:
    """The hold on a puzzle whose voting readings were made on another key than the one pinned: decide holds it
    until each is read again in its place (collect lifts it)."""
    return (f"{REREAD}: reading(s) {', '.join(map(str, readings))} made before the pin to {key['scan']} leaf {key['leaf']} "
            "(rules/pins.tsv): read again")


def stale(puzzle: Path, cache: Path | None = None) -> list[int]:
    """The voting readings made from other pages than a reader is given now: the count located the puzzle again
    (a map shown more pages, say), so they are read again, each in its place (collect --supersedes). With the page
    cache, a page of the same name whose image is another (a key linked anew: still s2-leaf0000) counts too: a
    reading records each page's image hash. So does a reading a pin's hold names (located_by.read_again, pair)."""
    p = F.load(puzzle, "puzzle.json") or {}
    now = given(p)
    every = p.get("pages", []) + candidates(p) if p else []
    shas = {}
    if cache is not None:
        for pg in every:
            img = image_of(Path(cache), pg)
            if img.exists():
                shas[page_name(pg, every)] = F.sha(img)
    again = set((p.get("located_by") or {}).get("read_again") or [])   # named by a pin's hold (pair)
    out = []
    for n in F.voting(puzzle):
        rec = (F.load(puzzle, f"readings/{n}.json") or {}).get("pages") or {}
        if n in again or set(rec) != now or any(rec.get(k) and rec[k] != v for k, v in shas.items()):
            out.append(n)
    return out


def task_text(p: dict, names: dict[str, str]) -> str:
    lines = ["Files in this folder:"]
    pages: dict[str, list[dict]] = {}
    for pg in p["pages"] + candidates(p):
        pages.setdefault(names[f"{pg['scan']}/{pg['leaf']}"], []).append(pg)
    for n, pgs in pages.items():  # each page once, with every role it has for this puzzle
        lines.append(f"  {n}.jpg       " + "; and ".join(ROLE_WORDS.get(pg["role"], pg["role"]) for pg in pgs)
                     + f", {LONG_SIDE} px on the long side")
        lines.append(f"  {n}_full.jpg  the same page at full scan resolution")
        if any(pg.get("area") for pg in pgs):
            lines.append(f"  {n}_where.jpg a small copy of the page with the puzzle's area"
                         + ("s" if sum(bool(pg.get("area")) for pg in pgs) > 1 else "") + " outlined in red")
    lines += ["", "Which puzzle is meant:"]
    grid = next((pg for pg in p["pages"] if pg["role"] == "grid"), None)
    if grid:
        where = f" (outlined in {names[grid['scan'] + '/' + str(grid['leaf'])]}_where.jpg)" if grid.get("area") else ""
        lines.append(f"  The crossword whose grid is on {names[grid['scan'] + '/' + str(grid['leaf'])]}{where}. "
                     "Count its squares yourself and give your count in notes.md.")
        if p.get("kind") == "diagramless":
            # GAMES prints its diagramlesses with a blank grid: the black squares are only in the key (pair: grid_from)
            lines.append("  It is a diagramless crossword: its printed grid is blank by design (the solver places the black "
                         "squares). Its grid is its answer key's: take every black square, and the grid's size, from the key "
                         "named below, and count the squares there. This is the puzzle's form, not a shape problem: add no "
                         "`shape` doubt for it.")
    others = [pg for pg in p["pages"] if pg["role"] in ("clues", "continuation")]
    if others:
        lines.append("  Its clues may also be on " + ", ".join(names[f"{pg['scan']}/{pg['leaf']}"] for pg in others)
                     + "; other puzzles may share these pages: transcribe only this one.")
    sol = next((pg for pg in p["pages"] if pg["role"] == "solution"), None)
    if sol and sol.get("form") == "word list":
        lines.append(f"  Its printed answers are on {names[sol['scan'] + '/' + str(sol['leaf'])]}, printed as a list of words, "
                     "not a solved grid (the publication's rule for this era: the answers ran in a later issue). Find the "
                     "list for this puzzle (its heading names the puzzle or its date) and take each answer's letters only "
                     "from it, by the number or squares it is printed with. Say which list you used, and how you knew it, "
                     "in notes.md (`Key used: <image name>: <why>`). If no list there is this puzzle's, write every letter "
                     "square as `.`, solve nothing, and say so in notes.md.")
    elif sol:
        where = f" The key that the key finder matched to this grid is outlined in {names[sol['scan'] + '/' + str(sol['leaf'])]}_where.jpg; check it is this puzzle's." if sol.get("area") else ""
        lines.append(f"  Its printed answer key is on {names[sol['scan'] + '/' + str(sol['leaf'])]}.{where}")
    elif candidates(p):
        cs = candidates(p)
        lines.append(f"  Its printed answer key is one of {len(cs)} keys whose black squares fit this grid equally well: "
                     + ", ".join(f"the one outlined in {names[c['scan'] + '/' + str(c['leaf'])]}_where.jpg" for c in cs)
                     + ". Find which is this puzzle's (the heading printed over a key names its puzzle and page) and "
                       "take letters only from it. Say which you used, and why, in notes.md (`Key used: <image name>: <why>`). "
                       "If none is this puzzle's, write every letter square as `.`, solve nothing, and say so in notes.md.")
    else:
        lines.append("  No page with a printed solution was found: write every letter square as `.` and solve nothing.")
    lines += ["", "Write in this folder: out.xd, doubts.tsv, notes.md (READ.md says how). Crops and scripts go in work/.", ""]
    return "\n".join(lines)


def prepare(puzzle: Path, task: Path, cache: Path) -> dict:
    """Write a reader's task folder: page images (long side 2000 px and full), a where-image per page with an
    area, task.txt and READ.md. Returns {pages: {name: sha256 of the full image}, rules}."""
    p = F.load(puzzle, "puzzle.json")
    task.mkdir(parents=True, exist_ok=True)
    (task / "work").mkdir(exist_ok=True)
    names, hashes, areas = {}, {}, {}
    for pg in p["pages"] + candidates(p):  # a page with two roles (the grid, and where the clues continue) is one image with both areas
        areas.setdefault(f"{pg['scan']}/{pg['leaf']}", (pg, []))[1].extend([pg["area"]] if pg.get("area") else [])
    for key, (pg, boxes) in areas.items():
        name = page_name(pg, p["pages"] + candidates(p))
        names[key] = name
        src = image_of(cache, pg)
        shutil.copyfile(src, task / f"{name}_full.jpg")
        hashes[name] = F.sha(src)
        im = Image.open(src).convert("RGB")
        k = LONG_SIDE / max(im.size)
        im.resize((round(im.width * k), round(im.height * k)), Image.LANCZOS).save(task / f"{name}.jpg", quality=90)
        if boxes:
            k2 = 1000 / max(im.size)
            small = im.resize((round(im.width * k2), round(im.height * k2)), Image.LANCZOS)
            for box in boxes:
                x0, y0, x1, y1 = (v * k2 for v in box)
                ImageDraw.Draw(small).rectangle([x0 - 4, y0 - 4, x1 + 4, y1 + 4], outline=(255, 0, 0), width=4)
            small.save(task / f"{name}_where.jpg", quality=85)
    (task / "task.txt").write_text(task_text(p, names), encoding="utf-8")
    shutil.copyfile(F.READER_RULES, task / "READ.md")
    info = {"pages": hashes, "rules": F.rules_version(F.READER_RULES), "names": names}
    (task / ".task.json").write_text(json.dumps(info, indent=1), encoding="utf-8")
    return info


class BadDoubts(ValueError):
    """The reader's doubts.tsv names values its out.xd lacks, or uses words the rules lack: the reader fixes it."""


def collect(puzzle: Path, task: Path, n: int, model: str, tokens: int | None, seconds: float | None,
            role: str = "reader", note: str = "", supersedes: int | None = None, cost: dict | None = None) -> dict:
    """Copy a reader's files into readings/<n>.* and write readings/<n>.json. A reading is never overwritten.
    The doubts are checked first (every `where` a value of this reading, confidence and how from the rules);
    collect refuses a reading whose doubts fail, so a doubt can never be dropped unseen later. A re-read by a
    reader names the reading it supersedes: puzzle.json's `voting` then has the new one in its place. `cost`, when the
    task's runner measured it (blitz drive): {usage: tokens by kind, dollars, dollars_from}, kept beside tokens."""
    rd = puzzle / "readings"
    rd.mkdir(exist_ok=True)
    if (rd / f"{n}.xd").exists():
        raise FileExistsError(f"{rd / f'{n}.xd'} exists: a re-read takes the next number")
    if not (task / "out.xd").exists():
        raise FileNotFoundError(f"{task / 'out.xd'}: the reader wrote no transcription")
    info = json.loads((task / ".task.json").read_text(encoding="utf-8"))
    xd = (task / "out.xd").read_text(encoding="utf-8")
    doubts = task / "doubts.tsv"
    dtext = doubts.read_text(encoding="utf-8") if doubts.exists() else "\t".join(F.DOUBT_COLUMNS) + "\n"
    (task / "work").mkdir(exist_ok=True)
    probe = task / "work" / ".doubts-check.tsv"
    probe.write_text(dtext, encoding="utf-8")
    bad = F.doubt_problems(F.parse_xd(xd), F.read_doubts(probe))
    probe.unlink()
    if bad:
        raise BadDoubts(f"{doubts}: " + "; ".join(bad))
    if supersedes is not None and role != "reader":
        raise ValueError("only a reader's reading supersedes another")
    (rd / f"{n}.xd").write_text(xd, encoding="utf-8", newline="\n")
    (rd / f"{n}.doubts.tsv").write_text(dtext, encoding="utf-8", newline="\n")
    notes = (task / "notes.md").read_text(encoding="utf-8") if (task / "notes.md").exists() else ""
    meta = {"reading": n, "role": role, "model": model, "rules": info["rules"], "pages": info["pages"],
            "tokens": tokens, "seconds": seconds, "made": F.now(), "tool": F.TOOL,
            "xd": F.text_sha(rd / f"{n}.xd"), "doubts": F.text_sha(rd / f"{n}.doubts.tsv"), "notes": notes,
            **({"supersedes": supersedes} if supersedes is not None else {}), **({"note": note} if note else {}),
            **(cost or {})}
    F.save(puzzle, f"readings/{n}.json", meta)
    p = F.load(puzzle, "puzzle.json")
    if supersedes is not None:
        old = F.voting(puzzle)
        if supersedes not in old:
            raise ValueError(f"reading {supersedes} does not vote (the voting pair is {old})")
        p["voting"] = [n if k == supersedes else k for k in old]
        F.save(puzzle, "puzzle.json", p)
    lb = p.get("located_by") or {}
    if lb.get("read_again") and not set(lb["read_again"]) & set(F.voting(puzzle)):
        # every reading made on another key than the pinned one has been read again in its place: the hold is lifted
        lb["held"] = [h for h in lb.get("held") or [] if not h.startswith(REREAD)]
        if not lb["held"]:
            lb.pop("held")
            if p["state"] == "held":   # held by a decide run on the old readings: read now, decided again (settle)
                p["state"] = "located"
        p.setdefault("log", []).append({"at": F.now(), "step": "read", "tool": F.TOOL,
                                        "says": f"read again on the pinned key in place of reading(s) "
                                                f"{', '.join(map(str, lb.pop('read_again')))}: the hold '{REREAD}' lifted"})
        F.save(puzzle, "puzzle.json", p)
    voting = [k for k in F.readings(puzzle) if (F.load(puzzle, f"readings/{k}.json") or {}).get("role") == "reader"]
    F.log(puzzle, "read", f"reading {n} by {model} ({role})" + (f", in place of reading {supersedes}" if supersedes is not None else ""),
          state="read" if len(voting) >= 2 and p["state"] == "located" else None)
    return meta
