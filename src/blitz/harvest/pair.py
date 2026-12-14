"""Pairing each puzzle with its printed solution: `issues/<issue>/pairing.json` and the puzzle's `solution` page
(formats/issue-folder.md). Runs only once every issue in each puzzle's key window has its count.

Candidates are answer keys whose black squares fit the puzzle's: answer grids the grid finder found (whole, or
a window of a bigger one: two keys printed touching), and the key finder's pattern fit on whole pages where a key
may be printed with no lattice the finder sees (pages a pointer names, pages headed as answers, pages holding
answer grids). They are ordered by the publication's era rule (where its keys ran: rules.json `keys`), then by
issue distance, then by the issue's own pointer (the page the puzzle says its answers are on, or a key headed
with the puzzle's page), then by printed title, then by fewest squares that disagree. One candidate ahead of
the rest is paired; several level ones are listed for the readers to choose (and their choice recorded); none
holds the puzzle on `pages (solution)`. A pairing a person pinned (rules/pins.tsv) is kept as it is, and it reaches a
folder already read or shipped too, one count left as it was (`kept`) included (its solution page: pin_past_located;
trace then runs again, and readings made on another key are read again unless it shipped); a pin whose
key_issue is `unsolved` sends the puzzle to the readers with no key (a person's call: read it unsolved now, the key
is added when found, as a decision).

A diagramless printed with a blank grid (count: kind `diagramless` with a grid) has no black squares to fit: its key
is an answer grid in the window headed with its printed title, at the blank grid's own size (a pointer alone does not
say which key on the page is its). A titled key read at another size is never taken: it is named in the hold, for a
person to check and pin (rules/pins.tsv). Its grid is then the key's: the pairing records `grid_from` ("grid from the answer key
(diagramless)") on the puzzle, and the readers take the black squares from the key.
"""
from __future__ import annotations

import csv
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

from .. import toolset
from ..run import folder as F
from . import pages as P
from . import rules as R

FORMAT = "issue-pairing/1"
VERSION = "pair/2"  # 2: a grid with no black square: no page-patch fit, only an answer grid of its own size (a blank pattern fits any empty patch); unsolved pins
# (a diagramless with a blank printed grid, paired by its key's title, is not a new version: only a count that says
# diagramless, which is a changed input, reaches it, so no issue is paired again for it)
GRID_FROM_KEY = "grid from the answer key (diagramless)"
DEFAULT_PITCH = (10, 60)


def near_limit(rows: int, cols: int) -> int:
    """As xword-ocr's keyfind.near_limit: the most disagreeing squares a candidate may have."""
    return max(8, rows * cols // 8)


def blacks(cells: list[str]) -> list[list[bool]]:
    return [[ch in "#_" for ch in row] for row in cells]


def mismatch(a: list[list[bool]], b: list[list[bool]], r0: int = 0, c0: int = 0) -> int:
    return sum(1 for r, row in enumerate(a) for c, x in enumerate(row) if x != b[r0 + r][c0 + c])


def blank_pages(named: set, win: list[str], pagess: dict) -> set:
    """The pages a blank pattern may be fitted on: the pages the puzzle's pointer names, when it has one; only when it
    has none, the main-scan pages of the window headed as answers (and then blank_fits keeps a single fit). Never every
    page (pattern_fit "window"): a blank pattern fits a lettered or empty patch almost anywhere (GAMES Four-Mid-Able
    1986-12: 4 more fits in the next issue's answer pages besides its own named page)."""
    if named:
        return set(named)
    out = set()
    for wi in win:
        for p in (pagess.get(wi) or {}).get("pages", []):
            if p["s"] == 0 and any(ptr["kind"] == "answer-heading" for ptr in p.get("pointers") or []):
                out.add((wi, p["id"]))
    return out


def blank_fits(good: list, blank: bool) -> list:
    """The fits a puzzle keeps: all of them, or for a blank pattern only a single one (two pages each with an empty
    patch say nothing about which is the key)."""
    return good if not blank or len(good) == 1 else []


def answer_fit(puz: list[list[bool]], key: list[list[bool]]) -> tuple[int, int, int] | None:
    """fit_grid on a found answer grid, except that a puzzle with no black square (its pattern fits inside anything)
    fits only an answer grid of its own size, whole: GAMES's blank 4x4s and picture grids keep their keys."""
    if not any(any(r) for r in puz) and (len(key), len(key[0]) if key else 0) != (len(puz), len(puz[0])):
        return None
    return fit_grid(puz, key)


def fit_grid(puz: list[list[bool]], key: list[list[bool]]) -> tuple[int, int, int] | None:
    """(mismatches, r0, c0) of the puzzle's black squares on a key grid of the same size or bigger (a window)."""
    R_, C = len(puz), len(puz[0])
    KR, KC = len(key), len(key[0]) if key else 0
    if KR < R_ or KC < C:
        return None
    best = None
    for r0 in range(KR - R_ + 1):
        for c0 in range(KC - C + 1):
            m = mismatch(puz, key, r0, c0)
            if best is None or m < best[0]:
                best = (m, r0, c0)
    return best


def _norm(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", (s or "").lower()).strip()


def same_title(a: str, b: str) -> bool:
    """Two printed titles the same, as _norm makes them; a title of punctuation only (GAMES 1988's "!!!") as printed."""
    na = _norm(a)
    if na:
        return na == _norm(b)
    return bool((a or "").strip()) and (a or "").strip().lower() == (b or "").strip().lower()


def issue_order(rules: dict) -> list[str]:
    """Every issue of the publication, in order (rules `issue_list`: sources.tsv, or a TSV with a date column)."""
    repo = Path(rules["_repo"])
    src = rules.get("issue_list", "sources.tsv")
    with open(repo / src, encoding="utf-8") as f:
        return sorted({r["date"] for r in csv.DictReader(f, delimiter="\t")})


def window(rules: dict, issue: str, order: list[str]) -> list[str]:
    k = R.key_rule(rules, issue)
    i = order.index(issue)
    lo = i - int(k.get("before", 0))
    return order[max(0, lo):i + 1 + int(k.get("window", 1))]


def relation(issue: str, cand: str, order: list[str]) -> str:
    i, j = order.index(issue), order.index(cand)
    return "same issue" if i == j else "next issue" if j == i + 1 else "later issue" if j > i else "earlier issue"


def era_rank(rule: dict, rel: str) -> int:
    where = rule["where"]
    if rel in where:
        return where.index(rel)
    if rel == "next issue" and "later issue" in where:
        return where.index("later issue")
    return len(where)


def _issue_after(issue: str, n: int, order: list[str]) -> str | None:
    """The issue n issues after this one, counted by date where the issues are dates: n times the run's usual gap
    (the commonest gap between neighbouring issues), so a missing issue in the list does not put the key an issue
    late; None when no issue has that date. By place in the list otherwise."""
    from collections import Counter
    from datetime import date, timedelta
    try:
        ds = [date.fromisoformat(i) for i in order]
    except ValueError:
        j = order.index(issue) + n
        return order[j] if j < len(order) else None
    gaps = Counter((b - a).days for a, b in zip(ds, ds[1:]) if b > a)
    if not gaps:
        return None
    want = (date.fromisoformat(issue) + timedelta(days=n * gaps.most_common(1)[0][0])).isoformat()
    return want if want in order else None


def not_saved(rules: dict, issue: str, order: list[str]) -> list[str]:
    """The issues the key window should reach that are not in the issue list (not saved): the dates 1..window issues on
    at the run's usual gap, where the issues are dates. The Richmond Planet's 1924-11-01: its key printed on 11-08, a
    page not saved, so the window's "next issue" is 11-15 and nothing there fits; the hold says the page is missing,
    not that the blacks read badly. Only for a run with a steady gap (at least 90% of the gaps between issues the
    same, or every gap a whole number of the commonest): a monthly or bimonthly run (GAMES) has no one gap, and stepping
    by its commonest would name issues that never existed (1980-05-01 -> "1980-06-01 is not saved"), so it names none."""
    from collections import Counter
    from datetime import date, timedelta
    try:
        ds = [date.fromisoformat(i) for i in order]
        day = date.fromisoformat(issue)
    except ValueError:
        return []
    gaps = Counter((b - a).days for a, b in zip(ds, ds[1:]) if b > a)
    if not gaps:
        return []
    gap, k = gaps.most_common(1)[0]
    # steady: at least 90% of the gaps the same, or every gap a whole number of it (a weekly run whose unsaved
    # issues show as gaps of two or three weeks: the Planet). Months of 28 to 31 days are neither
    if k < 0.9 * sum(gaps.values()) and any(g % gap for g in gaps):
        return []
    n = int(R.key_rule(rules, issue).get("window", 1))
    return [d for d in ((day + timedelta(days=k * gap)).isoformat() for k in range(1, n + 1)) if d not in order]


def word_list(rule: dict, issue: str, order: list[str], pagess: dict) -> dict | None:
    """An era whose answers ran as a list of words, not a solved grid (rules.json `keys`: `"form": "word list"`,
    `"at"`: how many issues later; the Afro-American's own puzzles of 1924-25, answered two weeks later in a puzzle
    corner): the page of the issue `at` issues on, as this puzzle's solution page. No pattern can fit a list, so this
    is the rule's pairing, not a match: it has no box, and the readers are told it is a list and to check it is this
    puzzle's (as with the World's printed pointer). None when the rule names no list, the issue is past the
    issue list, or that issue has not one main-scan page (or one with an answers heading) to name."""
    if rule.get("form") != "word list":
        return None
    ki = _issue_after(issue, int(rule.get("at", rule.get("window", 1))), order)
    if ki is None or ki not in pagess:
        return None
    main = [p for p in pagess[ki]["pages"] if p["s"] == 0]
    if len(main) > 1:
        main = [p for p in main if any(ptr["kind"] == "answer-heading" for ptr in p.get("pointers") or [])]
    if len(main) != 1:
        return None
    p = main[0]
    return {"issue": ki, "source": _src(pagess[ki], p), "scan": p["scan"], "leaf": p["leaf"], "page": p["id"], "box": None,
            "by": "the era rule (word list)", "key": "word list", "mismatches": None, "relation": relation(issue, ki, order),
            "pointer": False, "title_match": False, "form": "word list",
            "how": f"the era rule (rules/harvest.json keys: answers printed as a list of words {rule.get('at', rule.get('window', 1))} "
                   "issue(s) later, not a solved grid); no pattern can fit a list, so the readers check it is this puzzle's"}


def nearest_says(m: dict | None) -> str:
    """Where the closest key was, for a puzzle held with none that fits: the person's next look. A key of the right size
    whose squares are too far off (the Journal and Guide's 1925-01-31: its key is printed on 02-07, drawn, but its
    mottled blacks read white), or a key headed with the puzzle's title read at another size (GAMES 1988-03's Quizword:
    the puzzle 8x15, its key 8x14, the key finder having lost its last column). The size is never loosened: the hold
    names the key, and a person pins it (rules/pins.tsv) or the misread stage is fixed."""
    if not m:
        return ""
    src = f", {m['from']}" if m.get("from") else ""
    where = f"{m['issue']} {m['scan']} leaf {m['leaf']} box {m['box']}{src}"
    if m.get("key_size"):   # another size: no fit is taken, only said
        title = f"headed “{m['title']}”, " if m.get("title_match") else ""
        inside = (f"; its squares on the puzzle's, where it lies inside it: {m['mismatches']} disagree"
                  if m.get("mismatches") is not None else "")
        return (f" (nearest: a key {title}{where}, read {m['key_size']} against the puzzle's {m['grid_size']}{inside}: "
                "a size misread, the key's or the grid's; not paired, since a key of another size is never taken: pin it "
                "(rules/pins.tsv) once a person has checked it)")
    return (f" (nearest: {where}: {m['mismatches']} squares disagree, at most {m['limit']} for a fit)")


def pin_said(what: str, pin: dict) -> str:
    """A pin's reason as recorded: who said it (the row's `by`: a person, or an agent for one, never assumed to be
    a person) and the row's note."""
    note = (pin.get("note") or "").strip()
    return f"said {what} by {(pin.get('by') or '').strip() or 'someone not named'}" + (f": {note}" if note else "")


def keyed_pin(pin: dict | None) -> bool:
    """Whether a pin names a printed key (not `unsolved`, not `no key printed`): the only pin that reaches a folder
    already worked on (pin_past_located)."""
    return bool(pin) and pin.get("key_issue") != "unsolved" and pin.get("key_leaf", -1) >= 0


def pinned_rec(base: dict, pin: dict, over: dict | None = None, made: str | None = None) -> dict:
    """A pairing record for a pinned key. `over`: the standing record of a folder already worked on (count's `kept`)
    that the pin replaces, named in `pinned_over`."""
    rec = {k: base[k] for k in ("pid", "title", "size", "rule", "window") if k in base}
    rec["paired"] = {"issue": pin["key_issue"], "source": pin.get("key_source", "ia"), "scan": pin["key_scan"],
                     "leaf": pin["key_leaf"], "box": pin["key_box"], "how": pin_said("which key this is (a pin)", pin),
                     "pinned": True}
    rec["decision"] = "pinned"
    if over is not None:
        rec["pinned_over"] = (f"a folder already worked on: its pairing of {made or '?'} ({over.get('decision', '?')}) "
                              "gives way to the pin")
    return rec


def pin_carried(repo: Path, pairing: dict, count: dict, pages: dict, pinned: dict) -> list[str]:
    """A pin over a carried record (a folder count left as it was: `kept`), in a pairing whose inputs are otherwise
    unchanged: that record alone becomes the pin's, with no key fitted again, and pairing.json is written. The
    Herald Tribune's 1925-12-05 and 12-12, re-counted for a confirmed link and then pinned. Returns the pids."""
    leaf = {z["pid"]: next((p["leaf"] for p in pages["pages"] if p["id"] == z["page"]), None)
            for z in count.get("puzzles", []) if z.get("grid")}
    done = []
    for n, r in enumerate(pairing.get("puzzles", [])):
        pin = pinned.get((pairing["issue"], leaf.get(r["pid"])))
        if r.get("carried") and keyed_pin(pin):
            pairing["puzzles"][n] = pinned_rec(r, pin, over=r, made=pairing.get("made"))
            done.append(r["pid"])
    if done:
        pairing["counts"] = {d: sum(1 for r in pairing["puzzles"] if r.get("decision") == d)
                             for d in ("paired", "pinned", "unsolved", "choose", "none")}
        F.save(Path(repo) / "issues" / pairing["issue"], "pairing.json", pairing)
    return done


def pins(rules: dict) -> dict[tuple[str, int], dict]:
    """{(puzzle issue, grid leaf): pin} from rules/pins.tsv (issue, leaf, key_issue, key_scan, key_leaf, key_box,
    by, note). key_issue `unsolved`: read the puzzle with no key for now (key_scan, key_leaf, key_box empty)."""
    f = Path(rules["_repo"]) / "rules" / "pins.tsv"
    if not f.exists():
        return {}
    out = {}
    with open(f, encoding="utf-8") as fh:
        for r in csv.DictReader(fh, delimiter="\t"):
            out[(r["issue"], int(r["leaf"]))] = {**r, "key_leaf": int(r["key_leaf"] or -1),
                                                 "key_box": json.loads(r["key_box"]) if r.get("key_box") else None}
    return out


def gpu_extra(xword_ocr: Path) -> bool:
    """Whether this xword-ocr has the `gpu` extra (torch, for the fit on a CUDA GPU)."""
    import tomllib
    try:
        pp = tomllib.loads((Path(xword_ocr) / "pyproject.toml").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return False
    return "gpu" in (pp.get("project", {}).get("optional-dependencies") or {})


def run_fits(jobs: list[dict], rules: dict, xword_ocr: Path, cache: Path, folder: Path | None,
             device: str = "auto") -> dict[str, dict]:
    """xword-ocr fit-keys over jobs, all in one call (xword-ocr fits the jobs on one page together): {job id: fit}.
    device: where the fit runs (auto: a CUDA GPU when xword-ocr has its gpu extra and the machine has one; the fit
    is the same on either, and its records are reused across them)."""
    if not jobs:
        return {}
    has_gpu = gpu_extra(xword_ocr)  # an xword-ocr before it has no --device either
    extra = ["--extra", "gpu"] if has_gpu and device != "cpu" else []
    with tempfile.TemporaryDirectory() as td:
        jf, of = Path(td) / "jobs.json", Path(td) / "fits.json"
        jf.write_text(json.dumps(jobs), encoding="utf-8")
        args = ["uv", "run", "--project", str(xword_ocr), *extra, "xword-ocr", "--records", str(Path(rules["_repo"]) / "pipeline"),
                "fit-keys", str(jf), "--out", str(of), "--cache", str(cache), "--pub", rules["publication"]]
        if has_gpu:
            args += ["--device", device]
        if folder:
            args += ["--folder", str(folder)]
        p = subprocess.run(args, capture_output=True, text=True, encoding="utf-8", errors="replace",
                           env=toolset.grid_env(rules, {**os.environ, "PYTHONIOENCODING": "utf-8"}))
        if p.returncode != 0 or not of.exists():
            raise RuntimeError(f"xword-ocr fit-keys failed: {p.stderr[-2000:]}")
        data = json.loads(of.read_text(encoding="utf-8"))
    print(f"fit-keys: {len(jobs)} fits in {data.get('seconds')}s on {data.get('device', 'cpu')}", file=sys.stderr)
    return {f["id"]: f for f in data["fits"]}


def pair(rules: dict, repo: Path, issues: list[str], xword_ocr: Path, cache: Path, folder: Path | None = None,
         use_pins: bool = True, dry: bool = False, device: str = "auto", keep: set[str] = frozenset()) -> dict:
    """Pair every puzzle of the issues (see the module doc). Returns {issue: pairing}. An issue in keep (one with
    shipped puzzles that the caller did not name) is fitted if it must be but never written: it is reported instead."""
    repo = Path(repo)
    order = issue_order(rules)
    counts, pagess = {}, {}

    def load(i):
        if i not in counts:
            counts[i] = F.load(repo / "issues" / i, "count.json")
            pagess[i] = F.load(repo / "issues" / i, "pages.json")
        return counts[i]

    # an issue is paired only once every issue in its key window is counted; the rest wait (nothing written)
    waiting = {i: [w for w in window(rules, i, order) if load(w) is None] for i in issues}
    waiting = {i: m for i, m in waiting.items() if m}
    for i, m in waiting.items():
        print(f"{i}: waits: not every issue in its key window is mapped and counted ({', '.join(m)})", file=sys.stderr)
    issues = [i for i in issues if i not in waiting]
    if not issues:
        raise FileNotFoundError("no issue has its whole key window counted")
    # run once: what each pairing is made from (every window issue's count and pages, the rules, the pins), compared
    # before any key fit runs; an issue whose inputs are unchanged is neither fitted nor written again
    pins_file = Path(rules["_repo"]) / "rules" / "pins.tsv"
    pins_rec = (F.text_sha(pins_file) if pins_file.exists() else "none") if use_pins else "not used (--no-pins)"
    rules_file = Path(rules["_repo"]) / "rules" / "harvest.json"
    wins = {i: sorted(set(window(rules, i, order)) | {i}) for i in issues}
    olds = {i: F.load(repo / "issues" / i, "pairing.json") for i in issues}
    was = {i: (olds[i] or {}).get("inputs") or {} for i in issues}
    inputs = {i: {**{f"{w}/count.json": F.text_sha(repo / "issues" / w / "count.json") for w in wins[i]},
                  **{f"{w}/pages.json": P.pages_hash(was[i].get(f"{w}/pages.json"), repo / "issues" / w / "pages.json")
                     for w in wins[i]},
                  "rules/harvest.json": F.text_sha(rules_file), "rules/pins.tsv": pins_rec} for i in issues}
    todo = {i for i in issues if olds[i] is None or olds[i].get("version") != VERSION or olds[i].get("inputs") != inputs[i]}
    while True:  # an issue sharing window issues with one paired again is paired again too (one key, two puzzles)
        near = {i for i in issues if i not in todo and any(set(wins[i]) & set(wins[t]) for t in todo)}
        if not near:
            break
        todo |= near
    if use_pins and not dry:
        pinned = pins(rules)
        relabel(repo, issues, pinned)
        for i in issues:   # a pin over a folder already worked on, in a pairing otherwise unchanged: that record only
            if i not in todo and i not in keep and pin_carried(repo, olds[i], load(i), pagess[i], pinned):
                print(f"{i}: a pin over a folder already worked on: its record pinned, no key fitted again", file=sys.stderr)
    kept = {i: {**olds[i], "kept": "made before from the same inputs: not fitted or written again"}
            for i in issues if i not in todo}
    if use_pins and not dry:
        for i in kept:   # a pin standing in a pairing made before, not yet in a folder read or shipped before it
            if i not in keep:
                for r in kept[i].get("puzzles", []):
                    if r.get("decision") == "pinned" and not r.get("carried"):
                        p = F.load(Path(repo) / "puzzles" / r["pid"], "puzzle.json")
                        if p is not None and p.get("state") not in ("located", "counted", "held"):
                            pin_past_located(Path(repo) / "puzzles" / r["pid"], p, r, i, cache)
    issues = [i for i in issues if i in todo]
    if not issues:
        return kept
    pinned = pins(rules) if use_pins else {}
    lo, hi = rules.get("key_pitch", DEFAULT_PITCH)
    # true: fit on every answer page in the window; "named": only on pages the puzzle points to (ruled keys the
    # finder may split into pieces); "window": on every page of every issue in the key window (keys OCR finds no
    # sign of); false: keys only from the grid finder's answer grids
    pattern_fit = rules.get("pattern_fit", True)
    # the keys each window offers: answer grids, and pages to fit on
    work = []
    for i in issues:
        rule = R.key_rule(rules, i)
        win = window(rules, i, order)
        for z in counts[i]["puzzles"]:
            # (a diagramless printed with no grid at all is not paired: no size to go by; a puzzle count held for its
            # shape, an arrow-word, is not paired: no key fit reaches it yet)
            if z.get("state") == "held" or not z["in_scope"] or not z["grid"]:
                continue
            pg = pagess[i]
            pz_page = next(p for p in pg["pages"] if p["id"] == z["page"])
            # a folder already worked on is not paired again (carry), unless a pin names its key
            if z.get("kept", "").startswith("a folder already") and not keyed_pin(pinned.get((i, pz_page["leaf"]))):
                continue
            g = next(x for x in pz_page["grids"] if x["id"] == z["grid"])
            work.append({"issue": i, "z": z, "grid": g, "page": pz_page, "rule": rule, "win": win})
    jobs, fit_of = [], {}
    for w in work:
        z, g, i = w["z"], w["grid"], w["issue"]
        if (i, w["page"]["leaf"]) in pinned:
            continue
        w["diagramless"] = z["kind"] == "diagramless"
        sp = z.get("solution_pointer") or {}
        named = set()
        if sp.get("page"):
            named.add((i, sp["page"]))
        for ptr in w["page"]["pointers"]:
            if ptr["kind"] == "answers-at":
                named |= {(i, f"s{w['page']['s']}-L{lf:03d}") for lf in ptr["leaves"]}
        w["named"] = named
        if w["diagramless"]:   # a blank grid: nothing to fit on a page; its key is found by title (below)
            w["fit_pages"] = []
            continue
        fit_pages = set(named) if pattern_fit else set()
        for wi in (w["win"] if pattern_fit in (True, "window") else []):
            for p in pagess[wi]["pages"]:
                if p["s"] != 0:
                    continue
                # "window": every page of every issue in the key window, whatever OCR read on it (keys printed
                # with no lattice and no heading OCR can read: the Collegian's white-on-black classifieds keys)
                if pattern_fit == "window" or any(a["page"] == p["id"] for a in counts[wi]["answer_grids"]) or \
                        any(ptr["kind"] == "answer-heading" for ptr in p["pointers"]):
                    fit_pages.add((wi, p["id"]))
        # a pattern with no black square fits any empty patch of a page (a grid whose black squares the cells
        # missed: hatched, the Afro-American 1925-02-07): fitted only on pages the issue names (a pointer, an
        # answer heading), never every page of the window, and kept only when exactly one fits (blank_fits)
        w["blank"] = not any(any(r) for r in blacks(g["cells"]))
        if w["blank"]:
            fit_pages = blank_pages(named, w["win"], pagess) if pattern_fit else set()
        w["fit_pages"] = sorted(fit_pages)
        for wi, pid_ in w["fit_pages"]:
            p = next((x for x in pagess[wi]["pages"] if x["id"] == pid_), None)
            if p is None:
                continue
            jid = f"{z['pid']}@{wi}/{pid_}"
            fit_of.setdefault(z["pid"], []).append((jid, wi, p))
            jobs.append({"id": jid, "item": p["scan"], "leaf": p["leaf"], "cells": ["".join("#" if b else "." for b in row)
                                                                                      for row in blacks(g["cells"])],
                         "min_pitch": lo, "max_pitch": hi})
    fits = run_fits(jobs, rules, xword_ocr, cache, folder, device) if not dry else {}
    out: dict[str, dict] = {i: {"format": FORMAT, "version": VERSION, "issue": i, "made": F.now(), "tool": F.TOOL,
                                "pins": pins_rec, "puzzles": []} for i in issues}
    claims: dict[str, list] = {}
    for w in work:
        z, g, i, rule = w["z"], w["grid"], w["issue"], w["rule"]
        rec = {"pid": z["pid"], "title": z["title"], "size": z["size"], "rule": rule.get("where"), "window": w["win"]}
        out[i]["puzzles"].append(rec)
        pin = pinned.get((i, w["page"]["leaf"]))
        if pin and pin.get("key_issue") == "unsolved":
            rec["decision"] = "unsolved"
            rec["pinned_unsolved"] = pin_said("to read it unsolved", pin)
            continue
        if pin and pin["key_leaf"] < 0:
            rec["decision"] = "none"
            rec["pinned_none"] = pin_said("that no key was printed", pin)
            continue
        if pin:
            over = next((r for r in (olds[i] or {}).get("puzzles", []) if r["pid"] == z["pid"]), {"decision": "none recorded"}) \
                if z.get("kept", "").startswith("a folder already") else None
            rec.clear()
            rec.update(pinned_rec({"pid": z["pid"], "title": z["title"], "size": z["size"], "rule": rule.get("where"),
                                   "window": w["win"]}, pin, over=over, made=(olds[i] or {}).get("made")))
            continue
        pb = blacks(g["cells"])
        lim = near_limit(g["rows"], g["cols"])
        cands, misses, sizes = [], [], []
        for wi in w["win"]:
            for a in counts[wi]["answer_grids"]:
                ap = next(p for p in pagess[wi]["pages"] if p["id"] == a["page"])
                ag = next(x for x in ap["grids"] if x["id"] == a["id"])
                if w.get("diagramless"):
                    # no black squares to compare: only a key headed with the puzzle's title, at the blank grid's own
                    # size, is its key (a pointer alone does not say which key on the page). A titled key read at
                    # another size is never taken (Chance Encounters, 1988-03: a 19x19 grid, its key read 19x37 beside
                    # its neighbour's): it is named in the hold, as a misread key is for any puzzle
                    if not (same_title(z["title"], a.get("title", "")) or same_title(z["title"], (a.get("answers") or {}).get("title", ""))):
                        continue
                    if (ag["rows"], ag["cols"]) != (g["rows"], g["cols"]):
                        sizes.append({"issue": wi, "scan": ap["scan"], "leaf": ap["leaf"], "box": ag["box"], "key": a["id"],
                                      "title": a.get("title", ""), "title_match": True, "key_size": f"{ag['rows']}x{ag['cols']}",
                                      "grid_size": f"{g['rows']}x{g['cols']}", "mismatches": None,
                                      "off": abs(ag["rows"] - g["rows"]) + abs(ag["cols"] - g["cols"]), "from": ag.get("from", "")})
                        continue
                    cands.append({"issue": wi, "page": ap["id"], "scan": ap["scan"], "source": _src(pagess[wi], ap), "leaf": ap["leaf"],
                                  "folio": ap["folio"], "box": ag["box"], "key": a["id"], "copy_of": a.get("same_as") or a["id"],
                                  "by": "the printed title (a diagramless: its blank grid has no black squares to fit)",
                                  "window_at": None, "mismatches": 0, "key_size": f"{ag['rows']}x{ag['cols']}",
                                  "title": a.get("title", ""), "answers": a.get("answers") or {}})
                    continue
                f = answer_fit(pb, blacks(ag["cells"]))
                titled = bool(_norm(z["title"])) and _norm(z["title"]) in (_norm(a.get("title", "")),
                                                                         _norm((a.get("answers") or {}).get("title", "")))
                if f is None and titled and (ag["rows"], ag["cols"]) != (g["rows"], g["cols"]):
                    # a key headed with the puzzle's title, read at another size: never a candidate (the size is the
                    # test), but kept to name in the hold; where it is smaller, how its squares lie inside the puzzle's
                    inner = fit_grid(blacks(ag["cells"]), pb) if ag["rows"] <= g["rows"] and ag["cols"] <= g["cols"] else None
                    sizes.append({"issue": wi, "scan": ap["scan"], "leaf": ap["leaf"], "box": ag["box"], "key": a["id"],
                                  "title": a.get("title", ""), "title_match": True, "key_size": f"{ag['rows']}x{ag['cols']}",
                                  "grid_size": f"{g['rows']}x{g['cols']}", "mismatches": inner[0] if inner else None,
                                  "off": abs(ag["rows"] - g["rows"]) + abs(ag["cols"] - g["cols"]), "from": ag.get("from", "")})
                if f is not None and f[0] > lim:   # the right size, too many squares off: kept to say where it was
                    misses.append({"issue": wi, "scan": ap["scan"], "leaf": ap["leaf"], "box": ag["box"], "key": a["id"],
                                   "mismatches": f[0], "limit": lim, "from": ag.get("from", "")})
                if f is None or f[0] > lim:
                    continue
                cands.append({"issue": wi, "page": ap["id"], "scan": ap["scan"], "source": _src(pagess[wi], ap), "leaf": ap["leaf"], "folio": ap["folio"],
                              "box": ag["box"], "by": "drawn grid" if str(ag.get("from", "")).startswith("drawn by") else "grid finder",
                              **({"drawn": ag["from"]} if str(ag.get("from", "")).startswith("drawn by") else {}), "key": a["id"], "copy_of": a.get("same_as") or a["id"], "window_at": [f[1], f[2]] if f[1] or f[2] else None,
                              "mismatches": f[0], "title": a.get("title", ""), "answers": a.get("answers") or {}})
        good = [(jid, wi, p) for jid, wi, p in fit_of.get(z["pid"], [])
                if (f := fits.get(jid)) and f.get("found") and f["mismatches"] <= lim // 2 and f.get("lettered", 0) >= 0.5]
        for jid, wi, p in blank_fits(good, w.get("blank", False)):
            f = fits[jid]
            if wi == i and p["id"] == w["page"]["id"] and _overlap(f["box"], g["box"]) > 0.3:
                continue  # the puzzle's own grid
            same = next((c for c in cands if c["page"] == p["id"] and c["issue"] == wi and _overlap(c["box"], f["box"]) > 0.5), None)
            if same:
                same["fit"] = {"mismatches": f["mismatches"], "record": f["record"]}
                continue
            cands.append({"issue": wi, "page": p["id"], "scan": p["scan"], "source": _src(pagess[wi], p), "leaf": p["leaf"],
                          "folio": p["folio"], "box": f["box"],
                          "by": "key finder pattern fit", "key": f"fit:{f['record'][:19]}", "mismatches": f["mismatches"],
                          "lettered": f["lettered"], "title": "", "answers": {}})
        # copies of one key (the map's same_as): the best fitting copy only
        best_copy: dict = {}
        for c in cands:
            k = (c["issue"], c.get("copy_of") or c["key"])
            if k not in best_copy or c["mismatches"] < best_copy[k]["mismatches"]:
                best_copy[k] = c
        cands = list(best_copy.values())
        for c in cands:
            rel = relation(i, c["issue"], order)
            c["relation"] = rel
            c["era"] = era_rank(rule, rel)
            c["distance"] = abs(order.index(c["issue"]) - order.index(i))
            c["pointer"] = (c["issue"], c["page"]) in w.get("named", set()) or \
                (c["answers"].get("folio") is not None and c["answers"].get("folio") == w["page"]["folio"])
            c["title_match"] = same_title(z["title"], c["title"]) or same_title(z["title"], c["answers"].get("title", ""))
            c["rank"] = [c["era"], c["distance"], 0 if c["pointer"] else 1, 0 if c["title_match"] else 1, c["mismatches"]]
        if w.get("diagramless"):   # its candidates are its titled keys at its size (above)
            rec["diagramless"] = True
        cands.sort(key=lambda c: c["rank"])
        rec["candidates"] = cands
        if not cands:
            wl = word_list(rule, i, order, pagess)
            if wl:   # no key grid fits, and the era printed its answers as a list of words: the rule's page, unchecked
                rec["decision"] = "paired"
                rec["paired"] = wl
                continue
            rec["decision"] = "none"
            if sizes:   # a key headed with its title outranks a stranger of the right size (Quizword: a 15x15 window, 29 off)
                rec["nearest"] = min(sizes, key=lambda m: (m["off"], m["mismatches"] is None, m["mismatches"] or 0))
            elif misses:
                rec["nearest"] = min(misses, key=lambda m: m["mismatches"])
            if gone := not_saved(rules, i, order):
                rec["not_saved"] = gone
            continue
        top = [c for c in cands if c["rank"][:4] == cands[0]["rank"][:4]]
        # the same key in the issue's other scan (headed with the same title): one key, the main scan's copy
        main = {(c["issue"], _norm(c["title"])) for c in top if c["page"].startswith("s0-") and _norm(c["title"])}
        top = [c for c in top if c["page"].startswith("s0-") or (c["issue"], _norm(c["title"])) not in main]
        if len(top) == 1 or (top[0]["mismatches"] == 0 and all(c["mismatches"] > 0 for c in top[1:])):
            rec["decision"] = "paired"
            rec["paired"] = {**({"drawn": top[0]["drawn"]} if top[0].get("drawn") else {}),
                             **{k: top[0][k] for k in ("issue", "source", "scan", "leaf", "page", "box", "by", "key", "mismatches",
                                                    "relation", "pointer", "title_match")},
                             **({"grid_from": GRID_FROM_KEY, "key_size": top[0]["key_size"], "grid_size": z["size"]}
                                if w.get("diagramless") else {})}
            claims.setdefault(f"{top[0]['issue']}/{top[0]['key']}", []).append(rec)
        else:
            rec["decision"] = "choose"
            rec["level"] = len(top)
    # one key, two puzzles: the one with the issue's own pointer or title keeps it; otherwise both go to the readers
    for key, recs in claims.items():
        if len(recs) < 2:
            continue
        strong = [r for r in recs if r["paired"]["title_match"]] or             [r for r in recs if r["paired"]["pointer"]]  # a key headed with the puzzle's title outranks a page pointer
        for r in recs:
            if len(strong) == 1 and r is strong[0]:
                continue
            r["decision"] = "choose"
            r["level"] = len(recs)
            r["conflict"] = f"the key {key} fits {len(recs)} puzzles equally: " + ", ".join(x["pid"] for x in recs)
            r.pop("paired", None)
    for i in issues:
        carry(out[i], counts[i], olds[i])
        out[i]["counts"] = {d: sum(1 for r in out[i]["puzzles"] if r.get("decision") == d)
                            for d in ("paired", "pinned", "unsolved", "choose", "none")}
        out[i]["inputs"] = inputs[i]
        old = olds[i]
        if old is not None and old.get("version") == VERSION and old.get("inputs") == inputs[i]:
            out[i]["kept"] = "paired again beside a changed issue, from the same inputs: not written again"
            if not dry and i not in keep:
                apply(repo, old, cache)  # a folder count wrote again has lost its solution page; apply writes nothing otherwise
            continue
        if i in keep:
            out[i]["kept"] = "NOT written: the issue has shipped puzzles and was not named (--issues, or --force)"
            print(f"{i}: pairing would change but the issue has shipped puzzles: not written (name it with --issues, "
                  "or --force)", file=sys.stderr)
            continue
        if not dry:
            F.save(repo / "issues" / i, "pairing.json", out[i])
            apply(repo, out[i], cache)
    return {**kept, **out}



def pin_past_located(d: Path, p: dict, r: dict, issue: str, cache: Path | None = None) -> bool:
    """A pin for a folder already read, settled, waiting or shipped: its solution page becomes the pinned key. The
    pages are one of trace's inputs, so the folder's trace is stale until trace runs again; decide refuses until then.
    A folder not shipped whose voting readings were made on other pages than it has now (the wrong key, or a choice of
    keys) goes back to `located`, held (`read on another key`, in located_by.held, which decide reads) until it is
    read again (the drive reads each stale reading again, in its place: read.stale;
    two keys on leaf 0 of two scans share one name, s2-leaf0000, so their images are compared, from the page cache);
    the readings stay in readings/, their cost counted. The Herald Tribune's 1925-12-04, read on another day's key with
    its grid left empty, stood `waiting` unsolved on those readings. A shipped folder keeps its state, decision, xd and
    edition: ship ships again only if the decided transcription changed (ship's run once). A pairing that is not a pin
    never reaches such a folder. Returns whether it wrote."""
    s = r["paired"]
    page = {"source": f"{s.get('source', 'ia')}:{s['scan']}", "scan": s["scan"], "leaf": s["leaf"], "role": "solution",
            "area": s.get("box"), "area_from": "pinned in rules/pins.tsv", "how": s.get("how") or "pinned"}
    old = next((g for g in p["pages"] if g["role"] == "solution"), None)
    pages = [g for g in p["pages"] if g["role"] != "solution"] + [page]
    lb = p.setdefault("located_by", {})
    had = lb.pop("solution_candidates", None)
    lb["pairing"] = {"version": VERSION, "decision": "pinned", "pairing_json": f"issues/{issue}/pairing.json"}
    wrote = moved = False
    if not (old is not None and {k: old.get(k) for k in ("scan", "leaf", "area", "how")} == {k: page.get(k) for k in ("scan", "leaf", "area", "how")}
            and had is None):   # (the pin already the folder's solution page: no write, no log line)
        p["pages"] = pages
        was = (f"was {old['scan']} leaf {old['leaf']} {old.get('area')}" if old else
               f"was none: {len(had)} candidate(s) left for the readers to choose" if had else "was none")
        p.setdefault("log", []).append({"at": F.now(), "step": "pair", "tool": F.TOOL,
                                        "says": f"solution pinned after the {p.get('state')} step: {s['scan']} leaf {s['leaf']} "
                                                f"{s.get('box')} ({was}); " + ("the readings, decision and xd stand, and trace runs again"
                                                                              if p.get("state") == "shipped" else "trace runs again")})
        F.save(d, "puzzle.json", p)
        wrote = True
        moved = old is not None and (old.get("scan"), old.get("leaf")) != (page["scan"], page["leaf"])
    if p.get("state") in ("read", "settled", "waiting"):
        from ..run import read as RD
        # a key moved to another page: every voting reading had the other one; else the pages each had, image by image
        # (a choice of keys the readers had, the pinned one among them: their readings stand)
        redo = F.voting(d) if moved else RD.stale(d, Path(cache) if cache else None)
        if redo:
            # held until read again on the pinned key: decide reads located_by.held, so the readings made on the other
            # key can never settle it (by a settle run by hand, say); a re-read in their place lifts it (read.collect)
            q = F.load(d, "puzzle.json")
            qb = q.setdefault("located_by", {})
            qb["read_again"] = sorted(set(qb.get("read_again") or []) | set(redo))
            hold = RD.reread_hold(qb["read_again"], s)
            qb["held"] = [h for h in qb.get("held") or [] if not h.startswith(RD.REREAD)] + [hold]
            F.save(d, "puzzle.json", q)
            F.log(d, "pair", f"reading(s) {', '.join(map(str, redo))} made on other pages than the pinned key: held "
                             f"and read again (they stay in readings/): {hold}", state="located")
            wrote = True
    return wrote

DRAWN_KEY = "pages (solution): the key is a drawn grid ("   # a hold reason that quotes a drawn key's `from`
FINDER = "the grid finder ("                                   # a grid page's area_from, quoting its grid's `from`


def grid_froms(repo: Path, issue: str, cache: dict) -> dict[str, str]:
    """{grid id: its `from`} in an issue's pages.json as it stands."""
    if issue not in cache:
        pg = F.load(Path(repo) / "issues" / issue, "pages.json") or {}
        cache[issue] = {g["id"]: g.get("from", "") for p in pg.get("pages", []) for g in p.get("grids", [])}
    return cache[issue]


def relabel(repo: Path, issues: list[str], pinned: dict) -> list[str]:
    """Provenance labels in a folder brought to the records they quote, as those stand now. A change of wording only
    (who drew a grid, who said a pin) never runs a stage again (#183), so a folder keeps the label it was made with
    until this step refreshes it:
    - located_by.unsolved, from the unsolved pin (rules/pins.tsv) on the puzzle's grid page (the Afro-American's
      1925-03-21, 03-28: 'a person said ... (owner)');
    - a grid page's area_from, from its grid's `from` in the issue's pages.json (31 Richmond Planet folders: 'the grid
      finder (drawn by a person (rules/grids.tsv, ...) stage, ...)');
    - a hold reason that quotes a drawn key, from the key grid's `from` in its issue's pages.json (the Pittsburgh
      Courier's 1925-04-04).
    Only those fields, and a log line naming them: never a page's scan, leaf or area, the state, xd or edition.
    Returns the folders changed."""
    done, froms = [], {}
    for i in issues:
        for d in sorted((Path(repo) / "puzzles").glob(f"*{i}*")):
            p = F.load(d, "puzzle.json")
            if not p or p.get("issue") != i:
                continue
            lb = p.get("located_by") or {}
            changed = []
            full = F.pages_full_sha(p.get("pages"))
            leaf = next((g.get("leaf") for g in p.get("pages") or [] if g.get("role") == "grid"), None)
            pin = pinned.get((i, leaf)) if leaf is not None else None
            if "unsolved" in lb and pin and pin.get("key_issue") == "unsolved":
                now = pin_said("to read it unsolved", pin)
                if lb["unsolved"] != now:
                    changed.append(f"located_by.unsolved (was: {lb['unsolved']})")
                    lb["unsolved"] = now
            for g in p.get("pages") or []:
                af = g.get("area_from") or ""
                if g.get("role") != "grid" or not g.get("grid") or not af.startswith(FINDER) or " stage, record " not in af:
                    continue
                cur = grid_froms(repo, i, froms).get(g["grid"])
                if not cur:
                    continue
                now = FINDER + cur + " stage, record " + af.rsplit(" stage, record ", 1)[1]
                if af != now:
                    changed.append(f"area_from of {g['grid']} (was: {af})")
                    g["area_from"] = now
            held = lb.get("held") or []
            if any(h.startswith(DRAWN_KEY) for h in held):
                pj = lb.get("pairing", {}).get("pairing_json")
                rec = next((r for r in ((F.load(Path(repo) / Path(pj).parent, "pairing.json") or {}).get("puzzles", [])
                                        if pj else []) if r.get("pid") == p.get("id", d.name)), None) or {}
                s = rec.get("paired") or {}
                cur = grid_froms(repo, s["issue"], froms).get(s.get("key")) if s.get("issue") else None
                for n, h in enumerate(held):
                    if cur and h.startswith(DRAWN_KEY) and "); " in h:
                        now = DRAWN_KEY + cur + "); " + h.rsplit("); ", 1)[1]
                        if h != now:
                            changed.append(f"a hold reason (was: {h})")
                            held[n] = now
            if not changed:
                continue
            if F.pages_full_sha(p.get("pages")) != full:   # outputs that hashed the pages whole stay fresh (F.pages_fresh)
                p[F.PAGES_SINCE] = {**(p.get(F.PAGES_SINCE) or {}), full: F.pages_sha(p.get("pages"))}
            p.setdefault("log", []).append({"at": F.now(), "step": "pair", "tool": F.TOOL,
                                            "says": "labels brought to the records they quote, as they stand: " + "; ".join(changed)})
            F.save(d, "puzzle.json", p)
            done.append(d.name)
    return done


def carry(new: dict, count: dict, old: dict | None) -> None:
    """A folder already worked on (count's `kept`: read, settled, shipped) is not paired again, but its standing
    pairing record stays: carried forward from the old pairing.json, so a re-count can never empty the record of a
    shipped or waiting puzzle's key (Afro-American 1925-01-24 and 02-07, after a from-only change to pages.json).
    The puzzles keep count's order."""
    have = {r["pid"] for r in new["puzzles"]}
    was = {r["pid"]: r for r in (old or {}).get("puzzles", [])}
    for z in count["puzzles"]:
        if z["pid"] not in have and z.get("kept", "").startswith("a folder already") and z["pid"] in was:
            r = dict(was[z["pid"]])
            r.setdefault("carried", f"a folder already worked on: its pairing of {(old or {}).get('made', '?')} stands "
                                    "(not paired again)")
            new["puzzles"].append(r)
    order = {z["pid"]: n for n, z in enumerate(count["puzzles"])}
    new["puzzles"].sort(key=lambda r: order.get(r["pid"], len(order)))


def _src(pg: dict, p: dict) -> str:
    return next((s.get("source") or "ia" for s in pg["scans"] if s["n"] == p["s"]), "ia")


def _overlap(a, b) -> float:
    w = max(0, min(a[2], b[2]) - max(a[0], b[0]))
    h = max(0, min(a[3], b[3]) - max(a[1], b[1]))
    inter = w * h
    small = min((a[2] - a[0]) * (a[3] - a[1]), (b[2] - b[0]) * (b[3] - b[1])) or 1
    return inter / small


def _grid_from_key(pg: dict, s: dict | None) -> dict:
    """A diagramless's grid page, saying (s: the paired key) or no longer saying that its black squares are the key's."""
    if pg.get("role") != "grid":
        return pg
    how = (pg.get("how") or "").split(f"; {GRID_FROM_KEY}")[0]
    if s:
        how += f"; {GRID_FROM_KEY}: the printed grid is blank, its black squares are the key's ({s['scan']} leaf {s['leaf']})"
    return {**pg, "how": how}


def apply(repo: Path, pairing: dict, cache: Path | None = None) -> None:
    """The pairing into each puzzle's folder: its solution page, or `held: pages (solution)`, or the candidates
    for the readers. A folder past `located` is not touched, nor one whose record was carried forward (`carried`: a
    folder already worked on, its pairing standing as it was; a held one keeps its pages and its holds), except by a
    pin: a person's pin reaches a folder already read or shipped (pin_past_located)."""
    for r in pairing["puzzles"]:
        if r.get("carried"):
            continue
        d = Path(repo) / "puzzles" / r["pid"]
        p = F.load(d, "puzzle.json")
        if p is not None and p.get("state") not in ("located", "counted", "held") and r.get("decision") == "pinned":
            pin_past_located(d, p, r, pairing["issue"], cache)
            continue
        if p is None or p.get("state") not in ("located", "counted", "held"):
            continue
        pages = [_grid_from_key(pg, None) for pg in p["pages"] if pg["role"] != "solution"]
        lb = p.setdefault("located_by", {})
        lb.pop("solution_candidates", None)
        lb.pop("grid_from", None)
        held = [h for h in lb.get("held", []) if not h.startswith("pages (solution)")]
        # only a hold pairing set is pairing's to lift: a puzzle settle held (shape, ...) stays held
        mine = len(held) < len(lb.get("held", []))
        state = was = p["state"]
        dec = r.get("decision")
        if dec in ("paired", "pinned"):
            s = r["paired"]
            pages.append({"source": f"{s.get('source', 'ia')}:{s['scan']}",
                          "scan": s["scan"], "leaf": s["leaf"], "role": "solution", "area": s.get("box"),
                          **({"form": s["form"]} if s.get("form") else {}),
                          "area_from": ("pinned in rules/pins.tsv" if dec == "pinned" else
                                        "no area: a list of words, not a grid, named by the era rule" if s.get("form") else
                                        f"the answer grid {s['key']} ({s['key_size']}, for a {s['grid_size']} blank grid), found by "
                                        f"{s['by']}" if s.get("grid_from") else
                                        f"the {s['by']} ({s['key']}): {s['mismatches']} squares disagree with the puzzle's"),
                          "how": s.get("how") or (f"paired (pair/1): {s['relation']}"
                                                  + (", the page the issue points to" if s.get("pointer") else "")
                                                  + (", same printed title" if s.get("title_match") else "")
                                                  + f"; {len(r.get('candidates', []))} candidate(s) in the window"
                                                  + (f"; {GRID_FROM_KEY}: its black squares are the grid's" if s.get("grid_from") else ""))})
            says = f"solution paired: {s['scan']} leaf {s['leaf']}"
            if s.get("grid_from"):   # the blank printed grid's black squares are the key's
                lb["grid_from"] = {"from": GRID_FROM_KEY, "key": s["key"], "issue": s["issue"], "scan": s["scan"],
                                   "leaf": s["leaf"], "box": s["box"], "key_size": s["key_size"], "grid_size": s["grid_size"]}
                pages = [_grid_from_key(pg, s) for pg in pages]
                says += f"; {GRID_FROM_KEY}"
            if s.get("drawn") and s.get("mismatches"):
                # a key drawn by hand whose black squares, read from the pixels, disagree with the puzzle's: the
                # pairing may be right and the reading of the drawn grid wrong (the Courier's 1925-04-11 Village
                # Church key: 3 blacks read), or not; a person checks it before the puzzle can ship
                held.append(f"pages (solution): the key is a drawn grid ({s['drawn']}); {s['mismatches']} squares disagree"
                            " with the puzzle's: a person checks the pairing")
                state = "held" if state in ("located", "held") else state
            elif state == "held" and not held and mine:
                state = "located"
        elif dec == "unsolved":
            lb["unsolved"] = r["pinned_unsolved"]
            says = "solution: none; " + r["pinned_unsolved"]
            if state == "held" and not held and mine:
                state = "located"
        elif dec == "choose":
            lb["solution_candidates"] = [{k: c[k] for k in ("issue", "scan", "leaf", "box", "by", "mismatches", "relation",
                                                            "pointer", "title_match")} for c in r["candidates"][:r.get("level", 2)]]
            says = f"solution: {r.get('level')} level candidates; the readers choose (and record it)"
        else:
            # held again when pairing runs again: the reason is pairing's own, so it is written each time (it was
            # dropped above with the other "pages (solution)" holds, and a puzzle already held kept no reason:
            # the Journal and Guide's 1925-01-31, held with an empty reason on the results page)
            if state in ("located", "held"):
                state = "held"
                held.append("pages (solution): " + (r.get("pinned_none") or (
                    "no answer key headed with its title, at its size, in the window: a diagramless's "
                    "blank grid has no black squares to fit, so only its title and size say which key is its" if r.get("diagramless") else
                    f"the issue its key would print in ({', '.join(r['not_saved'])}) is not saved, and no key in the "
                    "issues searched fits" if r.get("not_saved") else "no printed key in the window fits the puzzle's black squares")
                    + nearest_says(r.get("nearest"))))
            says = "solution: none found in the window"
        lb["held"] = held
        if not held:
            lb.pop("held")
        p["pages"] = pages
        if dec != "unsolved":
            lb.pop("unsolved", None)
        lb["pairing"] = {"version": VERSION, "decision": dec, "pairing_json": "issues/" + pairing["issue"] + "/pairing.json"}
        if not held:
            lb.pop("held", None)
        before = F.load(d, "puzzle.json")
        if before is not None and before.get("pages") == pages and before.get("state") == state and before.get("located_by") == lb:
            continue  # the same pairing as before: no write, no log line
        p.setdefault("log", []).append({"at": F.now(), "step": "pair", "tool": F.TOOL, "says": says,
                                        **({"state": state} if state != was else {})})
        p["state"] = state
        F.save(d, "puzzle.json", p)
