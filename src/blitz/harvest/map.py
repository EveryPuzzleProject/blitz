"""Tier two of the issue map, by a model: `issues/<issue>/map.json` (formats/issue-folder.md).

`task`: a folder for one model agent: the issue's pages that matter (every page with a grid, every page a
pointer names, the pages either side of a page with an empty grid), each drawn with the grid finder's grids
(red, numbered) and the OCR's text blocks (blue, numbered), and task.md listing them with the pointers code
found. The rules are MAP.md (versioned).

`collect`: the agent's map.json, checked and recorded. Refused when a listed grid has no entry or two, or an
entry names a grid not listed (the model may not add a grid). Every link is then checked mechanically against
what tier one recorded: the clue blocks exist and hold clue lines, their numbers fit the grid's numbering, the
solution pointer's quote is in that page's OCR. A link that fails is kept, marked failed: it goes to a person.
"""
from __future__ import annotations

import difflib
import json
import os
import re
import time
from pathlib import Path

from ..run import folder as F
from . import pages as P
from . import pair as PR
from . import rules as R

FORMAT = "issue-map/1"
RULES = Path(__file__).resolve().parent / "MAP.md"
VIEW_PX = 1600   # the long side of a page image in the task (the model's own limit is about this)


def rules_version() -> str:
    return F.rules_version(RULES)


def rules_number() -> int:
    """The map rules' version number (MAP.md's first line): 4 for 'map/4 sha256:...'."""
    v = rules_version().split()[0].split("/")[-1]
    return int(v) if v.isdigit() else 0


# ---- what the model is shown -----------------------------------------------------------------------


CLUE_RUN = 1         # how many leaves past the page beside a grid a clue list is followed (a 25x25 spreads over three pages)
CLUE_LIST_LINES = 20  # a page holds a clue list: a text block with an ACROSS or DOWN heading, or this many clue lines


def clue_list(page: dict) -> bool:
    return any(b.get("heading") or b.get("clue_lines", 0) >= CLUE_LIST_LINES for b in page.get("blocks") or [])


def task_pages(pg: dict, rules: dict | None = None) -> list[dict]:
    """The pages the model is given, and why each: grid pages (of the main scan; another scan's only for a grid
    the main scan lacks), pages a pointer names, the pages either side of a page with an empty grid or a
    'continued' line, and past those, while each holds a clue list, up to CLUE_RUN leaves more. With the rules'
    `map_clue_pages` (a publication whose grids the finder may miss), also every main-scan page that holds a clue
    list and no grid the finder found, so the model can say `grid missed` (MAP.md): otherwise a page whose only
    grid the finder missed is never shown, and the puzzle leaves no trace (the Afro-American's hand-ruled grids
    of 1924-25: 0 found on 10 pages, and their map tasks had no page at all)."""
    pages = {p["id"]: p for p in pg["pages"]}
    why: dict[str, list[str]] = {}

    def add(pid, w):
        if pid in pages and w not in why.get(pid, []):
            why.setdefault(pid, []).append(w)

    if (rules or {}).get("map_clue_pages"):
        for p in pg["pages"]:
            if p["s"] == 0 and not p["grids"] and clue_list(p):
                add(p["id"], "a clue list and no grid found: the grid finder may have missed one (rules: map_clue_pages)")

    for p in pg["pages"]:
        own = [g for g in p["grids"] if not g.get("same_as")]
        if not own:
            continue
        add(p["id"], f"{len(own)} grid(s)")
        if any(not g["filled"] for g in own):
            for d in (-1, 1):
                add(P.page_id(p["s"], p["leaf"] + d), f"beside {p['id']}, which has an empty grid")
    for p in pg["pages"]:
        if p["id"] not in why:
            continue
        for ptr in p["pointers"]:
            for lf in ptr["leaves"]:
                add(P.page_id(p["s"], lf), f"named by {p['id']}: {ptr['quote']!r}")
            if ptr["kind"] in ("continued", "continued-on", "continued-from"):
                for d in (-1, 1):
                    add(P.page_id(p["s"], p["leaf"] + d), f"beside {p['id']}, which says {ptr['quote']!r}")
    # a clue list run over several pages: from a page given for being beside a grid's page, the next page outward is
    # given too when the page beside holds a clue list (CLUE_RUN leaves past it). GAMES 1986-01's "World's Most
    # Ornery Crossword", a 25x25: its Hard Across clues are two leaves before the grid, past its Easy clues' page
    for p in list(pg["pages"]):
        for d in (-1, 1):
            if not any(w.startswith(f"beside {p['id']}") for w in why.get(P.page_id(p["s"], p["leaf"] + d), [])):
                continue
            for k in range(1, CLUE_RUN + 1):
                near, far = pages.get(P.page_id(p["s"], p["leaf"] + d * k)), P.page_id(p["s"], p["leaf"] + d * (k + 1))
                if near is None or not clue_list(near) or far not in pages:
                    break
                add(far, f"past {near['id']}, whose clue list may run on from {p['id']}'s grid")
    return [{**pages[k], "why": v} for k, v in sorted(why.items(), key=lambda kv: (pages[kv[0]]["s"], pages[kv[0]]["leaf"]))]


def draw(cache: Path, page: dict, out: Path) -> dict:
    """The page drawn with its grids (red) and blocks (blue), at VIEW_PX on the long side."""
    from PIL import Image, ImageDraw, ImageFont

    src = Path(cache) / page["scan"] / f"leaf{page['leaf']:04d}.jpg"
    im = Image.open(src).convert("RGB")
    w, h = im.size
    f = min(1.0, VIEW_PX / max(w, h))
    if f < 1:
        im = im.resize((round(w * f), round(h * f)), Image.LANCZOS)
    d = ImageDraw.Draw(im)
    try:
        font = ImageFont.truetype("arial.ttf", 15)
        big = ImageFont.truetype("arialbd.ttf", 20)
    except OSError:
        font = big = ImageFont.load_default()
    for b in page["blocks"]:
        if b["n"] < 2 and not b["clue_lines"]:
            continue
        x0, y0, x1, y1 = (v * f for v in b["box"])
        d.rectangle([x0, y0, x1, y1], outline=(40, 90, 220), width=1)
        d.text((x0 + 1, y0 - 15 if y0 > 15 else y0), b["id"], fill=(20, 60, 200), font=font)
    for g in page["grids"]:
        x0, y0, x1, y1 = (v * f for v in g["box"])
        d.rectangle([x0, y0, x1, y1], outline=(220, 20, 20), width=3)
        label = g["id"].split("-", 1)[1].replace("-", " ")
        tw = d.textlength(label, font=big)
        d.rectangle([x0, y0, x0 + tw + 6, y0 + 22], fill=(220, 20, 20))
        d.text((x0 + 3, y0 + 1), label, fill=(255, 255, 255), font=big)
    out.parent.mkdir(parents=True, exist_ok=True)
    im.save(out, quality=88)
    return {"file": out.name, "scale": round(f, 5), "source": F.sha(src)}


def task(rules: dict, issue: str, repo: Path, cache: Path, out: Path) -> dict:
    """Write the task folder for one issue's map (see the module doc)."""
    pg = F.load(Path(repo) / "issues" / issue, "pages.json")
    if pg is None:
        raise FileNotFoundError(f"issues/{issue}/pages.json: run `blitz harvest pages` first")
    tp = task_pages(pg, rules)
    out = Path(out)
    # a task made again (new pages.json, rules or pages shown) never inherits the last one's answer: what that agent
    # wrote and its run record go to previous/<when>/, so a runner does not take its map.json for this task's
    if (out / "task.json").exists():
        prev = out / "previous" / F.now().replace(":", "")
        for name in ("map.json", "done.txt", ".drive-task.json", "task.json", "task.md"):
            if (out / name).exists():
                prev.mkdir(parents=True, exist_ok=True)
                os.replace(out / name, prev / name)
        for f in (out / "pages").glob("*.jpg") if (out / "pages").exists() else []:
            if f.stem not in {p["id"] for p in tp}:
                f.unlink()
    (out / "pages").mkdir(parents=True, exist_ok=True)
    shown = {}
    for p in tp:
        shown[p["id"]] = draw(cache, p, out / "pages" / f"{p['id']}.jpg")
    grids = [(p, g) for p in tp for g in p["grids"] if not g.get("same_as")]
    lines = [f"# Map of {rules['publication']} {issue}", "",
             f"Rules: `MAP.md` in this folder ({rules_version()}). Write `map.json` and `done.txt` here.", ""]
    if rules.get("map_note"):
        lines += ["## About this publication", "", rules["map_note"], ""]
    lines += ["## Pages", "", "Each is `pages/<id>.jpg`. Folio is the printed page number (code's reading; may be missing).", "",
              "| page | scan | leaf | folio | why it is here |", "|---|---|---|---|---|"]
    for p in tp:
        lines.append(f"| {p['id']} | {p['scan']} | {p['leaf']} | {p['folio'] if p['folio'] is not None else ''} | "
                     f"{'; '.join(p['why'])} |")
    lines += ["", "## Grids (every one needs an entry)", "", "| grid | page | size | filled | box |", "|---|---|---|---|---|"]
    for p, g in grids:
        lines.append(f"| {g['id']} | {p['id']} | {g['rows']}x{g['cols']} | {'yes' if g['filled'] else 'no'} | {g['box']} |")
    dups = [(g["id"], g["same_as"]) for p in pg["pages"] for g in p["grids"] if g.get("same_as")]
    if dups:
        lines += ["", f"({len(dups)} grids of the other scan are the same as one listed, by black squares and page: "
                      "they are not listed and need no entry.)"]
    lines += ["", "## Pointers code found in the OCR", "", "| page | kind | quote | names folio | names pages |", "|---|---|---|---|---|"]
    for p in tp:
        for ptr in p["pointers"]:
            named = ", ".join(P.page_id(p["s"], lf) for lf in ptr["leaves"])
            lines.append(f"| {p['id']} | {ptr['kind']} | {ptr['quote'].replace('|', '/')} | "
                         f"{', '.join(map(str, ptr['folios']))} | {named} |")
    lines += ["", "## Text blocks", "", "Per page: block, box, lines, clue lines, the numbers clue lines start with, first line.", ""]
    for p in tp:
        lines += [f"### {p['id']}", ""]
        for b in p["blocks"]:
            if b["n"] < 2 and not b["clue_lines"]:
                continue
            nums = b["numbers"]
            ns = (f"{nums[0]}-{nums[-1]} ({len(nums)})" if len(nums) > 3 else ",".join(map(str, nums))) if nums else ""
            lines.append(f"- {b['id']} {b['box']} n={b['n']} clue={b['clue_lines']} {b['heading'] or ''} [{ns}] "
                         f"{b['first'].replace('|', '/')}")
        lines.append("")
    (out / "task.md").write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    (out / "MAP.md").write_text(RULES.read_text(encoding="utf-8"), encoding="utf-8", newline="\n")
    meta = {"issue": issue, "publication": rules["publication"], "rules": rules_version(), "made": F.now(),
            "pages_json": P.pages_sha(Path(repo) / "issues" / issue / "pages.json"), "shown": shown,
            "grids": [g["id"] for _, g in grids]}
    F.save(out, "task.json", meta)
    return meta


# ---- numbering ---------------------------------------------------------------------------------------


def numbering(cells: list[str]) -> dict[str, set[int]]:
    """The grid's clue numbers, standard numbering: {'A': {...}, 'D': {...}}."""
    R_, C = len(cells), len(cells[0]) if cells else 0

    def white(r, c):
        return 0 <= r < R_ and 0 <= c < C and cells[r][c] not in "#_"

    n, out = 0, {"A": set(), "D": set()}
    for r in range(R_):
        for c in range(C):
            if not white(r, c):
                continue
            a = not white(r, c - 1) and white(r, c + 1)
            d = not white(r - 1, c) and white(r + 1, c)
            if a or d:
                n += 1
                if a:
                    out["A"].add(n)
                if d:
                    out["D"].add(n)
    return out


# ---- checks ------------------------------------------------------------------------------------------


def _norm(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", s.lower()).strip()


def quote_on_page(quote: str, page: dict, ocr_lines: list[list]) -> tuple[bool, float]:
    """Is the quote in the page's OCR (normalised; or a close match over a window of the text)?"""
    q = _norm(quote)
    if not q:
        return False, 0.0
    text = _norm(" ".join(l[0] for l in sorted(ocr_lines, key=lambda l: (l[2], l[1]))))
    if q in text:
        return True, 1.0
    best = 0.0
    n = len(q)
    for i in range(0, max(1, len(text) - n + 1), max(1, n // 4)):
        r = difflib.SequenceMatcher(None, q, text[i:i + n + 10]).ratio()
        best = max(best, r)
    # also each line and line pair, for a quote spanning a line break
    return best >= 0.8, round(best, 3)


NUMBERS_FOUND = 0.4  # of the grid's clue numbers, the share read in the areas named (OCR drops some)
NUMBERS_VALID = 0.9  # of the numbers read there, the share that are start squares of this grid



def pct(x: float, bar: float) -> str:
    """A share against its bar, never rounded onto the bar's side it is not on: 89.6% against 90% prints 89.6%,
    not 90% (the Journal and Guide's 1925-02-07 failed numbers-fit and read as a pass)."""
    whole = f"{x:.0%}"
    if (round(x * 100) >= bar * 100) != (x >= bar) or round(x * 100) == round(bar * 100):
        return f"{x:.1%}"
    return whole

def check_links(entry: dict, grid: dict | None, pages: dict[str, dict], lines_of) -> list[dict]:
    """Each link of a map entry, checked against tier one's records."""
    out = []
    want = numbering(grid["cells"]) if grid and not grid["filled"] else None
    seen_nums: set[int] = set()
    for role in ("clues", "continuation"):
        for area in entry.get(role) or []:
            p = pages.get(area.get("page"))
            if p is None:
                out.append({"check": f"{role}-page", "ok": False, "says": f"{area.get('page')!r} is not a page of the issue"})
                continue
            bl = {b["id"]: b for b in p["blocks"]}
            missing = [b for b in area.get("blocks") or [] if b not in bl]
            if missing or not area.get("blocks"):
                out.append({"check": f"{role}-blocks", "ok": False, "page": p["id"],
                            "says": f"no such block(s) {missing} on {p['id']}" if missing else "no blocks named"})
                continue
            chosen = [bl[b] for b in area["blocks"]]
            n_lines = sum(b["n"] for b in chosen)
            n_clue = sum(b["clue_lines"] for b in chosen)
            heading = any(b["heading"] for b in chosen)
            ok = n_clue >= 2 and (n_clue >= 0.25 * n_lines or heading)
            out.append({"check": f"{role}-text", "ok": ok, "page": p["id"],
                        "says": f"{n_clue} of {n_lines} OCR lines start with a clue number" + ("; an ACROSS/DOWN heading" if heading else "")})
            for b in chosen:
                seen_nums |= set(b["numbers"])
    if want is not None and (entry.get("clues") or entry.get("continuation")):
        allnums = want["A"] | want["D"]
        top = max(allnums) if allnums else 0
        got = seen_nums & allnums
        share = len(got) / len(allnums) if allnums else 0
        valid = len(got) / len(seen_nums) if seen_nums else 0
        sets = len({(a.get("set") or "") for a in entry.get("clues") or []})
        ok = share >= NUMBERS_FOUND and valid >= NUMBERS_VALID
        out.append({"check": "numbers-fit", "ok": ok, "share_found": round(share, 3), "share_valid": round(valid, 3),
                    "says": f"{len(got)} of the grid's {len(allnums)} clue numbers start OCR lines in the areas named"
                            f" ({pct(share, NUMBERS_FOUND)}, at least {NUMBERS_FOUND:.0%}); {len(got)} of the {len(seen_nums)} numbers read"
                            f" are start squares of the grid ({pct(valid, NUMBERS_VALID)}, at least {NUMBERS_VALID:.0%})"
                            + (f"; {sets} clue sets" if sets > 1 else "")})
    sol = entry.get("solution") or {}
    if sol.get("quote"):
        where = sol.get("found_on") or entry.get("_page")
        p = pages.get(where)
        if p is not None:
            ok, score = quote_on_page(sol["quote"], p, lines_of(p))
            if not ok:  # the pointer may be printed on the clue page, not the grid's
                for area in entry.get("clues") or []:
                    q = pages.get(area.get("page"))
                    if q is not None and q is not p:
                        ok2, s2 = quote_on_page(sol["quote"], q, lines_of(q))
                        if ok2:
                            ok, score, p = ok2, s2, q
                            break
            out.append({"check": "solution-quote", "ok": ok, "page": p["id"],
                        "says": f"the quote is in the OCR of {p['id']}" if ok else f"not found in the OCR of {p['id']} (best {score})"})
    if sol.get("page"):
        out.append({"check": "solution-page", "ok": sol["page"] in pages,
                    "says": f"{sol['page']} is a page of the issue" if sol["page"] in pages else f"{sol['page']!r} is not a page of the issue"})
    return out


def repeat_limit(rows: int, cols: int) -> int:
    """The most squares a repeat may disagree on: a card laid over part of the page covers a few."""
    return max(4, rows * cols // 12)


def check_repeat(g: dict, t: dict, p: dict, q: dict, lines_of) -> list[dict]:
    """A `same_as` link checked against tier one's records: the smaller grid's black squares on a window of the
    larger (a fragment, or the part a card leaves showing, inside the whole), and the same folio where both pages
    print one, a single number in the page bands (read there, not the folio offset, which differs leaf to leaf in one scan)."""
    sm, lg = (g, t) if g["rows"] * g["cols"] <= t["rows"] * t["cols"] else (t, g)
    fit = PR.fit_grid(PR.blacks(sm["cells"]), PR.blacks(lg["cells"]))
    lim = repeat_limit(sm["rows"], sm["cols"])
    out = [{"check": "repeat-pattern", "ok": fit is not None and fit[0] <= lim,
            "says": (f"the {sm['rows']}x{sm['cols']} grid does not fit inside the {lg['rows']}x{lg['cols']}" if fit is None else
                     f"the {sm['rows']}x{sm['cols']} grid's black squares on the {lg['rows']}x{lg['cols']}'s: {fit[0]} differ"
                     f" (at most {lim})")}]
    fa = P.folio_votes({"lines": lines_of(p), "size": p["size"]})
    fb = P.folio_votes({"lines": lines_of(q), "size": q["size"]})
    if p["id"] == q["id"]:
        out.append({"check": "repeat-folio", "ok": True, "says": "the same page"})
    elif len(fa) == 1 and len(fb) == 1:  # one number alone in the bands of each: a folio read
        out.append({"check": "repeat-folio", "ok": fa == fb, "says": f"folios printed {min(fa)} and {min(fb)}"})
    else:  # none, or several (an answer page's key numbers sit in the bands too)
        out.append({"check": "repeat-folio", "ok": None,
                    "says": f"a folio not read on both pages (numbers in the bands: {sorted(fa)}, {sorted(fb)}): not checked"})
    return out


class Refused(ValueError):
    pass


def collect(rules: dict, issue: str, repo: Path, task_dir: Path, scans_dir: Path, model: str,
            tokens: int | None, seconds: float | None, cost: dict | None = None) -> dict:
    """Check the agent's map.json and record it as issues/<issue>/map.json (see the module doc). `cost`: the task's
    measured usage by kind and dollars, when its runner measured them (blitz drive)."""
    task_dir = Path(task_dir)
    meta = F.load(task_dir, "task.json")
    got = F.load(task_dir, "map.json")
    if meta is None or got is None:
        raise Refused(f"{task_dir}: no task.json or no map.json")
    idir = Path(repo) / "issues" / issue
    pg = F.load(idir, "pages.json")
    if not P.pages_fresh(meta["pages_json"], idir / "pages.json"):
        raise Refused("pages.json changed since the task was made: make the task again")
    pages = {p["id"]: p for p in pg["pages"]}
    grids = {g["id"]: (p, g) for p in pg["pages"] for g in p["grids"]}
    listed = meta["grids"]
    entries = got.get("grids") or []
    ids = [e.get("grid") for e in entries]
    problems = []
    for gid in listed:
        if ids.count(gid) != 1:
            problems.append(f"grid {gid}: {ids.count(gid)} entries (one needed)")
    for gid in ids:
        if gid not in listed:
            problems.append(f"an entry names {gid!r}, which is not a grid listed (the model may not add a grid)")
    by_id = {e.get("grid"): e for e in entries}
    for e in entries:
        # a diagramless is a grid kind since map rules v4 (GAMES prints its diagramlesses with a blank grid)
        if e.get("kind") not in R.KINDS or (e.get("kind") == "diagramless" and rules_number() < 4):
            problems.append(f"{e.get('grid')}: kind {e.get('kind')!r} is not one of the grid kinds")
        if e.get("kind") == "variety" and not e.get("same_as") and rules_number() >= 3 and not isinstance(e.get("letters"), bool):
            problems.append(f"{e.get('grid')}: a variety needs letters: true or false (map rules v3: the count of letter-grid puzzles)")
        if e.get("same_as"):  # the same printed grid photographed twice: it must name another grid, not a repeat
            t = by_id.get(e["same_as"])
            if t is None or t is e or t.get("same_as"):
                problems.append(f"{e.get('grid')}: same_as {e['same_as']!r} must name another listed grid that is not itself a repeat")
    if problems:
        raise Refused("; ".join(problems))
    cache: dict[str, list] = {}

    def lines_of(p):
        if p["id"] not in cache:
            cache[p["id"]] = P.lines_of(scans_dir, p["scan"], p["leaf"])
        return cache[p["id"]]

    out_entries = []
    for e in entries:
        p, g = grids[e["grid"]]
        e = {**e, "_page": p["id"]}
        if e.get("same_as"):
            q, t = grids[e["same_as"]]
            e["checks"] = check_repeat(g, t, p, q, lines_of)
            e["repeat_ok"] = all(c["ok"] is not False for c in e["checks"])
        else:
            e["checks"] = check_links(e, g, pages, lines_of)
        e.pop("_page")
        e["page"] = p["id"]
        out_entries.append(e)
    gridless, doubts = [], list(got.get("doubts") or [])
    for x in got.get("gridless") or []:
        if x.get("kind") == "diagramless":
            x = {**x, "_page": x.get("page")}
            x["checks"] = check_links(x, None, pages, lines_of)
            x.pop("_page")
            gridless.append(x)
        else:  # any other puzzle without a grid: the finder missed it, a person looks
            doubts.append({"page": x.get("page", ""), "what": "grid missed",
                           "why": f"the model listed a {x.get('kind')} with no grid: {x.get('title', '')} {x.get('notes', '')}".strip()})
    for e in out_entries:  # a repeat whose check fails is counted as its own grid, and a person looks
        if e.get("same_as") and not e["repeat_ok"]:
            doubts.append({"page": e["page"], "what": "repeat unchecked",
                           "why": f"{e['grid']} same_as {e['same_as']}: "
                                  + "; ".join(c["says"] for c in e["checks"] if c["ok"] is False)})
    for d in doubts:
        if d.get("what") not in ("grid missed", "page not given", "repeat unchecked"):
            d["what"] = d.get("what") or "other"
    failed = sum(1 for e in out_entries + gridless for c in e["checks"] if c["ok"] is False)
    rec = {"format": FORMAT, "issue": issue, "publication": rules["publication"], "made": F.now(), "tool": F.TOOL,
           "rules": meta["rules"], "model": model, "tokens": tokens, "seconds": seconds, **(cost or {}),
           "inputs": {"pages.json": meta["pages_json"]}, "shown": meta["shown"],
           "grids": out_entries, "gridless": gridless, "doubts": doubts, "notes": got.get("notes", ""),
           "counts": {"grids": len(out_entries), "gridless": len(gridless), "doubts": len(doubts),
                      "links": sum(len(e["checks"]) for e in out_entries + gridless), "links_failed": failed,
                      "repeats": sum(1 for e in out_entries if e.get("same_as") and e["repeat_ok"]),
                      "repeats_refused": sum(1 for e in out_entries if e.get("same_as") and not e["repeat_ok"]),
                      "by_kind": {k: sum(1 for e in out_entries if e["kind"] == k) for k in R.KINDS if
                                  any(e["kind"] == k for e in out_entries)}}}
    F.save(idir, "map.json", rec)
    return rec
