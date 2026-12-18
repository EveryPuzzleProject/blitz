"""blitz: one command for a blitz run, from claiming puzzles to sending reviews.

    blitz doctor                         is everything set up?
    blitz start 3 [judge|games]          claim puzzles, download them, write text.md
          [--hand] [--model M] [--list-me]
    blitz status                         this run's puzzles and where each one is
    blitz instructions [pub]             how to review (for Claude, or you)
    blitz sheets <puzzle> <targets...>   crops of the scan on contact sheets
    blitz finish <puzzle>                draft.json -> review.json
    blitz submit <puzzle>                send a review to your pull request
    blitz watch [folder]                 a live page of the reviews as they happen
    blitz feedback [folder]              what reviewers said the tools got wrong
    blitz decisions [folder] [-o FILE]   your accept/reject decisions from the watch page, for import
    blitz drop                           forget this run (claims expire after 48 hours)

The public review site (helpers check agents' reviews in the browser; see site/README.md):
    blitz site-build                     write docs/review/ (the page, served by GitHub Pages)
    blitz site-publish <folder>          put a folder's reviewed puzzles on the site
    blitz site-publish-batch <name> [--watch URL] [--dry-run]
                                         the batch page's records for /review/batch/: a snapshot of a
                                         running watch's batch (its current run), then to the site
    blitz site-import [-o FILE] [--agreed]  what helpers decided, for xword-ocr (0.x) import-reviews --decisions
    blitz sync <pub> <folder> [--go] [--commit]  the site's work into the record: import, relink, sign off,
                                         sync; stops on surprises (dry run without --go)
    blitz checkup [folder] [--all]       grade each reviewed puzzle: check closely / worth a look / looks clean
    blitz site-status                    how many helpers checked each puzzle, and where they disagree
    blitz site-sync <repo> [--dry-run]   what a publication repo's main says, as committed, to the review site: its
                                         results page and each batch's ship record (the workflow on a push to main)
    blitz site-close <puzzle...>         take puzzles off the site
    blitz check-format <folder...> [--lines] [--notes] [--artifacts <store>]
                                         check proof packets and xd files against formats/ (reads files only)
    blitz key-squares <folder> --pub P  the key squares worth a glance, for /review/squares/ (site-publish puts them up)
    blitz hand-packets <hand-read dir> --pages DIR --dest DIR
                                         proof packets from puzzles read by hand from the scan (an xd and its
                                         boxes file each), for site-publish like any other
    blitz site-retire-batch <name>       take a whole batch off the site: its puzzles closed, the batch page's entry gone

Shipping a batch (design/ship.md):
    blitz ship <pub> --proof <run's proof packets> [--batch NAME] [--write] [--ai-ready off|both|either] [--ship-grades ...]
                                         the batch's reviewed puzzles into ../<pub>/xd/ under the ship rule: which
                                         are shipped, shippable and held, and why (dry run without --write)
                                         --backfill-records: edit records for puzzles shipped before ship kept them
                                         --record / --snapshot DIR / --publish: the batch's ship record alone (every
                                         puzzle's queue: what the batch page asks of people), shipping nothing
    blitz ship-export <pub> --dest DIR   the gxd export of what's shipped, as files (nothing is sent anywhere)
    blitz edition-check <pub>            mechanical checks over every published edition, as one pass
    blitz scan-audit <pub>               a model's look at the scan of a sample of them: plan, then collect
    blitz header-review <pub>            a model's read of all their headers as one table: table, then collect
    blitz edition <pub>                  each shipped puzzle's edition (edition/) and the manifest of the editions
                                         (shipped.tsv): which are published; blitz ship runs it when it writes or
                                         records. Publishing an edition is the owner's button on the batch page,
                                         or blitz edition-publish; not the review site's publish (site-publish, ship --publish)
          [--older-path]                 Judge's one-off manifest: its xd/ as transcriptions, no editions
    blitz edition-publish <pub> --batch B [--batch ...] [--take-back] [--write]
                                         publish (or take back) batches' editions: a publish-edition:<batch> record in
                                         the ledger, as the owner (his own shell) or, from an agent, "Claude for the
                                         owner" with --owner-said "<his words>" --said-on YYYY-MM-DD; dry run without --write
    blitz proof-ready <pub> --packets <run's proof packets> --pid P [--pid ...] [--not-ready] [--note ...] [--write]
                                         the owner's Ready (or Not ready) on puzzles' proofs: a proof:<pid> record on the
                                         packet's version, his own or "Claude for the owner" as edition-publish; dry run without --write
    blitz settle-squares build <pub> --packets <run's proof packets> [--out FILE]
                                         the key squares where two blind readers agree on the print and something else says
                                         another letter: settle-squares.json for /review/settle/ (formats/settle-squares.md)
    blitz settle-squares serve --list FILE --packets DIR   the page on a local, auto-reloading server
    blitz settle-squares publish --list FILE --packets DIR [--write]   the list and its key images onto R2
    blitz settle-squares take-in <pub> --list FILE [--rows FILE] [--write]
                                         the page's answers into the ledger as square:<pid>:<cell> records (dry run without --write)

The run for one puzzle (design/rethink.md; formats/puzzle-folder.md), each step on one puzzle folder:
    blitz puzzle locate <folder> --packet DIR   puzzle.json from the old run's records (slice 1)
    blitz puzzle read <folder> --task DIR       a blind reader's task folder (images, task.txt, READ.md)
    blitz puzzle collect <folder> --task DIR --reading N --model M [--role extra]  the reader's files into readings/N.*
    blitz puzzle compare|trace|checks|decide <folder...>
    blitz puzzle adjudicate <folder> --task DIR  the adjudicator's task (crops); --collect reads its answers

A <puzzle> is its id (judge1931-03-14), looked up in ../blitz-work, or a path
to any puzzle folder. `text` also takes a folder of puzzle folders (a batch).
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import work


def _root() -> Path:
    return work.repo_root()


def _packet(name: str) -> Path:
    p = Path(name)
    if (p / "ocr.json").exists():
        return p
    d = work.work_dir(_root()) / name
    if (d / "ocr.json").exists():
        return d
    raise work.Stop(f"No puzzle {name}: give its id from `blitz status`, or a path to its folder.")


def _packets(names: list[str]) -> list[Path]:
    """Puzzles by id or path; a folder of packets (a maintainer's batch) stands for all of them."""
    out = []
    for name in names:
        p = Path(name)
        if p.is_dir() and not (p / "ocr.json").exists() and any(p.glob("*/ocr.json")):
            out += sorted(d.parent for d in p.glob("*/ocr.json"))
        else:
            out.append(_packet(name))
    return out


def cmd_doctor(a) -> None:
    problems = work.doctor(_root())
    print("\n".join(problems) or "Ready: git and gh (logged in) are set.")


def cmd_start(a) -> None:
    s = work.start(_root(), a.count, a.pub or "", "hand" if a.hand else "claude", a.model or "", a.list_me)
    print(f"\nClaimed {len(s['puzzles'])} puzzles: {s['pr']}")
    _status(s)
    if s["by"] == "hand":
        print("\nOpen each puzzle's editor in your browser:")
        for p in s["puzzles"]:
            print(f"  {(work.work_dir(_root()) / p['xdid'] / 'edit.html').resolve()}")
        print("When you've saved a review from the editor: blitz submit <puzzle>")
    else:
        print("\nNext: review each one (blitz instructions), then blitz submit <puzzle>.")
        print("To watch the reviews as they happen: blitz watch")


def _status(s: dict) -> None:
    w = work.work_dir(_root())
    for p in s["puzzles"]:
        d = w / p["xdid"]
        state = ("sent" if p["sent"] else "reviewed, not sent" if (d / "review.json").exists()
                 else "drafted" if (d / "draft.json").exists() else "looking" if (d / "sheets").exists()
                 else "to review")
        dec = json.loads((d / "decisions.json").read_text(encoding="utf-8")) if (d / "decisions.json").exists() else {}
        rej = sum(1 for v in (dec.get("items") or {}).values() if v == "reject")
        if dec.get("verdict") or rej:
            state += f" (your check: {dec.get('verdict') or 'no verdict'}{f', {rej} rejected' if rej else ''})"
        lane = "" if p["lane"] == "text" else f"  (expect a whole-puzzle problem: {'; '.join(p['why'])})"
        print(f"  {p['xdid']:<18} {state}{lane}")


def cmd_status(a) -> None:
    s = work.load_session(_root())
    if not s:
        print("No run here yet. Start one: blitz start 3")
        return
    print(f"{s['pr']} ({s['branch']}, {'by hand' if s['by'] == 'hand' else s['model'] or 'Claude'})")
    _status(s)


def cmd_instructions(a) -> None:
    root = _root()
    pub = a.pub or ((work.load_session(root) or {}).get("puzzles") or [{}])[0].get("pub", "")
    print((root / "publications" / "REVIEW.md").read_text(encoding="utf-8"))
    notes = work.publication_notes(root, pub) if pub else ""
    if notes:
        print("\n" + notes)


def cmd_text(a) -> None:
    from .packet import write_text

    for d in _packets(a.puzzles):
        lane, why = write_text(d)
        print(f"{d / 'text.md'}" + (f"  (whole-puzzle problem: {'; '.join(why)})" if why else ""))


def cmd_check_format(a) -> None:
    """Check packets and xd files against formats/. Reads files only; exit 1 when a reader would break."""
    from . import formats

    res = formats.check([Path(x) for x in a.paths], Path(a.artifacts) if a.artifacts else None)
    if a.lines:
        for packet, level, text in res["lines"]:
            if level == "problem" or a.notes:
                print(f"{packet}	{level}	{text}")
    else:
        for (level, kind), n in sorted(res["by_text"].items(), key=lambda x: (x[0][0] != "problem", -x[1])):
            if level == "problem" or a.notes:
                print(f"{n:6}  {level}: {kind}")
    what = [f"{res['packets']} packets against {formats.PACKET}/1"] * bool(res["packets"]) + \
           [f"{res['xds']} xd files against formats/annotated-xd.md"] * bool(res["xds"]) + \
           [f"{res['assemblies']} issues' assembly records against {formats.ASSEMBLY}/1"
            + ("" if a.artifacts else " (records only: --artifacts <store> checks their outputs too)")] * bool(res["assemblies"]) +            [f"{res['ship_records']} ship record(s) or provenance file(s) against {formats.SHIP_RECORD}/1 (the grades)"] * bool(res["ship_records"]) + \
           [f"{res['puzzle_folders']} puzzle folder(s) against {formats.PUZZLE_FOLDER}/1"] * bool(res["puzzle_folders"])
    print(f"checked {' and '.join(what) or 'nothing'}: {res['problems']} problems, {res['notes']} notes"
          + ("" if a.notes or not res["notes"] else " (--notes shows them)"))
    if res["problems"]:
        sys.exit(1)


def cmd_sheets(a) -> None:
    from .crops import TARGET, make_sheets
    from .packet import load
    from .review import choose_targets

    d = _packet(a.puzzle)
    bad = [t for t in a.targets if not TARGET.fullmatch(t.strip())]
    asked = [m.group(0) for t in a.targets if (m := TARGET.fullmatch(t.strip()))]
    made = make_sheets(d, choose_targets(load(d), a.targets), a.fresh)
    for s in made["sheets"]:
        print(f"{s['file']}: {', '.join(s['crops'])}")
    extra = [c for s in made["sheets"] for c in s["crops"] if c not in asked]
    if extra:
        print(f"also added (always shown: title, byline, captions, odd words, flags, unsure letters): {', '.join(extra)}")
    why_targets: dict[str, list[str]] = {}
    for t, why in made["missed"]:  # one line per reason; a target already reported isn't, unless asked for again
        if t in asked or t not in made["told"]:
            why_targets.setdefault("no box" if why.startswith("no box for clue:") else why, []).append(t)
    for why, ts in why_targets.items():
        print(f"no crop for {', '.join(ts)}: "
              + ("the OCR found no box for them: crop where they are printed with box:" if why == "no box" else why))
    if bad:
        print(f"not a target: {', '.join(bad)}")
    mine = [(t, f) for t, f in made["already"] if t in asked]
    if mine:
        print("already on your sheets: " + ", ".join(f"{t} ({d / 'sheets' / f})" for t, f in mine))


def cmd_finish(a) -> None:
    from .packet import load, structural_checks
    from .review import finish_packet

    model = a.model or (work.load_session(_root()) or {}).get("model", "")
    for name in a.puzzles:
        d = _packet(name)
        if not (d / "draft.json").exists():
            raise work.Stop(f"No draft.json in {d}: write the review there first.")
        rv, ignored = finish_packet(d, model)
        unchecked = [k for k, v in rv["unsure"].items() if str(v).startswith("not checked")]
        print(f"{d.name}: {len(rv['corrections'])} corrections, {len(rv['sic'])} sic, {len(rv['unsure'])} unsure"
              + (f" (not on a sheet, so not applied: {', '.join(unchecked)})" if unchecked else "")
              + (f"; ignored: {'; '.join(ignored)}" if ignored else "")
              + (f"; escalated: {rv['escalate']}" if rv["escalate"] else ""))
        if rv.get("from_text_md"):
            print("  From text.md's proposals (you gave no text of your own): " + ", ".join(rv["from_text_md"]) + ".")
        if rv.get("junk_left"):
            print("  A page number or heading is still in your text for: "
                  + "; ".join(f"{k} ({n[0]})" for k, n in rv["junk_left"].items()) + ".")
        if rv.get("grid_check"):
            g = rv["grid_check"]
            print(f"  YOUR GRID FIX MAKES THE NUMBERING WORSE: {len(g['before'])} entries disagreed with the printed clue list before, "
                  f"{len(g['after'])} now" + (f"; it creates {', '.join(g['created'])}, which have no printed clue" if g["created"] else "")
                  + (f", and you marked {', '.join(g['covered'])} as '[no clue printed]'" if g["covered"] else "") + "." + chr(10) +
                  "  Look at grid:all and the numbers printed on the grid itself: if the numbering fits the scan as the OCR read it, "
                  "the grid fix is probably wrong. If it really is right, put \"grid:fix\" in \"confirm\".")
        if rv.get("title_left"):
            t = rv["title_left"]
            print(f"  The title still looks wrong ({t['why']}): {t['title']!r}"
                  + (f"; probably {t['probably']!r}" if t["probably"] else "")
                  + ". Correct meta:title (look at meta:top), or put meta:title in \"confirm\".")
        if structural_checks(load(d)).get("clue list continues on another page") and not rv["escalate"]:
            print("  text.md says the clue list continues on another page: set \"escalate\" (the packet lacks that page).")
        if rv.get("odd_left"):
            print("  Still odd after your review (OCR slips left in?): "
                  + "; ".join(f"{k} {' '.join(w)}" for k, w in rv["odd_left"].items())
                  + ".\n  Look at each on a sheet; then correct it, keep it as sic, or add it to \"as_printed\" "
                    "(a name, a pun or dialect printed that way), and run finish again.")


def cmd_submit(a) -> None:
    for x in a.puzzles:
        r = work.submit(_root(), x)
        rv = r["review"]
        print(f"Sent {x}: {len(rv.get('corrections') or {})} corrections, {len(rv.get('sic') or {})} misprints kept"
              f"{', escalated' if rv.get('escalate') else ''}.\n  Record: {r['record']}\n  Try it yourself: {r['solve']}")
        if r["all_sent"]:
            print(f"That was the last one: your pull request is ready for review. Thank you! {r['pr']}")


def cmd_watch(a) -> None:
    from .watch import serve

    serve(Path(a.folder) if a.folder else work.work_dir(_root()), a.port, not a.no_browser)


def cmd_feedback(a) -> None:
    from .review import feedback

    root = Path(a.folder) if a.folder else work.work_dir(_root())
    print(feedback(sorted(d for d in root.iterdir() if d.is_dir())))


def cmd_decisions(a) -> None:
    folder = Path(a.folder) if a.folder else work.work_dir(_root())
    text = json.dumps(work.export_decisions(folder), indent=1, ensure_ascii=False)
    if a.out:
        Path(a.out).write_text(text, encoding="utf-8")
        print(f"wrote {a.out}")
    else:
        print(text)


def cmd_site_build(a) -> None:
    from .site import build

    out = build(_root())
    print(f"wrote {out}: fill in {out / 'config.js'} if you haven't, then commit and push docs/review/")


def cmd_site_publish(a) -> None:
    from .site import publish

    done = publish(Path(a.folder), a.batch or "", a.dry_run, tuple(a.skip or ()), a.squares_only, a.force)
    print(f"{'would publish' if a.dry_run else 'published'} {len(done)} puzzles"
          + (" (their key squares only)" if a.squares_only else ""))


def cmd_hand_packets(a) -> None:
    from . import handread

    made = handread.build_all(Path(a.src), Path(a.pages), Path(a.dest), a.only or None, a.model or "")
    for m in made:
        print(f"  {m['xdid']}: {m['clues']} clues, {m['lines']} printed lines"
              + (f" ({m['outside']} clues no run can name)" if m['outside'] else "")
              + (f", {m['givens']} givens" if m['givens'] else "") + ("" if m['key'] else ", no key")
              + (", the World's own numbering" if m['pair_form'] else "")
              + (f", {m['flagged']} clues flagged" if m['flagged'] else ""))
    print(f"{len(made)} proof packets in {a.dest}")


def cmd_site_retire_batch(a) -> None:
    from .site import retire_batch

    retire_batch(a.name, a.dry_run)


def cmd_site_publish_batch(a) -> None:
    from . import sitebatch

    out = Path(a.out) if a.out else work.work_dir(_root()) / "site-batch" / a.name
    if a.keep:  # the snapshot already made (and looked at with --dry-run), as it is
        snap = json.loads((out / "batch.json").read_text(encoding="utf-8"))["snapshot"]
        print(f"{snap['run']}: {snap['puzzles']} puzzles ({snap['dropped']} dropped), snapshot of {snap['at']} in {out}")
    elif a.packets:  # puzzles read by hand: no watch, the packets themselves
        snap = sitebatch.from_packets(Path(a.packets), out, a.name, a.title or "", a.pub or "")["snapshot"]
        print(f"{snap['run']}: {snap['puzzles']} puzzles read by hand, written to {out}")
    else:
        snap = sitebatch.snapshot(a.watch, out, a.name, a.title or "", a.run or "")["snapshot"]
        print(f"{snap['run']}: {snap['puzzles']} puzzles ({snap['dropped']} dropped), written to {out}")
    keys = sitebatch.publish(out, a.dry_run, a.force)
    if a.dry_run:
        print(f"would put {len(keys)} files under batch/{a.name}/; see it locally with batch.html?data=<that folder>")
    else:
        print(f"batch/{a.name}/ has the snapshot's {len(keys)} files: https://blitz.xwordapp.com/review/batch/?b={a.name}")


def cmd_key_squares(a) -> None:
    from .squares import build

    root = _root()
    repo = Path(a.repo) if a.repo else root.parent / a.pub
    gxd = Path(a.gxd) if a.gxd else root.parent / "xd" / "gxd"
    if not (repo / "xd").is_dir():
        raise work.Stop(f"No xd/ in {repo}: give the publication's checkout with --repo.")
    out = build(Path(a.folder), a.pub, repo, gxd)
    for w in out["warnings"]:
        print(f"  warning: {w}")
    fl = out["flags"]
    by = lambda s: sum(s in f["source"] for f in fl)
    print(f"{len(fl)} key squares to check in {len({f['xdid'] for f in fl})} of {len(out['puzzles'])} puzzles "
          f"({by('ocr')} the OCR was unsure of, {by('words')} from the word check); "
          f"{len(out['clean'])} puzzles have none")
    for f in fl:
        if "words" in f["source"]:
            print(f"  {f['xdid']} {f['sq']}: {f['card']['why'][0]}")
    print(f"wrote {Path(a.folder) / 'key-squares.json'}; put it on the site with "
          f"blitz site-publish {a.folder} --squares-only (or with the puzzles)")


def cmd_site_import(a) -> None:
    from .site import fetch_decisions

    data = fetch_decisions(a.agreed)
    text = json.dumps(data, indent=1, ensure_ascii=False)
    if a.out:
        Path(a.out).write_text(text, encoding="utf-8")
        n = data["puzzles"]
        print(f"wrote {a.out}: {len(n)} puzzles, {sum(1 for p in n.values() if p['verdict'])} with a verdict, "
              f"{sum(len(p['reports']) for p in n.values())} reports, "
              f"{sum(len(c) for p in n.values() for c in (p.get('squares') or {}).get('checks', {}).values())} key-square checks")
    else:
        print(text)


def cmd_sync(a) -> None:
    from .sync import print_report, sync

    folder = Path(a.folder)
    repo = Path(a.repo or f"../{a.pub}")
    r = sync(a.pub, folder, xword_ocr=Path(a.xword_ocr), xword_ocr_0x=a.xword_ocr_0x, repo=repo, by=a.by,
             decisions=Path(a.decisions) if a.decisions else None, go=a.go, commit=a.commit, max_lines=a.max_lines)
    if a.json:
        print(json.dumps(r, indent=1, ensure_ascii=False))
    else:
        print_report(r, folder, repo, a.go)
    if r["surprises"]:
        sys.exit(1)


def cmd_checkup(a) -> None:
    """The grade of every reviewed puzzle in a folder, and what is behind the ones that need a closer look."""
    from .packet import GRADES, checkup, load

    root = Path(a.folder) if a.folder else _root()
    rows = []
    for d in sorted(p for p in root.iterdir() if (p / "review.json").exists() and (p / "ocr.json").exists()):
        rv = json.loads((d / "review.json").read_text(encoding="utf-8"))
        rows.append((d.name, rv.get("checkup") or checkup(load(d), rv)))
    count = {g: sum(c["grade"] == g for _, c in rows) for g in GRADES}
    print(f"{len(rows)} reviewed puzzles in {root.name}: " + ", ".join(f"{count[g]} {GRADES[g]}" for g in ("check", "look", "clean")))
    for level, title in (("check", "CHECK CLOSELY"), ("look", "WORTH A LOOK")):
        mine = [(x, c) for x, c in rows if c["grade"] == level]
        if mine and (level == "check" or a.all):
            print(f"\n{title} ({len(mine)}):")
            for x, c in mine:
                ws = [w for w in c["warnings"] if w["level"] != "info"]
                print(f"  {x}: " + "; ".join(w["text"] for w in ws[:3]) + (f" (+{len(ws) - 3} more)" if len(ws) > 3 else ""))
    if not a.all and count["look"]:
        print(f"\n({count['look']} more are worth a look: --all lists them)")


def cmd_site_sync(a) -> int:
    """A publication repo's committed results page and ship records to the review site's bucket (sitesync.py): what
    a workflow runs on a push to main. Without the R2 secrets in the environment it says so and does nothing (exit 0
    with --skip-without-secrets, else 1); the secrets' values are never printed."""
    import os

    from . import r2, sitesync
    from .site import _env

    repo = Path(a.repo).resolve()
    if a.skip_without_secrets:
        missing = [n for n in sitesync.SECRETS if not os.environ.get(n)]
        if missing:
            print(f"site-sync: skipped: {', '.join(missing)} not set (repository secrets); nothing read or sent")
            return 0
    try:
        account, key_id, secret, bucket = _env(*sitesync.SECRETS)
    except work.Stop as e:
        raise SystemExit(f"blitz site-sync: {e}")
    s3 = r2.client(account, key_id, secret)
    try:
        res = sitesync.run(repo, s3, bucket, dry_run=a.dry_run, check=not a.no_check)
    except ValueError as e:   # a key outside results/ and batch/<batch>/: nothing sent
        raise SystemExit(f"blitz site-sync: {e}")
    for line in res["says"]:
        print(line)
    keys = [p.key for p in res["puts"]]
    for k in keys:
        print(f"  {'would send' if a.dry_run else 'sent'}: {k}")
    print(f"{repo.name}: {len(keys)} file(s) {'would be sent' if a.dry_run else 'sent'}, {len(res['same'])} already on the "
          "site byte for byte" + (" (dry run: nothing sent)" if a.dry_run else ""))
    if res["stale"]:
        raise SystemExit(f"blitz site-sync: {', '.join(res['stale'])} out of date: the results page was not sent")
    return 0


def cmd_site_status(a) -> None:
    from .site import fetch_decisions, _rest_all

    data = fetch_decisions()["puzzles"]
    open_ids = [r["xdid"] for r in _rest_all("puzzles?select=xdid&open=eq.true&order=xdid")]
    by = {"agreed": [], "disputed": [], "single": [], "none": []}
    for x in open_ids:
        by[data.get(x, {}).get("agreement", "none")].append(x)
    print(f"{len(open_ids)} puzzles on the site:")
    for k, label in (("agreed", "two or more helpers agree: ready to import"), ("disputed", "helpers differ or said needs work: look at these"),
                     ("single", "one helper so far: could use a second pair of eyes"), ("none", "nobody yet")):
        print(f"  {len(by[k]):4d}  {k:9s} {label}")
    for x in by["disputed"]:
        d = data[x]
        why = ("; changes " + ", ".join(d["conflicts"][:6]) if d["conflicts"] else "") + ("; needs-work" if d["verdict"] == "needs-work" else "")
        print(f"        {x}: {d['eyes']} checked{why}")


def cmd_site_close(a) -> None:
    from .site import close

    close(a.puzzles)
    print(f"closed {len(a.puzzles)} puzzles")


def cmd_hand_ready(a) -> None:
    from . import handread

    repo = Path(a.repo or f"../{a.pub}").resolve()
    hold = {x.strip() for h in a.hold or [] for x in h.split(",") if x.strip()}
    recs = handread.ai_ready_records(Path(a.proof), a.by, a.note, hold)
    ledger = repo / "fixes" / "decisions.jsonl"
    have = {(r.get("id"), r.get("by"), ((r.get("proof") or {}).get("review") or {}).get("xd")) for r in
            (json.loads(ln) for ln in (ledger.read_text(encoding="utf-8").splitlines() if ledger.exists() else []) if ln.strip())}
    new = [r for r in recs if (r["id"], r["by"], r["proof"]["review"]["xd"]) not in have]
    for r in recs:
        print(f"  {r['id'][6:]}: Ready by {r['by']}" + ("" if r in new else " (already in the ledger)"))
    print(f"{len(new)} AI Ready record(s) to add, {len(recs) - len(new)} already there, {len(hold)} held: {', '.join(sorted(hold)) or 'none'}")
    if a.write and new:
        with ledger.open("a", encoding="utf-8", newline="\n") as fh:
            fh.writelines(json.dumps(r, ensure_ascii=False) + "\n" for r in new)
        print(f"added to {ledger}")
    elif new:
        print("a dry run: --write appends them to the ledger")


def cmd_ship(a) -> None:
    from . import ship

    repo = Path(a.repo or f"../{a.pub}").resolve()
    if not repo.is_dir():  # run from a worktree, ../<pub> is beside the worktree: no ledger, no rule, and every number wrong
        raise work.Stop(f"No publication repo at {repo}: give --repo <the {a.pub} repo> (the default is ../{a.pub} from where the command runs).")
    site = None
    if a.decisions:
        site = json.loads(Path(a.decisions).read_text(encoding="utf-8"))
    elif not a.no_site:
        from .site import fetch_decisions

        site = fetch_decisions(False)
    grades = None if a.ship_grades is None else [g for g in a.ship_grades.replace(",", " ").split() if g != "off"]
    if grades == ["all"]:
        grades = list(ship.SHIPS)
    rule = ship.rule_of(repo, a.batch or Path(a.proof).resolve().name, ai_ready=a.ai_ready, ignore=a.ignore or None, ship_grades=grades)
    scope = ship.scope_of(repo, a.batch or Path(a.proof).resolve().name, Path(a.scope)) if a.scope else None  # a rule to try
    p = ship.plan(repo, Path(a.proof), rule, a.batch or "", site, a.pub, scope=scope, reform=a.reform)
    if a.backfill_records:  # the edit records of puzzles shipped before ship kept them: provenance rows only, no xd touched
        rows = ship.backfill(repo, p) if a.write else ship.unrecorded(repo, p)
        if a.json:
            print(json.dumps(rows, ensure_ascii=False, indent=1))
            return
        for r in rows:
            e = r["edits"]
            n = {c: sum(x["class"] == c for x in e["records"]) for c in dict.fromkeys(x["class"] for x in e["records"])}
            print(f"  {r['xdid']} ({r['pid']}): {len(e['records'])} edit(s) by reviewers"
                  + (" (" + ", ".join(f"{c} {k}" for c, k in n.items()) + ")" if n else "")
                  + f", {len(r['corrections'])} correction(s) of the print proposed, {len(e['packet'])} change(s) by the text review")
        stuck = [r for r in ship.provenance(repo) if r.get("batch") == p["batch"] and "records" not in (r.get("edits") or {})
                 and r["xdid"] not in {x["xdid"] for x in rows}]
        print(f"{len(rows)} shipped puzzle(s) with no edit records: " + (f"added to {repo / 'provenance.jsonl'}" if a.write else
              "a dry run; --backfill-records --write appends these rows to provenance.jsonl (no xd is touched)"))
        if stuck and not a.write:
            print(f"{len(stuck)} more can't be made again (the xd in xd/ is no longer what the ledger and the packet make): "
                  + ", ".join(r["xdid"] for r in stuck))
        return
    res = ship.write(repo, p) if a.write else {"written": [], "ledger": 0}
    rec = ship.record(p, public=False)
    if a.json:
        print(json.dumps(rec, ensure_ascii=False, indent=1))
        return
    c = rec["counts"]
    print(f"{p['batch']} ({p['run']}), {c['puzzles']} puzzles; rule: one person's Ready and no Not ready, the owner's decision "
          f"overrides; ai_ready {rule.ai_ready}; held on {', '.join(rule.hold_codes) or 'no reason codes'}"
          + (f"; not counted: {', '.join(rule.ignore)}" if rule.ignore else "")
          + (f"; the owner on the review site: {', '.join(rule.owner)}" if rule.owner else ""))
    if p["site"]:
        print(f"{len(p['site'])} decision(s) from the review site {'added to' if a.write else 'not yet in'} the ledger")
    print(f"shipped {c['shipped']}, shippable {c['shippable']}, held {c['held']}, set aside or not a crossword {c['out']}")
    if res.get("withdrawn"):
        print(f"taken out of xd/ ({len(res['withdrawn'])}), set aside or said not a crossword since they shipped: "
              f"{', '.join(res['withdrawn'])}; shipped.tsv lists them as withdrawn")
    wd = ship.withdrawals(p)
    if wd.get("to-take-out"):
        print(f"--write would take out of xd/ ({len(wd['to-take-out'])}), set aside or said not a crossword by a person since "
              f"they shipped: {', '.join(wd['to-take-out'])}")
    if wd.get("awaits-person"):
        print(f"shipped, then put out by the pipeline's own record, not a person's ({len(wd['awaits-person'])}): "
              f"{', '.join(wd['awaits-person'])}; they stay in xd/ until a person sets them aside or drops them")
    q = c["queues"]
    print(f"what it asks of people: held on a question {q['question']}, not checked yet {q['unchecked']}, broken in the pipeline "
          f"{q['broken']}, ready to ship {q['shippable']}, shipped {q['shipped']} (spot-check {c['spot_check']}), set aside "
          f"{q['set-aside']}, not a crossword {q['not-a-crossword']}; a person has reviewed {c['reviewed']}")
    own = sum(1 for r in rec["puzzles"] if r["queue"] == "question" and not r["group"])
    if q["question"]:
        print("  questions: " + "; ".join([f"{g['label']} {g['puzzles']}" for g in rec["groups"] if g["puzzles"]] + [f"one puzzle's own {own}"]))
    g, gs = c["grades"], c["grade_ships"]  # every puzzle exits with a grade (design/v3-agent-forward.md)
    print("grades (how many ship): " + ", ".join(f"{k} {g[k]} ({gs[k]})" for k in ship.GRADES if g[k])
          + "; shipping by grade: " + (", ".join(rule.ship_grades) if rule.ship_grades else "off (ship-rule.json's ship_grades)"))
    if p.get("scope"):
        stubs = [r["stub"] for r in p["rows"] if r.get("stub")]
        print("scope: " + ", ".join(f"{k}: {v}" for k, v in p["scope"].items()) + f"; {len(stubs)} known, not transcribed ("
              + (", ".join(f"{k or 'kind not recorded'} {sum(1 for s in stubs if s['kind'] == k)}" for k in dict.fromkeys(s["kind"] for s in stubs)) or "none")
              + "); a kind is read from triage's codes (" + ", ".join(ship.KIND_CODES) + "): nothing records variety")
    w = c["ships_with"]
    print(f"the rule passes {w.get('off', 0)} as it stands; with --ai-ready both {w.get('off', 0) + w.get('both', 0)}; "
          f"with --ai-ready either {sum(w.values())} (before the import's own holds)")
    recs = [e for x in p["passing"].values() for e in x.get("edit_records", [])]
    kinds = {w: sum(e["class"] == w for e in recs) for w in dict.fromkeys(e["class"] for e in recs)}
    fixes = [c for x in p["passing"].values() for c in x.get("corrections", [])]
    print(f"edits in what ships: {len(recs)} in {sum(bool(x.get('edit_records')) for x in p['passing'].values())} puzzle(s)"
          + (" (" + ", ".join(f"{w} {n}" for w, n in kinds.items()) + ")" if kinds else "") + ", each with its record in provenance.jsonl; "
          f"{sum(len(x.get('notes', [])) for x in p['passing'].values())} corrected key letter(s) noted in the xd; "
          f"{len(fixes)} correction(s) of the print proposed for the edition, not applied here"
          + (f" ({sum(c['fits'] != 'printed' for c in fixes)} the edition can't place or finds already made)" if fixes else ""))
    for pid, x in sorted(p["passing"].items()):  # nothing says whether these fix a reading or correct the print: said, not guessed
        for e in x.get("edit_records", []):
            if e["class"] == "unclassed":
                print(f"  unclassed {pid} {e['key']} by {e['by']}: no comment on the row and no typos entry"
                      + (" (the rest of an edit whose misprint correction was taken back out)" if e.get("beside") else ""))
    old = ship.unrecorded(repo, p)
    if old:
        print(f"shipped earlier with no edit records: {len(old)} (--backfill-records lists them)")
    for status in ("shipped", "shippable"):
        for r in rec["puzzles"]:
            if r["status"] == status:
                print(f"  {status} {r['pid']} -> {r['xdid']}  {r['why']}")
    for reason, n in sorted(c["held_by"].items(), key=lambda kv: -kv[1]):
        print(f"held, {reason}: {n}")
        for r in rec["puzzles"]:
            if r["status"] == "held" and r["reason"] == reason:
                print(f"  {r['pid']}  {r['why'][:160]}" + (f"  [ships with --ai-ready {r['ships_with']}]" if r["ships_with"] not in ("", "off") else ""))
    eds = p.get("editions") or {}
    if eds:
        made = [e for e in eds.values() if e["status"] == "made"]
        rel = p.get("edition_published") or {}
        print(f"editions of what passes: {len(made)} made ({sum(bool(e['kinds']) for e in made)} differ from the transcription), "
              f"{len(eds) - len(made)} held" + "".join(f"; held {pid}: " + ", ".join(h["code"] for h in e["held"])
                                                     for pid, e in sorted(eds.items()) if e["status"] == "held")
              + f"; the edition: {'published ' + rel.get('at', '')[:10] if rel.get('published') else 'not published'} "
              f"({ship.editions_published(p)} puzzles' editions published)")
    if a.write:
        print(f"wrote {len(res['written'])} xd file(s) to {repo / 'xd'}, {res['ledger']} ledger record(s), provenance.jsonl, "
              f"gxd-exports.tsv and {repo / 'pipeline' / 'ship' / (p['batch'] + '.json')}")
        _edition_line(p.get("edition_run"), repo)
    elif a.record:
        print(f"status only: wrote {ship.write_record(repo, p)}; nothing shipped; {p.get('site_taken_in', 0)} review-site record(s) "
              "it used taken into the ledger, so the editions and the manifest rest on the repo alone")
        _edition_line(p.get("edition_run"), repo)
    else:
        print("dry run: --write writes the shippable puzzles and the batch's ship record; --record the record alone")
    for d in a.snapshot or []:
        Path(d).mkdir(parents=True, exist_ok=True)
        pub = ship.record(p)
        (Path(d) / "ship.json").write_text(json.dumps(pub, ensure_ascii=False, indent=1), encoding="utf-8")
        n = len(ship.write_as_shipped(Path(d), p, pub))
        print(f"wrote {Path(d) / 'ship.json'} (the batch page reads it beside batch.json) and {n} file(s) of the xd as it will ship "
              f"in {Path(d) / ship.AS_SHIPPED}")
    if a.publish:
        from . import r2
        from .site import _env

        account, key_id, secret, bucket = _env("R2_ACCOUNT_ID", "R2_ACCESS_KEY_ID", "R2_SECRET_ACCESS_KEY", "R2_BUCKET")
        s3 = r2.client(account, key_id, secret)
        key, pub = f"batch/{p['batch']}/ship.json", ship.record(p)
        docs = ship.as_shipped(p, pub)  # each beside ship.json, as-shipped/<pid>.json
        r2.sync(s3, bucket, [r2.Put(key, body=json.dumps(pub, ensure_ascii=False, indent=1).encode("utf-8"), cache="no-cache", type="application/json"),
                             *[r2.Put(f"batch/{p['batch']}/{ship.AS_SHIPPED}/{pid}.json", body=json.dumps(doc, ensure_ascii=False, indent=1).encode("utf-8"),
                                      cache="no-cache", type="application/json") for pid, doc in docs.items()]], {}, force=True)
        gone = ship.stale_as_shipped(r2.listing(s3, bucket, f"batch/{p['batch']}/{ship.AS_SHIPPED}/"), p["batch"], docs, ship.kept_as_shipped(p))
        for k in gone:  # a puzzle that no longer passes: its file goes, so nothing public says it will ship
            s3.delete_object(Bucket=bucket, Key=k)
        print(f"published {key} and {len(docs)} as-shipped file(s)" + (f", removed {len(gone)} stale one(s)" if gone else "")
              + f": https://blitz.xwordapp.com/review/batch/?b={p['batch']}")


def _edition_line(r: dict | None, repo: Path) -> None:
    if not r:
        return
    print(f"editions: {r['made']} made, {r['remade']} made again, {r['unchanged']} unchanged; {r['differ']} differ from their "
          f"transcription (" + (", ".join(f"{k} {n}" for k, n in sorted(r["kinds"].items())) or "none") + f"); {r['held']} held"
          + (" (" + ", ".join(f"{k} {n}" for k, n in sorted(r["holds"].items())) + ")" if r["holds"] else "")
          + f"; {repo / 'shipped.tsv'}: " + ", ".join(f"{k} {n}" for k, n in r["rows"].items()) + f"; notes: {r['notes_from']}")
    for c in r.get("sources") or []:
        print(f"  {c['xdid']}: made again from {c['now']} (was {c['was'] or 'nothing'})")
    if r.get("removed"):
        print(f"  withdrawn, edition file removed: {', '.join(r['removed'])}")
    for h, xs in sorted((r.get("notes_other") or {}).items()):  # a notes block the edition keeps without knowing it: to be decided
        print(f"  notes block kept, of no known kind: {h!r} in {len(xs)}: {', '.join(xs[:5])}" + (" ..." if len(xs) > 5 else ""))


def cmd_scan_audit(a) -> None:
    from . import audit

    repo = Path(a.repo or f"../{a.pub}").resolve()
    try:
        if a.plan:
            d = audit.plan(repo, a.pub, [Path(p).resolve() for p in a.proof or []], a.one_in)
            if a.json:
                print(json.dumps(d, ensure_ascii=False, indent=1))
            else:
                print(f"{a.pub}: {len(d['puzzles'])} puzzle(s) to audit: "
                      f"{sum(i['why'] != ['sample'] for i in d['puzzles'])} the edition check doubts for their squares, "
                      f"{sum('sample' in i['why'] for i in d['puzzles'])} in the fixed sample (one in {a.one_in} of all, "
                      f"{sum(i['why'] == ['sample'] for i in d['puzzles'])} of them not doubted)")
                for i in d["puzzles"]:
                    print(f"  {i['xdid']}  {', '.join(i['why'])}  " + (i["_packet"] if i["images"] else "NO PACKET FOUND: give its proof folder with --proof"))
            if a.write:
                print(f"wrote {audit.write_plan(repo, d)}")
            return
        d = audit.collect(repo, a.pub)
    except (ValueError, OSError) as e:
        raise SystemExit(f"blitz scan-audit: {e}")
    if a.json:
        print(json.dumps(d, ensure_ascii=False, indent=1))
        return
    c = d["counts"]
    print(f"{a.pub}: {c['planned']} planned, {c['audited']} audited ({c['agrees']} agree with the scan, {c['differs']} differ, "
          f"{c['cannot-tell']} could not be told), {c['waiting']} waiting, {c['refused']} refused")
    for z in d["refused"]:
        print(f"  refused {z['xdid']}: {z['why']}")
    if d["dropped"]:
        print(f"  {len(d['dropped'])} planned and no longer published, so not audited: {', '.join(d['dropped'])}")
    if d["unplanned"]:
        print(f"  {len(d['unplanned'])} the edition check doubts now and the plan does not have: {', '.join(d['unplanned'])}\n"
              f"  make the plan again (blitz scan-audit {a.pub} --plan --write); verdicts already written are kept")
    if a.write:
        print(f"wrote {audit.write(repo, d)}; blitz ship --record puts the audit on the batch page")
    else:
        print("dry run: --write keeps it as pipeline/scan-audit.json")


def cmd_header_review(a) -> None:
    from . import headers

    repo = Path(a.repo or f"../{a.pub}").resolve()
    try:
        if a.table:
            d = headers.table(repo, a.pub)
            if a.json:
                print(json.dumps(d, ensure_ascii=False, indent=1))
            else:
                print(f"{a.pub}: the headers of {len(d['puzzles'])} published edition(s) ({', '.join(d['headers'])})"
                      + (f"; {len(d['skipped'])} not read: {', '.join(d['skipped'])}" if d["skipped"] else ""))
            if a.write:
                print(f"wrote {headers.write_table(repo, d)}; the reviewer writes findings.json beside it (formats/header-review.md)")
            return
        d = headers.collect(repo, a.pub)
    except (ValueError, OSError) as e:
        raise SystemExit(f"blitz header-review: {e}")
    if a.json:
        print(json.dumps(d, ensure_ascii=False, indent=1))
        return
    c = d["counts"]
    if d["state"] == "waiting":
        print(f"{a.pub}: the table of {c['read']} edition(s) has no findings file yet")
    elif d["state"] == "refused":
        print(f"{a.pub}: the findings file is refused: it {d['refused']}")
    else:
        print(f"{a.pub}: {c['read']} edition(s) read, {c['findings']} finding(s) naming {c['named']} puzzle(s) "
              f"({c['error']} with an error, {c['warning']} with a doubt only), {c['clean']} with none")
    for k, word in (("remade", "remade since the table"), ("gone", "no longer published"), ("new", "published since the table and not read")):
        if d[k]:
            print(f"  {len(d[k])} {word}: {', '.join(d[k])}")
    if d["remade"] or d["new"]:
        print(f"  make the table again (blitz header-review {a.pub} --table --write) and have it read again")
    if a.write:
        print(f"wrote {headers.write(repo, d)}; blitz ship --record puts the review on the batch page")
    else:
        print("dry run: --write keeps it as pipeline/header-review.json")


def cmd_edition_check(a) -> None:
    from . import check

    repo = Path(a.repo or f"../{a.pub}").resolve()
    words = Path(a.words).resolve() if a.words else None
    try:
        if a.make_words:
            if not words:
                raise ValueError("--make-words needs --words: where the answers file goes")
            w = check.make_words(Path(a.make_words).resolve(), a.pub, words)
            print(f"{words}: {len(w['answers'])} answers from {w['puzzles']} puzzles of gxd at {w['gxd_commit'][:10] or 'a commit not known'}, without {a.pub}/")
        d = check.run(repo, a.pub, words)
    except (ValueError, OSError) as e:
        raise SystemExit(f"blitz edition-check: {e}")
    if a.json:
        print(json.dumps(d, ensure_ascii=False, indent=1))
        return
    c = d["counts"]
    print(f"{a.pub}: {c['published']} published edition(s), {c['checked']} checked ({c['skipped']} in a form not checked): "
          f"{c['clean']} clean, {c['error']} with an error, {c['warning']} with a doubt only"
          + ("" if words else "; answers not compared with gxd's (no --words)"))
    for k in d["checks"]:
        if k["found"]:
            print(f"  {k['found']:4}  {k['code']} ({k['level']}): {k['looks_for']}")
    for line in d["policy"]:
        print(f"  across the publication: {line['says']}")
    if a.write:
        print(f"wrote {check.write(repo, d)}; blitz ship --record puts the findings on the batch page")
    else:
        print("dry run: --write keeps it as pipeline/edition-check.json")


def cmd_edition(a) -> None:
    from . import edition, ship

    repo = Path(a.repo or f"../{a.pub}").resolve()
    try:
        if a.older_path:
            rows = edition.older_path(repo)
            print(f"{repo / edition.MANIFEST}: " + ", ".join(f"{k} {n}" for k, n in rows.items()) + " (xd/ as transcriptions, no editions: "
                  "Judge's edition went out by the older path; no edition/ written)")
            return
        r = edition.run(repo, a.pub)  # the repo alone: the review site's records come in through blitz ship
    except ValueError as e:
        raise SystemExit(f"blitz edition: {e}")
    if a.json:
        print(json.dumps(r, ensure_ascii=False, indent=1))
        return
    _edition_line(r, repo)
    print("editions published: " + (", ".join(f"{b} ({v['at'][:10]})" for b, v in r["published"].items()) or "no batch's"))
    if r.get("folders_refreshed"):
        print(f"puzzle folders brought up to date (puzzle.json's shipped edition and manifest row): {', '.join(r['folders_refreshed'])}; "
              f"commit them, and send the puzzle pages again (blitz puzzle site-files, site-upload)")


def _agent_shell() -> str:
    """The name of the agent this command runs under, or "": Claude Code sets CLAUDECODE=1 in every shell it runs
    (CLAUDE_CODE_ENTRYPOINT too), and the owner's own terminal has neither."""
    import os
    return next((f"{k}={os.environ[k]}" for k in ("CLAUDECODE", "CLAUDE_CODE_ENTRYPOINT") if os.environ.get(k)), "")


def _whose_word(a, cmd: str, verb: str, repo: Path) -> tuple[str, str, dict | None]:
    """(by, via, said) of a record a blitz command writes for the owner (design/ship.md, "From the command line"), told
    apart by the shell, not by a typed name (a guard against mistakes, not a security boundary):
    - the owner's own run (no agent in the shell): by "<owner> (blitz cli)", via "blitz cli", said None;
    - an agent's run (CLAUDECODE in the shell): only with the owner's words quoted verbatim (--owner-said) and the day
      he said them (--said-on, a real day no later than today): by "Claude for the owner", via "agent for the owner".
      --asked, optional, keeps the question he was answering beside the quote (`owner_said.asked`): never counted."""
    import subprocess
    from datetime import date

    from . import edition, ship

    agent = _agent_shell()
    if agent:
        quote, on = (a.owner_said or "").strip(), (a.said_on or "").strip()
        if not quote or not on:
            raise SystemExit(f"blitz {cmd}: this shell is an agent's ({agent}). An agent {verb} only on the owner's "
                             "word: give --owner-said with his words quoted verbatim and --said-on with the day he said them "
                             "(YYYY-MM-DD). Recorded as \"Claude for the owner\" with the quote.")
        if not edition.is_day(on) or on > date.today().isoformat():
            raise SystemExit(f"blitz {cmd}: --said-on is a day no later than today, YYYY-MM-DD, not {on!r}")
        asked = (getattr(a, "asked", None) or "").strip()
        return edition.FOR_OWNER_BY, edition.FOR_OWNER, {"quote": quote, "on": on, **({"asked": asked} if asked else {})}
    if a.owner_said or a.said_on or getattr(a, "asked", None):
        raise SystemExit(f"blitz {cmd}: --owner-said, --said-on and --asked are for an agent's run on the owner's word; "
                         "this shell has no agent in it, so the record is the owner's own: leave them out")
    rule = ship.rule_of(repo)
    name = (rule.owner[0] if rule.owner else
            subprocess.run(["git", "-C", str(repo), "config", "user.name"], capture_output=True, text=True, check=False).stdout.strip())
    if not name:
        raise SystemExit(f"blitz {cmd}: no owner's name (the ship rule's `owner`, or git's user.name) to record")
    return f"{name} ({edition.CLI})", edition.CLI, None


def _said_line(said: dict | None) -> str:
    """The owner's words as the dry run and the write say them: the quote, and the question it answered (--asked)."""
    if not said:
        return ""
    return f", the owner's words of {said['on']}: \"{said['quote']}\"" + (f", answering \"{said['asked']}\"" if said.get("asked") else "")


def cmd_edition_publish(a) -> None:
    """Publish (or take back) one or more batches' editions from the command line (design/ship.md, "Publishing the
    edition"): a publish-edition:<batch> record in the publication's ledger, which the next `blitz edition`, `blitz
    ship` or `blitz puzzle ship` reads. Two modes, told apart by the shell, not by a typed name:
    - the owner's own run (no agent in the shell): by "<owner> (blitz cli)", via "blitz cli";
    - an agent's run (CLAUDECODE in the shell): only with the owner's words quoted verbatim (--owner-said) and the
      day he said them (--said-on); by "Claude for the owner", via "agent for the owner", with the quote.
    A dry run (no --write) lists per batch what would change and writes nothing."""
    from datetime import datetime, timezone

    from . import edition

    repo = Path(a.repo or f"../{a.pub}").resolve()
    if not (repo / "provenance.jsonl").exists():
        raise SystemExit(f"blitz edition-publish: {repo} has no provenance.jsonl: nothing there was shipped by blitz ship "
                         f"(give --repo <the {a.pub} repo>)")
    by, via, said = _whose_word(a, "edition-publish", "publishes", repo)
    try:
        plan = edition.publish_plan(repo, list(dict.fromkeys(a.batch)), a.take_back)
    except ValueError as e:
        raise SystemExit(f"blitz edition-publish: {e}")
    at = datetime.now(timezone.utc).isoformat(timespec="seconds")
    recs = [edition.publish_record(p["batch"], a.take_back, by, via, at, said, editions=p["becomes"])
            for p in plan if p["change"]]
    word = "taken back" if a.take_back else "published"
    if a.json:
        print(json.dumps({"plan": plan, "records": recs, "written": bool(a.write and recs)}, ensure_ascii=False, indent=1))
    for p in plan if not a.json else []:
        n, now = len(p["becomes"]), p["now"]
        if not p["change"]:
            print(f"{p['batch']}: already {word}" + (f" ({now['at'][:10]} by {now['by']})" if now else "") + ": nothing to record")
        else:
            print(f"{p['batch']}: {n} shipped puzzle(s)' edition(s) would be {word}" + (" (rows go back to held: not-published)" if a.take_back else ""))
        if p["unshipped"]:
            print(f"  {len(p['unshipped'])} of them the batch's ship record of {p['record']['at'][:10]} does not count as shipped "
                  f"({p['record']['shipped']} shipped there); publishing publishes their editions too:")
            for x, why in p["unshipped"]:
                print(f"    {x}  {why}")
        if p["stays"]:
            print(f"  {len(p['stays'])} stay held whatever the mark:")
            for x, why in p["stays"]:
                print(f"    {x}  {why}")
        if p["rows"].get("withdrawn"):
            print(f"  {p['rows']['withdrawn']} withdrawn (not in xd/), unchanged")
    if not recs:
        return
    if not a.json:
        print(f"recorded as: by {by!r}, via {via!r}" + _said_line(said))
    if not a.write:
        print(f"dry run: --write appends {len(recs)} publish-edition record(s) to {repo / 'fixes' / 'decisions.jsonl'}")
        return
    edition.append_ledger(repo, recs)
    print(f"wrote {len(recs)} record(s) to {repo / 'fixes' / 'decisions.jsonl'}; `blitz edition {a.pub}` (or the batch's next "
          f"blitz ship) writes shipped.tsv with them; commit and push the publication repo")


def cmd_proof_ready(a) -> None:
    """The owner's Ready (or Not ready) on puzzles' proofs from the command line (design/ship.md, "Who can give a
    Ready"): a proof:<pid> record in the publication's ledger on the packet's version, which the next `blitz ship`
    reads as it reads the owner's Ready on the proof page. It applies no edit. Two modes, as edition-publish
    (_whose_word). A dry run (no --write) says, per puzzle, the version and the ship rule's answer now and after."""
    from datetime import datetime, timezone

    from . import edition, ship
    from .work import Stop

    repo, packets = Path(a.repo or f"../{a.pub}").resolve(), Path(a.packets).resolve()
    if not (repo / "fixes").is_dir():
        raise SystemExit(f"blitz proof-ready: {repo} has no fixes/ folder (give --repo <the {a.pub} repo>)")
    answer = "notready" if a.not_ready else "ready"
    by, via, said = _whose_word(a, "proof-ready", "says Ready", repo)
    at = datetime.now(timezone.utc).isoformat(timespec="seconds")
    try:
        plan = ship.proof_ready_plan(repo, packets, list(dict.fromkeys(a.pid)), answer, by, via, at, said, a.note or "", a.batch or "")
    except Stop as e:
        raise SystemExit(f"blitz proof-ready: {e}")
    recs = [p["record"] for p in plan if p["change"]]
    word = "Not ready" if a.not_ready else "Ready"
    if a.json:
        print(json.dumps({"plan": plan, "records": recs, "written": bool(a.write and recs)}, ensure_ascii=False, indent=1))
    for p in plan if not a.json else []:
        st = lambda s: f"{s['status']}" + (f" ({s['reason']})" if s["reason"] else f" (rule {s['rule']})" if s["rule"] else "") + f": {s['why']}"
        print(f"{p['pid']}: {word} on version {p['xd']}" + (f" (the packet counts {', '.join(p['current'][1:])} as the same)" if len(p["current"]) > 1 else ""))
        if not p["change"]:
            print(f"  already said by {by} on this version: nothing to record")
        print(f"  now:   {st(p['now'])}")
        if p["change"]:
            print(f"  after: {st(p['after'])}")
    if not recs:
        return
    if not a.json:
        print(f"recorded as: by {by!r}, via {via!r}" + _said_line(said)
              + ". No edit rides on it: the packet's xd is what ships.")
    if not a.write:
        print(f"dry run: --write appends {len(recs)} proof record(s) to {repo / 'fixes' / 'decisions.jsonl'}")
        return
    edition.append_ledger(repo, recs)
    print(f"wrote {len(recs)} record(s) to {repo / 'fixes' / 'decisions.jsonl'}; the batch's next `blitz ship {a.pub} --proof "
          f"{packets} --write` ships by it; commit and push the publication repo")


def cmd_inferred_squares(a) -> None:
    from . import ship

    repo = Path(a.repo or f"../{a.pub}").resolve()
    rows = ship.inferred_list(repo)
    if a.json:
        print(json.dumps(rows, indent=1, ensure_ascii=False))
        return
    for x in rows:
        print(f"{x['pid']} {x['key'][5:]}: {x['letter']} from {', '.join(f'{k} {v}' for k, v in x['words'].items())}; "
              f"read {', '.join((y.get('text') or '?') + '/' + (y.get('how') or '-') for y in x['readings'])}  {x['proof']}")
    print(f"{len(rows)} key letter(s) shipped inferred from their words, not read ({repo / 'provenance.jsonl'})")


def cmd_settle_squares(a) -> None:
    """Squares to settle (src/blitz/settle.py, formats/settle-squares.md): build the list, serve the page locally,
    or take the page's answers into the publication's ledger."""
    from . import settle
    from .work import Stop

    try:
        if a.step == "build":
            if not a.pub or not a.packets:
                raise Stop("build needs <pub> and --packets")
            repo = Path(a.repo or f"../{a.pub}").resolve()
            res = settle.build(Path(a.packets), a.pub, repo, a.batch or "", a.pid, Path(a.out) if a.out else None)
            c = res["counts"]
            print(f"{c['squares']} squares to settle in {c['puzzles']} puzzles ({c['published']} in published puzzles); "
                  f"{len(res['left_out'])} reads left out (not agreed, or read from the word)")
            print(f"wrote {Path(a.out) if a.out else Path(a.packets) / 'settle-squares.json'}")
        elif a.step == "publish":
            if not a.list or not a.packets:
                raise Stop("publish needs --list and --packets")
            keys = settle.publish(Path(a.list), Path(a.packets), dry_run=not a.write)
            print(f"{'would put' if not a.write else 'put'} {len(keys)} files on R2: {keys[0]} and {len(keys) - 1} key images"
                  + ("" if a.write else " (dry run: --write puts them)"))
        elif a.step == "serve":
            if not a.list or not a.packets:
                raise Stop("serve needs --list and --packets")
            settle.serve(Path(a.list), Path(a.packets), Path(a.rows or settle.LOCAL_ROWS), a.port)
        else:
            if not a.pub or not a.list:
                raise Stop("take-in needs <pub> and --list")
            repo = Path(a.repo or f"../{a.pub}").resolve()
            if not (repo / "fixes").is_dir():
                raise Stop(f"{repo} has no fixes/ folder (give --repo <the {a.pub} repo>)")
            lst = json.loads(Path(a.list).read_text(encoding="utf-8"))
            if lst.get("format") != settle.FORMAT or lst.get("pub") != a.pub:
                raise Stop(f"{a.list} is not a {settle.FORMAT} list for {a.pub}")
            if a.rows:
                rows, source = settle.LocalRows(Path(a.rows)).rows(), f"local:{Path(a.rows).name}"
                if not a.local_ok:
                    raise Stop("rows from a local file are tests, not a person's word: give --local-ok to take them in anyway")
            else:
                rows, source = settle.site_rows(a.pub)
            res = settle.take_in(repo, lst, [r for r in rows if r.get("pub") == a.pub], source, write=a.write)
            from .ship import kind_of, rule_of
            rule = rule_of(repo, lst.get("batch") or "")
            for r in res["taken"]:
                print(f"{r['square']['pid']} {r['square']['cell']}: {r['answer']}{' -> ' + r['correction'] if r.get('correction') else ''}"
                      f" by {r['by']} ({kind_of(r, rule)})")
            for k, why in res["refused"]:
                print(f"refused {k}: {why}")
            print(f"{len(res['taken'])} to take in, {res['already']} already in the ledger, {len(res['refused'])} refused")
            if res["taken"]:
                print(f"wrote them to {repo / 'fixes' / 'decisions.jsonl'}: commit and push the publication repo" if a.write
                      else "dry run: --write appends them to the ledger")
    except Stop as e:
        raise SystemExit(f"blitz settle-squares: {e}")


def cmd_ship_export(a) -> None:
    from . import ship

    repo = Path(a.repo or f"../{a.pub}").resolve()
    scans = Path(a.scans or f"../{a.pub}-scans").resolve()
    r = ship.export(repo, Path(a.dest), a.pub, scans if scans.exists() else None, a.shelf or "", a.archive or "", a.received or "",
                    a.feature_as, a.pages, a.name or "")
    print(f"{len(r['exported'])} puzzle(s) in {Path(a.dest) / r['shelf']}; {len(r['held'])} held back (held-back.tsv); "
          f"{r['pages']} source page(s) (source-pages.tsv), {r['pages_not_in_scans']} not in the scans repo; "
          f"{r['no_capture_date']} receipt(s) with no capture date")
    print(f"notes: {r['notes_from']}")
    for x, why in r["held"]:
        print(f"  held back {x}: {why}")
    print(f"nothing was sent anywhere. Lint it:  python ../xd/xdlint.py --profile gxd {Path(a.dest) / r['shelf']}")


def cmd_gxd_ids(a) -> None:
    import subprocess

    from . import ship

    repo = Path(a.repo or f"../{a.pub}").resolve()
    git = lambda *args: subprocess.run(["git", "-C", str(Path(a.gxd).resolve()), *args], capture_output=True, text=True,
                                       encoding="utf-8", check=True).stdout
    receipts = git("show", f"{a.ref}:receipts.tsv")
    files = {Path(f).name.removesuffix(".stub").removesuffix(".xd") for f in git("ls-tree", "-r", "--name-only", a.ref).splitlines()
             if f.endswith((".xd", ".xd.stub"))}
    try:
        r = ship.gxd_ids(repo, a.pub, receipts, files, a.mr or "", a.write)
    except ValueError as e:
        sys.exit(f"blitz gxd-ids: {e}")
    for xdid, old, new in r["changed"]:
        print(f"  {xdid}: {old or '(none)'} -> {new or '(none: not in gxd)'}")
    print(f"{len(r['changed'])} of {r['rows']} gxd id(s) {'changed' if a.write else 'would change'} (gxd at {a.ref}); "
          f"{len(r['missing'])} not in gxd's receipts" + ("" if a.write else " (--write to save)"))


def cmd_drop(a) -> None:
    s = work.drop(_root())
    print(f"Dropped {s['pr']}; its claims expire after 48 hours." if s else "No run to drop.")


def _utf8_output() -> None:
    """Reports quote OCR text and reviewers' notes (theta, accents, euro signs); a Windows console
    (cp1252) can't print those and `blitz feedback` died on one. Write UTF-8 instead."""
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass


def cmd_records(a) -> None:
    from .records import build
    pages = build(Path(a.pub_repo).resolve(), Path(a.out), Path(a.cache), only=a.only or None, pub=a.pub,
                  images_base=a.images_base, copy_images=a.copy_images)
    print(f"{len(pages)} record pages in {a.out}")


def cmd_harvest(a) -> None:
    from .harvest import cli as H

    H.main(a)


def cmd_puzzle(a) -> None:
    from .run import cli as R

    R.main(a)


def cmd_drive(a) -> None:
    from .run import drive as D

    sys.exit(D.main(a))


def cmd_world(a) -> None:
    from . import world as W

    sys.exit(W.main(a))


def main(argv=None) -> None:
    _utf8_output()
    p = argparse.ArgumentParser(prog="blitz", description=__doc__.split("\n\n")[0],
                                formatter_class=argparse.RawDescriptionHelpFormatter,
                                epilog=__doc__.split("\n\n", 1)[1])
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("doctor").set_defaults(fn=cmd_doctor)
    q = sub.add_parser("start", help="claim puzzles with a draft pull request and download them")
    q.add_argument("count", type=int, nargs="?", default=3)
    q.add_argument("pub", nargs="?", help="judge or games (default: whichever is next)")
    q.add_argument("--hand", action="store_true", help="review by hand in the browser editor")
    q.add_argument("--model", help="the model Claude reviews with, e.g. claude-fable-5-1")
    q.add_argument("--list-me", action="store_true", help="add your GitHub name to the contributors page")
    q.set_defaults(fn=cmd_start)
    sub.add_parser("status").set_defaults(fn=cmd_status)
    q = sub.add_parser("instructions")
    q.add_argument("pub", nargs="?")
    q.set_defaults(fn=cmd_instructions)
    q = sub.add_parser("text", help="(re)write text.md for puzzles")
    q.add_argument("puzzles", nargs="+")
    q.set_defaults(fn=cmd_text)
    q = sub.add_parser("check-format", help="check proof packets, xd files, assembly records and a ship record's grades against formats/ (reads files only)")
    q.add_argument("paths", nargs="+", help="a packet folder, an .xd file, a folder of either, or a harvest's assembly/ folder")
    q.add_argument("--lines", action="store_true", help="every line with its packet, not counts by kind")
    q.add_argument("--notes", action="store_true", help="also show notes (older forms, things today's writers add)")
    q.add_argument("--artifacts", help="for assembly records: the store their outputs are in (xword-ocr .cache/artifacts)")
    q.set_defaults(fn=cmd_check_format)
    q = sub.add_parser("sheets", help="crops of the scan on contact sheets (added to the puzzle's earlier ones)")
    q.add_argument("puzzle")
    q.add_argument("targets", nargs="*")
    q.add_argument("--fresh", action="store_true", help="start the puzzle's sheets over")
    q.set_defaults(fn=cmd_sheets)
    q = sub.add_parser("finish", help="turn draft.json into review.json")
    q.add_argument("puzzles", nargs="+")
    q.add_argument("--model")
    q.set_defaults(fn=cmd_finish)
    q = sub.add_parser("submit", help="send reviews to your pull request")
    q.add_argument("puzzles", nargs="+")
    q.set_defaults(fn=cmd_submit)
    q = sub.add_parser("watch", help="a live page of the reviews as they happen")
    q.add_argument("folder", nargs="?")
    q.add_argument("--port", type=int, default=8770)
    q.add_argument("--no-browser", action="store_true")
    q.set_defaults(fn=cmd_watch)
    q = sub.add_parser("feedback", help="the reviewers' notes on the tools, grouped")
    q.add_argument("folder", nargs="?")
    q.set_defaults(fn=cmd_feedback)
    q = sub.add_parser("decisions", help="your accept/reject decisions from the watch page, as one file for import")
    q.add_argument("folder", nargs="?")
    q.add_argument("-o", "--out")
    q.set_defaults(fn=cmd_decisions)
    sub.add_parser("drop").set_defaults(fn=cmd_drop)
    sub.add_parser("site-build", help="write docs/review/: the public review page").set_defaults(fn=cmd_site_build)
    q = sub.add_parser("site-publish", help="put a folder's reviewed puzzles on the public review site")
    q.add_argument("folder")
    q.add_argument("--batch", help="a name for this batch (default: the folder's name)")
    q.add_argument("--dry-run", action="store_true", help="list what would be published")
    q.add_argument("--skip", nargs="+", metavar="PUZZLE", help="leave these puzzles out (e.g. already imported ones)")
    q.add_argument("--squares-only", action="store_true",
                   help="only the folder's key squares (key-squares.json and the key images): the puzzles' "
                        "review pages aren't opened")
    q.add_argument("--force", action="store_true", help="upload every file, even ones the site already has byte for byte")
    q.set_defaults(fn=cmd_site_publish)
    q = sub.add_parser("hand-packets", help="proof packets from puzzles read by hand from the scan (xd + boxes file each)")
    q.add_argument("src", help="the folder of hand-read <xdid>.xd, <xdid>.boxes.json and doubts-<xdid>.md")
    q.add_argument("--pages", required=True, help="the folder of page images the boxes files name")
    q.add_argument("--dest", required=True, help="where to write the packets (one folder per xdid)")
    q.add_argument("--only", nargs="+", metavar="XDID", help="just these puzzles")
    q.add_argument("--model", help="who read them, for the packet's record (e.g. claude-opus-5-5)")
    q.set_defaults(fn=cmd_hand_packets)
    q = sub.add_parser("site-retire-batch", help="take a whole batch off the review site (its puzzles closed, "
                                                 "its batch page entry removed); the files stay in the bucket")
    q.add_argument("name")
    q.add_argument("--dry-run", action="store_true")
    q.set_defaults(fn=cmd_site_retire_batch)
    q = sub.add_parser("site-publish-batch", help="the batch page's records (a snapshot of a running watch's batch) "
                                                  "to the review site's /review/batch/")
    q.add_argument("name", help="the batch's name on the site, e.g. games-1977-79 (as site-publish --batch)")
    q.add_argument("--title", help="its heading, e.g. 'GAMES 1977-79' (default: the name)")
    q.add_argument("--watch", default="http://127.0.0.1:8772", help="the running watch (xword-ocr 0.x watch) to snapshot")
    q.add_argument("--packets", help="instead of a watch: a folder of proof packets read by hand (blitz hand-packets)")
    q.add_argument("--pub", help="with --packets: the publication's id, e.g. newyorkworld")
    q.add_argument("--run", help="the text step run (default: the watch's current one, from the publication's "
                                 "pipeline/triage/runs.json)")
    q.add_argument("--out", help="where to write the snapshot (default: ../blitz-work/site-batch/<name>)")
    q.add_argument("--dry-run", action="store_true", help="write the snapshot, upload nothing")
    q.add_argument("--keep", action="store_true", help="upload the snapshot already in --out instead of making it again")
    q.add_argument("--force", action="store_true", help="upload every file, even ones the site already has byte for byte")
    q.set_defaults(fn=cmd_site_publish_batch)
    q = sub.add_parser("key-squares", help="the answer-key squares worth a person's glance (the OCR was unsure, or "
                                           "the word check), for the key-squares page")
    q.add_argument("folder", help="packets (task-packets --current-review), e.g. ../xword-ocr/harvests/judge/tasks-final")
    q.add_argument("--pub", required=True)
    q.add_argument("--repo", help="the publication's checkout, with xd/ and fixes/ (default: ../<pub>)")
    q.add_argument("--gxd", help="a gxd checkout, for the word list (default: ../xd/gxd)")
    q.set_defaults(fn=cmd_key_squares)
    q = sub.add_parser("checkup", help="the grade of each reviewed puzzle (check closely / worth a look / looks clean) and why")
    q.add_argument("folder", nargs="?")
    q.add_argument("--all", action="store_true", help="also list the puzzles that are only worth a look")
    q.set_defaults(fn=cmd_checkup)
    q = sub.add_parser("site-sync", help="a publication repo's results page and batch ship records, as committed on its "
                                         "main, to the review site (only results/ and batch/<batch>/; deletes nothing)")
    q.add_argument("repo", help="the publication repo's checkout")
    q.add_argument("--dry-run", action="store_true", help="read the bucket and say what would be sent; send nothing")
    q.add_argument("--skip-without-secrets", action="store_true",
                   help="with no R2 secrets in the environment, say so and exit 0 (a workflow in a repo without them)")
    q.add_argument("--no-check", action="store_true", help="send results/<pub>.json even when `blitz puzzle results` "
                                                          "would now write it differently")
    q.set_defaults(fn=cmd_site_sync)
    sub.add_parser("site-status", help="how many puzzles on the site have been checked, by how many helpers, and where they disagree").set_defaults(fn=cmd_site_status)
    q = sub.add_parser("site-import", help="what helpers decided on the site, for xword-ocr 0.x import-reviews --decisions")
    q.add_argument("-o", "--out")
    q.add_argument("--agreed", action="store_true", help="only puzzles two or more helpers agree on (see site-status)")
    q.set_defaults(fn=cmd_site_import)
    q = sub.add_parser("sync", help="bring the review site's work into the record: site-import, a dry-run import "
                                     "(stops on surprises), then with --go import, relink, signoff, volunteer-sync and "
                                     "a check that only this batch's puzzles changed")
    q.add_argument("pub")
    q.add_argument("folder", help="the batch's packets on the site (task-packets --current-review), "
                                  "e.g. ../xword-ocr/harvests/games/tasks-site1")
    q.add_argument("--by", default="review site", help="who the folder's own review.json files would be credited to "
                                                       "(a current-review folder should credit nothing to it)")
    q.add_argument("--decisions", help="a site-import file instead of fetching")
    q.add_argument("--repo", help="the publication's checkout (default ../<pub>)")
    q.add_argument("--xword-ocr", default="../xword-ocr", help="the folder with harvests/<pub> (the old pipeline's; "
                                                           "its commands run with xword-ocr 0.x's code: --xword-ocr-0x)")
    q.add_argument("--xword-ocr-0x", help="a checkout of xword-ocr's branch 0.x (default $XWORD_OCR_0X, else "
                                          "~/Projects/xword-ocr-0.x)")
    q.add_argument("--go", action="store_true", help="do it (default: the dry run and its report)")
    q.add_argument("--commit", action="store_true", help="commit the publication's repo at the end")
    from .sync import MAX_LINES
    q.add_argument("--max-lines", type=int, default=MAX_LINES, help="refuse crediting anyone with more ledger lines than this")
    q.add_argument("--json", action="store_true")
    q.set_defaults(fn=cmd_sync)
    q = sub.add_parser("hand-ready", help="an AI's Ready on each puzzle read by hand in a packets folder, into the "
                                            "publication's ledger (dry run without --write): a review done outside the site")
    q.add_argument("pub")
    q.add_argument("--proof", required=True, help="the hand-packets folder")
    q.add_argument("--by", required=True, help="who said it, e.g. \"Claude (double read, newyorkworld second-read)\"")
    q.add_argument("--note", required=True, help="what the Ready rests on; the puzzle's provenance quotes it")
    q.add_argument("--hold", action="append", help="xdids to leave without it (comma-separated, repeatable): held for a person")
    q.add_argument("--repo", help="the publication's checkout (default ../<pub>)")
    q.add_argument("--write", action="store_true", help="append the records to fixes/decisions.jsonl")
    q.set_defaults(fn=cmd_hand_ready)

    q = sub.add_parser("ship", help="a batch's reviewed puzzles into the publication repo's xd/ under the ship rule; which "
                                     "are shipped, shippable and held, with the reason (dry run without --write)")
    q.add_argument("pub")
    q.add_argument("--proof", required=True, help="the run's proof packets, e.g. ../xword-ocr/harvests/games-7779/proof/run15-restart")
    q.add_argument("--batch", help="the batch's name on the review site (default: the run's name)")
    q.add_argument("--repo", help="the publication's checkout (default ../<pub>)")
    q.add_argument("--decisions", help="a site-import file instead of fetching helpers' decisions from the review site. With "
                                       "--record or --write its records are written into the publication's ledger: point a "
                                       "hand-made file only at a scratch copy")
    q.add_argument("--no-site", action="store_true", help="the ledger only: don't read the review site")
    q.add_argument("--ai-ready", choices=("off", "both", "ai", "either"),
                   help="let an AI count as the one Ready: both (the AI reviewer's Ready and a passing ship check), ai (the "
                        "AI's Ready alone) or either; ship-rule.json's \"batches\" can set it for one batch; "
                        "default: the publication's fixes/ship-rule.json, else off")
    q.add_argument("--ignore", action="append", help="a reviewer whose decisions don't count (repeatable; replaces "
                                                     "ship-rule.json's list)")
    q.add_argument("--ship-grades", help="ship by grade with no person's Ready: a list of clean, reviewed, doubts, incomplete "
                                         "(or all, or off); default: the publication's fixes/ship-rule.json (ship_grades), else off")
    q.add_argument("--scope", help="a scope rule to try, as a file ({\"cryptic\": \"defer\"}); default: the publication's fixes/scope.json")
    q.add_argument("--write", action="store_true", help="write the xd files, ledger records, provenance and the ship record")
    q.add_argument("--reform", action="store_true",
                   help="ship again a shipped puzzle whose xd the publication's rules alone change (a printed note a note_line "
                        "rule places; the note on key letters illegible in the print, recorded after it shipped), the reason "
                        "kept in its provenance row; without it such a puzzle stays as shipped")
    q.add_argument("--backfill-records", action="store_true",
                   help="list the provenance rows that give edit records to puzzles shipped before ship kept them; with "
                        "--write, append them (nothing else is written, no xd is touched)")
    q.add_argument("--record", action="store_true", help="status only: write the batch's ship record (pipeline/ship/<batch>.json) "
                                                         "and ship nothing")
    q.add_argument("--snapshot", action="append", help="also write ship.json into this batch snapshot folder (repeatable)")
    q.add_argument("--publish", action="store_true", help="put the ship record (ship.json) and its as-shipped files on the review site, beside the batch's batch.json; "
                                                         "this does not publish the edition (the owner's Publish the edition on the batch page does)")
    q.add_argument("--json", action="store_true")
    q.set_defaults(fn=cmd_ship)
    q = sub.add_parser("inferred-squares", help="the list to return to: every key letter that shipped inferred from its "
                       "crossing words (illegible in the key), from provenance.jsonl")
    q.add_argument("pub")
    q.add_argument("--repo", help="the publication's checkout (default ../<pub>)")
    q.add_argument("--json", action="store_true")
    q.set_defaults(fn=cmd_inferred_squares)
    q = sub.add_parser("ship-export", help="the gxd export of the publication's shipped puzzles, as files: nothing is sent")
    q.add_argument("pub")
    q.add_argument("--dest", required=True, help="where to write it, e.g. ../blitz-work/gxd-export-games")
    q.add_argument("--repo", help="the publication's checkout (default ../<pub>)")
    q.add_argument("--scans", help="the publication's scans repo, for capture dates and page files (default ../<pub>-scans)")
    q.add_argument("--shelf", help="gxd's folder for the publication (default: the pubid)")
    q.add_argument("--archive", help="the source archive's name, the receipts' InternalSource (default <pub>-scans-<date>.zip)")
    q.add_argument("--received", help="ReceivedTime for the receipts (default: today)")
    q.add_argument("--feature-as", help="the gxd header a Feature becomes, e.g. Category (default: left out, not decided)")
    q.add_argument("--pages", action="store_true", help="also copy the source pages into <dest>/source/")
    q.add_argument("--name", help="the publication's name for gxd's publications.tsv (default: the pubid in capitals)")
    q.set_defaults(fn=cmd_ship_export)
    q = sub.add_parser("gxd-ids", help="gxd-exports.tsv's gxd_id from gxd's receipts.tsv, after gxd imports the publication's "
                                       "editions (gxd letters puzzles its own way; crossref and the record pages go by this id)")
    q.add_argument("pub")
    q.add_argument("--gxd", default="../gxd", help="a gxd clone (default ../gxd); its receipts.tsv and files are read at --ref")
    q.add_argument("--ref", default="HEAD", help="gxd's commit to read, e.g. upstream/master (default HEAD)")
    q.add_argument("--repo", help="the publication's checkout (default ../<pub>)")
    q.add_argument("--mr", help="the gxd merge request that carried them, for gxd_mr where empty, e.g. rabidrat/gxd!512")
    q.add_argument("--write", action="store_true", help="save gxd-exports.tsv (default: say what would change)")
    q.set_defaults(fn=cmd_gxd_ids)
    q = sub.add_parser("edition", help="each shipped puzzle's edition (edition/<xdid>.xd: the misprint corrections and the Notes "
                                        "rule applied, with a note for each) and the manifest shipped.tsv; xd/ is untouched")
    q.add_argument("pub")
    q.add_argument("--repo", help="the publication's checkout (default ../<pub>)")
    q.add_argument("--older-path", action="store_true",
                   help="the one-off manifest of a publication shipped before the edition step (Judge): its xd/ files listed as "
                        "transcriptions with no edition")
    q.add_argument("--json", action="store_true")
    q.set_defaults(fn=cmd_edition)
    q = sub.add_parser("edition-publish", help="publish (or take back) one or more batches' editions: a publish-edition:<batch> "
                                               "record in the publication's ledger, the owner's own or, from an agent's shell, "
                                               "\"Claude for the owner\" with his words quoted (dry run without --write)")
    q.add_argument("pub")
    q.add_argument("--batch", action="append", required=True, help="a batch whose edition to publish (repeatable)")
    q.add_argument("--repo", help="the publication's checkout (default ../<pub>)")
    q.add_argument("--take-back", action="store_true", help="take the editions back: their rows go back to held")
    q.add_argument("--owner-said", help="an agent's run only: the owner's words that tell it to, quoted verbatim")
    q.add_argument("--said-on", help="an agent's run only: the day the owner said them, YYYY-MM-DD")
    q.add_argument("--asked", help="an agent's run only, optional: the question the owner was answering, kept beside his "
                                   "words and shown after them (never counted)")
    q.add_argument("--write", action="store_true", help="append the records to the ledger (default: say what would change)")
    q.add_argument("--json", action="store_true")
    q.set_defaults(fn=cmd_edition_publish)
    q = sub.add_parser("proof-ready", help="the owner's Ready (or Not ready) on one or more puzzles' proofs: a proof:<pid> record "
                                           "on the packet's version, the owner's own or, from an agent's shell, \"Claude for the "
                                           "owner\" with his words quoted (dry run without --write)")
    q.add_argument("pub")
    q.add_argument("--packets", "--proof", dest="packets", required=True, help="the run's proof packets (the folder blitz ship's --proof names)")
    q.add_argument("--pid", action="append", required=True, help="a puzzle's id in the run (repeatable)")
    q.add_argument("--repo", help="the publication's checkout (default ../<pub>)")
    q.add_argument("--batch", help="the batch's name (default: the run's name), for its ship rule")
    q.add_argument("--not-ready", action="store_true", help="say Not ready instead: a person's Not ready holds the puzzle for the owner")
    q.add_argument("--note", help="what the owner said about it, kept as the record's note")
    q.add_argument("--owner-said", help="an agent's run only: the owner's words that tell it to, quoted verbatim")
    q.add_argument("--said-on", help="an agent's run only: the day the owner said them, YYYY-MM-DD")
    q.add_argument("--asked", help="an agent's run only, optional: the question the owner was answering, kept beside his "
                                   "words and shown after them (never counted)")
    q.add_argument("--write", action="store_true", help="append the records to the ledger (default: say what would change)")
    q.add_argument("--json", action="store_true")
    q.set_defaults(fn=cmd_proof_ready)
    q = sub.add_parser("settle-squares", help="the key squares where two blind readers agree on the print and something else "
                                              "says another letter: build the list, serve the page locally, take its answers in")
    q.add_argument("step", choices=("build", "serve", "publish", "take-in"))
    q.add_argument("pub", nargs="?")
    q.add_argument("--packets", "--proof", dest="packets", help="the run's proof packets")
    q.add_argument("--repo", help="the publication's checkout (default ../<pub>)")
    q.add_argument("--batch", help="the batch's name, for its ship rule")
    q.add_argument("--pid", action="append", help="build: only these puzzles (repeatable)")
    q.add_argument("--out", help="build: where to write the list (default <packets>/settle-squares.json)")
    q.add_argument("--list", help="serve, take-in: the list (settle-squares.json)")
    q.add_argument("--rows", help="serve: the local file standing in for the site's square_calls table (default "
                                  "~/.blitz-local/square_calls.jsonl); take-in: take that file's rows instead of the site's")
    q.add_argument("--local-ok", action="store_true", help="take-in: take a local file's rows (tests) anyway")
    q.add_argument("--port", type=int, default=8766)
    q.add_argument("--write", action="store_true", help="take-in: append the records to the ledger; publish: put the files on R2")
    q.set_defaults(fn=cmd_settle_squares)
    q = sub.add_parser("edition-check", help="mechanical checks over every published edition as one pass: unknown squares, numbering, "
                                             "clues with no text, answers gxd has never seen, garbled notes, header outliers "
                                             "(formats/edition-check.md); the batch page lists what it finds")
    q.add_argument("pub")
    q.add_argument("--repo", help="the publication's checkout (default ../<pub>)")
    q.add_argument("--words", help="gxd's answers, as --make-words wrote them; without it the answers are not compared with gxd's")
    q.add_argument("--make-words", metavar="GXD", help="make the answers file at --words from this gxd checkout first (minutes; made again when gxd moves)")
    q.add_argument("--write", action="store_true", help="keep the result as pipeline/edition-check.json")
    q.add_argument("--json", action="store_true")
    q.set_defaults(fn=cmd_edition_check)
    q = sub.add_parser("scan-audit", help="the scan audit of a sample of the published editions (formats/scan-audit.md): --plan says which "
                                          "puzzles and why; a model writes a verdict for each from the packet's crops; without --plan the "
                                          "verdicts are collected into pipeline/scan-audit.json, which the batch page lists")
    q.add_argument("pub")
    q.add_argument("--repo", help="the publication's checkout (default ../<pub>)")
    q.add_argument("--plan", action="store_true", help="make the plan: the puzzles the edition check doubts for their squares, and a fixed sample of the rest")
    q.add_argument("--proof", action="append", help="with --plan: a proof folder that holds the packets (repeatable)")
    q.add_argument("--one-in", type=int, default=8, help="with --plan: the sample's share of the puzzles the edition check does not doubt (default 8)")
    q.add_argument("--write", action="store_true", help="keep the plan (pipeline/scan-audit/plan.json) or the collected audit (pipeline/scan-audit.json)")
    q.add_argument("--json", action="store_true")
    q.set_defaults(fn=cmd_scan_audit)
    q = sub.add_parser("header-review", help="the header review (formats/header-review.md): --table writes the headers of every published "
                                             "edition as one table; a model reads it and writes its findings; without --table the "
                                             "findings are collected into pipeline/header-review.json, which the batch page lists")
    q.add_argument("pub")
    q.add_argument("--repo", help="the publication's checkout (default ../<pub>)")
    q.add_argument("--table", action="store_true", help="make the table of every published edition's headers")
    q.add_argument("--write", action="store_true", help="keep the table (pipeline/header-review/table.json) or the collected review (pipeline/header-review.json)")
    q.add_argument("--json", action="store_true")
    q.set_defaults(fn=cmd_header_review)
    q = sub.add_parser("records", help="the public record page of each transcribed puzzle (everypuzzleproject.org/<pub>/<date>/)")
    q.add_argument("pub_repo", help="the publication's repo, e.g. ../judge")
    q.add_argument("--pub", help="the publication (default: the repo folder's name)")
    q.add_argument("--out", required=True, help="folder for the pages: <out>/<date>/index.html")
    q.add_argument("--cache", default=".records-cache", help="where the review packages are downloaded to")
    q.add_argument("--only", nargs="*", help="just these xdids")
    q.add_argument("--images-base", help="serve images from here instead of the R2 package (e.g. a custom domain)")
    q.add_argument("--copy-images", action="store_true", help="copy the images beside each page (a local preview)")
    q.set_defaults(fn=cmd_records)
    q = sub.add_parser("site-close", help="take puzzles off the public review site")
    q.add_argument("puzzles", nargs="+")
    q.set_defaults(fn=cmd_site_close)
    from .run import cli as R
    R.add_parser(sub, cmd_puzzle)
    from .run import drive as D
    D.add_parser(sub, cmd_drive)
    from . import world as W
    W.add_parser(sub, cmd_world)
    q = sub.add_parser("harvest", help="the harvest (design/rethink.md 2b; formats/issue-folder.md): scan, pages, map-task, "
                                       "map-collect, count, pair, results")
    q.add_argument("step", choices=["scan", "pages", "map-task", "map-collect", "count", "pair", "results", "confirm-part", "confirm-link", "confirm-repeat", "confirm-kind"])
    q.add_argument("repo", help="the publication repo (its rules/harvest.json)")
    q.add_argument("--issues", nargs="*", default=[], help="issue dates (default: --issues-file, else every issue with a page scan)")
    q.add_argument("--issues-file", help="a TSV whose first column is the issue date")
    q.add_argument("--run", help="the run folder outside the repos: page scans in <run>/pages, map tasks in <run>/map "
                                 "(default $EPP_RUNS/harvest/<publication>, else ~/Projects/blitz-work/runs/harvest/<publication>)")
    q.add_argument("--xword-ocr", help="the checkout of the pinned xword-ocr (default $XWORD_OCR, else ~/Projects/xword-ocr; "
                                       "it must be the release src/blitz/toolset.py pins)")
    q.add_argument("--cache", default=str(Path.home() / "Projects" / "xword-ocr" / ".cache" / "ia"), help="the page-image cache")
    q.add_argument("--folder", help="a page folder (pages.tsv) the scans come from (publications with a folder source)")
    q.add_argument("--workers", type=int, default=3)
    q.add_argument("--task", help="map-collect: the task folder (default <run>/map/<issue>)")
    q.add_argument("--model", default="claude-opus-5-5", help="map-collect: the model that mapped the issue")
    q.add_argument("--tokens", type=int, help="map-collect: tokens the agent used")
    q.add_argument("--seconds", type=float, help="map-collect: the agent's wall-clock seconds")
    q.add_argument("--no-pins", action="store_true", help="pair: ignore pairings a person pinned (a blind measurement)")
    q.add_argument("--device", default="auto", choices=["auto", "cpu", "cuda"],
                   help="pair: where xword-ocr's key fit runs (auto: a CUDA GPU when xword-ocr has its gpu extra)")
    q.add_argument("--force", action="store_true", help="scan: scan again even when a page scan exists")
    q.add_argument("--truth", help="results: the scoring script's output (JSON) to record as harvest/results.json")
    q.add_argument("--grid", help="confirm-part: the grid that is a part of another (the finder split one printed grid)")
    q.add_argument("--part-of", help="confirm-part: the grid it is a part of")
    q.add_argument("--same-as", help="confirm-repeat: the grid it repeats (this issue's), <issue>/<grid> for a reprint, or gxd:<xdid> for a reprint of a puzzle outside the publication")
    q.add_argument("--kind", help="confirm-kind: the grid's kind of puzzle (diagramless: a blank printed grid; the map said crossword)")
    q.add_argument("--by", help="confirm-part: the person whose decision it is")
    q.add_argument("--source", help="confirm-part: where the decision was given (a relayed decision says by whom)")
    q.add_argument("--note", help="confirm-part: a note kept with the decision")
    q.add_argument("--undo", action="store_true", help="confirm-part: record that the grid is a puzzle of its own after all")
    q.set_defaults(fn=cmd_harvest)
    a = p.parse_args(argv)
    try:
        a.fn(a)
    except work.Stop as e:
        sys.exit(str(e))


if __name__ == "__main__":
    main()
