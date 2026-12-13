"""The results page's record: `results/<pub>.json` in the publication repo (run-results/1; design/rethink.md section 4,
formats/batch.md). The results page (src/blitz/results.html) draws it as recorded and computes nothing.

Per batch (`batches/<name>.tsv`, the puzzles in it) and over time (each batch in the order it began, and the whole
publication):

- **the count**: what the batches' issues printed (issues/<issue>/count.json: in scope, out), and the batch's puzzles
  by state: counted, located, read, settled, shipped by grade, waiting (and which of those shipped before a call sent
  them back), held by reason, out;
- **accuracy** from the audited sample: people's audit marks in calls.jsonl (`via: check`, a `right` or `wrong` mark on
  a value shown in check mode), with the sample's size; none yet says "no audit yet";
- **the cost line**, from what the steps recorded, never estimated by the page: the readers' tokens and seconds
  (readings/<n>.json), the adjudicator's (compare.json `adjudication`), the harvest map's for the batch's issues
  (issues/<issue>/map.json, shared evenly among the issue's puzzles in scope), and the operating sessions' tokens,
  hours and owner messages kept as the work goes (`batches/<name>.cost.tsv`); dollars at the stated blended rate; and
  each per shipped puzzle;
- **what waits for a person**: each value a puzzle waits on, opening its call (`/review/puzzle/?p=<pid>&v=<value>`);
  each held puzzle and why; each puzzle counted and never located, with the gate its count step recorded, opening the
  count page at its grid's page (a repeat the map named and its check did not pass gets a button to confirm it, which
  records a decision in issues/<issue>/decisions.jsonl that count honors); each out not yet confirmed (the count page).
- **accuracy** counts only the audit's auditor's marks (audit.json names the auditor).

Run once: the file is rewritten only when what it says changes (apart from when it was made).
"""
from __future__ import annotations

import json
import re
from pathlib import Path

from . import audit as AU
from . import calls as C
from . import folder as F

FORMAT = "run-results/1"
PAGE = "/review/puzzle/?p="
# Opus 5.5 list prices: $4/M input, $20/M output, $0.20/M cache reads, cache writes 1.25x input. An agent's token total is
# not split by kind; an agent's turns are mostly cache reads. The same blend the harvest's results use (rethink slice 3).
BLEND = {"cache read": (0.85, 0.20), "cache write": (0.10, 5.00), "input": (0.02, 4.00), "output": (0.03, 20.00)}
PER_M = sum(share * price for share, price in BLEND.values())
RATE_NOTE = (f"dollars = tokens x ${PER_M:.2f}/M, Opus 5.5 list prices blended as "
             + ", ".join(f"{int(s * 100)}% {k} at ${p}/M" for k, (s, p) in BLEND.items())
             + " (a token total is not split by kind: an estimate, stated here so the page computes nothing)")
COST_COLUMNS = ("at", "kind", "what", "tokens", "hours", "owner_messages", "dollars", "by", "note")
# kind: operating (running the batch: counted per shipped puzzle) or development (building the tools it ran on: shown
# on its own line, never in the per-puzzle figures). A row with no kind is operating.
COST_KINDS = ("operating", "development")


def _tsv(path: Path) -> list[dict]:
    if not path.exists():
        return []
    lines = [ln for ln in path.read_text(encoding="utf-8").replace("\r\n", "\n").split("\n") if ln.strip() and not ln.startswith("#")]
    if not lines:
        return []
    head = lines[0].split("\t")
    return [dict(zip(head, ln.split("\t"))) for ln in lines[1:]]


def batches(repo: Path) -> dict[str, list[str]]:
    """{batch: [pid, ...]} from batches/<name>.tsv (a `pid` column; formats/batch.md)."""
    d = Path(repo) / "batches"
    return {f.stem: [r["pid"] for r in _tsv(f) if r.get("pid")] for f in sorted(d.glob("*.tsv")) if not f.name.endswith(".cost.tsv")}


def cost_rows(repo: Path, batch: str) -> list[dict]:
    return _tsv(Path(repo) / "batches" / f"{batch}.cost.tsv")


def _num(v) -> float:
    try:
        return float(v)
    except (TypeError, ValueError):
        return 0.0


def _measured(rec: dict) -> bool:
    """A model task whose runner measured its usage by kind and its dollars (blitz drive: from its subagent's transcript, or from `claude -p`'s report before 2026-12-11)."""
    return isinstance(rec.get("usage"), dict) and str(rec.get("dollars", "")).strip() != ""


def task_dollars(rec: dict) -> float:
    """A model task's dollars: as measured when its record has them, else its tokens at the blended rate. Records made from
    the Agent tool's usage notice (GAMES 1983-85) hold the agent's last context size, not its whole use, so the blend
    understates them (blitz design/run-driver.md)."""
    if not rec:
        return 0.0
    return _num(rec.get("dollars")) if _measured(rec) else _num(rec.get("tokens")) * PER_M / 1e6   # unrounded: summed, then rounded


def _title(d: Path) -> str:
    t = d / "transcription.xd"
    if t.exists():
        return F.parse_xd(t.read_text(encoding="utf-8"))["headers"].get("Title", "")
    return (F.load(d, "puzzle.json") or {}).get("title_printed", "")


def audit(d: Path) -> dict:
    """{values, wrong}: the values the audit's auditor marked in check mode (the latest audit mark on each; any person's
    when the puzzle's sample names no auditor)."""
    last = {v: c["choice"] for v, c in AU.marks(d, AU.auditor_of(d)).items()}
    return {"values": len(last), "wrong": sum(v == "wrong" for v in last.values())}


def rules_proposed(rows: list[dict], repo: Path) -> list[dict]:
    """The publication rules the run proposes and no one has decided (decide's `rule_proposed`, rules/run.json
    standing_headings with no `decided`), each once with every puzzle that waits on it: one question for the owner,
    answered by the owner's signed-in account on the live results page (rule_decisions), taken into run.json by
    `blitz puzzle take-rules`, never by editing run.json by hand or a local button."""
    out: dict = {}
    for r in rows:
        rp = r.get("rule_proposed")
        if rp:
            k = (rp["rule"], rp["name"])
            out.setdefault(k, {"pub": r.get("publication", ""), **{x: rp.get(x, "") for x in ("rule", "name", "as", "why", "source")},
                               "pids": []})["pids"].append(r["pid"])
    return list(out.values())


def puzzle_row(d: Path) -> dict:
    """One puzzle as the results record carries it: what puzzle.json, its readings and compare.json recorded."""
    p = F.load(d, "puzzle.json") or {}
    dec = p.get("decision") or {}
    reads = [F.load(d, f"readings/{n}.json") or {} for n in F.readings(d)]
    adj = (F.load(d, "compare.json") or {}).get("adjudication") or {}
    state = p.get("state")
    # a hold's reasons: the decision's, the puzzle's, or the pairing's (pair holds a puzzle with no key in its
    # window on "pages (solution)" in located_by.held)
    held = list(dict.fromkeys([*(dec.get("held") or p.get("held") or []), *((p.get("located_by") or {}).get("held") or [])]))
    shipped = p.get("shipped") or {}
    return {"pid": p.get("id", d.name), "issue": p.get("issue"), "title": _title(d), "state": state,
            "publication": p.get("publication", ""),
            **({"rule_proposed": dec["rule_proposed"]} if state in ("waiting", "held") and dec.get("rule_proposed") else {}),
            "grade": shipped.get("grade") if state == "shipped" else None, "xdid": shipped.get("xdid", ""),
            "shipped_before": bool(shipped) and state != "shipped",
            "held": [str(h).split(":", 1)[0] for h in held] if state == "held" else [], "held_why": held if state == "held" else [],
            "out": p.get("out") if state == "out" else None,
            # out as a repeat a person confirmed (count's out_from): listed with an Undo, since decisions are reversible
            **({"repeat_out": {"pub": p.get("publication", ""), "issue": p.get("issue", ""),
                               "grid": p["out_from"]["repeat_confirmed"], "same_as": p["out_from"]["same_as"],
                               "by": p["out_from"].get("by", ""), "at": p["out_from"].get("at", "")}}
               if state == "out" and (p.get("out_from") or {}).get("repeat_confirmed") else {}),
            # out as a part of a split grid a person confirmed: listed with an Undo likewise
            **({"part_out": {"pub": p.get("publication", ""), "issue": p.get("issue", ""),
                             "grid": p["out_from"]["part_confirmed"], "part_of": p["out_from"]["part_of"],
                             "whole_pid": p["out_from"].get("whole_pid", ""),
                             "by": p["out_from"].get("by", ""), "at": p["out_from"].get("at", "")}}
               if state == "out" and (p.get("out_from") or {}).get("part_confirmed") else {}),
            "waits_on": dec.get("waits_on") or [] if state == "waiting" else [],
            "waits": dec.get("waits") or [] if state == "waiting" else [],
            # a reader's letter correction the edition applied with no person confirming it (listed apart: follow-up 1)
            "unconfirmed": [{k: x.get(k) for k in ("value", "printed", "meant", "by", "class")}
                            for x in dec.get("misprints_proposed") or [] if x.get("unconfirmed")],
            "model": {"readings": len(reads), "tokens": sum(int(r.get("tokens") or 0) for r in reads) + int(adj.get("tokens") or 0),
                      "seconds": round(sum(_num(r.get("seconds")) for r in reads) + _num(adj.get("seconds")), 1),
                      "adjudicator_tokens": int(adj.get("tokens") or 0),
                      "dollars": round(sum(task_dollars(r) for r in reads) + task_dollars(adj), 4),
                      "tasks": len(reads) + (1 if adj else 0),
                      "measured": sum(1 for r in reads + ([adj] if adj else []) if _measured(r)),
                      "unmeasured_attempts": sum(int(r.get("unmeasured_attempts") or 0) for r in reads + ([adj] if adj else []))},
            "audit": audit(d), "thumb": thumb(p), **({"not_located": not_located(p)} if state == "counted" else {})}


REPEAT = "repeat unchecked"

# What a person is asked to decide for each kind of wait, and where the button is: the ship queue says it in words, so
# no one has to work out from the reason what to do. Matched on the start of the reason decide or count recorded.
ASKS = [
    ("publication rule proposed", "a publication rule the run proposes, not yet decided, would answer this (rules/run.json "
                                  "standing_headings): every puzzle it covers waits on the same question, asked once under "
                                  "“Publication rules waiting for a decision”. The owner answers it on the live results page, "
                                  "signed in; blitz puzzle take-rules records the answer in the rule (account, when), and the "
                                  "puzzles take it in at their next decide."),
    ("no box on the page", "the trace found no box for this clue, so nobody has checked it against the scan. Open it: "
                           "the call shows the page. If the clue reads as printed, press “Both readings” (or the reading "
                           "that matches); if not, press Typed… and say what the page says."),
    ("the readings differ", "the two readers wrote it differently. Open it: the call shows both beside the crop; press the "
                            "reading that matches the print, or Typed… if neither does."),
    (re.compile(r"reading \S+ guessed "), "a reader guessed this value. Open it: press the reading that matches the print, or Typed…, or Cannot tell."),
    ("marked wrong", "someone marked this value wrong. Open it: press the reading that matches the print, or Typed…."),
    ("held: shape", "a reader said the file cannot hold this puzzle's form. Open it: if the grid as read holds the puzzle, "
                    "press the grid's reading on its call (that overrules the hold); if not, it waits for a new xd form."),
    ("held: pages (solution)", "held: pages (solution). No printed key was found in the issues searched (contest "
                               "answers often print a few issues later). If you know where the key ran, add its page: "
                               "say the issue and page in the puzzle's report."),
    ("held:", "held: open it to see why; the call for the value named says what would release it."),
    ("check headers-present", "a Title or Author the puzzle should have was not read (often because it is not printed). "
                              "No button settles this yet: a call on a header neither reader wrote is refused. Say in "
                              "the puzzle's report whether the page prints one."),
    ("check ", "a check failed. Open it: the check names the values to look at, each with its call."),
    ("counted, not located: repeat unchecked", "is this grid the same printed page as the one named (an insert over the "
                                               "page fails the check)? Press “The same page as …” or “Not the same” here."),
    ("counted, not located:", "count found this puzzle but could not place its clues. Open the count page at its page "
                              "and look: the gate named failed there."),
]


def ask_of(why: str) -> str:
    return next((a for k, w in ASKS if (k.match(why) if isinstance(k, re.Pattern) else why.startswith(k)) for a in [w]), "open it and choose the value that matches the scan.")


def not_located(p: dict) -> dict:
    """Why count left a puzzle counted and did not locate it: the doubts its count step recorded (located_by.doubts:
    the gate that failed, or a repeat the map named whose check did not pass), and where to look (the count page at
    its grid's page). A repeat the map named gives the grid and the one it repeats, for a person to confirm."""
    lb = p.get("located_by") or {}
    g = next((x for x in p.get("pages") or [] if x.get("role") == "grid"), {}) or {}
    grid = g.get("grid") or ""
    page = grid.rsplit("-g", 1)[0] if grid else ""
    rep = next((x for x in lb.get("doubts") or [] if x.startswith(REPEAT)), "")
    same = rep.split("repeats ", 1)[1].split(";", 1)[0].strip() if "repeats " in rep else ""
    return {"doubts": lb.get("doubts") or ["count recorded no reason"], "grid": grid, "page": page,
            "link": f"/review/count/?pub={p.get('publication', '')}&issue={p.get('issue', '')}" + (f"&page={page}" if page else ""),
            **({"repeat": {"pub": p.get("publication", ""), "issue": p.get("issue", ""), "grid": grid, "same_as": same}} if same else {})}


def thumb(p: dict) -> dict | None:
    """The puzzle's thumbnail as recorded: its grid page and the area locate recorded there (the page cuts it)."""
    g = next((x for x in p.get("pages") or [] if x.get("role") == "grid"), None) or next(iter(p.get("pages") or []), None)
    if not g:
        return None
    return {"scan": g["scan"], "leaf": g["leaf"], "area": g.get("area"),
            "from": f"{g.get('role')} page, " + (g.get("area_from") or "no area recorded: the whole page")}


def issue_count(repo: Path, issue: str) -> dict:
    idir = Path(repo) / "issues" / str(issue)
    ct, mp = F.load(idir, "count.json") or {}, F.load(idir, "map.json") or {}
    c = ct.get("counts") or {}
    return {"issue": issue, "printed": c.get("printed"), "in_scope": c.get("in_scope"), "out": (c.get("by_state") or {}).get("out"),
            "map_tokens": int(mp.get("tokens") or 0), "map_seconds": _num(mp.get("seconds")),
            "map_dollars": task_dollars(mp), "map_measured": _measured(mp), "mapped": bool(mp),
            "map_unmeasured_attempts": int(mp.get("unmeasured_attempts") or 0),
            "counted": bool(ct)}


def boxes(repo: Path, pids: list[str]) -> dict:
    """The batch's tight-box share, as each puzzle's trace.json recorded it: clue lines and headers (tight, loose, page
    only), the grid and solution squares, and Difficulty apart (its marks are boxed by the Title's line, trace/3)."""
    vals = {k: {"tight": 0, "loose": 0, "page": 0} for k in ("clues", "headers")}
    sq = {k: {} for k in ("grid", "solution")}
    diff = {"tight": 0, "loose": 0, "page": 0, "not traced": 0}
    traced = 0
    for pid in pids:
        d = Path(repo) / "puzzles" / pid
        tr = F.load(d, "trace.json")
        if not tr:
            continue
        traced += 1
        for k in vals:
            for t, n in ((tr.get("counts") or {}).get(k) or {}).items():
                vals[k][t] = vals[k].get(t, 0) + n
        for k, t in ((tr.get("counts") or {}).get("squares") or {}).items():
            if k in sq:
                sq[k][t] = sq[k].get(t, 0) + 1
        tx = d / "transcription.xd"
        if tx.exists() and F.parse_xd(tx.read_text(encoding="utf-8"))["headers"].get("Difficulty"):
            v = (tr.get("values") or {}).get("header:Difficulty")
            diff[v["tightness"] if v else "not traced"] += 1
    tight = vals["clues"]["tight"] + vals["headers"]["tight"]
    total = sum(vals["clues"].values()) + sum(vals["headers"].values())
    return {"puzzles": traced, "values": vals, "tight": tight, "of": total, "share": round(tight / total, 4) if total else None,
            "squares": sq, "difficulty": diff,
            "from": "each puzzle's trace.json counts (clue lines and headers) and its squares; Difficulty from the value itself, "
                    "for each transcription that has one"}


def _dollars(tokens: float) -> float:
    return round(tokens * PER_M / 1e6, 2)


def stop_rules(rows: list[dict], cost: dict, bx: dict, au: dict | None) -> list[dict]:
    """design/rethink.md section 7's stop rules for a batch, each scored on what the milestones recorded: {rule, value,
    threshold, met (True, False, or None when not measured yet), on (how the value was worked out)}."""
    rows = [r for r in rows if r["state"] != "out"]   # a confirmed repeat or part of a split grid is out of the count
    shape = [r for r in rows if r["state"] == "held" and "shape" in r["held"]]
    ok = [r for r in rows if r["state"] == "shipped" or (r["state"] == "waiting" and len(r["waits"]) <= 3)]
    base = len(rows) - len(shape)
    share = len(ok) / base if base else None
    shipped = sum(r["state"] == "shipped" for r in rows)
    per_d = cost["per_shipped"]["dollars"]
    owner5 = cost["owner_messages"] * 5 / shipped if shipped else None
    lines, grids = (au or {}).get("lines") or {}, (au or {}).get("grids") or {}
    lmarked = (au or {}).get("task", {}).get("marked", 0) - grids.get("marked", 0)
    over = sorted(r["pid"] for r in rows if r["state"] == "waiting" and len(r["waits"]) > 3)
    return [
        {"rule": "any grid error in the audit",
         "value": ("this audit draws no grids (clue lines and headers only)" if au and not grids.get("drawn") else grids.get("says")) or "no audit drawn",
         "threshold": "0 grids wrong",
         "met": (grids.get("wrong", 0) > 0) if grids.get("marked") else None,
         "on": f"{grids.get('drawn', 0)} grids drawn" if au else "no audit sample"},
        {"rule": "an error bound clearly worse than about 1 in 70 (clue lines and headers, scored as B section 2)",
         "value": (lines.get("verdict") or "not marked yet") if au else "no audit drawn", "threshold": "the bound's low end above 1 in 70",
         "met": lines.get("met") if au else None,
         "on": f"{au['drawn']['items']} items drawn, {lmarked} marked" if au else "no audit sample"},
        {"rule": "fewer than 4 in 5 counted crosswords, leaving out those held for shape, shipped or waiting on at most 3 calls",
         "value": f"{len(ok)} of {base} = {share:.0%}" if share is not None else "nothing counted", "threshold": "4 in 5 (80%)",
         "met": share < 0.8 if share is not None else None,
         "on": f"{shipped} shipped + {len(ok) - shipped} waiting on at most 3 calls, of {len(rows)} counted less {len(shape)} held for shape"
               + (f"; waiting on more than 3: {', '.join(over)}" if over else "")},
        {"rule": "tight boxes under 90% of the clues", "value": f"{bx['share']:.1%}" if bx.get("share") is not None else "not traced",
         "threshold": "90%", "met": bx["share"] < 0.9 if bx.get("share") is not None else None,
         "on": f"{bx.get('tight', 0)} tight of {bx.get('of', 0)} clue lines and headers, as the traces recorded them"},
        {"rule": "the run's cost over $15 per shipped puzzle (operating and fix sessions, not building)",
         "value": f"${per_d:.2f}" if per_d is not None else "nothing shipped", "threshold": "$15",
         "met": per_d > 15 if per_d is not None else None,
         "on": "readers, adjudicators, the harvest's map and the operating rows of the cost file; development rows left out"},
        {"rule": "more than one owner message per five shipped puzzles",
         "value": f"{cost['owner_messages']} for {shipped} shipped: {owner5:.2f} per five" if owner5 is not None else "nothing shipped",
         "threshold": "1 per five", "met": owner5 > 1 if owner5 is not None else None,
         "on": "the operating rows' owner_messages"},
    ]


FLOOR_NOTE = ("their tokens are what the Agent tool's usage notice gave: the agent's last context size, not all it used, "
              "so these dollars are a floor (GAMES 1985: recorded $29.64, re-priced from the transcripts $114.65; design/run-driver.md)")


def measured_line(tasks: int, measured: int, unmeasured_attempts: int = 0) -> dict:
    """How many of a batch's model tasks (readers, adjudicators, the maps) have measured dollars, and what that means for
    the batch's dollars: `floor` when any task is unmeasured, or an attempt's spend was lost (a timeout, a crash)."""
    if not tasks:
        says = "no model tasks"
    elif measured == tasks:
        says = f"dollars measured for all {tasks} model tasks (from each task's own usage)"
    elif not measured:
        says = f"dollars measured for none of the {tasks} model tasks: " + FLOOR_NOTE
    else:
        says = f"dollars measured for {measured} of {tasks} model tasks; for the other {tasks - measured}, " + FLOOR_NOTE
    if unmeasured_attempts:
        says += (f"; {unmeasured_attempts} attempt{'s' if unmeasured_attempts != 1 else ''} timed out or crashed with no report, "
                 "so its spend is not counted (a floor)")
    return {"tasks": tasks, "measured": measured, "unmeasured_attempts": unmeasured_attempts,
            "floor": bool(tasks) and (measured < tasks or bool(unmeasured_attempts)), "says": says}


def batch_result(repo: Path, name: str, pids: list[str]) -> dict:
    repo = Path(repo)
    rows = [puzzle_row(repo / "puzzles" / pid) for pid in pids if (repo / "puzzles" / pid / "puzzle.json").exists()]
    missing = [pid for pid in pids if not (repo / "puzzles" / pid / "puzzle.json").exists()]
    issues = [issue_count(repo, i) for i in sorted({r["issue"] for r in rows if r["issue"]})]
    states = {s: sum(r["state"] == s for r in rows) for s in F.STATES}
    grades, held = {}, {}
    for r in rows:
        if r["state"] == "shipped":
            grades[r["grade"] or "?"] = grades.get(r["grade"] or "?", 0) + 1
        for h in r["held"]:
            held[h] = held.get(h, 0) + 1
    # the harvest's map, per issue, shared evenly among the issue's puzzles in scope; this batch carries its puzzles' share
    in_batch = {i["issue"]: sum(r["issue"] == i["issue"] for r in rows) for i in issues}
    map_tokens = sum(i["map_tokens"] * in_batch[i["issue"]] / max(1, i["in_scope"] or 1) for i in issues)
    map_seconds = sum(i["map_seconds"] * in_batch[i["issue"]] / max(1, i["in_scope"] or 1) for i in issues)
    map_dollars = sum(i["map_dollars"] * in_batch[i["issue"]] / max(1, i["in_scope"] or 1) for i in issues)
    model_tokens = sum(r["model"]["tokens"] for r in rows)
    model_dollars = sum(r["model"]["dollars"] for r in rows)
    model_seconds = sum(r["model"]["seconds"] for r in rows)
    every = cost_rows(repo, name)
    ops = [o for o in every if (o.get("kind") or "operating").strip() != "development"]
    dev = [o for o in every if (o.get("kind") or "").strip() == "development"]
    row_dollars = lambda o: _num(o.get("dollars")) if str(o.get("dollars") or "").strip() else _dollars(_num(o.get("tokens")))
    op_tokens = sum(_num(o.get("tokens")) for o in ops)
    op_hours = sum(_num(o.get("hours")) for o in ops)
    owner = sum(_num(o.get("owner_messages")) for o in ops)
    # a row's own dollars (worked out from its session's token kinds) stand; a row without them takes the blend
    op_dollars = sum(row_dollars(o) for o in ops)
    dollars = round(model_dollars + map_dollars + op_dollars, 2)
    tokens = model_tokens + map_tokens + op_tokens
    shipped = states["shipped"]
    hours = (model_seconds + map_seconds) / 3600 + op_hours
    per = (lambda v, nd=2: round(v / shipped, nd) if shipped else None)
    measured = measured_line(sum(r["model"]["tasks"] for r in rows) + sum(i["mapped"] for i in issues),
                             sum(r["model"]["measured"] for r in rows) + sum(i["map_measured"] for i in issues),
                             sum(r["model"]["unmeasured_attempts"] for r in rows) + sum(i["map_unmeasured_attempts"] for i in issues))
    cost = {"model": {"tokens": model_tokens, "seconds": round(model_seconds, 1), "readings": sum(r["model"]["readings"] for r in rows),
                      "adjudicator_tokens": sum(r["model"]["adjudicator_tokens"] for r in rows), "dollars": round(model_dollars, 2),
                      "measured": sum(r["model"]["measured"] for r in rows),
                      "hours": round(model_seconds / 3600, 2), "from": "readings/<n>.json tokens and seconds; compare.json adjudication; "
                                                                      "a task's own measured dollars where it has them, else the blend"},
            "harvest_map": {"tokens": round(map_tokens), "seconds": round(map_seconds, 1), "hours": round(map_seconds / 3600, 2), "dollars": round(map_dollars, 2),
                            "from": "issues/<issue>/map.json tokens and seconds, shared evenly among each issue's puzzles in scope"},
            "operating": {"tokens": round(op_tokens), "hours": round(op_hours, 2), "owner_messages": int(owner), "rows": ops, "dollars": round(op_dollars, 2),
                          "from": f"batches/{name}.cost.tsv" if ops else f"batches/{name}.cost.tsv: no rows yet"},
            "development": {"tokens": round(sum(_num(o.get("tokens")) for o in dev)), "hours": round(sum(_num(o.get("hours")) for o in dev), 2),
                            "owner_messages": int(sum(_num(o.get("owner_messages")) for o in dev)),
                            "dollars": round(sum(row_dollars(o) for o in dev), 2), "rows": dev,
                            "from": f"batches/{name}.cost.tsv, kind development: building the tools, kept out of the totals "
                                    "and the per-puzzle figures" if dev else "no development rows"},
            "tokens": round(tokens), "hours": round(hours, 2), "owner_messages": int(owner), "dollars": dollars,
            "measured": measured,
            "rate": RATE_NOTE + "; an operating row's own dollars, where it gives them, stand",
            "per_shipped": {"tokens": per(tokens, 0), "hours": per(hours), "owner_messages": per(owner), "dollars": per(dollars)}}
    audited = sum(r["audit"]["values"] for r in rows)
    wrong = sum(r["audit"]["wrong"] for r in rows)
    accuracy = ({"audited_values": audited, "wrong": wrong, "puzzles": sum(bool(r["audit"]["values"]) for r in rows),
                 "says": f"{wrong} wrong of {audited} values audited"} if audited else
                {"audited_values": 0, "wrong": 0, "puzzles": 0, "says": "no audit yet"})
    waits = []
    for r in rows:
        if r["state"] == "waiting":
            named = [{"pid": r["pid"], "title": r["title"], "value": w["value"], "why": w["why"], "thumb": r["thumb"],
                      "link": f"{PAGE}{r['pid']}&v={w['value']}"} for w in r["waits_on"]]
            other = [{"pid": r["pid"], "title": r["title"], "value": "", "why": w, "link": f"{PAGE}{r['pid']}", "thumb": r["thumb"]}
                     for w in r["waits"] if not any(w.startswith(x["value"] + ":") for x in r["waits_on"])
                     and not w.startswith("no box on the page for")]
            waits += named + other
        elif r["state"] == "held":  # (each wait gets its ask below)
            waits += [{"pid": r["pid"], "title": r["title"], "value": "", "why": f"held: {h}", "link": f"{PAGE}{r['pid']}", "thumb": r["thumb"]}
                      for h in r["held_why"]]
        elif r["state"] == "counted":   # counted, never located: the gate count recorded, opening the count page there
            nl = r["not_located"]
            waits += [{"pid": r["pid"], "title": r["title"], "value": "", "why": f"counted, not located: {w}", "link": nl["link"],
                       "thumb": r["thumb"], **({"repeat": nl["repeat"]} if w.startswith(REPEAT) and nl.get("repeat") else {})}
                      for w in nl["doubts"]]
    for w in waits:
        w["ask"] = ask_of(w["why"])
    line = (f"{len(rows)} puzzles: {shipped} shipped" + (f" ({', '.join(f'{n} {g}' for g, n in sorted(grades.items()))})" if grades else "")
            + f", {states['waiting']} waiting, {states['held']} held"
            + (f", ${cost['per_shipped']['dollars']:.2f} and {cost['per_shipped']['tokens']:,.0f} tokens per shipped puzzle" if shipped else ""))
    first = min((e.get("at", "") for pid in pids for e in ((F.load(repo / "puzzles" / pid, "puzzle.json") or {}).get("log") or [])[:1]), default="")
    bx = boxes(repo, pids)
    au = AU.score(repo, name) if not name.startswith("(") else None
    return {"batch": name, "puzzles": len(rows), "missing": missing, "began": first[:10], "issues": issues,
            "printed": {"issues": len(issues), "printed": sum(i["printed"] or 0 for i in issues),
                        "in_scope": sum(i["in_scope"] or 0 for i in issues), "out": sum(i["out"] or 0 for i in issues)},
            "states": states, "shipped_by_grade": grades, "held_by_reason": held,
            "reopened": [r["pid"] for r in rows if r["shipped_before"]],
            "accuracy": accuracy, "cost": cost, "boxes": bx, "waits": waits, "rows": rows, "line": line,
            "repeats_out": [{"pid": r["pid"], "title": r["title"], "thumb": r["thumb"], **r["repeat_out"]} for r in rows if r.get("repeat_out")],
            "parts_out": [{"pid": r["pid"], "title": r["title"], "thumb": r["thumb"], **r["part_out"]} for r in rows if r.get("part_out")],
            "rules_proposed": rules_proposed(rows, repo),
            "audit": au, "stop_rules": stop_rules(rows, cost, bx, au) if not name.startswith("(") else [],
            "unconfirmed": [{"pid": r["pid"], "title": r["title"], "state": r["state"], **x, "link": f"{PAGE}{r['pid']}&v={x['value']}"}
                            for r in rows for x in r["unconfirmed"]]}


def published(repo: Path) -> dict[str, dict]:
    """{batch: {at, by}} for each batch whose edition the owner has published (the ledger, as the edition step reads it)."""
    from .. import edition
    from ..ship import ledger, rule_of
    try:
        return edition.publications(ledger(repo), rule_of(repo))
    except (OSError, ValueError, KeyError):
        return {}


def editions(repo: Path, b: dict, pub_marks: dict) -> dict:
    """The batch's editions as the manifest lists them: {published: {at, by} or None, rows: {status: n}, shipped_in: the
    provenance batches its shipped puzzles' editions belong to (a re-ship keeps the batch it first shipped in)}."""
    from .. import edition
    man = edition.read_manifest(repo)
    xs = [r["xdid"] for r in b["rows"] if r["xdid"]]
    rows: dict[str, int] = {}
    for x in xs:
        st = (man.get(x) or {}).get("status", "not in shipped.tsv")
        rows[st] = rows.get(st, 0) + 1
    shipped_in = sorted({(man.get(x) or {}).get("batch", "") for x in xs} - {""})
    return {"published": pub_marks.get(b["batch"]), "rows": rows, "shipped_in": shipped_in,
            "shipped_in_published": {sb: pub_marks.get(sb) for sb in shipped_in}}


def make(repo: Path) -> dict:
    repo = Path(repo)
    pub = json.loads((repo / "rules" / "harvest.json").read_text(encoding="utf-8")).get("publication") if (repo / "rules" / "harvest.json").exists() else repo.name
    bs = [batch_result(repo, n, pids) for n, pids in batches(repo).items()]
    marks = published(repo)
    for b in bs:
        b["editions"] = editions(repo, b, marks)
    bs.sort(key=lambda b: (b["began"], b["batch"]))
    every = sorted(d.name for d in (repo / "puzzles").iterdir() if (d / "puzzle.json").exists()) if (repo / "puzzles").exists() else []
    whole = batch_result(repo, "(every puzzle folder)", every)
    over = [{"batch": b["batch"], "began": b["began"], "puzzles": b["puzzles"], "shipped": b["states"]["shipped"],
             "waiting": b["states"]["waiting"], "held": b["states"]["held"], "tokens": b["cost"]["tokens"],
             "dollars": b["cost"]["dollars"], "dollars_per_shipped": b["cost"]["per_shipped"]["dollars"],
             "dollars_floor": b["cost"]["measured"]["floor"],
             "owner_messages": b["cost"]["owner_messages"], "accuracy": b["accuracy"]["says"]} for b in bs]
    return {"format": FORMAT, "publication": pub, "made": F.now(), "tool": F.TOOL,
            "about": "the results page's record (blitz puzzle results): counts, accuracy, the cost line and what waits, per batch and over time",
            "batches": bs, "over_time": over,
            "whole": {k: whole[k] for k in ("puzzles", "states", "shipped_by_grade", "held_by_reason", "reopened", "accuracy", "line")}
            | {"cost": {k: whole["cost"][k] for k in ("tokens", "hours", "dollars", "per_shipped", "measured")}}}


def write(repo: Path) -> dict:
    """results/<pub>.json, rewritten only when it says something new. Returns {path, batches: [{batch, line}], changed}."""
    repo = Path(repo)
    r = make(repo)
    f = repo / "results" / f"{r['publication']}.json"
    was = F.load(f.parent, f.name)
    same = was is not None and {k: v for k, v in was.items() if k != "made"} == {k: v for k, v in r.items() if k != "made"}
    if not same:
        F.save(f.parent, f.name, r)
    return {"path": f.relative_to(repo).as_posix(), "changed": not same,
            "batches": [{"batch": b["batch"], "line": b["line"]} for b in r["batches"]]}
