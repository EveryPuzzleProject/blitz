"""Decide: transcription.xd and the puzzle's state, by rule (design/rethink.md section 2).

- held: a reader marked the puzzle's form as one the file cannot hold (a `shape` doubt), or the grid page
  was never located. A person's standing reading call on the grid overrules a shape doubt: the person says the grid
  as read holds the puzzle (recorded as `shape_overruled`, with the call's note).
- waiting: any difference not settled from sight on a tight box, a `guess` doubt from either reader, a
  failed check, a clue with no tight or loose box (page only, or no entry in trace.json), or a doubt that
  names no value of its reading or uses a confidence or how the rules lack. Each reason is listed.
- a person's standing call (calls.jsonl, from the call page) sets its value and settles it: a difference, a
  `guess`, a clue with no box. A `wrong` mark waits until a later call settles the value. A model's settle in
  compare.json counts only with its line in calls.jsonl.
- decide refuses to run (Stale) when trace.json is missing, or when a reading's xd or doubts changed since
  collect, or compare.json, trace.json or checks.json was made from other files than those now on disk
  (each records its `inputs`): so a call or a re-read that lands after checks cannot ship past them. The one
  exception: when only calls.jsonl changed since checks, decide re-runs checks first (a call's remake).
- a publication's run rules (rules/run.json) apply to the decided values: `not_features` names the publication's
  section heads (GAMES' "Pencilwise"), which a reader may take for a feature; a Feature that is one is left out, with a
  note naming the rule. `standing_headings` names a heading printed over every puzzle (a Feature, not a title; until
  the owner decides it, every puzzle it covers waits on that one question); `title_numbers` turns a series heading
  and number into Number; `headers_not_printed` answers a header the paper did not print. Any rule may carry `from`
  and `until` dates. The rules file is one of decide's inputs, so a rule added later invalidates the decision.
- otherwise the puzzle passes: state `settled`, decision `ship` (the ship step is slice 5). Its grade is
  `incomplete` when a clue is `[unreadable]`, `unsolved` with no printed solution, else `clean`.

transcription.xd is written in every case (a waiting puzzle's has reading 1's value where a difference
waits), with the values decided by context (a `likely` doubt with `how` = `context`) listed under
`Solved, not read:` and the values a model adjudicator settled under `Settled by a model, from sight:`.
"""
from __future__ import annotations

import difflib
import re
import unicodedata
from pathlib import Path

from . import calls as C
from . import folder as F
from .checks import merge, run as run_checks

VERSION = "decide/7"  # 7: each waits_on entry names its kind (differ, wrong, guess, correction, nobox)


class Stale(RuntimeError):
    """decide will not run on step files made from other inputs than the files now on disk."""


def _fresh(puzzle: Path, a: int, b: int) -> tuple[dict, dict, dict, bool]:
    """compare.json, checks.json, trace.json, made from the files on disk; raises Stale when they are not.
    checks is re-run first when the only input that changed is calls.jsonl (a call taken in): that is the
    remake a call asks for, and checks is mechanical. Returns (compare, checks, trace, rechecked)."""
    cmp_, chk, tr = F.load(puzzle, "compare.json"), F.load(puzzle, "checks.json"), F.load(puzzle, "trace.json")
    if cmp_ is None or chk is None or tr is None:
        raise FileNotFoundError("compare.json, trace.json and checks.json are needed: run compare, trace, adjudicate and checks first")
    if cmp_.get("readings") != [a, b] or tr.get("readings") != [a, b]:
        raise Stale(f"compare.json or trace.json is of other readings than the voting pair {a} and {b}: re-run them")
    changed = [s for n in (a, b) for s in F.reading_stale(puzzle, n)]
    if changed:
        raise Stale("; ".join(changed) + ": a reading was changed after collect. Restore it, or re-read as a new number "
                    "(collect --supersedes); a reading is never edited")
    rechecked = False
    calls_only = F.stale(puzzle, "checks.json", chk) and all(
        "calls.jsonl" in x for x in F.stale(puzzle, "checks.json", chk)) and not F.stale(puzzle, "compare.json", cmp_)
    if calls_only:
        chk, rechecked = run_checks(puzzle), True
    bad = [s for name, d in (("compare.json", cmp_), ("trace.json", tr), ("checks.json", chk)) for s in F.stale(puzzle, name, d)]
    if bad:
        raise Stale("; ".join(bad) + " (re-run compare, trace, checks in order; adjudicate rewrites compare.json, so checks after it)")
    return cmp_, chk, tr, rechecked


def numbers(grid: list[str]) -> dict[str, int]:
    """{"r1c1": 1, ...}: the printed number of each square that starts an entry (the page draws them)."""
    from ..check import slots
    if not grid or len({len(r) for r in grid}) != 1:
        return {}
    return {f"r{r}c{c}": n for (_, n), (_, r, c) in slots(grid).items()}


def run(puzzle: Path) -> dict:
    p = F.load(puzzle, "puzzle.json")
    a, b = F.voting(puzzle)
    cmp_, chk, tr, rechecked = _fresh(puzzle, a, b)
    m = merge(puzzle)
    called, wrong = m["called"], m["wrong"]
    # the publication's run rules: a Feature that is one of its section heads is left out. A wrong mark on that
    # Feature (an audit's, say) is answered by the rule, so it waits on nothing
    issue, rules = p.get("issue", ""), F.run_rules(puzzle)
    ruled = section_feature(m["headers"], rules, issue)
    if ruled:
        m["headers"] = {h: v for h, v in m["headers"].items() if h != "Feature"}
        wrong = {v: c for v, c in wrong.items() if v != "header:Feature"}
    xs = {n: F.parse_xd((puzzle / "readings" / f"{n}.xd").read_text(encoding="utf-8")) for n in (a, b)}
    doubts = {n: F.read_doubts(puzzle / "readings" / f"{n}.doubts.tsv") for n in (a, b)}
    held, waits, on = [], [], []   # on: [{value, why, kind}] for each reason that names a value (the page links them,
    # grouped by kind: differ, wrong, guess, correction, nobox)

    def wait_on(vid, why, kind):
        waits.append(f"{vid}: {why}")
        on.append({"value": vid, "why": why, "kind": kind})
    for n in (a, b):
        waits += [f"reading {n}'s doubts.tsv {x}" for x in F.doubt_problems(xs[n], doubts[n])]
    shape = [f"reading {n}: {d.get('why', '')}" for n in (a, b) for d in doubts[n] if F.doubt_where(d.get("where", "")) == "shape"]
    # a person's standing reading call on the grid says the grid as read holds the puzzle: it overrules a reader's
    # shape doubt (the diagnosis "a valid crossword, not a shape hold"); a later wrong mark on the grid undoes it
    grid_call = C.standing(puzzle).get("grid")
    overruled = shape if shape and grid_call and grid_call.get("choice") == "reading" else []
    if shape and not overruled:
        held.append("shape: " + "; ".join(shape))
    if not any(pg["role"] == "grid" for pg in p["pages"]):
        held.append("pages: no grid page located")
    # a hold pairing set stands until pairing lifts it (a drawn key that disagrees, no key in the window): a reading
    # never overrides it (the Courier's 1925-04-04, re-paired with its drawn key after it was read)
    held += [h for h in (p.get("located_by") or {}).get("held", []) if h not in held]
    heading = standing_heading(m, [xs[a], xs[b]], rules, issue)
    if heading and not heading["decided"]:
        wait_on("header:Title", f"publication rule proposed, not yet decided: “{heading['name']}” is the paper's standing "
                f"heading, {_as_said(heading['as'])} ({heading['why']}; rules/run.json standing_headings, "
                f"{heading['source']}): it waits for the owner's yes", "rule")
    for vid in m["unsettled"]:
        wait_on(vid, f"the readings differ ({m['why'].get(vid, 'not adjudicated')})", "differ")
    for vid, c in wrong.items():
        wait_on(vid, c.get("waits") or "marked wrong", "wrong")
    for n in (a, b):
        for d in doubts[n]:
            w = F.doubt_where(d.get("where", ""))
            if d.get("confidence", "").strip().lower() == "guess" and w not in called:
                wait_on(w, f"reading {n} guessed “{d.get('wrote', '')}” ({d.get('why', '')})", "guess")
    numbered = title_number(m["headers"], rules, issue)
    not_printed = headers_not_printed(m["headers"], rules, issue)
    answered = []
    for c in chk["checks"]:
        if c["ok"] is False:
            if c["code"] == "headers-present" and (not_printed or not [h for h in ("Title", "Author") if not m["headers"].get(h)]):
                # the only headers missing are ones the publication's rules say it does not print, or none is missing
                # now: checks ran on the readings, and a rule here gave the header (a standing heading decided as Title)
                answered += headers_answered(c, m["headers"], called, heading)
                continue
            waits.append(f"check {c['code']}: {c['says']}")
    tv = tr.get("values") or {}
    # a clue a person called was seen on the page by that person (the call records what crop they had)
    no_box = [k for k in m["order"] if (tv.get(f"clue:{k}") or {}).get("tightness") not in ("tight", "loose")
              and f"clue:{k}" not in called]
    if no_box:
        waits.append(f"no box on the page for {len(no_box)} clue(s): {', '.join(no_box[:12])}")
        on += [{"value": f"clue:{k}", "why": "no box on the page", "kind": "nobox"} for k in no_box]
    final = {**{f"header:{h}": v for h, v in m["headers"].items()},
             **{f"clue:{k}": c["text"] for k, c in m["clues"].items()},
             **{f"cell:r{r + 1}c{c + 1}": ch for r, row in enumerate(m["grid"]) for c, ch in enumerate(row)}}
    solved = sorted({F.doubt_where(d["where"]) for n in (a, b) for d in doubts[n]
                     if d.get("how", "").strip().lower() == "context" and d.get("confidence", "").strip().lower() == "likely"
                     and final.get(F.doubt_where(d["where"])) is not None and F.doubt_where(d["where"]) not in called})
    by_model = [d["id"] for d in cmp_["differ"] if (d.get("settled") or {}).get("by") == "adjudicator"
                and d["id"] not in m["unsettled"] and d["id"] not in called]
    keyed = key_letters_from_sense(final, doubts, called)
    proposed, held_back = [], []
    for x in proposals(final, doubts, called):
        (proposed if x["applies"] else held_back).append(x)
    for x in held_back:  # a correction a person must confirm (design/rethink-slice5.md, follow-up 1)
        wait_on(x["value"], f"{x['by']} proposes '{x['printed']}' be corrected to '{x['meant']}' ({x['class']}): "
                            "a person confirms it with a misprint call, or keeps the print with a reading call", "correction")
    short = lambda ids: ", ".join(x.split(":", 1)[-1] for x in ids)
    typed = [v for v, c in called.items() if c.get("typed")]
    unread = [v for v, c in called.items() if c.get("choice") == "cannot tell"]
    misprints = [v for v, c in called.items() if c.get("choice") == "misprint"]
    notes = []
    if solved:
        notes.append("Solved, not read: " + short(solved))
    if by_model:
        notes.append("Settled by a model, from sight: " + short(by_model))
    if called:
        notes.append("Called by a person: " + "; ".join(
            f"{v.split(':', 1)[-1]} ({c['who'].get('name', 'a person')}, {c['choice']}"
            + (f" {c['picked_reading']}" if c.get("choice") == "reading" else "") + ")" for v, c in called.items()))
    if typed:
        notes.append("Typed by hand: " + short(typed))
    if unread:
        notes.append("Left unreadable by a person: " + short(unread))
    for v in misprints:
        notes.append(f"Misprint, as printed: {v.split(':', 1)[-1]} (proposed correction: {called[v]['correction']})")
    if numbered:
        notes.append(f"Publication rule: {numbered['header']} “{numbered['said']}” is the series heading and its number: "
                     f"Number: {numbered['number']}: {numbered['why']} (rules/run.json title_numbers; {numbered['source']})")
    for r in not_printed:
        notes.append(f"Publication rule: no {r['header']}: {r['why']} (rules/run.json headers_not_printed; {r['source']})")
    if heading and heading["decided"]:
        notes.append(f"Publication rule: “{heading['said']}” is the paper's standing heading, {_as_said(heading['as'])}: "
                     f"{heading['why']} (rules/run.json standing_headings; {heading['source']}; decided by "
                     f"{heading['decided'].get('by', '?')} {heading['decided'].get('at', '')})")
    if ruled:
        notes.append(f"Publication rule: Feature “{ruled['said']}” left out: {ruled['why']} (rules/run.json not_features; {ruled['source']})")
    text = F.write_xd(m["headers"], m["grid"], m["clues"], m["order"], notes)
    (puzzle / "transcription.xd").write_text(text, encoding="utf-8", newline="\n")
    cells = "".join(m["grid"])
    grade = ("unsolved" if cells and not any(ch.isalpha() for ch in cells) else
             "incomplete" if any("[unreadable]" in c["text"] for c in m["clues"].values()) else "clean")
    state, decision = ("held", "hold") if held else ("waiting", "wait") if waits else ("settled", "ship")
    # what the puzzle page draws: each doubt by the value it names (as decide reads it), and the calls that stand
    doubt_rows = [{"value": F.doubt_where(d.get("where", "")), "reading": n, **{k: d.get(k, "") for k in F.DOUBT_COLUMNS}}
                  for n in (a, b) for d in doubts[n]]
    out = {"version": VERSION, "decision": decision, "grade": grade if decision == "ship" else None,
           "held": held, "waits": waits,
           **({"shape_overruled": {"doubts": overruled, "by": (grid_call.get("who") or {}).get("name"), "at": grid_call.get("at"),
                                   "why": grid_call.get("why", "")}} if overruled else {}),
           "solved_not_read": solved, "settled_by_model": by_model,
           "called_by_person": sorted(called), "typed": sorted(typed), "misprints": sorted(misprints), "misprints_proposed": proposed,
           "misprints_waiting": held_back, "key_letters_from_sense": keyed,
           "marked_wrong": sorted(wrong), "unsettled": m["unsettled"], "doubts": doubt_rows, "waits_on": on,
           "numbers": numbers(m["grid"]),
           **({"rule_applied": ([ruled] if ruled else []) + ([numbered] if numbered else [])
                               + ([heading] if heading and heading["decided"] else []) + not_printed}
              if ruled or numbered or not_printed or (heading and heading["decided"]) else {}),
           **({"rule_proposed": heading} if heading and not heading["decided"] else {}),
           **({"checks_answered": answered} if answered else {}),
           "transcription": F.text_sha(puzzle / "transcription.xd"),
           "inputs": F.inputs(puzzle, [f"readings/{n}.{e}" for n in (a, b) for e in ("xd", "doubts.tsv")]
                              + ["compare.json", "trace.json", "checks.json", "calls.jsonl", F.RUN_RULES])}
    p = F.load(puzzle, "puzzle.json")
    p["decision"] = out
    F.save(puzzle, "puzzle.json", p)
    F.log(puzzle, "decide", ("checks re-run first: calls.jsonl changed. " if rechecked else "")
          + {"ship": f"passes: ships as {grade}", "wait": f"waits for a person on {len(waits)} value(s)",
             "hold": f"held: {'; '.join(held)}"}[decision], state=state)
    return out


# ---- which proposals apply on their own (design/rethink-slice5.md, follow-up 1; the owner, 2026-12-08) -----------
QUOTES = str.maketrans({c: '"' for c in "'‘’“”`´"})
WAIT_WORDS = (("_", "a blank"), ("'", "an apostrophe"), ("-", "a hyphen"), (".", "a period"), (",", "a comma"))


def _norm(s: str) -> str:
    return re.sub(r"\s+", " ", s or "").strip().casefold()


def in_force(r: dict, issue: str) -> bool:
    """Whether a run rule applies to an issue: its optional `from` and `until` (ISO dates, both kept) bound it, so a
    rule true of part of a run says so (the Richmond Planet printed real titles until 1924-11-15, then only its
    standing heading). A puzzle with no issue date is under every rule."""
    return not issue or (r.get("from") or "0000") <= issue <= (r.get("until") or "9999")


def standing_heading(m: dict, readings: list[dict], rules: dict, issue: str = "") -> dict | None:
    """The run rule `standing_headings` (rules/run.json, each {name, as, why, source, from, until, decided}): a heading
    the paper printed over every puzzle, the same each week ("Try Your Luck With This Deep One", the Richmond Planet
    1924-25), which a reader may take for the Title and the other for a Feature. When every Title and Feature both
    readings and the decided headers give is that heading (case and spacing aside), the rule answers which header it
    is: decided ({by, at}), it sets that header (`as`, Feature by default) to the heading, drops the other, and the two
    readings' difference over it settles; proposed (no `decided`), the puzzle waits on the one question, for the owner,
    in place of the readers' difference. Changes `m` in place; the record of what it did, or None."""
    for r in rules.get("standing_headings") or []:
        if not in_force(r, issue) or not r.get("name") or r.get("declined"):
            continue
        vals = [x["headers"][h] for x in [*readings, m] for h in ("Title", "Feature") if (x["headers"].get(h) or "").strip()]
        if not vals or any(_norm(v) != _norm(r["name"]) for v in vals):
            continue
        said = sorted({v.strip() for v in vals}, key=lambda v: (-vals.count(v), v))[0]
        rec = {"rule": "standing_headings", "name": r["name"], "said": said, "as": r.get("as", "Feature"),
               "why": r.get("why", ""), "source": r.get("source", ""), "decided": r.get("decided") or None}
        gone = {"header:Title", "header:Feature"}
        m["unsettled"] = [v for v in m["unsettled"] if v not in gone]
        if rec["decided"]:
            m["headers"] = {h: v for h, v in m["headers"].items() if h not in ("Title", "Feature")}
            m["headers"][rec["as"]] = said
        return rec
    return None


def take_rule_decisions(repo: Path, rows: list[dict], source: str, owner_ids, pub: str) -> dict:
    """The owner's answers to proposed publication rules, from the live results page's table (rule_decisions,
    site/schema-11-rule-decisions.sql), into rules/run.json: `decided` on a yes, `declined` on a no, each
    {by: "owner", account, at, source}. The answer is the owner's alone and goes by account id, never by a name: a row
    counts only when its account is one of `owner_ids` (the publication's fixes/ship-rule.json); any other is refused,
    and nothing else writes a decision here (no local button, no typed name). Only this publication's rows (`pub`).
    The latest row for a rule stands; a different answer than the one recorded replaces it, the earlier kept under
    `was`; the same answer taken again changes nothing. A row whose question proposed another header than the rule now
    does (`as_header`) is refused: it answered a different question. The puzzles take the answer in at their next
    decide (run.json is one of decide's inputs). Returns {taken, already, refused}."""
    import json as _json
    f = Path(repo) / "rules" / "run.json"
    rules = _json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}
    owners = set(owner_ids or ())
    out = {"taken": [], "already": 0, "refused": []}
    latest: dict = {}
    for row in sorted((r for r in rows if r.get("pub") == pub), key=lambda r: r.get("at", "")):
        if not owners or row.get("user_id") not in owners:
            out["refused"].append((row.get("name", ""), "not the owner's account (fixes/ship-rule.json owner_ids)" if owners else
                                   "the publication's fixes/ship-rule.json lists no owner_ids, so no account's answer counts: "
                                   "add the owner's account id there"))
            continue
        latest[(row.get("rule"), row.get("name"))] = row
    changed = False
    for (rule, name), row in latest.items():
        r = next((x for x in rules.get(rule) or [] if x.get("name") == name), None) if rule == "standing_headings" else None
        if r is None:
            out["refused"].append((name, f"rules/run.json proposes no such {rule}"))
            continue
        if row.get("as_header") and row["as_header"] != r.get("as", "Feature"):
            out["refused"].append((name, f"answered a question about {row['as_header']}; the rule now proposes {r.get('as', 'Feature')}"))
            continue
        key = "decided" if row.get("agree") else "declined"
        said = {"by": "owner", "account": row["user_id"], "at": row.get("at", ""),
                "source": f"{source} rule_decisions (the results page, signed in as the owner's account)",
                **({"note": row["note"]} if row.get("note") else {})}
        if (r.get(key) or {}).get("account") == said["account"] and (r.get(key) or {}).get("at") == said["at"]:
            out["already"] += 1
            continue
        before = {k: r.pop(k) for k in ("decided", "declined") if k in r}
        if before:
            r["was"] = [*r.get("was", []), before]
        r[key] = said
        out["taken"].append((name, key))
        changed = True
    if changed:
        f.write_text(_json.dumps(rules, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    return out


def rule_decision_rows() -> tuple[list[dict], str]:
    """Every row of the site's rule_decisions table and its source, supabase:<project ref> (SUPABASE_URL and
    SUPABASE_SERVICE_KEY); none when the table is not there yet (a 404). Any other error (a bad key, the site down) is
    raised, never read as "no answers"."""
    import urllib.error
    from urllib.parse import urlparse
    from ..site import _env, _rest_all
    url, = _env("SUPABASE_URL")
    try:
        rows = _rest_all("rule_decisions?select=*&order=at")
    except urllib.error.HTTPError as e:
        if e.code != 404:
            raise
        rows = []   # no rule_decisions table yet (site/schema-11-rule-decisions.sql not run)
    return rows, "supabase:" + (urlparse(url).hostname or url).split(".")[0]


def section_feature(headers: dict, rules: dict, issue: str = "") -> dict | None:
    """The run rule a decided Feature falls under: a section head of the publication (rules/run.json `not_features`,
    each {name, why, source}), matched whole, case and spacing aside. None when the Feature is not one."""
    v = headers.get("Feature")
    for r in [r for r in rules.get("not_features") or [] if in_force(r, issue)] if v else []:
        if _norm(v) == _norm(r["name"]):
            return {"rule": "not_features", "said": v, "name": r["name"], "why": r.get("why", ""), "source": r.get("source", "")}
    return None


def title_number(headers: dict, rules: dict, issue: str = "") -> dict | None:
    """The run rule `title_numbers` (rules/run.json, each {pattern, why, source}): a decided Title or Feature that is
    only the series heading and its number ("CROSS WORD PUZZLE—NO. 1", the Pittsburgh Courier 1925) becomes
    Number: n, and the heading is dropped. Changes `headers` in place; the record of what it did, or None."""
    for r in [r for r in rules.get("title_numbers") or [] if in_force(r, issue)]:
        try:
            pat = re.compile(r.get("pattern") or "", flags=re.I)
        except re.error:
            continue
        if pat.groups < 1 or not r.get("pattern"):
            continue   # a rule that cannot say the number answers nothing: the puzzle decides as if it were not there
        for h in ("Title", "Feature"):
            v = headers.get(h)
            mt = pat.fullmatch(v.strip()) if v else None
            if mt and not headers.get("Number"):
                del headers[h]
                headers["Number"] = mt.group(1)
                return {"rule": "title_numbers", "header": h, "said": v, "number": mt.group(1), "why": r.get("why", ""),
                        "source": r.get("source", "")}
    return None


def headers_answered(c: dict, headers: dict, called: dict, heading: dict | None) -> list[dict]:
    """Why a failed headers-present check (run on the readings) waits on nothing: for each header it said was missing
    and decide's headers now hold, who gave it and from what. A person's call on the header (its `who`), else a
    standing heading decided as that header (whoever decided the rule), else the readings as decide merged them."""
    out = []
    for h in re.findall(r"no (Title|Author)", c.get("says", "")):
        if not headers.get(h):
            continue   # answered by headers_not_printed, recorded in rule_applied
        call = called.get(f"header:{h}")
        if call:
            by, source = (call.get("who") or {}).get("name") or "a person", f"a call on header:{h} ({call.get('at', '')})"
        elif heading and heading.get("decided") and heading.get("as") == h:
            by = heading["decided"].get("by") or "?"
            source = (f"publication rule: “{heading['name']}” is the paper's standing heading, {_as_said(h)} "
                      f"(rules/run.json standing_headings; {heading['source']}; decided {heading['decided'].get('at', '')})")
        else:
            by, source = "decide", "the readings as decide merged them"
        out.append({"check": c["code"], "says": c["says"], "header": h, "value": headers[h], "by": by, "source": source})
    return out


def _as_said(as_header: str) -> str:
    """How a standing heading's rule says what it records the heading as."""
    return "each puzzle's Title" if as_header == "Title" else f"a {as_header}, not this puzzle's title"


def headers_not_printed(headers: dict, rules: dict, issue: str = "") -> list[dict]:
    """The run rules (rules/run.json `headers_not_printed`, each {header, why, source}) that answer a missing required
    header: a publication that did not print it (the New York World named a contributor only for puzzles readers sent
    in). [] unless every required header missing (checks.py headers-present: Title, Author) is one of them."""
    need = [h for h in ("Title", "Author") if not headers.get(h)]
    rs = {r["header"]: r for r in rules.get("headers_not_printed") or [] if in_force(r, issue)}
    if not need or any(h not in rs for h in need):
        return []
    return [{"rule": "headers_not_printed", "header": h, "why": rs[h].get("why", ""), "source": rs[h].get("source", "")}
            for h in need]


def _plain(s: str) -> str:
    """Step 1: accents dropped (NFKD, combining marks removed)."""
    return "".join(ch for ch in unicodedata.normalize("NFKD", s) if not unicodedata.combining(ch))


def _spaces_added(printed: str, meant: str) -> bool:
    """Step 3: `meant` is `printed` with whitespace added (never removed, nothing else)."""
    i = 0
    for ch in meant:
        if i < len(printed) and ch == printed[i]:
            i += 1
        elif not ch.isspace():
            return False
    return i == len(printed)


def classify(printed: str, meant: str) -> tuple[str, bool]:
    """(class, applies on its own) for a reader's proposed correction, compared case-sensitively.
    Applies: equal after dropping accents, folding quote marks and adding whitespace ('accent', 'quote mark',
    'space', or a '+'-joined mix), or differing after those only in letters ('letters': applies with an
    'unconfirmed' note). Waits: anything else, named by what it touches (a blank, an apostrophe, a hyphen, a period,
    a comma, a case change, a space removed, or 'other')."""
    kinds = []
    a, b = _plain(printed), _plain(meant)
    if (a, b) != (printed, meant):
        kinds.append("accent")
    qa, qb = a.translate(QUOTES), b.translate(QUOTES)   # step 2, kept only when it is what makes them equal
    if (qa, qb) != (a, b) and (qa == qb or _spaces_added(qa, qb)) and not (a == b or _spaces_added(a, b)):
        kinds.append("quote mark")
        a, b = qa, qb
    if a == b:
        return "+".join(kinds) or "same", True
    if _spaces_added(a, b):
        return "+".join(kinds + ["space"]), True
    why = set()
    # a whole word taken out or put in is an edit of the clue, not a letter fix: it waits for a person
    # (GAMES 1984-03 "To Your Health" D66: a reader proposed "The Silent Spring" be "Silent Spring")
    for op, *_ in difflib.SequenceMatcher(None, a.split(), b.split(), autojunk=False).get_opcodes():
        if op in ("delete", "insert"):
            why.add("a word removed" if op == "delete" else "a word added")
    for op, i1, i2, j1, j2 in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        if op == "equal":
            continue
        old, new = a[i1:i2], b[j1:j2]
        if op == "replace" and old.lower() == new.lower():
            why.add("a case change")
            continue
        if any(ch.isspace() for ch in old):
            why.add("a space removed")
        for ch in old + new:
            if ch.isalpha() or ch.isspace():
                continue
            why.add(next((w for c, w in WAIT_WORDS if ch == c), "a blank" if ch == "_" else "other: " + repr(ch)))
    if not why:
        why |= _word_guard(a, b)
    if not why:
        return "+".join(kinds + ["letters"]), True
    return ", ".join(sorted(why)), False


LETTERS_AT_MOST = 2   # a letter fix changes at most this many letters of a word; more is another word, for a person
REAL_ZIPF = 1.5       # a printed word this common (wordfreq zipf, packet.RARE's line) ...
NEAR_ZIPF = 1.5       # ... and within this of the meant word's zipf is a real spelling, not a misprint


def _word_guard(a: str, b: str) -> set[str]:
    """Why a letters-only correction still waits for a person: a word with more than two letters changed
    ("Berkhampshire" -> "Berkhamsted" is another word), or a printed word that is already a real spelling (as common as the meant one, within NEAR_ZIPF)
    ("Tranquillity" -> "Tranquility" is a variant). GAMES 1984, the owner's decision of 2026-12-10."""
    from wordfreq import zipf_frequency
    why = set()
    for pw, mw in zip(a.split(), b.split()):
        if pw == mw:
            continue
        changed = sum(max(i2 - i1, j2 - j1) for op, i1, i2, j1, j2 in
                      difflib.SequenceMatcher(None, pw.lower(), mw.lower(), autojunk=False).get_opcodes() if op != "equal")
        if changed > LETTERS_AT_MOST:
            why.add("more than two letters of a word")
        word, meant = ("".join(ch for ch in w.lower() if ch.isalpha()) for w in (pw, mw))
        zp = zipf_frequency(word, "en") if word else 0.0
        # wordfreq learned common misspellings from web text ("thier" 2.99): a printed word is a real spelling only
        # when it is about as common as the meant one (within NEAR_ZIPF: form 5.31 for from 6.63; misspellings sit 2 or more below, thier 2.99 for their 6.33), not merely common
        if zp >= REAL_ZIPF and zp >= (zipf_frequency(meant, "en") if meant else 0.0) - NEAR_ZIPF:
            why.add("the printed word is a real spelling")
    return why


# a reader saying a space is missing where it was printed ("no visible space after comma", "printed with no space"):
# not a doubt about spacing ("spacing of printed dots"), which stays the reader's reading
MISSING_SPACE = re.compile(r"\b(no|missing|without)\b[^.;]*\bspace", re.I)


def _span(printed: str, meant: str) -> tuple[str, str]:
    """The smallest run of whole space-separated words where two values differ: ('New,in', 'New, in')."""
    a, b = printed.split(" "), meant.split(" ")
    i = 0
    while i < min(len(a), len(b)) and a[i] == b[i]:
        i += 1
    j = 0
    while j < min(len(a), len(b)) - i and a[-1 - j] == b[-1 - j]:
        j += 1
    return " ".join(a[i:len(a) - j]), " ".join(b[i:len(b) - j])


def key_letters_from_sense(final: dict, doubts: dict, called: dict) -> list[dict]:
    """The key's letters a reader set from sense over a printed shape that reads as another letter (a `likely` cell
    doubt, `how` context, its alternative one other letter: "bowl broken, reads like F; RIPE and SPAR fit P"). The
    grid keeps the letter that fits, as the answer-key misprint rule corrects a misprinted key letter, and the edition
    notes each one, so none is set silently (review of newyorkworld #42). A person's call on the square stands instead."""
    out = {}
    for n, ds in doubts.items():
        for d in ds:
            vid = F.doubt_where(d.get("where", "")) or ""
            wrote, alt = str(d.get("wrote") or "").strip(), str(d.get("alternative") or "").strip()
            if (not vid.startswith("cell:") or vid in called or vid in out or final.get(vid) != wrote
                    or d.get("how", "").strip().lower() != "context" or d.get("confidence", "").strip().lower() != "likely"
                    or len(wrote) != 1 or len(alt) != 1 or not (wrote.isalpha() and alt.isalpha()) or wrote == alt):
                continue
            out[vid] = {"value": vid, "printed": alt, "meant": wrote, "by": f"reading {n}", "why": str(d.get("why") or "")}
    return [out[v] for v in sorted(out)]


def proposals(final: dict, doubts: dict, called: dict) -> list[dict]:
    """A reader's suspected misprint, as a proposed correction for the edition step (design/rethink.md section 2,
    "Misprints"; ship hands it on in provenance `corrections`). The transcription keeps the value as printed. A doubt
    proposes when the value ships as that reader says it is printed and the reader gives what was meant: its `why`
    says "misprint" (READ.md), or the two differ only in spacing (a typographic fault such as a missing space, which
    the corpus rule of 2026-11-06 corrects). A person's call on the value stands instead of any proposal."""
    out = {}
    for n, ds in doubts.items():
        for d in ds:
            vid = F.doubt_where(d.get("where", "")) or ""
            now = final.get(vid)
            if not vid.startswith(("clue:", "header:")) or vid in called or now is None:
                continue
            wrote, alt, why = str(d.get("wrote") or ""), str(d.get("alternative") or ""), str(d.get("why") or "")
            if "misprint" in why.lower() and wrote == now and alt and alt != now:
                meant = alt
            elif (wrote != alt and "".join(wrote.split()) == "".join(alt.split()) and now in (wrote, alt)
                  and MISSING_SPACE.search(why)):
                meant = alt if now == wrote else wrote
                if len(meant.split()) < len(now.split()):   # only a missing space: never take one out
                    continue
            else:
                continue
            pr, me = _span(now, meant)
            if vid not in out:
                cls, applies = classify(pr, me)
                out[vid] = {"value": vid, "printed": pr, "meant": me, "by": f"reading {n}", "why": why,
                            "class": cls, "applies": applies, "unconfirmed": applies and "letters" in cls}
    return [out[v] for v in sorted(out)]

