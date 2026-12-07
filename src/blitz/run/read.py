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
              "solution": "the page with the printed solutions (this puzzle's answer key is among them)"}


def task_text(p: dict, names: dict[str, str]) -> str:
    size = p.get("grid_size") or {}
    lines = ["Files in this folder:"]
    for pg in p["pages"]:
        n = names[f"{pg['scan']}/{pg['leaf']}"]
        lines.append(f"  {n}.jpg       {ROLE_WORDS.get(pg['role'], pg['role'])}, {LONG_SIDE} px on the long side")
        lines.append(f"  {n}_full.jpg  the same page at full scan resolution")
        if pg.get("area"):
            lines.append(f"  {n}_where.jpg a small copy of the page with the puzzle's area outlined in red")
    lines += ["", "Which puzzle is meant:"]
    grid = next((pg for pg in p["pages"] if pg["role"] == "grid"), None)
    if grid:
        where = f" (outlined in {names[grid['scan'] + '/' + str(grid['leaf'])]}_where.jpg)" if grid.get("area") else ""
        lines.append(f"  The crossword whose grid, {size.get('cols', '?')} squares wide and {size.get('rows', '?')} tall as "
                     f"the grid finder counted it, is on {names[grid['scan'] + '/' + str(grid['leaf'])]}{where}.")
    others = [pg for pg in p["pages"] if pg["role"] in ("clues", "continuation")]
    if others:
        lines.append("  Its clues may also be on " + ", ".join(names[f"{pg['scan']}/{pg['leaf']}"] for pg in others)
                     + "; other puzzles may share these pages: transcribe only this one.")
    sol = next((pg for pg in p["pages"] if pg["role"] == "solution"), None)
    if sol:
        where = f" The key that the key finder matched to this grid is outlined in {names[sol['scan'] + '/' + str(sol['leaf'])]}_where.jpg; check it is this puzzle's." if sol.get("area") else ""
        lines.append(f"  Its printed answer key is on {names[sol['scan'] + '/' + str(sol['leaf'])]}.{where}")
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
    names, hashes = {}, {}
    for pg in p["pages"]:
        name = page_name(pg, p["pages"])
        names[f"{pg['scan']}/{pg['leaf']}"] = name
        src = image_of(cache, pg)
        shutil.copyfile(src, task / f"{name}_full.jpg")
        hashes[name] = F.sha(src)
        im = Image.open(src).convert("RGB")
        k = LONG_SIDE / max(im.size)
        im.resize((round(im.width * k), round(im.height * k)), Image.LANCZOS).save(task / f"{name}.jpg", quality=90)
        if pg.get("area"):
            k2 = 1000 / max(im.size)
            small = im.resize((round(im.width * k2), round(im.height * k2)), Image.LANCZOS)
            x0, y0, x1, y1 = (v * k2 for v in pg["area"])
            ImageDraw.Draw(small).rectangle([x0 - 4, y0 - 4, x1 + 4, y1 + 4], outline=(255, 0, 0), width=4)
            small.save(task / f"{name}_where.jpg", quality=85)
    (task / "task.txt").write_text(task_text(p, names), encoding="utf-8")
    shutil.copyfile(F.READER_RULES, task / "READ.md")
    info = {"pages": hashes, "rules": F.rules_version(F.READER_RULES), "names": names}
    (task / ".task.json").write_text(json.dumps(info, indent=1), encoding="utf-8")
    return info


def collect(puzzle: Path, task: Path, n: int, model: str, tokens: int | None, seconds: float | None,
            role: str = "reader", note: str = "") -> dict:
    """Copy a reader's files into readings/<n>.* and write readings/<n>.json. A reading is never overwritten."""
    rd = puzzle / "readings"
    rd.mkdir(exist_ok=True)
    if (rd / f"{n}.xd").exists():
        raise FileExistsError(f"{rd / f'{n}.xd'} exists: a re-read takes the next number")
    if not (task / "out.xd").exists():
        raise FileNotFoundError(f"{task / 'out.xd'}: the reader wrote no transcription")
    info = json.loads((task / ".task.json").read_text(encoding="utf-8"))
    (rd / f"{n}.xd").write_text((task / "out.xd").read_text(encoding="utf-8"), encoding="utf-8", newline="\n")
    doubts = task / "doubts.tsv"
    (rd / f"{n}.doubts.tsv").write_text(doubts.read_text(encoding="utf-8") if doubts.exists() else "\t".join(F.DOUBT_COLUMNS) + "\n",
                                        encoding="utf-8")
    notes = (task / "notes.md").read_text(encoding="utf-8") if (task / "notes.md").exists() else ""
    meta = {"reading": n, "role": role, "model": model, "rules": info["rules"], "pages": info["pages"],
            "tokens": tokens, "seconds": seconds, "made": F.now(), "tool": F.TOOL,
            "xd": F.text_sha(rd / f"{n}.xd"), "notes": notes, **({"note": note} if note else {})}
    F.save(puzzle, f"readings/{n}.json", meta)
    p = F.load(puzzle, "puzzle.json")
    voting = [k for k in F.readings(puzzle) if (F.load(puzzle, f"readings/{k}.json") or {}).get("role") == "reader"]
    F.log(puzzle, "read", f"reading {n} by {model} ({role})", state="read" if len(voting) >= 2 and p["state"] == "located" else None)
    return meta
