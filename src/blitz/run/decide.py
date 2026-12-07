"""Decide: transcription.xd and the puzzle's state, by rule (design/rethink.md section 2).

- held: a reader marked the puzzle's form as one the file cannot hold (a `shape` doubt), or the grid page
  was never located.
- waiting: any difference not settled from sight on a tight box, a `guess` doubt from either reader, a
  failed check, or a clue with no box (page only). Each reason is listed.
- otherwise the puzzle passes: state `settled`, decision `ship` (the ship step is slice 5). Its grade is
  `incomplete` when a clue is `[unreadable]`, `unsolved` with no printed solution, else `clean`.

transcription.xd is written in every case (a waiting puzzle's has reading 1's value where a difference
waits), with the values decided by context (a `likely` doubt with `how` = `context`) listed under
`Solved, not read:` and the values a model adjudicator settled under `Settled by a model, from sight:`.
"""
from __future__ import annotations

from pathlib import Path

from . import folder as F
from .checks import merge

VERSION = "decide/1"


def run(puzzle: Path) -> dict:
    p = F.load(puzzle, "puzzle.json")
    cmp_, chk, tr = F.load(puzzle, "compare.json"), F.load(puzzle, "checks.json"), F.load(puzzle, "trace.json") or {}
    if cmp_ is None or chk is None:
        raise FileNotFoundError("compare.json and checks.json are needed: run compare, trace, adjudicate and checks first")
    m = merge(puzzle)
    a, b = m["readings"]
    doubts = {n: F.read_doubts(puzzle / "readings" / f"{n}.doubts.tsv") for n in (a, b)}
    held, waits = [], []
    shape = [f"reading {n}: {d.get('why', '')}" for n in (a, b) for d in doubts[n] if F.doubt_where(d.get("where", "")) == "shape"]
    if shape:
        held.append("shape: " + "; ".join(shape))
    if not any(pg["role"] == "grid" for pg in p["pages"]):
        held.append("pages: no grid page located")
    for d in cmp_["differ"]:
        s = d.get("settled") or {}
        if "value" not in s:
            waits.append(f"{d['id']}: the readings differ ({s.get('waits') or (d.get('route') or {}).get('why') or 'not adjudicated'})")
    for n in (a, b):
        for d in doubts[n]:
            if d.get("confidence", "").strip().lower() == "guess":
                waits.append(f"{F.doubt_where(d.get('where', ''))}: reading {n} guessed “{d.get('wrote', '')}” ({d.get('why', '')})")
    for c in chk["checks"]:
        if c["ok"] is False:
            waits.append(f"check {c['code']}: {c['says']}")
    no_box = [i.split(":", 1)[1] for i, v in (tr.get("values") or {}).items() if i.startswith("clue:") and v.get("tightness") == "page"]
    if no_box:
        waits.append(f"no box on the page for {len(no_box)} clue(s): {', '.join(no_box[:12])}")
    final = {**{f"header:{h}": v for h, v in m["headers"].items()},
             **{f"clue:{k}": c["text"] for k, c in m["clues"].items()},
             **{f"cell:r{r + 1}c{c + 1}": ch for r, row in enumerate(m["grid"]) for c, ch in enumerate(row)}}
    solved = sorted({F.doubt_where(d["where"]) for n in (a, b) for d in doubts[n]
                     if d.get("how", "").strip().lower() == "context" and d.get("confidence", "").strip().lower() == "likely"
                     and final.get(F.doubt_where(d["where"])) is not None})
    by_model = [d["id"] for d in cmp_["differ"] if (d.get("settled") or {}).get("by") == "adjudicator"]
    notes = []
    if solved:
        notes.append("Solved, not read: " + ", ".join(x.split(":", 1)[-1] for x in solved))
    if by_model:
        notes.append("Settled by a model, from sight: " + ", ".join(x.split(":", 1)[-1] for x in by_model))
    text = F.write_xd(m["headers"], m["grid"], m["clues"], m["order"], notes)
    (puzzle / "transcription.xd").write_text(text, encoding="utf-8", newline="\n")
    cells = "".join(m["grid"])
    grade = ("unsolved" if cells and not any(ch.isalpha() for ch in cells) else
             "incomplete" if any("[unreadable]" in c["text"] for c in m["clues"].values()) else "clean")
    state, decision = ("held", "hold") if held else ("waiting", "wait") if waits else ("settled", "ship")
    out = {"version": VERSION, "decision": decision, "grade": grade if decision == "ship" else None,
           "held": held, "waits": waits, "solved_not_read": solved, "settled_by_model": by_model,
           "transcription": F.text_sha(puzzle / "transcription.xd")}
    p = F.load(puzzle, "puzzle.json")
    p["decision"] = out
    F.save(puzzle, "puzzle.json", p)
    F.log(puzzle, "decide", {"ship": f"passes: ships as {grade}", "wait": f"waits for a person on {len(waits)} value(s)",
                             "hold": f"held: {'; '.join(held)}"}[decision], state=state)
    return out
