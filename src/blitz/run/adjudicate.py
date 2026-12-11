"""Adjudicate (untested before slice 1): a third model settles values the two readers wrote differently,
from sight, on a crop of the traced box. The guards (design/rethink.md section 2):

- Only a value with a tight box goes to the adjudicator; a loose or page-only value, a differing grid
  shape and a differing Difficulty (no box: marks are not text the OCR reads) wait for a person.
- The adjudicator sees only the crops and both readings, never the page: it may pick reading 1 or 2, or
  answer `cannot tell` or `neither` (with what it sees).
- A pick by context, `cannot tell` and `neither` wait for a person. A pick from sight on a tight crop settles
  the value; it is recorded in calls.jsonl (who: the model) and reported apart in the audit.

`prepare` writes the adjudicator's task folder (crops, task.tsv, ADJUDICATE.md) and marks in compare.json
where each value goes; `collect` reads its answers.tsv into calls.jsonl and compare.json.
"""
from __future__ import annotations

import json
import shutil
from pathlib import Path

from PIL import Image, ImageDraw

from . import folder as F

NONE = "(not written)"


def _crop(cache: Path, scan: str, leaf: int, boxes: list[list[int]], pad_line: bool = True) -> Image.Image:
    im = Image.open(cache / scan / f"leaf{leaf:04d}.jpg").convert("RGB")
    pieces = []
    for x0, y0, x1, y1 in boxes:
        h = max(12, y1 - y0)
        px, py = (h * 1.2, h * 0.7) if pad_line else ((x1 - x0) * 0.6, (y1 - y0) * 0.6)
        c = im.crop((max(0, x0 - px), max(0, y0 - py), min(im.width, x1 + px), min(im.height, y1 + py)))
        if not pad_line:  # a square: mark it
            d = ImageDraw.Draw(c)
            d.rectangle([x0 - max(0, x0 - px), y0 - max(0, y0 - py), x1 - max(0, x0 - px), y1 - max(0, y0 - py)],
                        outline=(255, 0, 0), width=max(2, int((x1 - x0) / 25)))
        pieces.append(c)
    w, h = max(p.width for p in pieces), sum(p.height for p in pieces) + 8 * (len(pieces) - 1)
    out = Image.new("RGB", (w, h), (255, 255, 255))
    y = 0
    for p in pieces:
        out.paste(p, (0, y))
        y += p.height + 8
    if out.width < 900 and pad_line:
        k = 900 / out.width
        out = out.resize((900, round(out.height * k)), Image.LANCZOS)
    return out


def route(d: dict, tr: dict) -> tuple[str, str]:
    """('adjudicate', tightness) or ('person', why) for a differing value."""
    i, k = d["id"], d["kind"]
    if k == "grid":
        return "person", "the readings' grids differ in shape"
    if i == "header:Difficulty":
        return "person", "difficulty marks are not text: their box is the title line's"
    if i == f"header:{F.SPECIAL}":
        return "person", "whether the squares are circled or shaded is the grid's form: a person looks at the puzzle grid"
    if k == "cell" and None not in d["values"].values() and len({v.upper() for v in d["values"].values()}) == 1:
        return "person", "one reader marked the square circled or shaded and the other did not: a person looks at the puzzle grid"
    if k == "cell":
        sq = (tr.get("squares") or {}).get("solution") or {}
        return ("adjudicate", "cell") if sq.get("tightness") == "tight" else ("person", f"the solution square's box is {sq.get('tightness', 'none')}")
    if k == "header" and None in d["values"].values():
        return "person", "a header one reader did not write: which line is which header is a person's call"
    t = ((tr.get("values") or {}).get(i) or {}).get("tightness", "page")
    return ("adjudicate", "tight") if t == "tight" else ("person", f"the text's box is {t}")


def prepare(puzzle: Path, task: Path, cache: Path) -> dict:
    cmp_, tr = F.load(puzzle, "compare.json"), F.load(puzzle, "trace.json") or {}
    if cmp_ is None:
        raise FileNotFoundError("compare.json: run compare first")
    a, b = (str(n) for n in cmp_["readings"])
    rows, sent, person = [], 0, 0
    # a task folder prepared again (the puzzle adjudicated again) never inherits the last adjudicator's answers or its
    # listing: they go to previous/<when>/, so the old answers.tsv is not collected for the new task.tsv, nor the old
    # subagent's transcript counted again (as harvest map.task does)
    old = [n for n in ("answers.tsv", ".drive-task.json", "task.tsv", ".task.json") if (task / n).exists()]
    if old:
        prev = task / "previous" / F.now().replace(":", "")
        prev.mkdir(parents=True, exist_ok=True)
        for n in old:
            (task / n).replace(prev / n)
    task.mkdir(parents=True, exist_ok=True)
    (task / "crops").mkdir(exist_ok=True)
    (task / "work").mkdir(exist_ok=True)
    for k, d in enumerate(cmp_["differ"]):
        if d.get("settled"):
            continue
        where, why = route(d, tr)
        d["route"] = {"to": where, "why": why}
        if where == "person":
            person += 1
            continue
        vid = f"v{k + 1:03d}"
        if d["kind"] == "cell":
            sq = tr["squares"]["solution"]
            cell = d["id"].split(":")[1]
            img = _crop(cache, sq["page"]["scan"], sq["page"]["leaf"], [sq["cells"][cell]], pad_line=False)
            tight = "cell"
        else:
            v = tr["values"][d["id"]]
            pg = v["boxes"][0]
            img = _crop(cache, pg["scan"], pg["leaf"], [x["box"] for x in v["boxes"]])
            tight = "tight"
        name = f"crops/{vid}.png"
        img.save(task / name)
        d["route"]["id"], d["route"]["crop"] = vid, F.sha((task / name))
        rows.append([vid, d["id"], tight, name, d["values"][a] if d["values"][a] is not None else NONE,
                     d["values"][b] if d["values"][b] is not None else NONE])
        sent += 1
    lines = ["id\tvalue\ttightness\tcrop\treading 1\treading 2"] + ["\t".join(map(str, r)) for r in rows]
    (task / "task.tsv").write_text("\n".join(lines) + "\n", encoding="utf-8")
    shutil.copyfile(F.ADJUDICATOR_RULES, task / "ADJUDICATE.md")
    (task / ".task.json").write_text(json.dumps({"rules": F.rules_version(F.ADJUDICATOR_RULES), "readings": [a, b]}), encoding="utf-8")
    F.save(puzzle, "compare.json", cmp_)
    F.log(puzzle, "adjudicate", f"{sent} values to the adjudicator, {person} wait for a person")
    return {"sent": sent, "person": person}


def collect(puzzle: Path, task: Path, model: str, tokens: int | None, seconds: float | None, cost: dict | None = None) -> dict:
    cmp_ = F.load(puzzle, "compare.json")
    info = json.loads((task / ".task.json").read_text(encoding="utf-8"))
    a, b = info["readings"]
    answers = {r["id"]: r for r in F.read_doubts(task / "answers.tsv")}
    calls, counts = [], {"settled": 0, "waits": 0, "unanswered": 0}
    for d in cmp_["differ"]:
        r = d.get("route") or {}
        if r.get("to") != "adjudicate" or d.get("settled"):
            continue
        ans = answers.get(r["id"])
        if not ans:
            counts["unanswered"] += 1
            d["settled"] = {"waits": "the adjudicator gave no answer"}
            continue
        choice, how = ans.get("choice", "").strip().lower(), ans.get("how", "").strip().lower()
        pick = {"1": a, "2": b}.get(choice)
        ok = pick is not None and how == "sight"
        why_wait = ("" if ok else "a pick by context" if pick else "the adjudicator could not tell" if choice == "cannot tell"
                    else "the adjudicator saw neither reading" if choice == "neither" else f"an answer the rules do not have ({choice})")
        call = {"at": F.now(), "value": d["id"], "readings": d["values"], "choice": choice, "picked_reading": pick,
                "chosen": d["values"][pick] if pick else None, "seen": ans.get("seen") or None,
                "who": {"kind": "model", "model": model, "rules": info["rules"]}, "how": how,
                "crop": {"tightness": "cell" if d["kind"] == "cell" else "tight", "sha256": r.get("crop")},
                "why": ans.get("why", ""), "settles": ok, **({"waits": why_wait} if not ok else {})}
        calls.append(call)
        d["settled"] = {"by": "adjudicator", "value": call["chosen"], "reading": pick} if ok else {"waits": why_wait}
        counts["settled" if ok else "waits"] += 1
    with (puzzle / "calls.jsonl").open("a", encoding="utf-8", newline="\n") as f:
        for c in calls:
            f.write(json.dumps(c, ensure_ascii=False) + "\n")
    cmp_["adjudication"] = {"model": model, "tokens": tokens, "seconds": seconds, "rules": info["rules"], **counts, **(cost or {})}
    F.save(puzzle, "compare.json", cmp_)
    F.log(puzzle, "adjudicate", f"{counts['settled']} settled from sight, {counts['waits']} wait for a person"
          + (f", {counts['unanswered']} unanswered" if counts["unanswered"] else ""))
    return counts
