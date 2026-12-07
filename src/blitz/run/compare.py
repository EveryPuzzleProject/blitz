"""Compare: every value of the two readings, side by side. Only values both readers wrote identically are
accepted unseen; every other value is listed in compare.json for adjudication or a person.

A value is a header (header:Title), the grid's shape (grid), a square (cell:r3c4, only when both grids
have one shape) or a clue's text (clue:A12, clue:A12^Easier). Identical means the same characters after
runs of spaces are made one; quote style, blank length and the like are fixed by the reader rules, so they
are not normalised here. An extra reading (role `extra`, e.g. a cheaper model on trial) is compared too and
reported, but has no vote.
"""
from __future__ import annotations

import re
from pathlib import Path

from . import folder as F


def values(x: dict) -> dict[str, str | None]:
    """{value id: value} of a parsed reading. Headers are all five names (absent: None)."""
    out: dict[str, str | None] = {f"header:{h}": x["headers"].get(h) for h in F.HEADERS}
    for h, v in x["headers"].items():
        out.setdefault(f"header:{h}", v)
    g = x["grid"]
    out["grid"] = f"{len(g[0]) if g else 0}x{len(g)}"
    for r, row in enumerate(g):
        for c, ch in enumerate(row):
            out[f"cell:r{r + 1}c{c + 1}"] = ch
    for k, c in x["clues"].items():
        out[f"clue:{k}"] = c["text"]
    return out


def same(a: str | None, b: str | None) -> bool:
    if a is None or b is None:
        return a is b
    return re.sub(r"\s+", " ", a).strip() == re.sub(r"\s+", " ", b).strip()


def kind(vid: str) -> str:
    return vid.split(":")[0]


def pair(va: dict, vb: dict) -> tuple[list[str], list[str]]:
    """(agreed ids, differing ids) of two readings' values. Squares count only when the shapes agree;
    when they do not, the grid value differs and stands for all of them."""
    ids = list(dict.fromkeys(list(va) + list(vb)))
    shapes = va.get("grid") == vb.get("grid")
    agreed, differ = [], []
    for i in ids:
        if kind(i) == "cell" and not shapes:
            continue
        if va.get(i) is None and vb.get(i) is None:
            continue  # a header neither reader wrote is not a value
        (agreed if same(va.get(i), vb.get(i)) else differ).append(i)
    return agreed, differ


def run(puzzle: Path) -> dict:
    ns = F.readings(puzzle)
    meta = {n: F.load(puzzle, f"readings/{n}.json") or {} for n in ns}
    voting = F.voting(puzzle)
    if len(voting) < 2 or any(n not in ns for n in voting):
        raise ValueError(f"{puzzle}: two readings by readers are needed, found {voting}")
    vals = {n: values(F.parse_xd((puzzle / "readings" / f"{n}.xd").read_text(encoding="utf-8"))) for n in ns}
    a, b = voting
    agreed, differ = pair(vals[a], vals[b])
    by_kind = {}
    for i in agreed + differ:
        k = by_kind.setdefault(kind(i), {"values": 0, "agreed": 0})
        k["values"] += 1
        k["agreed"] += i in agreed
    prev = F.load(puzzle, "compare.json") or {}
    old = {d["id"]: d for d in prev.get("differ", [])} if prev.get("readings") == [a, b] else {}
    rows = []
    for i in differ:
        v = {str(a): vals[a].get(i), str(b): vals[b].get(i)}
        o = old.get(i) if (old.get(i) or {}).get("values") == v else {}
        # a value that was routed or settled keeps that, so long as both readings still say the same
        rows.append({"id": i, "kind": kind(i), "values": v, **({"route": o["route"]} if o.get("route") else {}),
                     "settled": o.get("settled")})
    extra = {}
    for n in ns:
        if n in voting:
            continue
        ag_a, df_a = pair(vals[n], vals[a])
        ag_b, df_b = pair(vals[n], vals[b])
        on_agreed = [i for i in agreed if i in vals[n] or kind(i) == "header"]
        missed = [i for i in on_agreed if not same(vals[n].get(i), vals[a].get(i))]
        sides = {"took 1": 0, "took 2": 0, "neither": 0}
        for i in differ:
            v = vals[n].get(i)
            sides["took 1" if same(v, vals[a].get(i)) else "took 2" if same(v, vals[b].get(i)) else "neither"] += 1
        extra[str(n)] = {"model": meta[n].get("model"),
                         f"agrees with {a}": round(len(ag_a) / max(1, len(ag_a) + len(df_a)), 4),
                         f"agrees with {b}": round(len(ag_b) / max(1, len(ag_b) + len(df_b)), 4),
                         "on the pair's agreed values": {"values": len(on_agreed), "differs": len(missed),
                                                         "differs_by_kind": _count(missed), "first": [
                                                             {"id": i, "extra": vals[n].get(i), "pair": vals[a].get(i)} for i in missed[:40]]},
                         "on the pair's differences": sides}
    out = {"format": "compare/1", "tool": F.TOOL, "made": F.now(), "readings": [a, b],
           "inputs": F.inputs(puzzle, [f"readings/{n}.xd" for n in ns]),
           **({"adjudication": prev["adjudication"]} if old and prev.get("adjudication") else {}),
           "counts": {"values": len(agreed) + len(differ), "agreed": len(agreed), "differ": len(differ),
                      "agreement": round(len(agreed) / max(1, len(agreed) + len(differ)), 4), "by_kind": by_kind},
           "differ": rows, **({"extra": extra} if extra else {})}
    F.save(puzzle, "compare.json", out)
    F.log(puzzle, "compare", f"{len(agreed)} values agreed, {len(differ)} differ (readings {a} and {b})")
    return out


def _count(ids: list[str]) -> dict:
    out: dict[str, int] = {}
    for i in ids:
        out[kind(i)] = out.get(kind(i), 0) + 1
    return out
