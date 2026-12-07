"""Checks: the mechanical checks on the puzzle as the readings and calls make it. Writes checks.json.

The puzzle checked is the merge (merge()): the two readings' agreed values, each differing value as it was
settled, and reading 1's value where a difference still waits (marked unsettled). Each check is pass,
fail or skipped (with why); a fail sends the puzzle to a person at decide. The same checks are also run
on each reading on its own and reported, so a fault can be told from a difference.
"""
from __future__ import annotations

import re
from collections import Counter
from pathlib import Path

from . import folder as F
from ..check import slots

VERSION = "checks/2"
_NUM_IN = re.compile(r"(?<![\d,.$/:-])(\d{1,3})(?:\.|\s+)\s*[A-Z\"'][a-z]")


def merge(puzzle: Path) -> dict:
    """{headers, grid, clues, order, unsettled: [value ids], readings}: the puzzle as the readings and calls make it."""
    cmp_ = F.load(puzzle, "compare.json")
    a, b = cmp_["readings"]
    xa = F.parse_xd((puzzle / "readings" / f"{a}.xd").read_text(encoding="utf-8"))
    xb = F.parse_xd((puzzle / "readings" / f"{b}.xd").read_text(encoding="utf-8"))
    headers, grid = dict(xa["headers"]), [list(r) for r in xa["grid"]]
    clues, order = {k: dict(v) for k, v in xa["clues"].items()}, list(xa["order"])
    unsettled = []
    for d in cmp_["differ"]:
        s = d.get("settled") or {}
        if "value" not in s:
            unsettled.append(d["id"])
            continue
        v, (kind, _, where) = s["value"], d["id"].partition(":")
        if kind == "header":
            if v is None:
                headers.pop(where, None)
            else:
                headers[where] = v
        elif kind == "cell":
            r, c = map(int, re.match(r"r(\d+)c(\d+)", where).groups())
            grid[r - 1][c - 1] = v
        elif kind == "clue":
            if v is None:
                clues.pop(where, None)
                order.remove(where)
            elif where in clues:
                clues[where]["text"] = v
            else:
                clues[where] = dict(xb["clues"][where])
                at = xb["order"].index(where)
                prev = next((k for k in reversed(xb["order"][:at]) if k in clues and k != where), None)
                order.insert(order.index(prev) + 1 if prev in order else 0, where)
    rows = ["".join(r) for r in grid]
    sl = slots(rows) if rows and len({len(r) for r in rows}) == 1 else {}
    for k in order:
        c = clues[k]
        if not c["set"] and (c["dir"], c["num"]) in sl:
            c["answer"] = sl[(c["dir"], c["num"])][0]
    order.sort(key=lambda k: (clues[k]["dir"], clues[k]["num"], clues[k]["set"] != "", clues[k]["set"]))
    return {"headers": {h: headers[h] for h in list(F.HEADERS) + [h for h in headers if h not in F.HEADERS] if h in headers},
            "grid": rows, "clues": clues, "order": order, "unsettled": unsettled, "readings": [a, b]}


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
    odd = sorted({ch for ch in cells if not (ch.isalpha() and ch.isupper()) and ch not in "#_.?"})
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
               and c["answer"] != sl[(c["dir"], c["num"])][0]]
        missing = [k for k, c in clues.items() if not c["set"] and (c["dir"], c["num"]) in sl and not c.get("answer")]
        add("answers-fit", not bad and not missing, "every clue's answer is its slot's letters" if not bad and not missing
            else f"answer not the slot's: {', '.join(bad[:12])}" + (f"; no answer: {', '.join(missing[:12])}" if missing else ""))
    else:
        add("answers-fit", None, "skipped: no printed solution")
    texts = Counter((c["set"], c["text"].strip()) for c in clues.values() if len(c["text"].strip()) > 12 and "[unreadable]" not in c["text"])
    twice = [t for (s, t), n in texts.items() if n > 1]
    add("no-text-twice", not twice, "no clue text twice in a set" if not twice else f"text twice: “{twice[0][:60]}”")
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
    skipped = not any(ch.isalpha() for ch in "".join(m["grid"]))
    res.append({"code": "answers-fit", "ok": None if skipped else not fit,
                "says": "skipped: no printed solution" if skipped else
                "each reading's answers are its own grid's letters" if not fit else "; ".join(fit)})
    out = {"format": "checks/1", "tool": F.TOOL, "version": VERSION, "made": F.now(),
           "inputs": F.inputs(puzzle, [f"readings/{n}.xd" for n in m["readings"]] + ["compare.json"]),
           "of": f"the merge of readings {m['readings'][0]} and {m['readings'][1]} with the calls"
                 + (f" ({len(m['unsettled'])} differences unsettled: reading {m['readings'][0]}'s value stands in)" if m["unsettled"] else ""),
           "passed": sum(1 for c in res if c["ok"] is True), "failed": sum(1 for c in res if c["ok"] is False),
           "skipped": sum(1 for c in res if c["ok"] is None), "checks": res, "readings_fail": each}
    F.save(puzzle, "checks.json", out)
    F.log(puzzle, "checks", f"{out['passed']} passed, {out['failed']} failed, {out['skipped']} skipped")
    return out
