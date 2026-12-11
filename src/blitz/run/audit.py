"""The audit of a batch (design/rethink.md section 7, "The audit"; decision 7): random clue lines and grids drawn
from the batch's shipped puzzles with a fixed, recorded seed, and every header of each puzzle drawn, checked by the
named auditor against the page in the puzzle page's check mode, and scored as the baseline scored (B section 2: wrong
words, punctuation, missing, headers; its "about 1 in 70" counts header errors among its lines) with a confidence
bound. Values a model adjudicator settled are reported apart (decision 3).

- `draw`: `batches/<batch>.audit.json` (audit-sample/2): the seed and where it came from, the auditor, the population
  it was drawn from (each shipped puzzle's transcription, its clue lines in the transcription's order and its
  headers), the clue lines and grids drawn, and the header items (every header of each puzzle with a line or its
  grid drawn); and in each drawn puzzle's folder `audit.json`: the values of that puzzle the sample holds (what check
  mode shows). Drawn once: a second draw over the same population and seed writes nothing; another seed or population
  is refused unless `again`, since a sample redrawn after marks are in is no longer random. A redraw records the
  sample it replaces and why.
- The seed: derived when none is given, from the batch id and the population's sha (`derived_seed`), so no one
  chooses it; a seed given by hand is recorded as chosen.
- `score`: the auditor's marks in check mode on the drawn values (calls.jsonl, `via: check`, the latest mark the
  auditor made on each; matched by the person's name or account). Other people's marks are counted apart and never
  replace the auditor's. A `wrong` mark's fault is the bracketed word its note starts with (`[words]`,
  `[punctuation]`, `[missing]`, `[header]`, `[grid]`, `[other]`), which the page's Wrong box writes; a mark with none
  counts as `unstated`.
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

FORMAT = "audit-sample/2"
FAULTS = ("words", "punctuation", "missing", "header", "grid", "other")
FAULT = re.compile(r"^\s*\[(" + "|".join(FAULTS) + r")\]", re.I)
OLD_RATE = 1 / 70   # the old pipeline's rate, about one in 70 lines with header errors among them (B section 2): the stop rule's line


def population(repo: Path, pids: list[str]) -> list[dict]:
    """Every shipped puzzle of the batch with its transcription's sha256, clue lines and headers, as recorded."""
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
                    "headers": [f"header:{h}" for h in x["headers"] if h != F.SPECIAL],   # Special is the grid's form
                    "adjudicated": sorted(v for v in dec.get("settled_by_model") or [] if v.startswith(("clue:", "header:"))),
                    "grid": bool(x["grid"])})
    return out


def _sha(obj) -> str:
    return "sha256:" + hashlib.sha256(json.dumps(obj, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()


def derived_seed(batch: str, population_sha: str) -> int:
    """The seed no one chooses: the first 8 hex digits of sha256("<batch> <population sha>")."""
    return int(hashlib.sha256(f"{batch} {population_sha}".encode("utf-8")).hexdigest()[:8], 16)


def draw(repo: Path, batch: str, pids: list[str], seed: int | None = None, lines: int = 600, grids: int = 10,
         again: bool = False, auditor: str = "", why: str = "") -> dict:
    repo = Path(repo)
    pop = population(repo, pids)
    key = _sha([{k: p[k] for k in ("pid", "transcription", "lines")} for p in pop])
    seed_from = ("chosen: given with --seed" if seed is not None else
                 'derived: the first 8 hex digits of sha256("<batch> <population sha>"), so no one chose it')
    if seed is None:
        seed = derived_seed(batch, key)
    f = repo / "batches" / f"{batch}.audit.json"
    was = F.load(f.parent, f.name) if f.exists() else None
    if was and was.get("format") == FORMAT and was.get("seed") == seed and was.get("population", {}).get("sha") == key and \
            (was["asked"]["lines"], was["asked"]["grids"]) == (lines, grids) and was.get("auditor", "") == auditor:
        return {"path": f.relative_to(repo).as_posix(), "changed": False, **{k: was[k] for k in ("seed", "drawn")}}
    if was and not again:
        raise SystemExit(f"{f.name} was drawn with seed {was.get('seed')} over another population, size, auditor or format: a "
                         "redraw after marks may be in is not random (pass --again and --why to draw anew)")
    if was and not why.strip():
        raise SystemExit("a redraw needs --why: it is recorded with the sample it replaces")
    rng = random.Random(seed)
    every = [(p["pid"], v) for p in pop for v in p["lines"]]
    picked = sorted(rng.sample(range(len(every)), min(lines, len(every))))
    gpicked = sorted(rng.sample([p["pid"] for p in pop if p["grid"]], min(grids, sum(p["grid"] for p in pop))))
    adj = {(p["pid"], v) for p in pop for v in p["adjudicated"]}
    drawn = [{"pid": every[i][0], "value": every[i][1], "adjudicated": every[i] in adj} for i in picked]
    touched = sorted({x["pid"] for x in drawn} | set(gpicked))
    heads = [{"pid": p["pid"], "value": h, "adjudicated": (p["pid"], h) in adj}
             for p in pop if p["pid"] in touched for h in p["headers"]]
    rec = {"format": FORMAT, "batch": batch, "made": F.now(), "tool": F.TOOL, "seed": seed, "seed_from": seed_from,
           "auditor": auditor,
           "how": "random.Random(seed): first sample() of the clue-line indexes (puzzles in pid order, each "
                  "transcription's lines in its order), then sample() of the shipped pids with a grid; then every "
                  "header of each puzzle with a line or its grid drawn (B section 2's 1 in 70 counts header errors)",
           "asked": {"lines": lines, "grids": grids},
           "population": {"sha": key, "puzzles": len(pop), "lines": len(every), "headers": sum(len(p["headers"]) for p in pop),
                          "puzzles_with_grid": sum(p["grid"] for p in pop),
                          "transcriptions": {p["pid"]: p["transcription"] for p in pop}},
           "drawn": {"lines": len(drawn), "headers": len(heads), "items": len(drawn) + len(heads), "grids": len(gpicked),
                     "adjudicated_lines": sum(x["adjudicated"] for x in drawn + heads)},
           **({"replaces": {"seed": was.get("seed"), "made": was.get("made"), "format": was.get("format"),
                            "sha256": F.text_sha(f), "why": why.strip()}} if was else {}),
           "lines": drawn, "headers": heads, "grids": gpicked}
    F.save(f.parent, f.name, rec)
    sample = F.text_sha(f)
    for p in pop:
        d = repo / "puzzles" / p["pid"]
        mine = [x["value"] for x in drawn if x["pid"] == p["pid"]]
        mh = [x["value"] for x in heads if x["pid"] == p["pid"]]
        if p["pid"] not in touched:
            if (d / "audit.json").exists() and (F.load(d, "audit.json") or {}).get("batch") == batch:
                (d / "audit.json").unlink()
            continue
        F.save(d, "audit.json", {"format": FORMAT, "batch": batch, "seed": seed, "auditor": auditor,
                                 "sample": f"batches/{batch}.audit.json", "sample_sha256": sample,
                                 "transcription": p["transcription"], "values": mh + mine, "headers": mh,
                                 "grid": p["pid"] in gpicked})
        F.log(d, "audit", f"drawn for the audit of {batch} (seed {seed}{', redrawn' if was else ''}): {len(mine)} clue "
              f"line(s), {len(mh)} header(s)" + (" and the grid" if p["pid"] in gpicked else ""))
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


def is_auditor(who: dict | None, auditor: str | dict, source: str = "") -> bool:
    """A mark is the auditor's (no auditor named: any person's). `auditor` is the name, or the sample's record
    {auditor, names, accounts}.
    - A mark from the site (source supabase:…) counts by its signed-in account only: the auditor or one of the
      sample's `accounts`. Anyone can type a name there.
    - Any other mark (a local server's, taken in on the maintainer's word; a relayed call) counts by name: the
      auditor, or one of the sample's `names`, each recorded with its source (blitz puzzle audit-name)."""
    rec = auditor if isinstance(auditor, dict) else {"auditor": auditor or ""}
    who, a = who or {}, rec.get("auditor") or ""
    if who.get("kind") != "person":
        return False
    if not a:
        return True
    if str(source or "").startswith("supabase:"):
        return who.get("account") in {a} | set(rec.get("accounts") or [])
    return who.get("name") in {a} | {n["name"] for n in rec.get("names") or []}


def marks(d: Path, auditor: str | dict = "", others: bool = False) -> dict[str, dict]:
    """{value: the latest audit mark the auditor made on it in check mode}; with others, the latest by any other person."""
    last = {}
    for c in C.read(d):
        who = c.get("who") or {}
        if who.get("kind") == "person" and c.get("via") == "check" and c.get("choice") in ("right", "wrong") \
                and is_auditor(who, auditor, (c.get("site") or {}).get("source", "")) != others:
            last[c["value"]] = c
    return last


def auditor_of(d: Path) -> dict:
    """Whose marks the sample this puzzle was drawn in scores: {auditor, names, accounts} (auditor "" when none)."""
    a = F.load(d, "audit.json") or {}
    return {"auditor": a.get("auditor", ""), "names": a.get("names") or [], "accounts": a.get("accounts") or []}


def add_name(repo: Path, batch: str, name: str, source: str, account: bool = False) -> dict:
    """Record another name (or, with account, a site account) as the auditor's, with its source, in the sample and in
    each drawn puzzle's audit.json. The draw is unchanged: who marks is not what was drawn."""
    if not (name.strip() and source.strip()):
        raise SystemExit("audit-name needs --name and --source (whose word it is)")
    repo = Path(repo)
    s = F.load(repo / "batches", f"{batch}.audit.json")
    if not s:
        raise SystemExit(f"no batches/{batch}.audit.json")
    key = "accounts" if account else "names"
    have = s.get(key) or []
    if any((x if account else x["name"]) == name.strip() for x in have):
        return {"changed": False, key: have}
    if account:
        s[key] = have + [name.strip()]
        s.setdefault("accounts_from", []).append({"account": name.strip(), "source": source.strip(), "at": F.now()})
    else:
        s[key] = have + [{"name": name.strip(), "source": source.strip(), "at": F.now()}]
    F.save(repo / "batches", f"{batch}.audit.json", s)
    sha = F.text_sha(repo / "batches" / f"{batch}.audit.json")
    pids = sorted({x["pid"] for x in s["lines"] + (s.get("headers") or [])} | set(s["grids"]))
    for pid in pids:
        d = repo / "puzzles" / pid
        a = F.load(d, "audit.json")
        if not a or a.get("batch") != batch:
            continue
        F.save(d, "audit.json", {**a, "names": s.get("names") or [], "accounts": s.get("accounts") or [], "sample_sha256": sha})
        F.log(d, "audit", f"{'account' if account else 'name'} {name.strip()} recorded as the auditor's ({source.strip()})")
    return {"changed": True, key: s[key], "puzzles": len(pids)}


HOW_PARTS = ("grids", "lines", "headers")


def add_how(repo: Path, batch: str, part: str, method: str, said: str, source: str) -> dict:
    """Record how the auditor checked a part of the sample (e.g. grids: "spot check"), in the auditor's words with their
    source: batches/<batch>.audit-how.jsonl, appended to; the latest line per part stands. The score shows it beside
    that part's result, and a part not checked in full is never reported as fully measured."""
    if part not in HOW_PARTS or not (method.strip() and said.strip() and source.strip()):
        raise SystemExit(f"audit-how needs --value ({', '.join(HOW_PARTS)}), --choice (the method), --said and --source")
    repo = Path(repo)
    if not (repo / "batches" / f"{batch}.audit.json").exists():
        raise SystemExit(f"no batches/{batch}.audit.json")
    row = {"part": part, "method": method.strip(), "said": said.strip(), "source": source.strip(), "at": F.now()}
    with open(repo / "batches" / f"{batch}.audit-how.jsonl", "a", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(row, ensure_ascii=False) + "\n")
    return row


def how_of(repo: Path, batch: str) -> dict:
    """How each part was checked, as recorded (add_how): {part: row}; a part with no line was checked in full."""
    f = Path(repo) / "batches" / f"{batch}.audit-how.jsonl"
    out = {}
    if f.exists():
        for line in f.read_text(encoding="utf-8").splitlines():
            if line.strip():
                r = json.loads(line)
                out[r["part"]] = r
    return out


def score(repo: Path, batch: str) -> dict | None:
    """The batch's audit as the results page draws it; None when no sample is drawn."""
    repo = Path(repo)
    s = F.load(repo / "batches", f"{batch}.audit.json")
    if not s:
        return None
    auditor = s.get("auditor", "")
    how = how_of(repo, batch)
    who = {"auditor": auditor, "names": s.get("names") or [], "accounts": s.get("accounts") or []}
    heads = s.get("headers") or []
    pids = sorted({x["pid"] for x in s["lines"] + heads} | set(s["grids"]))
    by_pid = {pid: marks(repo / "puzzles" / pid, who) for pid in pids}
    other = {pid: marks(repo / "puzzles" / pid, who, others=True) for pid in pids} if auditor else {}
    # the database rows already taken in, by source: the results page counts the check marks recorded and not yet taken
    taken_in = {}
    for pid in pids:
        for c in C.read(repo / "puzzles" / pid):
            site = c.get("site") or {}
            if c.get("via") == "check" and site.get("source") and site.get("id") is not None:
                taken_in.setdefault(site["source"], []).append(site["id"])
    rows = []
    for x in s["lines"] + heads:
        m = by_pid[x["pid"]].get(x["value"])
        rows.append({**x, "kind": "header" if x["value"].startswith("header:") else "line",
                     "mark": m.get("choice") if m else None, "fault": fault_of(m) if m and m.get("choice") == "wrong" else None,
                     "who": (m.get("who") or {}).get("name") if m else None, "note": m.get("why") if m else None})
    grid_rows = []
    for pid in s["grids"]:
        ms = by_pid[pid]
        cells = [v for v, m in ms.items() if v.startswith("cell:") and m.get("choice") == "wrong"]
        g = ms.get("grid")
        mark = "wrong" if cells or (g and g.get("choice") == "wrong") else (g.get("choice") if g else None)
        # what else backs the grid, as its milestones recorded: the two readings' agreement on every square
        # (compare.json differ: no grid or cell value) and the checks (checks.json failed)
        cmp, chk = F.load(repo / "puzzles" / pid, "compare.json") or {}, F.load(repo / "puzzles" / pid, "checks.json") or {}
        differ = [x["id"] for x in cmp.get("differ") or [] if x.get("id") == "grid" or str(x.get("id", "")).startswith("cell:")]
        grid_rows.append({"pid": pid, "mark": mark, "cells_wrong": sorted(cells), "note": (g or {}).get("why"),
                          "readings_agree": bool(cmp) and not differ, "checks_failed": chk.get("failed")})
    marked = [r for r in rows if r["mark"]]
    plain = [r for r in marked if not r["adjudicated"]]
    adj = [r for r in marked if r["adjudicated"]]
    wrong = lambda rs: sum(r["mark"] == "wrong" for r in rs)
    faults = {f: sum(r["fault"] == f for r in marked) for f in FAULTS + ("unstated",)}
    items = _rate(wrong(marked), len(marked))
    lo = items["bound95"][0]
    verdict = ("not marked yet" if not marked else
               "clearly worse than the old pipeline's 1 in 70 (the bound's low end is above it): the stop rule is met"
               if lo > OLD_RATE else "not clearly worse than 1 in 70: the stop rule is not met"
               + ("" if len(marked) == len(rows) else f" so far ({len(marked)} of {len(rows)} marked)"))
    gmarked = [g for g in grid_rows if g["mark"]]
    per_puzzle = {}
    for r in rows:
        q = per_puzzle.setdefault(r["pid"], {"pid": r["pid"], "lines": 0, "headers": 0, "marked": 0, "wrong": 0, "grid": r["pid"] in s["grids"]})
        q["lines" if r["kind"] == "line" else "headers"] += 1
        q["marked"] += bool(r["mark"])
        q["wrong"] += r["mark"] == "wrong"
    for g in grid_rows:
        per_puzzle.setdefault(g["pid"], {"pid": g["pid"], "lines": 0, "headers": 0, "marked": 0, "wrong": 0, "grid": True})
        per_puzzle[g["pid"]]["grid_mark"] = g["mark"]
    # the drawn values each puzzle has an auditor's mark on, taken in ("grid" for its grid, a wrong cell included): the
    # results page adds the marks recorded and not yet taken in to these, so a puzzle's progress shows as it is marked
    for q in per_puzzle.values():
        taken = {r["value"]: r["mark"] for r in rows if r["pid"] == q["pid"] and r["mark"]}
        taken |= {"grid": g["mark"] for g in grid_rows if g["pid"] == q["pid"] and g["mark"]}
        q["taken"] = dict(sorted(taken.items()))
    om = [m for ms in other.values() for m in ms.values()]
    total = len(rows) + len(grid_rows)
    task = {"auditor": auditor or "any person", "puzzles": len(per_puzzle), "marks": total,
            "marked": len(marked) + len(gmarked), "left": total - len(marked) - len(gmarked),
            "names": [n["name"] for n in who["names"]],
            "says": (f"The audit is {auditor or 'a person'}'s{' (also marking as ' + ', '.join(n['name'] for n in who['names']) + ')' if who['names'] else ''}: open each of the {len(per_puzzle)} puzzles below; each opens in "
                     f"check mode; mark every drawn value Right or Wrong (on Wrong, say what kind of error). "
                     f"{total - len(marked) - len(gmarked)} of {total} marks left, as of the marks taken into the puzzles (each puzzle's "
                     f"page counts the marks made since, recorded and not yet taken in).")}
    kind = lambda k: [r for r in marked if r["kind"] == k]
    drawn_values = {}
    for x in s["lines"] + heads:
        drawn_values.setdefault(x["pid"], []).append(x["value"])
    for pid in s["grids"]:
        drawn_values.setdefault(pid, []).append("grid")
    return {"task": task, "taken_in": {k: sorted(set(v)) for k, v in taken_in.items()}, "drawn_values": drawn_values,
            "whose": {"auditor": auditor, "names": [n["name"] for n in who["names"]], "accounts": list(who["accounts"])},
            "sample": f"batches/{batch}.audit.json", "seed": s["seed"], "seed_from": s.get("seed_from", ""), "made": s["made"],
            "how": s["how"], "auditor": auditor or "any person (no auditor named)", "replaces": s.get("replaces"),
            "population": {k: s["population"].get(k) for k in ("puzzles", "lines", "headers", "puzzles_with_grid")},
            "drawn": {"headers": 0, "items": s["drawn"]["lines"], **s["drawn"]},
            "lines": items | {"by_fault": faults, "verdict": verdict, "met": (lo > OLD_RATE) if marked else None,
                              "against": "the old pipeline: about 1 in 70 lines, header errors among them (B section 2)"},
            "clue_lines": _rate(wrong(kind("line")), len(kind("line"))),
            "headers": _rate(wrong(kind("header")), len(kind("header"))),
            "not_adjudicated": _rate(wrong(plain), len(plain)),
            "adjudicated": _rate(wrong(adj), len(adj)) | {"drawn": sum(r["adjudicated"] for r in rows)},
            "grids": {"drawn": len(grid_rows), "marked": len(gmarked), "wrong": sum(g["mark"] == "wrong" for g in gmarked),
                      "says": (f"{sum(g['mark'] == 'wrong' for g in gmarked)} wrong of {len(gmarked)} grids marked"
                               + (f" on a {how['grids']['method']}; not a letter-by-letter audit, so the stop rule (any grid "
                                  "error) is not fully measured" if "grids" in how else "")
                               + (": the stop rule (any grid error) is met" if any(g["mark"] == "wrong" for g in gmarked) else "")
                               if gmarked else "none marked yet"),
                      "how": how.get("grids"),
                      "backed": (f"the two readings agreed on every square in {sum(g['readings_agree'] for g in grid_rows)} of "
                                 f"{len(grid_rows)}, and every check passed in {sum(g['checks_failed'] == 0 for g in grid_rows)} "
                                 f"of {len(grid_rows)} (compare.json, checks.json)"),
                      "rows": grid_rows},
            "methods": how,   # how each part was checked (audit-how.jsonl); "how" above is how the sample was drawn
            "others": {"marks": len(om), "wrong": sum(m.get("choice") == "wrong" for m in om),
                       "people": sorted({(m.get("who") or {}).get("name") or "?" for m in om}),
                       "says": "marks by people other than the auditor: shown here, never scored"},
            "wrong_lines": [r for r in rows if r["mark"] == "wrong"],
            "puzzles": [per_puzzle[k] | {"link": f"/review/puzzle/?p={k}&check=1"} for k in sorted(per_puzzle)]}
