"""`blitz harvest <step> <repo>`: the harvest's steps over a publication repo (formats/issue-folder.md).

    scan         xword-ocr's page tools on every page of every scan of the issues (`xword-ocr pages`), into
                 <run>/pages/<scan>.json; a scan already done is not done again (the stages reuse their records
                 in <repo>/pipeline/ anyway)
    pages        tier one: issues/<issue>/pages.json (folios, grids, blocks, pointers, duplicates)
    map-task     tier two's task folder for a model agent: <run>/map/<issue>/
    map-collect  the agent's map.json, checked, into issues/<issue>/map.json
    count        issues/<issue>/count.json and the puzzles' folders (counted, located, held, out)
    pair         solutions, once every issue in the key windows is counted: issues/<issue>/pairing.json and
                 each puzzle's solution page
    results      record a scoring's output as harvest/results.json (the results page draws it)
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

from .. import toolset
from ..run import folder as F
from . import count as C
from . import map as M
from . import pages as P
from . import pair as PR
from . import rules as R


def run_dir(a, rules) -> Path:
    if a.run:
        return Path(a.run)
    base = Path(os.environ["EPP_RUNS"]) if os.environ.get("EPP_RUNS") else Path.home() / "Projects" / "blitz-work" / "runs"
    return base / "harvest" / rules["publication"]


def issues_of(a, rules, run: Path) -> list[str]:
    out = list(a.issues or [])
    if a.issues_file:
        out += [l.split("\t")[0] for l in Path(a.issues_file).read_text(encoding="utf-8").splitlines() if l[:4].isdigit()]
    if not out:
        out = sorted(d.name for d in (Path(a.repo) / "issues").iterdir() if (d / "pages.json").exists()) \
            if (Path(a.repo) / "issues").exists() else []
    out = [i.strip() for i in out]
    bad = [i for i in out if not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", i)]
    if bad:  # a stray character makes an item key no source knows (xword-ocr then asks archive.org for it)
        raise SystemExit(f"not an issue date (YYYY-MM-DD): {', '.join(map(repr, bad[:5]))}")
    return list(dict.fromkeys(out))


SAME_APART_FROM = ("made", "version", "tool")


def same_content(old: dict | None, new: dict) -> bool:
    """True when a rebuilt record differs from the old one only in when and by what version it was made."""
    strip = lambda r: {k: v for k, v in r.items() if k not in SAME_APART_FROM}
    return old is not None and strip(old) == strip(new)


def tiles_of(rules: dict) -> int:
    return int((rules.get("ocr") or {}).get("tiles", 1) or 1)


def recorded_tiles(records: Path | None, scan: str) -> int | None:
    """The OCR tiles a scan's pages were actually read with, from xword-ocr's own records (the publication repo's
    pipeline/scan/<scan>.json, each page's `ocr` record's settings; no `tiles` there is 1). None when there is no
    record, or its pages disagree."""
    f = Path(records) / f"{scan}.json" if records else None
    if not f or not f.exists():
        return None
    got = {int((st["ocr"].get("settings") or {}).get("tiles", 1) or 1)
           for st in json.loads(f.read_text(encoding="utf-8")).values() if isinstance(st, dict) and "ocr" in st}
    return got.pop() if len(got) == 1 else None


def scans_to_do(scans: list[str], pages: Path, tiles: int, force: bool = False, records: Path | None = None) -> list[str]:
    """The scans to scan: those with no page scan yet, or scanned with other OCR tiles than the rules give now
    (pages/scan-tiles.json, written by the scan step). A scan from before that file was kept takes the tiles its OCR
    records say it was read with (recorded_tiles), else 1: so a scan read with the rules' tiles is not read again just
    because the note is new (the Richmond Planet, Courier, Journal and Guide, 2026-12-13: all read with 2)."""
    f = Path(pages) / "scan-tiles.json"
    was = json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}
    def had(s):
        return int(was[s]) if s in was else (recorded_tiles(records, s) or 1)
    return [s for s in dict.fromkeys(scans)
            if force or not (Path(pages) / f"{s}.json").exists() or had(s) != tiles]


def note_tiles(scans: list[str], pages: Path, tiles: int) -> None:
    f = Path(pages) / "scan-tiles.json"
    was = json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}
    f.write_text(json.dumps({**was, **{s: tiles for s in scans}}, indent=1, sort_keys=True), encoding="utf-8", newline="\n")


def pages_stand(old: dict | None, rec: dict) -> bool:
    """Whether an issue's pages.json stands: the same page scans, version and the rules that shape it (the clue
    number dash, column and headings, the grids drawn by hand, the finder grids they cover, and every grid's `from`, so
    a changed provenance (who drew a grid, when) is written, not left stale), and every grid's squares: a drawn grid's
    are read by the pinned xword-ocr (drawn.py), so a new release that reads them differently is written too."""
    return bool(old) and [s["page_scan"] for s in old["scans"]] == [s["page_scan"] for s in rec["scans"]] \
        and old.get("version") == rec["version"] and old.get("clue_number_dash") == rec.get("clue_number_dash") \
        and old.get("clue_number_column") == rec.get("clue_number_column") \
        and old.get("clue_headings") == rec.get("clue_headings") \
        and old.get("drawn") == rec.get("drawn") \
        and [p.get("covered_by_drawn") for p in old.get("pages", [])] \
        == [p.get("covered_by_drawn") for p in rec.get("pages", [])] \
        and [[(g.get("from"), g.get("cells"), g.get("filled")) for g in p["grids"]] for p in old.get("pages", [])] \
        == [[(g.get("from"), g.get("cells"), g.get("filled")) for g in p["grids"]] for p in rec.get("pages", [])]


def scan_env(rules: dict) -> dict:
    """The environment for the pinned `xword-ocr pages`: the publication's `ocr.tiles` (rules/harvest.json) as
    XWORD_OCR_TILES, which xword-ocr 1.0.1 reads (the setting goes into each page's ocr record). Small newspaper type
    on a whole page needs the tiles (the World's pages, nyw-1914-s2); `blitz world pages` already passed them, and
    harvest scan did not, so a publication harvested from a page folder was read whole whatever its rules said."""
    env = toolset.grid_env(rules, {**os.environ, "PYTHONUTF8": "1"})   # and its grid settings (grid.shaded_blocks)
    tiles = tiles_of(rules)
    if tiles > 1:
        env["XWORD_OCR_TILES"] = str(tiles)
    else:
        env.pop("XWORD_OCR_TILES", None)
    return env


def shipped_issues(repo: Path) -> set[str]:
    """The issues with a shipped puzzle (a puzzle folder in state shipped, or a shipped.tsv row not withdrawn, which also
    covers puzzles shipped before puzzle folders): their harvest records are left alone unless named (see guarded)."""
    out = set()
    tsv = repo / "shipped.tsv"
    if tsv.exists():
        rows = tsv.read_text(encoding="utf-8").splitlines()
        head = rows[0].split("\t") if rows else []
        if "date" in head and "status" in head:
            di, si = head.index("date"), head.index("status")
            out |= {r[di] for r in (l.split("\t") for l in rows[1:]) if len(r) > max(di, si) and r[si] != "withdrawn" and r[di]}
    for f in (repo / "puzzles").glob("*/puzzle.json") if (repo / "puzzles").exists() else []:
        d = json.loads(f.read_text(encoding="utf-8"))
        if d.get("state") == "shipped" and d.get("issue"):
            out.add(d["issue"])
    return out


def guarded(a, repo: Path) -> set[str]:
    """Issues pages and pair must not rewrite: those with a shipped puzzle, unless --issues/--issues-file names them or
    --force is given. A run with no --issues covers every issue, and a code change (a new VERSION) would otherwise
    rewrite the records of published issues (GAMES 1985: pair re-paired 1982-84)."""
    if a.force:
        return set()
    named = set(a.issues or [])
    if a.issues_file:
        named |= {l.split("\t")[0].strip() for l in Path(a.issues_file).read_text(encoding="utf-8").splitlines()}
    return shipped_issues(repo) - named


def main(a) -> None:
    if a.step == "confirm-link":   # a decision relayed from a person
        from . import views as V
        if len(a.issues) != 1 or not (a.grid and a.by and a.source):
            raise SystemExit("confirm-link needs one --issues date, --grid, --by and --source")
        out = V.confirm_link(Path(a.repo), {"issue": a.issues[0], "grid": a.grid, "by": a.by, "source": a.source,
                                            "agree": not a.undo, **({"note": a.note} if a.note else {})})
        print(f"{a.issues[0]}: {a.grid} link {'not ' if a.undo else ''}confirmed: recorded ({out}); "
              "the next `blitz harvest count` takes it in")
        return
    if a.step == "confirm-repeat":   # a decision relayed from a person (the results page records its own)
        from . import views as V
        if len(a.issues) != 1 or not (a.grid and a.same_as and a.by and a.source):
            raise SystemExit("confirm-repeat needs one --issues date, --grid, --same-as (a grid of this issue, or "
                             "<issue>/<grid> for a reprint of an earlier issue's puzzle, or gxd:<xdid> for a reprint of a puzzle outside "
                             "the publication, checked against the gxd corpus at $GXD or ~/Projects/gxd), --by and --source")
        out = V.confirm_repeat(Path(a.repo), {"issue": a.issues[0], "grid": a.grid, "same_as": a.same_as, "by": a.by,
                                              "source": a.source, "agree": not a.undo, **({"note": a.note} if a.note else {})})
        print(f"{a.issues[0]}: {a.grid} {'not ' if a.undo else ''}a repeat of {a.same_as}: recorded ({out}); "
              "the next `blitz harvest count` takes it in")
        return
    if a.step == "confirm-kind":   # a decision relayed from a person, or an agent's diagnosis from the map's records
        from . import views as V
        if len(a.issues) != 1 or not (a.grid and a.kind and a.by and a.source):
            raise SystemExit("confirm-kind needs one --issues date, --grid, --kind (e.g. diagramless), --by and --source")
        out = V.confirm_kind(Path(a.repo), {"issue": a.issues[0], "grid": a.grid, "kind": a.kind, "by": a.by,
                                            "source": a.source, "agree": not a.undo, **({"note": a.note} if a.note else {})})
        print(f"{a.issues[0]}: {a.grid} {'not ' if a.undo else ''}a {a.kind}: recorded ({out}); "
              "the next `blitz harvest count` takes it in")
        return
    if a.step == "confirm-part":   # a decision relayed from a person (the results page records its own)
        from . import views as V
        if len(a.issues) != 1 or not (a.grid and a.part_of and a.by and a.source):
            raise SystemExit("confirm-part needs one --issues date, --grid, --part-of, --by and --source")
        out = V.confirm_part(Path(a.repo), {"issue": a.issues[0], "grid": a.grid, "part_of": a.part_of, "by": a.by,
                                            "source": a.source, "agree": not a.undo, **({"note": a.note} if a.note else {})})
        print(f"{a.issues[0]}: {a.grid} {'not ' if a.undo else ''}a part of {a.part_of}: recorded ({out}); "
              "the next `blitz harvest count` takes it in")
        return
    rules = R.load(Path(a.repo))
    run = run_dir(a, rules)
    issues = issues_of(a, rules, run)
    repo = Path(a.repo)
    folder = Path(a.folder) if a.folder else (Path(rules["scans"]["folder"]).expanduser()
                                              if rules["scans"].get("folder") else None)
    t0 = time.time()
    if a.step == "scan":
        scans = [s["scan"] for i in issues for s in R.scans(rules, i)]
        todo = scans_to_do(scans, run / "pages", tiles_of(rules), a.force, repo / "pipeline" / "scan")
        print(f"{len(scans)} scan(s), {len(todo)} to scan", flush=True)
        if todo:
            args = toolset.command(toolset.pinned(a.xword_ocr), "--records", str(repo / "pipeline"), "pages", *todo,
                                   "--out", str(run / "pages"), "--cache", a.cache, "--pub", rules["publication"],
                                   "--workers", str(a.workers))
            if folder:
                args += ["--folder", str(folder)]
            subprocess.run(args, check=True, env=scan_env(rules))
            note_tiles(todo, run / "pages", tiles_of(rules))
    elif a.step == "pages":
        keep, held = guarded(a, repo), []
        from . import drawn as D
        d_rows = D.rows_of(repo)
        d_made = D.cells(repo, run, folder, toolset.pinned(a.xword_ocr)) if d_rows else {}
        for i in issues:
            scans_i = {s["scan"] for s in R.scans(rules, i)}
            mine = [r for r in d_rows if r["scan"] in scans_i]
            by_page: dict = {}
            for r in mine:
                by_page.setdefault((r["scan"], r["leaf"]), []).extend(D.for_page([r], d_made, r["scan"], r["leaf"]))
            rec = P.build(rules, i, run / "pages", by_page)
            if mine:
                rec["drawn"] = sorted(D.key(r) for r in mine)
            old = F.load(repo / "issues" / i, "pages.json")
            if pages_stand(old, rec):
                print(f"{i}: pages.json stands (same page scans)")
                continue
            if same_content(old, rec):   # a new VERSION that changes nothing here: the old file stands
                print(f"{i}: pages.json stands (same content under {rec['version']})")
                continue
            if i in keep:
                held.append(i)
                print(f"{i}: NOT rewritten: it has shipped puzzles and its pages would change under {rec['version']} "
                      f"({old['counts'] if old else None} -> {rec['counts']}); name it with --issues, or --force", file=sys.stderr)
                continue
            if old and P.content_sha(old) == P.content_sha(rec):
                # provenance only (a grid's `from`): records made from the old text stay fresh (P.pages_fresh)
                rec["provenance_only_since"] = [*old.get("provenance_only_since", []), F.text_sha(repo / "issues" / i / "pages.json")]
            F.save(repo / "issues" / i, "pages.json", rec)
            print(f"{i}: {rec['counts']}" + (" (provenance only: its maps stand)" if rec.get("provenance_only_since") else ""))
        if held:
            print(f"{len(held)} issue(s) with shipped puzzles would change and were left: {' '.join(held)}", file=sys.stderr)
    elif a.step == "map-task":
        for i in issues:
            out = run / "map" / i
            old = F.load(out, "task.json")
            pg = F.load(repo / "issues" / i, "pages.json") or {"pages": []}
            if old and P.pages_fresh(old.get("pages_json"), repo / "issues" / i / "pages.json") and old.get("rules") == M.rules_version() \
                    and set(old.get("shown") or {}) == {p["id"] for p in M.task_pages(pg, rules)}:
                print(f"{i}: task stands ({out})")
                continue
            meta = M.task(rules, i, repo, Path(a.cache), out)
            print(f"{i}: {len(meta['shown'])} pages, {len(meta['grids'])} grids -> {out}")
    elif a.step == "map-collect":
        for i in issues:
            try:
                rec = M.collect(rules, i, repo, Path(a.task) if a.task else run / "map" / i, run / "pages", a.model,
                                a.tokens, a.seconds)
            except (M.Refused, FileNotFoundError) as e:
                print(f"{i}: REFUSED: {e}", file=sys.stderr)
                continue
            print(f"{i}: {rec['counts']}")
    elif a.step == "count":
        for i in issues:
            c = C.write(rules, i, repo)
            print(f"{i}: {c['counts']}")
    elif a.step == "pair":
        out = PR.pair(rules, repo, issues, toolset.pinned(a.xword_ocr), Path(a.cache), folder, use_pins=not a.no_pins,
                       device=getattr(a, "device", "auto"), keep=guarded(a, repo))
        tot = {}
        for i, r in out.items():
            for k, v in r["counts"].items():
                tot[k] = tot.get(k, 0) + v
        print(f"{len(out)} issue(s): {tot}")
    elif a.step == "results":
        data = json.loads(Path(a.truth).read_text(encoding="utf-8"))
        F.save(repo / "harvest", "results.json", {**data, "recorded": F.now()})
        print(f"harvest/results.json recorded from {a.truth}")
    print(f"({time.time() - t0:.1f}s)")
