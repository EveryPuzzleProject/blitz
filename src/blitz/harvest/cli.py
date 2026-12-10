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


def main(a) -> None:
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
        todo = [s for s in dict.fromkeys(scans) if a.force or not (run / "pages" / f"{s}.json").exists()]
        print(f"{len(scans)} scan(s), {len(todo)} to scan", flush=True)
        if todo:
            args = toolset.command(toolset.pinned(a.xword_ocr), "--records", str(repo / "pipeline"), "pages", *todo,
                                   "--out", str(run / "pages"), "--cache", a.cache, "--pub", rules["publication"],
                                   "--workers", str(a.workers))
            if folder:
                args += ["--folder", str(folder)]
            subprocess.run(args, check=True)
    elif a.step == "pages":
        for i in issues:
            rec = P.build(rules, i, run / "pages")
            old = F.load(repo / "issues" / i, "pages.json")
            if old and [s["page_scan"] for s in old["scans"]] == [s["page_scan"] for s in rec["scans"]] \
                    and old.get("version") == rec["version"]:
                print(f"{i}: pages.json stands (same page scans)")
                continue
            F.save(repo / "issues" / i, "pages.json", rec)
            print(f"{i}: {rec['counts']}")
    elif a.step == "map-task":
        for i in issues:
            out = run / "map" / i
            old = F.load(out, "task.json")
            if old and old.get("pages_json") == F.text_sha(repo / "issues" / i / "pages.json") and old.get("rules") == M.rules_version():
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
                       device=getattr(a, "device", "auto"))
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
