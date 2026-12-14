"""`blitz puzzle <step> <folders...>`: the run for one puzzle (design/rethink.md; formats/puzzle-folder.md).

Moved here from src/blitz/cli.py in rethink slice 5 (the section 5 sort): the run's own commands live beside its
steps, as the harvest's do (src/blitz/harvest/cli.py).

    locate      puzzle.json from the old run's records (slice 1)
    read        a blind reader's task folder (images, task.txt, READ.md); collect: its files into readings/N.*
    compare, trace, adjudicate, checks, decide
    ship        settled puzzles into xd/, provenance.jsonl, their editions and shipped.tsv (run/ship.py); the site's
                calls are taken in first, and a puzzle with new calls is decided again
    results     the results page's record, results/<pub>.json (run/results.py)
    audit-sample  draw a batch's audit: random clue lines and grids of its shipped puzzles and their headers, seed recorded (run/audit.py)
    serve       the puzzle page, the call and the results page on a local server; site-files: their files for R2
    site-upload  a site-files folder to R2, its puzzles/index.json and results/index.json merged with the bucket's (run/upload.py)
    take-calls  the site's calls into each puzzle's calls.jsonl
    take-rules  the owner's answers to proposed publication rules (the live results page) into rules/run.json; give the publication repo
    record-call  a person's call relayed from chat into calls.jsonl, as the call page records it (run/calls.py relay)
    audit-how   record how the auditor checked a part (--value grids --choice "spot check" --said --source)
    audit-name  record another name (or --account, a site account) as an audit's auditor's, with --source (run/audit.py)
    attribute   name the person who made unnamed rows of the local calls file, by appending a row (run/calls.py)
"""
from __future__ import annotations

from pathlib import Path

STEPS = ["locate", "read", "collect", "compare", "trace", "adjudicate", "checks", "decide", "ship", "withdraw", "results",
         "audit-sample", "serve", "site-files", "site-upload", "take-calls", "take-rules", "record-call", "attribute", "audit-name", "audit-how"]


def add_parser(sub, fn) -> None:
    q = sub.add_parser("puzzle", help="the run for one puzzle (formats/puzzle-folder.md): locate, read, collect, compare, trace, "
                                      "adjudicate, checks, decide, ship, results; serve, site-files, site-upload, take-calls")
    q.add_argument("step", choices=STEPS,
                   help="ship: settled puzzles into xd/ and their editions (calls taken in first); results: the results "
                        "page's record; serve: the puzzle page, the call and the results page on a local server; "
                        "site-files: their files for R2; take-calls: the site's calls into each puzzle's calls.jsonl")
    q.add_argument("folders", nargs="+", help="puzzle folders (puzzles/<pid>/ in the publication repo); results: the publication repo")
    q.add_argument("--packet", help="locate: the old run's proof packet of the puzzle")
    q.add_argument("--pid", help="locate: the puzzle's id (default: the folder's name)")
    q.add_argument("--pub", default="", help="locate (default games), ship: the publication")
    q.add_argument("--batch", help="locate: a batch the puzzle is in; ship: the batch a first ship goes in (default: the "
                                   "batch file under batches/ that lists it, else puzzle.json's first batch)")
    q.add_argument("--task", help="read, collect, adjudicate: the task folder")
    q.add_argument("--reading", type=int, help="collect: the reading's number")
    q.add_argument("--model", help="collect, adjudicate --collect: the model that did the work")
    q.add_argument("--role", default="reader", choices=["reader", "extra"], help="collect: reader (votes) or extra (compared, no vote)")
    q.add_argument("--tokens", type=int, help="collect: tokens the agent used")
    q.add_argument("--seconds", type=float, help="collect: the agent's wall-clock seconds")
    q.add_argument("--collect", action="store_true", help="adjudicate: read the adjudicator's answers.tsv")
    q.add_argument("--supersedes", type=int, help="collect: a re-read takes this voting reading's place")
    q.add_argument("--force", action="store_true", help="locate: replace an existing puzzle.json (its log is kept); site-upload: send every file, even those the bucket has")
    q.add_argument("--records", help="the publication's pipeline/ia stage records (default: <folder>/../../pipeline/ia)")
    q.add_argument("--xword-ocr", help="trace: the checkout of the pinned xword-ocr (default $XWORD_OCR, else "
                                       "~/Projects/xword-ocr; it must be the release src/blitz/toolset.py pins)")
    q.add_argument("--store", help="xword-ocr's artifact store (default: the artifacts folder beside --cache, "
                                   "~/Projects/xword-ocr/.cache/artifacts with the default cache)")
    q.add_argument("--cache", help="the page images, <scan>/leafNNNN.jpg (default ~/Projects/xword-ocr/.cache/ia)")
    q.add_argument("--port", type=int, default=8765, help="serve: the local port")
    q.add_argument("--calls-file", help="serve: the local file standing in for the site's calls table (default "
                                        "~/.blitz-local/calls.jsonl); take-calls, ship: take from that file, not the site")
    q.add_argument("--no-calls", action="store_true", help="ship: take no calls in first (say so: the site may hold calls)")
    q.add_argument("--dry-run", action="store_true", help="ship: say what would ship and how its xd would differ; write nothing; site-upload: merge and count, send nothing")
    q.add_argument("--reform", action="store_true", help="ship: ship a published puzzle again when only the form code's "
                   "output changed (form drift); the diff goes to its log. Without it, such a re-ship is refused")
    q.add_argument("--allow-dirty", action="store_true", help="ship: ship from a blitz checkout with uncommitted changes "
                   "(its stamp then names no commit the code is in: for tests only)")
    q.add_argument("--out", help="site-files: the folder to write, laid out as the R2 bucket (puzzles/, results/)")
    q.add_argument("--local-ok", action="store_true", help="take-calls, ship: take rows from the local stand-in, recorded as "
                                                          "a local test's (or --agent's): they settle nothing")
    q.add_argument("--withdraw-published", action="store_true", help="withdraw: take out a puzzle whose edition row is published "
                   "(refused without it)")
    q.add_argument("--person", help="withdraw: who decided it (recorded as the withdrawal's by); take-calls --local-ok: the person who made the local server's check-mode marks "
                                    "(right and wrong, via check: the owner's audit on the local server; without it, the puzzle's audit auditor); only those rows "
                                    "are recorded as that person's, every other local row stays a local test's")
    q.add_argument("--seed", type=int, help="audit-sample: a chosen seed (recorded as chosen); by default the seed is derived "
                                            "from the batch id and the population's sha, so no one chooses it")
    q.add_argument("--auditor", help="audit-sample: the person whose check-mode marks are scored (name or site account); "
                                     "other people's marks are shown apart, never scored")
    q.add_argument("--value", help="record-call: the value called (clue:D15, grid, header:Title, ...)")
    q.add_argument("--choice", help="record-call: reading, typed, cannot tell, misprint, wrong")
    q.add_argument("--said", help="record-call: the person's own words, kept as the call's note")
    q.add_argument("--source", help="record-call: where the words were said, e.g. \"owner, in chat with the PM session, 2026-12-08\"")
    q.add_argument("--name", help="audit-name: the other name the auditor marks under")
    q.add_argument("--account", help="audit-name: a site account (signed-in user id) whose marks are the auditor's")
    q.add_argument("--ids", help="attribute: the unnamed rows' ids in --calls-file, e.g. 1,2,3")
    q.add_argument("--why", help="withdraw: why the shipped puzzle is taken out (provenance and its log keep it); attribute: why the rows are that person's; audit-sample --again: why the sample is redrawn (recorded with the sample it replaces)")
    q.add_argument("--lines", type=int, default=600, help="audit-sample: clue lines to draw")
    q.add_argument("--grids", type=int, default=10, help="audit-sample: grids to draw")
    q.add_argument("--again", action="store_true", help="audit-sample: draw anew over a sample already drawn")
    q.add_argument("--agent", help="take-calls --local-ok: the agent that made the local rows (recorded as kind agent)")
    q.add_argument("--recover", action="store_true", help="site-upload: give back index entries to folders on the bucket "
                                                          "that no index lists (made from the bucket's copy, marked recovered)")
    q.add_argument("--drop", action="append", help="site-upload: a puzzle id to take out of the site's index (repeatable)")
    q.add_argument("--harvest", action="append", help="serve: a publication repo whose count page, harvest results and run "
                                                      "results to serve too (/review/count/, /review/results/); repeatable")
    q.set_defaults(fn=fn)


def _take_calls(a, dirs: dict[str, Path]) -> dict:
    """The site's calls (or the local file's) into each folder's calls.jsonl: {taken: {pid: n}, values: {pid: [ids]},
    already, refused, elsewhere, source}."""
    from . import calls as C
    rows, source = ((C.local_rows(Path(a.calls_file)), C.local_source(Path(a.calls_file))) if a.calls_file else C.site_rows())
    res = {"taken": {}, "values": {}, "already": 0, "refused": [], "pending": [], "source": source}
    for root in {d.parent for d in dirs.values()}:
        mine = [x for x in rows if x.get("pid") in dirs and dirs[x["pid"]].parent == root]
        before = {pid: len(C.read(dirs[pid])) for pid in {x["pid"] for x in mine}}
        r = C.take_in(root, mine, source, local_ok=a.local_ok, agent=a.agent or "", person=getattr(a, "person", "") or "")
        res["taken"].update(r["taken"])
        for pid in r["taken"]:
            # an audit mark (`right`, check mode) reopens nothing; every other call does
            res["values"][pid] = [c["value"] for c in C.read(dirs[pid])[before[pid]:] if c.get("choice") != "right"]
        res["already"] += r["already"]
        res["refused"] += r["refused"]
        res["pending"] += r.get("pending", [])
    res["elsewhere"] = sorted({str(x.get("pid")) for x in rows if x.get("pid") not in dirs})
    return res


def _print_taken(res: dict, dirs: dict[str, Path], hint: bool = True) -> None:
    print(f"{res['source']}: {sum(res['taken'].values())} call(s) taken in, {res['already']} taken before, "
          f"{len(res['refused'])} refused, {len(res.get('pending', []))} left pending, {len(res['elsewhere'])} puzzle(s) with calls not in the folders given"
          + (f" ({', '.join(res['elsewhere'][:8])})" if res["elsewhere"] else ""))
    for pid, n in res["taken"].items():
        print(f"  {pid}: {n}" + (f": remake it with  blitz puzzle decide {dirs[pid]}" if hint else ""))
    for pid, i, why in res["refused"]:
        print(f"  refused: {pid} row {i}: {why}")
    for pid, i, why in res.get("pending", [])[:20]:
        print(f"  pending: {pid} row {i}: {why}")


def _batch_of(repo: Path, pid: str) -> str:
    """The batch file (batches/<name>.tsv) that lists the puzzle, if exactly one does."""
    from . import results as RS
    names = [b for b, pids in RS.batches(repo).items() if pid in pids]
    return names[0] if len(names) == 1 else ""


def cmd_ship(a, dirs: dict[str, Path]) -> None:
    from . import decide, ship as SH
    from . import folder as F
    stamp = SH.blitz_version()
    if stamp.endswith(".dirty") and not (a.dry_run or a.allow_dirty):
        raise SystemExit(f"ship: blitz has uncommitted changes ({stamp}): commit them first, so the ship's stamp names "
                         "the code that shipped (or --allow-dirty, for tests)")
    if a.no_calls:
        print("calls: none taken in (--no-calls): calls made on the site since the last take-in are not seen")
    else:
        res = _take_calls(a, dirs)
        _print_taken(res, dirs, hint=False)
        for pid, values in res["values"].items():
            d = dirs[pid]
            if values:
                SH.reopen(d, values)
            if (F.load(d, "puzzle.json") or {}).get("state") in ("held", "out", "counted", "located"):
                continue
            try:
                o = decide.run(d)
                print(f"  {pid}: decided again: {o['decision']}" + (f" ({o['grade']})" if o["grade"] else ""))
            except (decide.Stale, FileNotFoundError) as e:
                print(f"  {pid}: not decided again: {e}")
    counts: dict[str, int] = {}
    for pid, d in sorted(dirs.items()):
        repo = d.resolve().parents[1]
        r = SH.ship(d, repo, a.batch or _batch_of(repo, pid), a.pub, dry_run=a.dry_run, reform=a.reform)
        counts[r["status"]] = counts.get(r["status"], 0) + 1
        if r["status"] == "refused":
            print(f"{pid}: not shipped: {r['why']}")
            continue
        print(f"{pid}: {r['status']}" + (f" as {r['xdid']} ({r.get('xdid_from', '')}), batch {r.get('batch', '')}" if r["status"] != "unchanged" else f" ({r['xdid']})"))
        if r.get("edition"):
            print(f"  edition {r['edition']['status']}" + (f" ({', '.join(r['edition']['kinds'])})" if r["edition"].get("kinds") else "")
                  + f"; shipped.tsv {r['manifest']['status']}" + (f": {r['manifest']['why']}" if r["manifest"].get("why") else ""))
        if a.dry_run and r.get("before") is not None and r["before"] != r["text"]:
            print(f"  xd/{r['xdid']}.xd would change")
    print(", ".join(f"{n} {k}" for k, n in sorted(counts.items())) + (" (dry run: nothing written)" if a.dry_run else ""))


def main(a) -> None:
    """Each step on each folder named (a batch is a loop)."""
    from . import adjudicate, checks, compare, decide, locate, read, trace
    from . import folder as F

    home = Path.home() / "Projects" / "xword-ocr" / ".cache"
    cache = Path(a.cache or home / "ia")
    store = trace.store_for(cache, a.store)   # beside the cache unless given, as blitz drive's
    if a.step == "record-call":
        from . import calls as C, decide as D
        if not (a.value and a.choice and a.person and a.source and a.said):
            raise SystemExit("record-call needs --value, --choice, --person, --source and --said (the person's words)")
        for d in map(Path, a.folders):
            r = C.relay(d, a.value, a.choice, a.person, a.source, a.said, reading=a.reading)
            if r["refused"]:
                raise SystemExit(f"{d.name}: refused: {r['refused']}")
            out = D.run(d)
            print(f"{d.name}: {a.value} {a.choice} by {a.person} recorded; decide: {out['decision']}"
                  + (f" ({'; '.join(out['held'] + out['waits'])})" if out["decision"] != "ship" else f" ({out['grade']})"))
        return
    if a.step == "withdraw":
        from . import ship as SH
        if not a.why:
            raise SystemExit("withdraw needs --why")
        for d in map(Path, a.folders):
            r = SH.withdraw(d, d.resolve().parents[1], a.why, a.pub, by=a.person or "", published=a.withdraw_published)
            print(f"{d.name}: {r['status']}" + (f": {r['why']}" if r["status"] != "withdrawn" else f" ({r['xdid']})"))
        return
    if a.step == "audit-how":
        from . import audit as AU
        for repo in map(Path, a.folders):
            print(f"{repo}: {a.batch}: recorded: {AU.add_how(repo, a.batch or '', a.value or '', a.choice or '', a.said or '', a.source or '')}")
        return
    if a.step == "audit-name":
        from . import audit as AU
        if not a.batch or not a.source or not (a.name or a.account):
            raise SystemExit("audit-name needs --batch, --source and --name or --account")
        for repo in map(Path, a.folders):
            out = AU.add_name(repo, a.batch, a.account or a.name, a.source, account=bool(a.account))
            print(f"{repo}: {a.batch}: " + ("recorded" if out["changed"] else "already recorded") + f": {out}")
        return
    if a.step == "attribute":
        from . import calls as C
        if not a.calls_file:
            raise SystemExit("attribute needs --calls-file")
        for r in C.attribute_local(Path(a.calls_file), [int(x) for x in (a.ids or "").split(",") if x.strip()],
                                   a.person or "", a.why or ""):
            print(f"{a.calls_file}: row {r['id']}: rows {r['ids']} of {r['pid']} are {r['who']}'s ({r['note']})")
        return
    if a.step == "audit-sample":
        from . import audit as AU, results as RS
        if not a.batch or not a.auditor:
            raise SystemExit("audit-sample needs --batch and --auditor (whose marks are scored)")
        for repo in map(Path, a.folders):
            pids = RS.batches(repo).get(a.batch)
            if pids is None:
                raise SystemExit(f"{repo}: no batches/{a.batch}.tsv")
            out = AU.draw(repo, a.batch, pids, a.seed, a.lines, a.grids, again=a.again, auditor=a.auditor,
                          why=a.why or "")
            print(f"{repo}: {out['path']}: seed {out['seed']}, drawn {out['drawn']}" + ("" if out["changed"] else " (unchanged)"))
        return
    if a.step == "take-rules":
        from . import decide as D
        from .. import ship as SH
        import json as _json
        rows, source = D.rule_decision_rows()
        for repo in map(Path, a.folders):
            pub = _json.loads((repo / "rules" / "harvest.json").read_text(encoding="utf-8")).get("publication", "")
            owners = SH.rule_of(repo).owner_ids
            if not owners:
                print(f"{repo}: fixes/ship-rule.json lists no owner_ids: no answer on the results page can count until the "
                      "owner's account id is added there")
            out = D.take_rule_decisions(repo, rows, source, owners, pub)
            print(f"{repo}: {source}: {len(out['taken'])} answer(s) taken into rules/run.json, {out['already']} taken before, "
                  f"{len(out['refused'])} refused")
            for name, key in out["taken"]:
                print(f"  {name}: {key}: remake its puzzles with  blitz puzzle decide")
            for name, why in out["refused"]:
                print(f"  refused: {name}: {why}")
        return
    if a.step == "results":
        from . import results as RS
        for repo in map(Path, a.folders):
            out = RS.write(repo)
            print(f"{repo}: {out['path']}: " + "; ".join(f"{b['batch']}: {b['line']}" for b in out["batches"]))
        return
    if a.step == "site-upload":
        from . import upload as U
        for root in map(Path, a.folders):
            res = U.main(root, force=a.force, dry_run=a.dry_run, recover=a.recover, drop=tuple(a.drop or ()))
            for line in res["says"]:
                print(line)
            print(f"{root}: {res['files']} files; " + (res["summary"] if res["uploaded"] is not None
                                                        else f"{res['on_bucket']} already on the bucket (dry run: nothing sent)"))
        return
    if a.step in ("serve", "site-files", "take-calls", "ship"):
        from . import serve as S
        dirs = S.puzzle_dirs([Path(x) for x in a.folders])
        if a.step == "serve":
            S.serve(dirs, cache, Path(a.calls_file or Path.home() / ".blitz-local" / "calls.jsonl"), a.port,
                    [Path(h) for h in (a.harvest or [])])
        elif a.step == "site-files":
            if not a.out:
                raise SystemExit("site-files needs --out <folder>")
            print(S.bundle(dirs, cache, Path(a.out), [Path(h) for h in (a.harvest or [])]))
        elif a.step == "ship":
            cmd_ship(a, dirs)
        else:
            _print_taken(_take_calls(a, dirs), dirs)
        return
    for d in map(Path, a.folders):
        records = Path(a.records) if a.records else d.resolve().parents[1] / "pipeline" / "ia"
        if a.step == "locate":
            was = F.load(d, "puzzle.json")
            if was is not None and not a.force:
                raise SystemExit(f"{d}: puzzle.json exists (state {was.get('state')}); locate --force replaces it, keeping its log")
            p = locate.from_packet(Path(a.packet), a.pid or d.name, a.pub or "games", records, store, a.batch or "")
            d.mkdir(parents=True, exist_ok=True)
            if was is not None:
                p["log"] = (was.get("log") or []) + [{"at": F.now(), "step": "locate", "tool": F.TOOL,
                    "says": f"--force: replaced puzzle.json (it was {was.get('state')}"
                            + (f", decision {was['decision'].get('decision')}" if isinstance(was.get("decision"), dict) else "")
                            + f", {len(was.get('pages') or [])} pages)"}] + p.get("log", [])
            F.save(d, "puzzle.json", p)
            print(f"{d}: located, {len(p['pages'])} pages")
        elif a.step == "read":
            info = read.prepare(d, Path(a.task), cache)
            print(f"{a.task}: {len(info['pages'])} pages, rules {info['rules']}")
        elif a.step == "collect":
            m = read.collect(d, Path(a.task), a.reading, a.model, a.tokens, a.seconds, a.role, supersedes=a.supersedes)
            print(f"{d}: reading {m['reading']} by {m['model']}")
        elif a.step == "compare":
            c = compare.run(d)["counts"]
            print(f"{d.name}: {c['agreed']} of {c['values']} values agreed, {c['differ']} differ")
        elif a.step == "trace":
            c = trace.run(d, records, store, cache, a.xword_ocr)["counts"]
            print(f"{d.name}: clues {c['clues']}, headers {c['headers']}, squares {c['squares']}")
        elif a.step == "adjudicate":
            if a.collect:
                print(f"{d.name}: {adjudicate.collect(d, Path(a.task), a.model, a.tokens, a.seconds)}")
            else:
                print(f"{d.name}: {adjudicate.prepare(d, Path(a.task), cache)}")
        elif a.step == "checks":
            c = checks.run(d)
            print(f"{d.name}: {c['passed']} passed, {c['failed']} failed, {c['skipped']} skipped")
        elif a.step == "decide":
            o = decide.run(d)
            print(f"{d.name}: {o['decision']}" + (f" ({o['grade']})" if o["grade"] else ""))
            for w in o["held"] + o["waits"][:20]:
                print(f"  {w}")
