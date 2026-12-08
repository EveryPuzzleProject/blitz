"""The audit of a batch (design/rethink.md section 7, "The audit"; decision 7): random clue lines and grids drawn
from the batch's shipped puzzles with a fixed, recorded seed, checked by a person against the page in the puzzle
page's check mode, and scored as the baseline scored (B section 2: wrong words, punctuation, missing, headers) with
a confidence bound. Values a model adjudicator settled are reported apart (decision 3).

- `draw`: `batches/<batch>.audit.json` (audit-sample/1): the seed, the population it was drawn from (each shipped
  puzzle's transcription and its clue lines, in the transcription's order), the lines and grids drawn; and in each
  drawn puzzle's folder `audit.json`: the values of that puzzle the sample holds (what check mode shows). Drawn once:
  a second draw over the same population and seed writes nothing; another seed or population is refused unless
  `again`, since a sample redrawn after marks are in is no longer random.
- `score`: the marks people made in check mode on the drawn values (calls.jsonl, `via: check`, the latest mark a
  person made on each value), as the results page draws them. A `wrong` mark's fault is the bracketed word its note
  starts with (`[words]`, `[punctuation]`, `[missing]`, `[header]`, `[grid]`, `[other]`), which the page's Wrong box
  writes; a mark with none counts as `unstated`.
"""
from __future__ import annotations

import hashlib
import json
import math
import random
import re
from pathlib import Path

from . import calls as C
from . import folder as F

FORMAT = "audit-sample/1"
FAULTS = ("words", "punctuation", "missing", "header", "grid", "other")
FAULT = re.compile(r"^\s*\[(" + "|".join(FAULTS) + r")\]", re.I)
OLD_RATE = 1 / 70   # the old pipeline's clue error rate, about one in 70 lines (B section 2): the stop rule's line


def population(repo: Path, pids: list[str]) -> list[dict]:
    """Every shipped puzzle of the batch with its transcription's sha256 and clue lines, as recorded."""
    out = []
    for pid in sorted(pids):
        d = Path(repo) / "puzzles" / pid
        p = F.load(d, "puzzle.json") or {}
        t = d / "transcription.xd"
        if p.get("state") != "shipped" or not t.exists():
            continue
        x = F.parse_xd(t.read_text(encoding="utf-8"))
        dec = p.get("decision") or {}
        out.append({"pid": pid, "transcription": F.text_sha(t), "lines": [f"clue:{k}" for k in x["order"]],
                    "adjudicated": sorted(v for v in dec.get("settled_by_model") or [] if v.startswith("clue:")),
                    "grid": bool(x["grid"])})
    return out


def _sha(obj) -> str:
    return "sha256:" + hashlib.sha256(json.dumps(obj, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()


def draw(repo: Path, batch: str, pids: list[str], seed: int, lines: int = 600, grids: int = 10, again: bool = False) -> dict:
    repo = Path(repo)
    pop = population(repo, pids)
    key = _sha([{k: p[k] for k in ("pid", "transcription", "lines")} for p in pop])
    f = repo / "batches" / f"{batch}.audit.json"
    was = F.load(f.parent, f.name) if f.exists() else None
    if was and was.get("seed") == seed and was.get("population", {}).get("sha") == key and \
            (was["asked"]["lines"], was["asked"]["grids"]) == (lines, grids):
        return {"path": f.relative_to(repo).as_posix(), "changed": False, **{k: was[k] for k in ("seed", "drawn")}}
    if was and not again:
        raise SystemExit(f"{f.name} was drawn with seed {was.get('seed')} over another population or size: a redraw "
                         "after marks may be in is not random (pass --again to draw anew, and say why in the batch's notes)")
    rng = random.Random(seed)
    every = [(p["pid"], v) for p in pop for v in p["lines"]]
    picked = sorted(rng.sample(range(len(every)), min(lines, len(every))))
    gpicked = sorted(rng.sample([p["pid"] for p in pop if p["grid"]], min(grids, sum(p["grid"] for p in pop))))
    adj = {(p["pid"], v) for p in pop for v in p["adjudicated"]}
    drawn = [{"pid": every[i][0], "value": every[i][1], "adjudicated": every[i] in adj} for i in picked]
    rec = {"format": FORMAT, "batch": batch, "made": F.now(), "tool": F.TOOL, "seed": seed,
           "how": "random.Random(seed): first sample() of the clue-line indexes (puzzles in pid order, each "
                  "transcription's lines in its order), then sample() of the shipped pids with a grid",
           "asked": {"lines": lines, "grids": grids},
           "population": {"sha": key, "puzzles": len(pop), "lines": len(every),
                          "puzzles_with_grid": sum(p["grid"] for p in pop),
                          "transcriptions": {p["pid"]: p["transcription"] for p in pop}},
           "drawn": {"lines": len(drawn), "grids": len(gpicked), "adjudicated_lines": sum(x["adjudicated"] for x in drawn)},
           "lines": drawn, "grids": gpicked}
    F.save(f.parent, f.name, rec)
    sample = F.text_sha(f)
    touched = sorted({x["pid"] for x in drawn} | set(gpicked))
    for p in pop:
        d = repo / "puzzles" / p["pid"]
        mine = [x["value"] for x in drawn if x["pid"] == p["pid"]]
        if p["pid"] not in touched:
            if (d / "audit.json").exists() and (F.load(d, "audit.json") or {}).get("batch") == batch:
                (d / "audit.json").unlink()
            continue
        F.save(d, "audit.json", {"format": FORMAT, "batch": batch, "seed": seed, "sample": f"batches/{batch}.audit.json",
                                 "sample_sha256": sample, "transcription": p["transcription"], "values": mine,
                                 "grid": p["pid"] in gpicked})
        F.log(d, "audit", f"drawn for the audit of {batch} (seed {seed}): {len(mine)} clue line(s)"
              + (" and the grid" if p["pid"] in gpicked else ""))
    return {"path": f.relative_to(repo).as_posix(), "changed": True, "seed": seed, "drawn": rec["drawn"], "puzzles": len(touched)}


def _binom_cdf(k: int, n: int, p: float) -> float:
    if p <= 0:
        return 1.0
    if p >= 1:
        return 0.0 if k < n else 1.0
    lp, lq = math.log(p), math.log1p(-p)
    return min(1.0, sum(math.exp(math.lgamma(n + 1) - math.lgamma(i + 1) - math.lgamma(n - i + 1) + i * lp + (n - i) * lq)
                        for i in range(k + 1)))


def bound(k: int, n: int, conf: float = 0.95) -> tuple[float, float]:
    """The exact (Clopper-Pearson) two-sided interval for k wrong in n, at `conf`."""
    if not n:
        return 0.0, 1.0
    a = (1 - conf) / 2

    def solve(f):
        lo, hi = 0.0, 1.0
        for _ in range(80):
            mid = (lo + hi) / 2
            lo, hi = (mid, hi) if f(mid) else (lo, mid)
        return (lo + hi) / 2
    upper = 1.0 if k >= n else solve(lambda p: _binom_cdf(k, n, p) > a)
    lower = 0.0 if k == 0 else solve(lambda p: 1 - _binom_cdf(k - 1, n, p) < a)
    return lower, upper


def _one_in(p: float) -> str:
    return "none" if p <= 0 else f"1 in {1 / p:,.0f}"


def _rate(k: int, n: int) -> dict:
    lo, hi = bound(k, n)
    return {"marked": n, "wrong": k, "rate": round(k / n, 5) if n else None, "bound95": [round(lo, 5), round(hi, 5)],
            "says": (f"{k} wrong of {n} marked: {_one_in(k / n)}; 95% bound {_one_in(hi)} to {_one_in(lo)}" if n else "none marked yet")}


def fault_of(c: dict) -> str:
    m = FAULT.match(str(c.get("why") or ""))
    return m.group(1).lower() if m else "unstated"


def marks(d: Path) -> dict[str, dict]:
    """{value: the latest audit mark a person made on it in check mode}."""
    last = {}
    for c in C.read(d):
        if (c.get("who") or {}).get("kind") == "person" and c.get("via") == "check" and c.get("choice") in ("right", "wrong"):
            last[c["value"]] = c
    return last


def score(repo: Path, batch: str) -> dict | None:
    """The batch's audit as the results page draws it; None when no sample is drawn."""
    repo = Path(repo)
    s = F.load(repo / "batches", f"{batch}.audit.json")
    if not s:
        return None
    by_pid: dict[str, dict] = {}
    for pid in sorted({x["pid"] for x in s["lines"]} | set(s["grids"])):
        by_pid[pid] = marks(repo / "puzzles" / pid)
    rows = []
    for x in s["lines"]:
        m = by_pid[x["pid"]].get(x["value"])
        rows.append({**x, "mark": m.get("choice") if m else None, "fault": fault_of(m) if m and m.get("choice") == "wrong" else None,
                     "who": (m.get("who") or {}).get("name") if m else None, "note": m.get("why") if m else None})
    grid_rows = []
    for pid in s["grids"]:
        ms = by_pid[pid]
        cells = [v for v, m in ms.items() if v.startswith("cell:") and m.get("choice") == "wrong"]
        g = ms.get("grid")
        mark = "wrong" if cells or (g and g.get("choice") == "wrong") else (g.get("choice") if g else None)
        grid_rows.append({"pid": pid, "mark": mark, "cells_wrong": sorted(cells), "note": (g or {}).get("why")})
    marked = [r for r in rows if r["mark"]]
    plain = [r for r in marked if not r["adjudicated"]]
    adj = [r for r in marked if r["adjudicated"]]
    wrong = lambda rs: sum(r["mark"] == "wrong" for r in rs)
    faults = {f: sum(r["fault"] == f for r in marked) for f in FAULTS + ("unstated",)}
    lines = _rate(wrong(marked), len(marked))
    lo = lines["bound95"][0]
    verdict = ("not marked yet" if not marked else
               "clearly worse than the old pipeline's 1 in 70 (the bound's low end is above it): the stop rule is met"
               if lo > OLD_RATE else "not clearly worse than 1 in 70: the stop rule is not met"
               + ("" if len(marked) == len(rows) else f" so far ({len(marked)} of {len(rows)} marked)"))
    gmarked = [g for g in grid_rows if g["mark"]]
    per_puzzle = {}
    for r in rows:
        q = per_puzzle.setdefault(r["pid"], {"pid": r["pid"], "lines": 0, "marked": 0, "wrong": 0, "grid": r["pid"] in s["grids"]})
        q["lines"] += 1
        q["marked"] += bool(r["mark"])
        q["wrong"] += r["mark"] == "wrong"
    for g in grid_rows:
        per_puzzle.setdefault(g["pid"], {"pid": g["pid"], "lines": 0, "marked": 0, "wrong": 0, "grid": True})
        per_puzzle[g["pid"]]["grid_mark"] = g["mark"]
    return {"sample": f"batches/{batch}.audit.json", "seed": s["seed"], "made": s["made"], "how": s["how"],
            "population": {k: s["population"][k] for k in ("puzzles", "lines", "puzzles_with_grid")}, "drawn": s["drawn"],
            "lines": lines | {"by_fault": faults, "verdict": verdict, "against": "the old pipeline: about 1 in 70 lines (B section 2)"},
            "not_adjudicated": _rate(wrong(plain), len(plain)),
            "adjudicated": _rate(wrong(adj), len(adj)) | {"drawn": sum(r["adjudicated"] for r in rows)},
            "grids": {"drawn": len(grid_rows), "marked": len(gmarked), "wrong": sum(g["mark"] == "wrong" for g in gmarked),
                      "says": (f"{sum(g['mark'] == 'wrong' for g in gmarked)} wrong of {len(gmarked)} grids marked"
                               + (": the stop rule (any grid error) is met" if any(g["mark"] == "wrong" for g in gmarked) else "")
                               if gmarked else "none marked yet"), "rows": grid_rows},
            "wrong_lines": [r for r in rows if r["mark"] == "wrong"],
            "puzzles": [per_puzzle[k] | {"link": f"/review/puzzle/?p={k}&check=1"} for k in sorted(per_puzzle)]}
