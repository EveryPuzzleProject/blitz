"""Score slice 3's harvest against the truth sets (design/rethink.md 2b), into a results.json the results page draws.

    uv run python design/rethink-slice3/score.py collegian <collegian repo> <out.json> [--dates collegian-dates.tsv]
    uv run python design/rethink-slice3/score.py games <games repo> <out.json> --issues-file <games issues>
    then: uv run blitz harvest results <repo> --truth <out.json>

It reads only what the harvest recorded (issues/<issue>/{pages,map,count,pairing}.json, the page scans in the run
folder) and the truth scripts beside it; it computes no harvest of its own. Cost: tier one is the page tools' seconds
per page (the page scans), tier two the map agents' tokens and seconds (map.json), dollars at Opus 5.5's list price
under the blend stated in BLEND.
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

# Opus 5.5: $4/M input, $20/M output, $0.20/M cache reads, cache writes 1.25x input. An agent's total_tokens is not
# split by kind; a Claude Code agent's turns are mostly cache reads. BLEND is the assumed mix, stated on the page.
BLEND = {"cache read": (0.85, 0.20), "cache write": (0.10, 5.00), "input": (0.02, 4.00), "output": (0.03, 20.00)}
PER_M = sum(share * price for share, price in BLEND.values())
BLEND_NOTE = (f"dollars = tokens x ${PER_M:.2f}/M, Opus 5.5 list prices blended as "
              + ", ".join(f"{int(s * 100)}% {k} at ${p}/M" for k, (s, p) in BLEND.items())
              + " (an agent's token total is not split by kind; this is an estimate)")


def jload(p: Path):
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None


def leaf_of(page_id: str) -> tuple[int, int]:
    s, l = page_id.split("-L")
    return int(s[1:]), int(l)


def issue_files(repo: Path, issue: str) -> dict:
    d = repo / "issues" / issue
    return {k: jload(d / f"{k}.json") for k in ("pages", "map", "count", "pairing")}


def scan_seconds(run: Path, scan: str) -> tuple[float, int]:
    ps = jload(run / "pages" / f"{scan}.json")
    if not ps:
        return 0.0, 0
    return sum(p.get("seconds") or 0 for p in ps["pages"]), len(ps["pages"])


def cost_rows(repo: Path, run: Path, issues: list[str]) -> tuple[list, dict]:
    rows, tot = [], {"pages": 0, "t1": 0.0, "tokens": 0, "t2": 0.0, "mapped": 0}
    for i in issues:
        f = issue_files(repo, i)
        if not f["pages"]:
            continue
        sec, n = 0.0, 0
        for s in f["pages"]["scans"]:
            a, b = scan_seconds(run, s["scan"])
            sec += a
            n += b
        m = f["map"] or {}
        tok, ms = m.get("tokens") or 0, m.get("seconds") or 0
        rows.append([i, n, round(sec), tok, round(ms), round(tok * PER_M / 1e6, 2)])
        tot["pages"] += n
        tot["t1"] += sec
        tot["tokens"] += tok
        tot["t2"] += ms
        tot["mapped"] += 1 if m else 0
    return rows, tot


def cost_table(rows, tot, note=""):
    n = max(1, tot["mapped"])
    return {"title": "Cost per issue, by tier",
            "note": "tier one: the page tools (image, OCR, grid finder, answer layout) on every page, seconds on this "
                    "PC (RTX 4080); tier two: the map agent (Opus 5.5), tokens and wall clock. " + BLEND_NOTE + ". " + note,
            "columns": ["issue", "pages", "tier one s", "tier two tokens", "tier two s", "tier two $"],
            "rows": rows + [["all", tot["pages"], round(tot["t1"]), tot["tokens"], round(tot["t2"]),
                             round(tot["tokens"] * PER_M / 1e6, 2)],
                            ["per issue (mapped)", round(tot["pages"] / max(1, len(rows))), round(tot["t1"] / max(1, len(rows))),
                             round(tot["tokens"] / n), round(tot["t2"] / n), round(tot["tokens"] * PER_M / 1e6 / n, 2)]]}


def stop(rule, value, threshold, met, on=""):
    return {"rule": rule, "value": value, "threshold": threshold, "met": met, "on": on}


def link(pid, text=None, k=None):
    return {"text": text or pid, "link": f"/review/puzzle/?p={pid}" + (f"&k={k}" if k else "")}


# ---------------------------------------------------------------- Collegian

def native_width(issue: str, leaf: int) -> int | None:
    f = Path.home() / "Projects" / "collegian-scans" / "cache" / "manifest" / f"{issue}.json"
    m = jload(f)
    try:
        return m["sequences"][0]["canvases"][leaf]["width"]
    except (TypeError, KeyError, IndexError):
        return None


def overlap(a, b) -> float:
    ix = max(0, min(a[2], b[2]) - max(a[0], b[0]))
    iy = max(0, min(a[3], b[3]) - max(a[1], b[1]))
    inter = ix * iy
    small = min((a[2] - a[0]) * (a[3] - a[1]), (b[2] - b[0]) * (b[3] - b[1])) or 1
    return inter / small


def collegian(repo: Path, run: Path, dates_tsv: Path) -> dict:
    import collegian_truth as CT
    truth = CT.truth()
    with open(dates_tsv, encoding="utf-8") as f:
        dates = [r["date"] for r in csv.DictReader(f, delimiter="\t")]
    rows, misses, wrong_keys, false_pairs, chooses = [], [], [], [], []
    n = {"found_truth": 0, "found_new": 0, "found_old": 0, "absent_truth": 0, "absent_new_ok": 0, "absent_old_ok": 0,
         "key_truth": 0, "key_new": 0, "key_new_choose": 0, "key_old": 0, "nokey": 0, "nokey_new_false": 0,
         "nokey_old_false": 0, "not_harvested": 0, "extra": 0}
    for d in dates:
        t = truth[d]
        f = issue_files(repo, d)
        if not f["count"]:
            n["not_harvested"] += 1
            rows.append([d, t["verdict"], "not harvested", "", "", ""])
            continue
        puz = [p for p in f["count"]["puzzles"] if p["in_scope"]]
        pairing = {r["pid"]: r for r in (f["pairing"] or {}).get("puzzles", [])}
        new_leaves = {leaf_of(p["page"])[1]: p for p in puz}
        old = t.get("old_finder") or {}
        if t["verdict"] == "absent":
            n["absent_truth"] += 1
            n["absent_new_ok"] += not puz
            n["absent_old_ok"] += old.get("verdict") != "found"
            if puz:
                n["extra"] += 1
                misses.append({**link(puz[0]["pid"]), "text": f"{d}: no crossword printed, harvest counted {len(puz)}"})
            rows.append([d, "absent", "none" if not puz else f"{len(puz)} counted", old.get("verdict") or "", "", ""])
            continue
        n["found_truth"] += 1
        want = t["seq"] - 1
        p = new_leaves.get(want)
        n["found_new"] += p is not None
        n["found_old"] += old.get("verdict") == "found" and old.get("seq") == t["seq"]
        if p is None:
            misses.append({"text": f"{d}: crossword on seq {t['seq']} not found"
                                   + (f" (harvest counted leaf {', '.join(str(x) for x in new_leaves)})" if new_leaves else ""),
                           "link": f"/review/count/?pub=collegian&issue={d}"})
        if len(puz) > 1:
            n["extra"] += 1
        key = t.get("key")
        r = pairing.get(p["pid"]) if p else None
        dec = (r or {}).get("decision")
        new_key = ""
        if isinstance(key, dict):
            n["key_truth"] += 1
            om = t.get("old_matcher")
            n["key_old"] += bool(om and om["issue"] == key["issue"] and om["seq"] == key["seq"])

            def right(c):
                if not c or c.get("issue") != key["issue"] or c.get("leaf") != key["seq"] - 1:
                    return False
                w = native_width(key["issue"], key["seq"] - 1)
                if not w or not c.get("box"):
                    return True
                s = 2400 / w
                return overlap([v * s for v in key["box"]], c["box"]) >= 0.5
            if dec == "paired" and right(r["paired"]):
                n["key_new"] += 1
                new_key = "right"
            elif dec == "choose" and any(right(c) for c in r.get("candidates", []) if c.get("level", True)):
                n["key_new_choose"] += 1
                new_key = "among the choices"
                chooses.append({**link(p["pid"]), "text": f"{d}: readers choose among {r.get('level')} keys (the right one among them)"})
            else:
                new_key = dec or "no pairing"
                if p:
                    got = r.get("paired") if r else None
                    wrong_keys.append({**link(p["pid"]), "text": f"{d}: key {key['issue']} seq {key['seq']}; harvest: {dec or 'none'}"
                                               + (f" {got['issue']} leaf {got['leaf']}" if got else "")})
        elif key is None:
            n["nokey"] += 1
            n["nokey_old_false"] += bool(t.get("old_matcher"))
            if dec == "paired":
                n["nokey_new_false"] += 1
                false_pairs.append({**link(p["pid"]), "text": f"{d}: no key printed; harvest paired {r['paired']['issue']} leaf {r['paired']['leaf']}"})
            new_key = dec or ""
        rows.append([d, "found", "found" if p else "MISSED", "found" if old.get("seq") == t["seq"] else (old.get("verdict") or ""),
                     new_key, "right" if (isinstance(key, dict) and t.get("old_matcher") and t["old_matcher"]["issue"] == key["issue"]
                                         and t["old_matcher"]["seq"] == key["seq"]) else ("" if not isinstance(key, dict) else "wrong/none")])
    pct = lambda a, b: f"{a} of {b} ({100 * a / b:.1f}%)" if b else "n/a"
    found_rate = n["found_new"] / n["found_truth"] if n["found_truth"] else None
    rows_c, tot = cost_rows(repo, run, list(dict.fromkeys(dates + sorted(p.name for p in (repo / "issues").iterdir()))))
    return {
        "format": "harvest-results/1", "publication": "collegian", "title": "The Daily Collegian: 100 dates",
        "made": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "scope": f"{len(dates)} dates (design/rethink-slice3/collegian-dates.tsv: five runs of ten issues per key era), pairing blind (--no-pins)",
        "summary": (f"Pages found {pct(n['found_new'], n['found_truth'])} (old finder {pct(n['found_old'], n['found_truth'])}); "
                    f"keys paired right {pct(n['key_new'], n['key_truth'])}, plus {n['key_new_choose']} where readers choose and the right key is among the choices "
                    f"(old matcher {pct(n['key_old'], n['key_truth'])}); false pairings on no-key dates "
                    f"{n['nokey_new_false']} of {n['nokey']} (old matcher {n['nokey_old_false']}). The truth includes keys the old "
                    f"matcher found and the owner accepted, so it favours the old matcher: the comparison is conservative."),
        "stop_conditions": [
            stop("puzzles found below 95%", pct(n["found_new"], n["found_truth"]), "< 95%",
                 None if found_rate is None else found_rate < 0.95, "the owner's settled pages"),
            stop("fewer Collegian keys right than the old matcher", f"{n['key_new']} vs {n['key_old']} (+{n['key_new_choose']} to choose)",
                 "new < old", n["key_new"] < n["key_old"], "keys the owner settled"),
            stop("wrong clue page linked over 2%", "not measured on the Collegian", "> 2%", None,
                 "the Collegian prints clues beside the grid; measured on GAMES"),
        ],
        "tables": [
            {"title": "Scores", "columns": ["measure", "harvest (slice 3)", "old tools"],
             "rows": [["crossword pages found", pct(n["found_new"], n["found_truth"]), pct(n["found_old"], n["found_truth"])],
                      ["no-crossword dates right", pct(n["absent_new_ok"], n["absent_truth"]), pct(n["absent_old_ok"], n["absent_truth"])],
                      ["dates with an extra puzzle counted", n["extra"], ""],
                      ["keys paired right", pct(n["key_new"], n["key_truth"]), pct(n["key_old"], n["key_truth"])],
                      ["keys for readers to choose (right one among them)", n["key_new_choose"], ""],
                      ["false pairings on no-key dates", pct(n["nokey_new_false"], n["nokey"]), pct(n["nokey_old_false"], n["nokey"])],
                      ["dates not harvested", n["not_harvested"], ""]]},
            cost_table(rows_c, tot, "Window issues (the day after a sample date) are harvested too and are in the rows."),
            {"title": "Per date", "columns": ["date", "truth", "harvest page", "old finder", "harvest key", "old matcher key"], "rows": rows},
        ],
        "lists": [{"title": "Crossword pages missed or extra", "items": misses},
                  {"title": "Keys not paired right", "items": wrong_keys},
                  {"title": "False pairings (no key printed)", "items": false_pairs},
                  {"title": "Readers choose", "items": chooses}],
        "counts": n,
    }


# ---------------------------------------------------------------- GAMES

def games(repo: Path, run: Path, issues: list[str]) -> dict:
    import games_truth as GT
    truth = GT.truth()
    scan_issue, folio = {}, {}
    new = []
    for i in issues:
        f = issue_files(repo, i)
        if not f["pages"]:
            continue
        sc = {s["n"]: s["scan"] for s in f["pages"]["scans"]}
        for s in sc.values():
            scan_issue[s] = i
        for pg in f["pages"]["pages"]:
            folio[(pg["scan"], pg["leaf"])] = pg.get("folio")
        # a scan with no folios read (GAMES Oct. 1982, the main scan): a page takes the folio of the page the map
        # says repeats it in the other scan (same_as), so the two scans' pages compare
        pairs = [(e["grid"], e["same_as"]) for e in (jload(repo / "issues" / i / "map.json") or {}).get("grids", [])
                 if e.get("same_as")] + [tuple(d) for d in f["pages"].get("duplicates", [])]
        for x_, y_ in pairs:  # the map's repeats, and the duplicates tier one found across scans
            (sa, la), (sb, lb) = [leaf_of(x.rsplit("-g", 1)[0]) for x in (x_, y_)]
            ka, kb = (sc.get(sa), la), (sc.get(sb), lb)
            if folio.get(ka) is None and folio.get(kb) is not None:
                folio[ka] = folio[kb]
            elif folio.get(kb) is None and folio.get(ka) is not None:
                folio[kb] = folio[ka]
        if not f["count"]:
            continue
        own = None
        for z in f["count"]["puzzles"]:
            kept = (z.get("kept") or "").startswith("a folder already")
            if kept:  # a slice 1-2 folder the harvest left as it was: score the map's own links, not the folder's
                if own is None:
                    from blitz.harvest import count as C
                    from blitz.harvest import rules as HR
                    own = {pz["id"]: pz for pz in C.build(HR.load(repo), i, repo)[1]}
                pj = own[z["pid"]]
            else:
                pj = jload(repo / "puzzles" / z["pid"] / "puzzle.json") or {}
            grids = {(sc[leaf_of(z["page"])[0]], leaf_of(z["page"])[1])}
            for tw in z.get("twins") or []:
                s, l = leaf_of(tw.rsplit("-g", 1)[0])
                grids.add((sc[s], l))
            new.append({"z": z, "pj": pj, "issue": i, "grids": grids, "kept": kept})

    def norm(scan, leaf):
        fo = folio.get((scan, leaf))
        return (scan_issue.get(scan, scan), fo if fo is not None else f"{scan}:L{leaf}")

    def clue_set(pj, grid_pages):
        s = {norm(p["scan"], p["leaf"]) for p in pj.get("pages", []) if p["role"] in ("clues", "continuation")}
        return s | {norm(*g) for g in grid_pages} if s else s
    mapped = {i for i in issues if (repo / "issues" / i / "count.json").exists()}
    T_all = [t for t in truth.values() if t["issue"] in mapped]
    # the old run's own not-a-crossword items are not puzzles to find; listed with what the map called their grid
    nac = [t for t in T_all if t["grade"] == "not-a-crossword"]
    T = [t for t in T_all if t["grade"] != "not-a-crossword"]
    kinds = {}
    for i in mapped:
        m = jload(repo / "issues" / i / "map.json") or {}
        sc = {s["n"]: s["scan"] for s in (issue_files(repo, i)["pages"] or {}).get("scans", [])}
        for e in m.get("grids", []):
            s_, l_ = leaf_of(e["grid"].rsplit("-g", 1)[0])
            kinds.setdefault((sc.get(s_), l_), []).append(f"{e['kind']}" + (f" {e['title']!r}" if e.get("title") else ""))
    rows, missed, clue_wrong, sol_wrong = [], [], [], []
    n = {"truth": len(T), "found": 0, "clue_compared": 0, "clue_wrong": 0, "clue_wrong_raw": 0, "sol_truth": 0, "sol_right": 0, "sol_choose": 0, "sol_kept": 0,
         "sol_wrong": 0, "sol_none": 0, "new_in_scope": sum(1 for x in new if x["z"]["in_scope"]), "new_not_in_old": 0}
    used = set()
    for t in sorted(T, key=lambda t: t["pid"]):
        g = tuple(t["grid"]) if t["grid"] else None
        on = [x for x in new if g in x["grids"]]  # several grids may share a page: same id, then same size
        # several grids may share a page: same size first (an old id names a leaf of either scan, so the same id
        # can be another puzzle on the other scan's leaf: GAMES Oct. 1982 L030b), then same id
        size_ok = lambda x: t["size"] and x["z"].get("size") in (t["size"], t["size"].split("x"))
        hit = next((x for x in on if size_ok(x) and x["z"]["pid"] == t["pid"]), None) or             next((x for x in on if size_ok(x)), None) or             next((x for x in on if x["z"]["pid"] == t["pid"]), None) or (on[0] if on else None)
        if hit is None:
            missed.append({"text": f"{t['pid']} {t['title']!r} ({t['grade'] or t['status']}) not found",
                           "link": f"/review/count/?pub=games&issue={t['issue']}"})
            rows.append([t["pid"], t["title"], t["grade"] or "", "MISSED", "", ""])
            continue
        n["found"] += 1
        used.add(hit["z"]["pid"])
        pid = hit["z"]["pid"]
        tc = {norm(*c) for c in t["clue_pages"]}
        nc = clue_set(hit["pj"], [tuple(t["grid"])])
        clue = ""
        if hit["z"]["in_scope"] and nc:
            n["clue_compared"] += 1
            if nc != {norm(*c) for c in t["clue_pages_raw"]}:
                n["clue_wrong_raw"] += 1  # against the old links as they were, before the corrections
            if nc != tc:
                n["clue_wrong"] += 1
                clue = "differs"
                clue_wrong.append({**link(pid), "text": f"{t['pid']} {t['title']!r}: old {sorted(map(str, tc))}, harvest {sorted(map(str, nc))}"})
            else:
                clue = "same"
        elif hit["z"]["in_scope"]:
            clue = "no clue link (" + hit["z"]["state"] + ")"
        sol = ""
        if t["solution"] and not hit["z"]["in_scope"]:
            sol = "out of scope (not paired)"
        elif t["solution"] and hit["kept"]:
            n["sol_kept"] += 1
            sol = "left out: a slice 1-2 folder, not paired by the harvest"
        elif t["solution"]:
            n["sol_truth"] += 1
            ts = norm(*t["solution"])
            sp = [p for p in hit["pj"].get("pages", []) if p["role"] == "solution"]
            cands = (hit["pj"].get("located_by") or {}).get("solution_candidates") or []
            if sp and norm(sp[0]["scan"], sp[0]["leaf"]) == ts:
                n["sol_right"] += 1
                sol = "same"
            elif any(norm(c["scan"], c["leaf"]) == ts for c in cands):
                n["sol_choose"] += 1
                sol = "to choose"
            elif sp:
                n["sol_wrong"] += 1
                sol = "differs"
                sol_wrong.append({**link(pid), "text": f"{t['pid']}: old {ts}, harvest {norm(sp[0]['scan'], sp[0]['leaf'])}"})
            else:
                n["sol_none"] += 1
                sol = "none"
                sol_wrong.append({**link(pid), "text": f"{t['pid']}: old {ts}, harvest none ({'; '.join(hit['pj'].get('held') or [])})"})
        rows.append([t["pid"], t["title"], t["grade"] or "", {"text": pid, "link": f"/review/puzzle/?p={pid}"}, clue, sol])
    extra = [x for x in new if x["z"]["in_scope"] and x["z"]["pid"] not in used]
    n["new_not_in_old"] = len(extra)
    pct = lambda a, b: f"{a} of {b} ({100 * a / b:.1f}%)" if b else "n/a"
    rows_c, tot = cost_rows(repo, run, issues)
    # recall of what was printed: the owner's marks on the count issues (count page), once every page is marked
    from blitz.harvest import views as V
    to_count = V.count_issues(repo)
    rec = {"marked": 0, "found": 0, "issues_done": [], "issues_open": []}
    for ci in to_count:
        cd = V.count_data(repo, ci) if (repo / "issues" / ci / "pages.json").exists() else {"pages": [], "fully_marked": False}
        if not cd.get("fully_marked"):
            rec["issues_open"].append(ci)
            continue
        rec["issues_done"].append(ci)
        ct = jload(repo / "issues" / ci / "count.json") or {}
        main_of = {}  # a puzzle found on the other scan is on its twin's main-scan page
        for z in ct.get("puzzles", []):
            pg_ = z["page"] if z["page"].startswith("s0-") else next((t.rsplit("-g", 1)[0] for t in z.get("twins") or []
                                                                       if t.startswith("s0-")), z["page"])
            if z["kind"] in ("crossword", "cryptic", "diagramless"):
                main_of[pg_] = main_of.get(pg_, 0) + 1
        for pid_, m in cd["marks"].items():
            if m.get("crosswords"):
                rec["marked"] += m["crosswords"]
                rec["found"] += min(m["crosswords"], main_of.get(pid_, 0))
    recall_done = to_count and not rec["issues_open"]
    recall = rec["found"] / rec["marked"] if recall_done and rec["marked"] else None
    # outs and not-puzzles: doubts until a person confirms them on the count page
    ex = [{**x, "issue": i} for i in sorted(mapped) for x in V.exclusions(repo, i)]
    ex_open = [x for x in ex if not x["confirmed"]]
    # truth corrections: each confirmed (or disputed) by a person after the puzzle's proof page
    dec = [d for d in V.decisions(repo) if d.get("what") == "truth correction confirmed"]
    corr = []
    for t in sorted(T, key=lambda t: t["pid"]):
        for c in t["corrections"]:
            val = json.loads(c["value"]) if c["value"] else None
            d = [x for x in dec if x["pid"] == t["pid"] and x["field"] == c["field"] and x.get("value") == val]
            corr.append({**link(t["pid"]), "text": f"{t['pid']} {c['field']} {c['value']}: {c['why']}",
                         "confirm": {"pid": t["pid"], "field": c["field"], "value": val},
                         "state": ("confirmed" if d[-1]["agree"] else "disputed") if d else "not confirmed"})
    cw = n["clue_wrong"] / n["clue_compared"] if n["clue_compared"] else None
    fr = n["found"] / n["truth"] if n["truth"] else None
    n_conf = sum(1 for c in corr if c["state"] == "confirmed")
    return {
        "format": "harvest-results/1", "publication": "games", "title": "GAMES 1980-82: links against the old run",
        "made": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "scope": f"{len(mapped)} issues mapped; truth: the old run's links after xword-ocr #88, scored before and after "
                 f"design/rethink-slice3/games-truth-corrections.tsv ({len(corr)} corrections, {n_conf} confirmed by a person)",
        "summary": (f"Agreement with the old run: {pct(n['found'], n['truth'])} of its puzzles found. "
                    f"Clue pages differ on {pct(n['clue_wrong_raw'], n['clue_compared'])} against the old links as they were, "
                    f"{pct(n['clue_wrong'], n['clue_compared'])} after the {len(corr)} corrections ({n_conf} confirmed). "
                    f"Solution page the same on {pct(n['sol_right'], n['sol_truth'])} (+{n['sol_choose']} for readers to choose), "
                    f"in-sample: pattern_fit \"named\" was chosen after the first, blind run, which had 48 of 71. "
                    f"{n['new_not_in_old']} puzzles in scope the old run did not have. Recall of what was printed: "
                    + (f"{pct(rec['found'], rec['marked'])} on the counted issues" if recall is not None
                       else f"not measured until {', '.join(rec['issues_open'])} are marked on the count page")
                    + f". Left out of the count: {len(ex)} outs and not-puzzles, {len(ex_open)} still doubts (unconfirmed)."),
        "stop_conditions": [
            stop("puzzles found below 95%", pct(rec["found"], rec["marked"]) if recall is not None else "not measured",
                 "< 95%", None if recall is None else recall < 0.95,
                 "recall of what was printed, from the owner's marks on " + ", ".join(to_count)
                 + ("" if recall is not None else f"; waiting for every page of {', '.join(rec['issues_open'])} to be marked")),
            {**stop("wrong clue page linked over 2%", f"{pct(n['clue_wrong'], n['clue_compared'])} after the corrections; "
                    f"{pct(n['clue_wrong_raw'], n['clue_compared'])} before", "> 2%",
                    # the verdict stands on the corrections only once a person has confirmed every one
                    (None if cw is None else cw > 0.02) if n_conf == len(corr) else
                    (True if n["clue_wrong_raw"] / n["clue_compared"] > 0.02 and cw > 0.02 else None),
                    f"against the old links with {len(corr)} corrections, {n_conf} confirmed by a person (the list below)"),
             **({} if n_conf == len(corr) else
                {"state": f"waits: {'not met' if cw <= 0.02 else 'met'} with the corrections, "
                          f"{'met' if n['clue_wrong_raw'] / n['clue_compared'] > 0.02 else 'not met'} without; confirm them"})},
            stop("fewer Collegian keys right than the old matcher", "see the Collegian", "", None, ""),
        ],
        "tables": [
            {"title": "Scores", "columns": ["measure", "value"],
             "rows": [["recall of what was printed (count page marks)", pct(rec["found"], rec["marked"]) if recall is not None else "not measured"],
                      ["agreement with the old run: its puzzles found", pct(n["found"], n["truth"])],
                      ["clue pages differ, against the old links as they were", pct(n["clue_wrong_raw"], n["clue_compared"])],
                      ["clue pages differ, after the corrections", pct(n["clue_wrong"], n["clue_compared"])],
                      ["solution page the same (in-sample; the first, blind run: 48 of 71)", pct(n["sol_right"], n["sol_truth"])],
                      ["solutions left out: slice 1-2 folders the harvest does not pair", n["sol_kept"]],
                      ["left out of the count (outs, not-puzzles)", len(ex)],
                      ["  of them, doubts until confirmed", len(ex_open)],
                      ["solution for readers to choose (old one among them)", n["sol_choose"]],
                      ["solution differs", n["sol_wrong"]], ["no solution paired", n["sol_none"]],
                      ["harvest puzzles in scope", n["new_in_scope"]], ["in scope, not in the old run", n["new_not_in_old"]]]},
            cost_table(rows_c, tot),
            {"title": "Per puzzle (old run)", "columns": ["old pid", "title", "old grade", "harvest", "clue pages", "solution"], "rows": rows},
        ],
        "lists": [{"title": "Truth corrections (confirm each after its proof page)", "items": corr,
                   "note": "Each changes the old links the harvest is scored against. Open the puzzle's proof page, then confirm or say it is wrong; "
                           "the decision is recorded in harvest/decisions.jsonl with your name."},
                  {"title": "Issues with outs and not-puzzles to confirm (the count page)",
                   "items": [{"text": f"{i}: {sum(1 for x in ex_open if x['issue'] == i)} of {sum(1 for x in ex if x['issue'] == i)} to confirm",
                              "link": f"/review/count/?pub=games&issue={i}"} for i in sorted({x["issue"] for x in ex_open})]},
                  {"title": "Old puzzles not found", "items": missed},
                  {"title": "The old run's not-a-crossword items (not counted as puzzles to find)",
                   "items": [{"text": f"{t['pid']} {t['size']}: the map called the grids on its page "
                                      + "; ".join(kinds.get(tuple(t["grid"]), ["nothing"]))} for t in nac]},
                  {"title": "Clue pages that differ", "items": clue_wrong},
                  {"title": "Solutions that differ or are missing", "items": sol_wrong},
                  {"title": "In scope, not in the old run",
                   "items": [{**link(x['z']['pid']), "text": f"{x['z']['pid']} {x['z'].get('title') or ''!r} ({x['z']['kind']}, {x['z']['state']})"} for x in extra]}],
        "counts": n,
    }


def side_by_side(r: dict, first: dict, re: dict) -> None:
    """A re-score beside the first score: the same dates, the same truth, one rule changed."""
    f, n = first["counts"], r["counts"]
    pct = lambda a, b: f"{a} of {b} ({100 * a / b:.1f}%)" if b else "n/a"
    mins = lambda sec: f"{sec / 60:.0f} min" if sec else ""
    r["tables"].insert(0, {
        "title": "The first score and the re-score",
        "note": f"One change between them: {re.get('change', '')}. The same 100 dates, the same truth, pairing blind "
                f"(--no-pins); no other rule, threshold, era rule or tie-break changed. The first score was {first.get('made', '')[:10]}.",
        "columns": ["measure", "first score", "re-score", "old matcher"],
        "rows": [["keys paired right", pct(f["key_new"], f["key_truth"]), pct(n["key_new"], n["key_truth"]), pct(n["key_old"], n["key_truth"])],
                 ["readers choose (the right key among them)", f["key_new_choose"], n["key_new_choose"], ""],
                 ["false pairings on no-key dates", pct(f["nokey_new_false"], f["nokey"]), pct(n["nokey_new_false"], n["nokey"]),
                  pct(n["nokey_old_false"], n["nokey"])],
                 ["crossword pages found", pct(f["found_new"], f["found_truth"]), pct(n["found_new"], n["found_truth"]), ""],
                 ["pairing wall clock", re.get("first_pair", ""), mins(re.get("pair_seconds")), ""],
                 ["whole-page key fits", re.get("first_fits", ""), re.get("fits", ""), ""],
                 ["model tokens for pairing", 0, 0, ""]]})
    verdict = "still fewer than" if n["key_new"] < n["key_old"] else "at least as many as"
    r["summary"] = (f"Re-score ({re.get('change', '')}): keys paired right {n['key_new']} (first score {f['key_new']}), "
                    f"{verdict} the old matcher's {n['key_old']}; false pairings {n['nokey_new_false']} (first {f['nokey_new_false']}). "
                    + r["summary"])
    r["scope"] += f"; re-score of {first.get('made', '')[:10]}'s with {re.get('change', '')}"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("pub", choices=["collegian", "games"])
    ap.add_argument("repo")
    ap.add_argument("out")
    ap.add_argument("--run", required=True)
    ap.add_argument("--dates", default=str(HERE / "collegian-dates.tsv"))
    ap.add_argument("--issues-file")
    ap.add_argument("--first", help="collegian: the first score's results.json, shown beside this one (a re-score)")
    ap.add_argument("--rescore", help="collegian: what changed for the re-score, and its pairing's wall clock, as JSON "
                                      '{"change": ..., "pair_seconds": ..., "fits": ..., "first_pair": ...}')
    a = ap.parse_args()
    repo, run = Path(a.repo), Path(a.run)
    if a.pub == "collegian":
        r = collegian(repo, run, Path(a.dates))
        if a.first:
            side_by_side(r, json.loads(Path(a.first).read_text(encoding="utf-8")), json.loads(a.rescore or "{}"))
    else:
        issues = [l.split("\t")[0] for l in Path(a.issues_file).read_text(encoding="utf-8").splitlines() if l[:4].isdigit()]
        r = games(repo, run, issues)
    Path(a.out).write_text(json.dumps(r, indent=1, ensure_ascii=False), encoding="utf-8")
    print(r["summary"])
    for s in r["stop_conditions"]:
        print(f"  {s['rule']}: {s['value']} -> {'STOP' if s['met'] else ('ok' if s['met'] is False else s.get('state', 'not measured'))}")


if __name__ == "__main__":
    main()
