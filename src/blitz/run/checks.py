"""Checks: the mechanical checks on the puzzle as the readings and calls make it. Writes checks.json.

The puzzle checked is the merge (merge()): the two readings' agreed values, each differing value as it was
settled, every person's standing call (calls.jsonl), and reading 1's value where a difference still waits
(marked unsettled). Each check is pass,
fail or skipped (with why); a fail sends the puzzle to a person at decide. The same checks are also run
on each reading on its own and reported, so a fault can be told from a difference.
"""
from __future__ import annotations

import re
from collections import Counter
from pathlib import Path

from . import folder as F
from ..check import slots

VERSION = "checks/5"  # 5: special (xd v3 circled or shaded squares, lower case, with their Special header); 4: sets-named
_NUM_IN = re.compile(r"(?<![\d,.$/:-])(\d{1,3})(?:\.|\s+)\s*[A-Z\"'][a-z]")


def _set(headers: dict, grid: list[list[str]], clues: dict, order: list[str], vid: str, v, xs: dict) -> None:
    """Make value vid v in the merge (None: the value is not there). xs: the voting readings, parsed, for a clue
    one reading lacks and for a grid taken whole."""
    kind, _, where = vid.partition(":")
    if kind == "header":
        if v is None:
            headers.pop(where, None)
        else:
            headers[where] = v
    elif kind == "cell":
        r, c = map(int, re.match(r"r(\d+)c(\d+)", where).groups())
        if r - 1 < len(grid) and c - 1 < len(grid[r - 1]):
            grid[r - 1][c - 1] = v if v is not None else "?"
    elif kind == "grid":
        grid[:] = [list(row) for row in v]
    elif kind == "clue":
        if v is None:
            if where in clues:
                clues.pop(where)
                order.remove(where)
        elif where in clues:
            clues[where]["text"] = v
        else:
            src = next((x["clues"][where] for x in xs.values() if where in x["clues"]), None)
            m = re.fullmatch(r"([AD])(\d+)(?:\^(.+))?", where)
            clues[where] = dict(src) if src else {"dir": m.group(1), "num": int(m.group(2)), "set": m.group(3) or "", "answer": ""}
            clues[where]["text"] = v
            order.append(where)


def merge(puzzle: Path) -> dict:
    """{headers, grid, clues, order, unsettled, why, called, wrong, readings}: the puzzle as the readings and calls
    make it. A model's settle counts only with its line in calls.jsonl; a person's standing call (calls.standing)
    sets its value over both readings and any model's settle; a `wrong` mark sets nothing and is listed."""
    from . import calls as C
    cmp_ = F.load(puzzle, "compare.json")
    a, b = cmp_["readings"]
    xs = {n: F.parse_xd((puzzle / "readings" / f"{n}.xd").read_text(encoding="utf-8")) for n in (a, b)}
    xa = xs[a]
    headers, grid = dict(xa["headers"]), [list(r) for r in xa["grid"]]
    clues, order = {k: dict(v) for k, v in xa["clues"].items()}, list(xa["order"])
    unsettled, why = [], {}
    for d in cmp_["differ"]:
        s = d.get("settled") or {}
        if "value" not in s:
            unsettled.append(d["id"])
            why[d["id"]] = s.get("waits") or (d.get("route") or {}).get("why") or "not adjudicated"
            continue
        if s.get("by") == "adjudicator" and not C.model_settle_has_call(puzzle, d["id"], s):
            unsettled.append(d["id"])
            why[d["id"]] = "compare.json says a model settled it, but calls.jsonl has no such call"
            continue
        _set(headers, grid, clues, order, d["id"], s["value"], xs)
    called, wrong = {}, {}
    for vid, c in C.standing(puzzle).items():
        sets, v = C.value_of(c)
        if not sets:
            wrong[vid] = c
            continue
        if vid == "grid":
            n = c.get("picked_reading")
            v = xs[n]["grid"] if n in xs else None
            if v is None:
                continue
        _set(headers, grid, clues, order, vid, v, xs)
        called[vid] = c
        if vid in unsettled:
            unsettled.remove(vid)
            why.pop(vid, None)
    rows = ["".join(r) for r in grid]
    sl = slots(rows) if rows and len({len(r) for r in rows}) == 1 else {}
    for k in order:
        c = clues[k]
        if not c["set"] and (c["dir"], c["num"]) in sl:
            c["answer"] = sl[(c["dir"], c["num"])][0].upper()
    order.sort(key=lambda k: (clues[k]["dir"], clues[k]["num"], clues[k]["set"] != "", clues[k]["set"]))
    return {"headers": {h: headers[h] for h in list(F.HEADERS) + [h for h in headers if h not in F.HEADERS] if h in headers},
            "grid": rows, "clues": clues, "order": order, "unsettled": unsettled, "why": why,
            "called": called, "wrong": wrong, "readings": [a, b]}


def run_checks(x: dict) -> list[dict]:
    """[{code, ok (True/False/None for skipped), says}] for a puzzle {headers, grid, clues}."""
    out = []
    add = lambda code, ok, says: out.append({"code": code, "ok": ok, "says": says})
    grid, clues = x["grid"], x["clues"]
    if not grid or len({len(r) for r in grid}) != 1:
        add("grid-rectangular", False, "the grid's rows are not one length" if grid else "no grid")
        return out
    add("grid-rectangular", True, f"{len(grid[0])}x{len(grid)}")
    cells = "".join(grid)
    solved = any(ch.isalpha() for ch in cells)
    special = x["headers"].get(F.SPECIAL)
    lower = sum(1 for ch in cells if ch.isalpha() and ch.islower())
    if special or lower:
        ok = special in F.SPECIAL_KINDS and lower > 0
        add("special", ok, f"{lower} {special} square(s), lower case" if ok else
            f"Special: {special} is not one of {', '.join(F.SPECIAL_KINDS)}" if special and special not in F.SPECIAL_KINDS else
            f"Special: {special}, but no square is lower case" if special else
            f"{lower} lower-case square(s) and no Special header to say what they are")
    odd = sorted({ch for ch in cells if not (ch.isalpha() and (ch.isupper() or special)) and ch not in "#_.?"})
    add("squares-letters", not odd, "every square a letter, black or outside" if not odd else f"squares that are not one letter: {' '.join(odd)}")
    unknown = cells.count("?") + (cells.count(".") if solved else 0)
    add("squares-known", None if not solved else unknown == 0,
        "skipped: no printed solution (every letter square is '.')" if not solved
        else "every letter square read" if not unknown else f"{unknown} square(s) not read ('?')")
    sl = slots(grid)
    sets = list(dict.fromkeys(c["set"] for c in clues.values()))
    for s in sets or [""]:
        have = Counter((c["dir"], c["num"]) for c in clues.values() if c["set"] == s)
        no_clue = sorted(set(sl) - set(have))
        no_slot = sorted(set(have) - set(sl))
        tag = f"^{s} " if s else ""
        add(f"labels-match{'^' + s if s else ''}", not no_clue and not no_slot,
            f"{tag}{len(have)} clues for {len(sl)} slots"
            + (f"; no {tag}clue for {', '.join(f'{d}{n}' for d, n in no_clue[:12])}" if no_clue else "")
            + (f"; no slot for {', '.join(f'{d}{n}' for d, n in no_slot[:12])}" if no_slot else ""))
    if solved:
        bad = [k for k, c in clues.items() if not c["set"] and (c["dir"], c["num"]) in sl and c.get("answer")
               and c["answer"] != sl[(c["dir"], c["num"])][0].upper()]   # answers are upper case; a special square is not
        missing = [k for k, c in clues.items() if not c["set"] and (c["dir"], c["num"]) in sl and not c.get("answer")]
        add("answers-fit", not bad and not missing, "every clue's answer is its slot's letters" if not bad and not missing
            else f"answer not the slot's: {', '.join(bad[:12])}" + (f"; no answer: {', '.join(missing[:12])}" if missing else ""))
    else:
        add("answers-fit", None, "skipped: no printed solution")
    twice = list(_twice(clues))
    add("no-text-twice", not twice, "no clue text twice in a set" if not twice else f"text twice: “{twice[0][1][:60]}”")
    labels = {(c["dir"], c["set"]): set() for c in clues.values()}
    for c in clues.values():
        labels[(c["dir"], c["set"])].add(c["num"])
    run_on = [k for k, c in clues.items()
              if any(int(m.group(1)) in labels[(c["dir"], c["set"])] and int(m.group(1)) > c["num"] and m.start() >= 6
                     for m in _NUM_IN.finditer(c["text"]))]
    add("no-clue-inside-clue", not run_on, "no clue runs into the next one" if not run_on
        else f"a later clue's number inside: {', '.join(run_on[:8])}")
    hd = x["headers"]
    need = [h for h in ("Title", "Author") if not hd.get(h)]
    add("headers-present", not need, "Title and Author present" if not need else f"no {' and no '.join(need)}")
    return out


def _twice(clues: dict) -> dict:
    """Each clue text (over 12 characters, readable) that stands in more than one slot of a set:
    {(set, text): the slots holding it, as sorted (dir, num)}."""
    at: dict = {}
    for c in clues.values():
        t = c["text"].strip()
        if len(t) > 12 and "[unreadable]" not in t:
            at.setdefault((c["set"], t), []).append((c["dir"], c["num"]))
    return {k: sorted(v) for k, v in at.items() if len(v) > 1}


def _set_key(name: str) -> str:
    """A set's name for matching: letters only, lower case, without a trailing "clues" ("Easier Clues" → easier)."""
    k = re.sub(r"[^a-z]", "", name.lower())
    return k[:-5] if k.endswith("clues") and len(k) > 5 else k


def sets_named(pages: list[dict], sets: list[str]) -> dict:
    """Each clue set the located pages name (puzzle.json pages' `set`) is in the transcription. One named set is
    the main one, written as plain clue lines; every other must be an alternate set (^<name>) whose name
    matches it ("Easier Clues" and ^Easier; "Puns and Anagrams" and ^Puns). Which set is main is not guessed
    from its name ("Hard", "Regular"): any one named set may go unmatched, two may not."""
    named = list(dict.fromkeys(p["set"] for p in pages if p.get("role") in ("clues", "continuation") and p.get("set")))
    if len(named) < 2:
        return {"code": "sets-named", "ok": None, "says": "skipped: the located pages name fewer than two clue sets"}
    alts = [k for k in (_set_key(a) for a in sets if a) if k]
    hit = lambda n: any(_set_key(n).startswith(a) or a.startswith(_set_key(n)) for a in alts) if _set_key(n) else False
    unmatched = [n for n in named if not hit(n)]
    ok = len(unmatched) <= 1
    return {"code": "sets-named", "ok": ok,
            "says": f"the pages name {', '.join(named)}; the transcription has "
                    + (", ".join("^" + a for a in sets if a) or "no alternate set")
                    + ("" if ok else f": no clues of {', '.join(unmatched)} beyond the main set")}


def run(puzzle: Path) -> dict:
    m = merge(puzzle)
    each, fit = {}, []
    for n in m["readings"]:
        x = F.parse_xd((puzzle / "readings" / f"{n}.xd").read_text(encoding="utf-8"))
        each[str(n)] = [c for c in run_checks(x) if c["ok"] is False]
        fit += [f"reading {n}: {c['says']}" for c in each[str(n)] if c["code"] == "answers-fit"]
    # merge() gives every answer its slot's letters, so answers-fit on the merge cannot fail: it is taken on
    # each reading instead, where a reader's answers that are not its own grid's letters show a slip
    res = [c for c in run_checks(m) if c["code"] != "answers-fit"]
    # A text twice is a slip to catch (a line read into two slots), but early puzzles print the same definition
    # for two answers ("A preposition." for IN and AT). The merge's repeat passes only when the page shows it twice:
    # every reading repeats it in the same slots (two readers on one model can make the same slip, so that alone is
    # weak), and trace found each of those slots on a line of its own: a box for each (tight or loose, not page
    # only) and no box shared by two of them. A copy trace matched loosely to the real line's box still waits.
    rep = _twice(m["clues"])
    if rep:
        per = [_twice(F.parse_xd((puzzle / "readings" / f"{n}.xd").read_text(encoding="utf-8"))["clues"]) for n in m["readings"]]
        tr = (F.load(puzzle, "trace.json") or {}).get("values") or {}
        def own_lines(s: str, slots: list) -> str | None:
            """None when each slot has a box of its own on the page, else why not."""
            seen = {}
            for d, n in slots:
                v = tr.get(f"clue:{d}{n}" + (f"^{s}" if s else "")) or {}
                if v.get("tightness") not in ("tight", "loose") or not v.get("boxes"):
                    return f"{d}{n} has no box on the page"
                b = v["boxes"][0]
                key = (b.get("scan"), b.get("leaf"), tuple(b.get("box") or ()))
                if key in seen:
                    return f"{seen[key]} and {d}{n} share one box"
                seen[key] = f"{d}{n}"
            return None
        why = {}
        for k, slots in rep.items():
            if any(r.get(k) != slots for r in per):
                why[k] = "not every reading has it in the same slots"
            elif (w := own_lines(k[0], slots)):
                why[k] = w
        for c in res:
            if c["code"] == "no-text-twice":
                c["ok"] = not why
                if why:
                    (s, t), w = next(iter(why.items()))
                    c["says"] = f"text twice: “{t[:60]}” ({w})"
                else:
                    c["says"] = ("text twice in every reading, in the same slots, each on its own line of the page "
                                 "(printed so): " + "; ".join(f"“{t[:40]}” at {', '.join(d + str(n) for d, n in sl)}"
                                                             for (s, t), sl in list(rep.items())[:4]))
    skipped = not any(ch.isalpha() for ch in "".join(m["grid"]))
    res.append({"code": "answers-fit", "ok": None if skipped else not fit,
                "says": "skipped: no printed solution" if skipped else
                "each reading's answers are its own grid's letters" if not fit else "; ".join(fit)})
    pages = (F.load(puzzle, "puzzle.json") or {}).get("pages") or []
    res.append(sets_named(pages, list(dict.fromkeys(c["set"] for c in m["clues"].values()))))
    out = {"format": "checks/1", "tool": F.TOOL, "version": VERSION, "made": F.now(),
           "inputs": F.inputs(puzzle, [f"readings/{n}.xd" for n in m["readings"]] + ["compare.json", "calls.jsonl", F.PAGES]
                               + (["trace.json"] if (puzzle / "trace.json").exists() else [])),
           "of": f"the merge of readings {m['readings'][0]} and {m['readings'][1]} with the calls"
                 + (f" ({len(m['unsettled'])} differences unsettled: reading {m['readings'][0]}'s value stands in)" if m["unsettled"] else ""),
           "passed": sum(1 for c in res if c["ok"] is True), "failed": sum(1 for c in res if c["ok"] is False),
           "skipped": sum(1 for c in res if c["ok"] is None), "checks": res, "readings_fail": each}
    F.save(puzzle, "checks.json", out)
    F.log(puzzle, "checks", f"{out['passed']} passed, {out['failed']} failed, {out['skipped']} skipped")
    return out
