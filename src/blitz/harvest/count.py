"""The count and locate: `issues/<issue>/count.json` and each puzzle's `puzzle.json` (formats/issue-folder.md).

From the issue's two tiers (pages.json by code, map.json by the model): every puzzle printed, once (a grid found
in two scans is one puzzle: tier one pairs them by black squares and folio), with its kind, scope and pages.
Answer grids and grids that are no puzzle are listed, not counted.

A puzzle's folder is written with:
- `located`: an in-scope crossword whose grid and clue areas are found and whose clue links pass their checks;
- `counted`: in the count, but a clue link is missing or failed its check (the failed checks are its `doubts`,
  for a person);
- `held` (`shape`): a puzzle printed with no grid (diagramless), counted;
A diagramless printed with a blank grid (GAMES's 19x19s) is located like a crossword: its grid is the blank lattice,
and pair takes its black squares from its answer key (pair.py, the key headed with its title). Its clue numbers are
not checked against the blank grid's numbering (they fit only the key's). The kind is the map's, or a person's
`kind confirmed` decision (views.confirm_kind: a map made before map rules v4 had no grid kind `diagramless`); a
crossword whose printed grid is blank and whose numbers do not fit it gets a `blank grid` doubt, the sign to look.
- `out`: a kind the publication's scope rule leaves out (confirmed in bulk on the results page).
A folder a later step has already worked on (read or beyond) is left as it is; count.json says so.
"""
from __future__ import annotations

import json
from pathlib import Path

from ..run import folder as F
from . import pages as P
from . import rules as R

FORMAT = "issue-count/1"
VERSION = "count/2"
PUZZLE_KINDS = ("crossword", "cryptic", "variety", "diagramless", "arrowword")


def _union(boxes: list[list]) -> list[int]:
    return [min(b[0] for b in boxes), min(b[1] for b in boxes), max(b[2] for b in boxes), max(b[3] for b in boxes)]


def _area_pages(areas: list[dict], role: str, pages: dict[str, dict], blocks_how: str, srcs: dict[int, str]) -> list[dict]:
    out = []
    for a in areas or []:
        p = pages.get(a.get("page"))
        if p is None:
            continue
        bl = {b["id"]: b for b in p["blocks"]}
        chosen = [bl[b]["box"] for b in a.get("blocks") or [] if b in bl]
        out.append({"source": f"{srcs[p['s']]}:{p['scan']}",
                    "scan": p["scan"], "leaf": p["leaf"], "role": role, "folio": p["folio"],
                    "area": _union(chosen) if chosen else None,
                    "area_from": f"OCR text blocks {', '.join(a.get('blocks') or [])} of {p['id']} ({blocks_how})",
                    "blocks": list(a.get("blocks") or []), **({"set": a["set"]} if a.get("set") else {}),
                    "how": "the issue map's model named these blocks; code checked them (map.json checks)"})
    return out


def build(rules: dict, issue: str, repo: Path) -> tuple[dict, list[dict]]:
    """count.json and the puzzle.json of each puzzle counted (not yet written)."""
    idir = Path(repo) / "issues" / issue
    pg, mp = F.load(idir, "pages.json"), F.load(idir, "map.json")
    if pg is None or mp is None:
        raise FileNotFoundError(f"{idir}: pages.json and map.json are needed (blitz harvest pages, map-task, map-collect)")
    pages = {p["id"]: p for p in pg["pages"]}
    grids = {g["id"]: (p, g) for p in pg["pages"] for g in p["grids"]}
    twins: dict[str, list[str]] = {}
    for a, b in pg.get("duplicates", []):
        twins.setdefault(b, []).append(a)
    from . import views as V
    confirmed = {g: d for g, d in V.confirmed_repeats(repo, issue).items() if d.get("agree", True)}
    # a reprint of an outside puzzle whose check could not run (no gxd corpus on the machine that decided it): kept in
    # the count, with a doubt, until the decision is made again where the corpus is (views.outside_check)
    unchecked_out = {g: d for g, d in confirmed.items()
                     if V.outside(d.get("same_as", "")) and (d.get("reprint") or {}).get("ok") is None}
    confirmed = {g: d for g, d in confirmed.items() if g not in unchecked_out}
    # a grid a person said is part of another (the finder split one printed grid in two): no puzzle of its own
    parts = {g: d for g, d in V.confirmed_parts(repo, issue).items() if d.get("agree", True)}
    # a grid whose clue link a person confirmed over failed checks: located, the checks kept as doubts
    links = {g: d for g, d in V.confirmed_links(repo, issue).items() if d.get("agree", True)}
    # a grid whose kind a person (or an agent, named) said the map got wrong: the decision's kind
    kinds = {g: d for g, d in V.confirmed_kinds(repo, issue).items() if d.get("agree", True) and d.get("kind") in PUZZLE_KINDS}

    def repeat(e: dict) -> str | None:
        """The grid this one repeats, when map-collect's check passed or a person confirmed it (decisions.jsonl,
        `repeat confirmed`: an insert over the page fails the check). A repeat that failed its check, or was never
        checked (a map collected before the check), is counted as its own grid, with a doubt."""
        c = confirmed.get(e["grid"]) or {}
        if "/" in c.get("same_as", "") or V.outside(c.get("same_as", "")):
            # a reprint of another issue's puzzle (views.reprint_check), or of one outside the publication (a gxd
            # puzzle, views.outside_check): not a puzzle of its own
            return c["same_as"]
        if not e.get("same_as"):
            return None
        ok = e.get("repeat_ok") is True or (confirmed.get(e["grid"]) or {}).get("same_as") == e["same_as"]
        return e["same_as"] if ok else None

    for e in mp["grids"]:  # the map's repeats: the same printed page photographed twice in one scan
        if repeat(e) and e.get("same_as"):
            twins.setdefault(e["same_as"], []).append(e["grid"])
    blocks_how = pg["version"]
    puzzles, answer_grids, not_puzzles = [], [], []
    by_grid = {e["grid"]: e for e in mp["grids"]}
    for e in mp["grids"]:
        p, g = grids[e["grid"]]
        local = e.get("same_as") if repeat(e) == e.get("same_as") else None   # a repeat within this issue
        if e["kind"] == "answer grid" or (local and by_grid[local]["kind"] == "answer grid"):
            # a repeat of a key stays a key: the finder may have found one copy whole and the other in pieces
            # (pair takes the best fitting copy of each key)
            t = by_grid[local] if local else e
            answer_grids.append({"id": g["id"], "page": p["id"], "scan": p["scan"], "leaf": p["leaf"], "folio": p["folio"],
                                 "box": g["box"], "rows": g["rows"], "cols": g["cols"], "filled": g["filled"],
                                 "title": e.get("title") or t.get("title", ""), "answers": e.get("answers") or t.get("answers") or {},
                                 "twins": twins.get(g["id"], []), **({"same_as": local} if local else {})})
            continue
        if repeat(e) or e["grid"] in parts:
            continue
        ft = R.feature(rules, e.get("title", ""))
        if ft and ft["kind"] != e["kind"] and e["kind"] in PUZZLE_KINDS:   # the publication's rule for the feature
            e = {**e, "kind": ft["kind"], "map_kind": e["kind"]}
        kd = kinds.get(e["grid"])
        if kd:   # a person's or agent's decision outranks the map and the feature rule
            e = {**e, "kind": kd["kind"], "map_kind": e.get("map_kind") or e["kind"]}
        if e["kind"] not in PUZZLE_KINDS:
            not_puzzles.append({"id": g["id"], "page": p["id"], "kind": e["kind"], "notes": e.get("notes", ""),
                                "box": g["box"], "rows": g["rows"], "cols": g["cols"]})
            continue
        puzzles.append({"kind": e["kind"], "entry": e, "page": p, "grid": g})
    for x in mp.get("gridless", []):
        p = pages.get(x.get("page"))
        if p is not None:
            puzzles.append({"kind": "diagramless", "entry": x, "page": p, "grid": None})
    # ids: the grid page's leaf; a second puzzle on a leaf gets b, c, ... (top to bottom, then left to right)
    def place(z):
        b = z["grid"]["box"] if z["grid"] else (z["entry"].get("box") or [0, 0, 0, 0])
        return (z["page"]["s"], z["page"]["leaf"], b[1], b[0])

    puzzles.sort(key=place)
    srcs = {s["n"]: s.get("source") or "ia" for s in pg["scans"]}
    nth: dict[tuple, int] = {}
    records, folders = [], []
    for z in puzzles:
        p, g, e = z["page"], z["grid"], z["entry"]
        k = (p["s"], p["leaf"])
        n = nth.get(k, 0)
        nth[k] = n + 1
        pid = R.pid(rules, issue, p["leaf"], n) + ("" if p["s"] == 0 else f"-s{p['s']}")
        inscope, why = R.scope(rules, z["kind"])
        checks = e.get("checks") or []
        failed = [c for c in checks if c["ok"] is False]
        # a diagramless's printed grid is blank: its clue numbers fit only its key's numbering, so numbers-fit is not
        # its check (the clue blocks still must hold clue lines)
        clue_failed = [c for c in failed if not c["check"].startswith(("solution", "repeat"))
                       and not (z["kind"] == "diagramless" and c["check"] == "numbers-fit")]
        has_clues = bool(e.get("clues"))
        blank = bool(g) and not g["filled"] and not any(ch in "#_" for row in g["cells"] for ch in row)
        kd = kinds.get(e["grid"]) if g else None
        ft = R.feature(rules, e.get("title", "")) if g and not kd else None
        kind_from = (f"kind {kd['kind']} (the map said {e.get('map_kind') or '?'}): decided by {kd['by']} {kd['at'][:10]} "
                     f"(issues/{issue}/decisions.jsonl)" + (f": {kd['note']}" if kd.get("note") else "")) if kd else ""
        kind_from = kind_from or ((f"kind {ft['kind']} by the publication's rule for the feature “{ft['title']}” (rules/harvest.json "
                     f"features)" + (f": {ft['why']}" if ft.get("why") else "") + (f"; the map said {e['map_kind']}" if e.get("map_kind") else "")) if ft else "")
        if z["kind"] == "diagramless" and not g:
            state, held = "held", ["shape: printed with no grid (diagramless); counted, xd form decided later"]
        elif z["kind"] in R.SHAPE_HELD and inscope:
            state, held = "held", [R.SHAPE_HELD[z["kind"]]]
        elif not inscope:
            state, held = "out", []
        elif not g or not has_clues or (clue_failed and e["grid"] not in links):
            state, held = "counted", []
        else:
            state, held = "located", []
        unchecked = "repeat unchecked" + ("" if "repeat_ok" in e else " (map collected before the check)")
        lk = links.get(e["grid"]) if clue_failed and g and has_clues else None
        uo = unchecked_out.get(e.get("grid"))
        out_doubt = [f"reprint unchecked: {uo['by']} {uo['at'][:10]} said it is a reprint of {uo['same_as']} (issues/{issue}/decisions.jsonl), "
                     f"but {(uo.get('reprint') or {}).get('says') or 'it was not checked'}; counted until the decision is made again "
                     "where the gxd corpus is (`blitz harvest confirm-repeat`), which checks the shape"] if uo else []
        blank_doubt = ["blank grid: the printed grid has no black square and its clue numbers do not fit it: a diagramless? "
                       "(`blitz harvest confirm-kind --kind diagramless`, from the map's notes and the page)"] \
            if z["kind"] == "crossword" and blank and any(c["check"] == "numbers-fit" for c in failed) else []
        doubts = out_doubt + ([kind_from] if kind_from else []) + blank_doubt + ([f"link confirmed by {lk['by']} {lk['at'][:10]} over the failed checks below (issues/{issue}/decisions.jsonl)"
                   + (f": {lk['note']}" if lk.get("note") else "")] if lk else []) + ([f"{unchecked}: the map says it repeats {e['same_as']}; counted on its own"] if e.get("same_as") else []) \
            + [f"{c['check']}: {c['says']}" for c in failed] + ([] if has_clues or z["kind"] in ("diagramless", *R.SHAPE_HELD) or not inscope
                                                                     else ["clues: the map names no clue blocks"])
        pz_pages = []
        if g:
            pz_pages.append({"source": f"{srcs[p['s']]}:{p['scan']}", "scan": p["scan"], "leaf": p["leaf"], "role": "grid",
                             "folio": p["folio"], "area": g["box"],
                             "area_from": f"the grid finder ({g['from']} stage, record {(p['records'].get(g['from']) or {}).get('output', '?')[:19]}): "
                                          f"its quad's bounding box, grid {g['id']} {g['rows']}x{g['cols']}",
                             "grid": g["id"], "twins": twins.get(g["id"], []),
                             "how": "tier one found the grid; the issue map's model said what it is"})
        pz_pages += _area_pages(e.get("clues"), "clues", pages, blocks_how, srcs)
        pz_pages += _area_pages(e.get("continuation"), "continuation", pages, blocks_how, srcs)
        rec = {"pid": pid, "kind": z["kind"], "in_scope": inscope, "scope_why": why, "title": e.get("title", ""),
               "grid": g["id"] if g else None, "page": p["id"], "twins": twins.get(g["id"], []) if g else [],
               "size": f"{g['rows']}x{g['cols']}" if g else None, "state": state, "held": held, "doubts": doubts,
               **({"kind_from": kind_from} if kind_from else {}), **({"map_kind": e["map_kind"]} if e.get("map_kind") else {}),
               "solution_pointer": e.get("solution") or {}, "notes": e.get("notes", ""),
               # the owner's count rule (2026-12-07): every letter-grid puzzle counts; map rules v3 say so of a variety
               "letter_grid": z["kind"] in ("crossword", "cryptic", "diagramless", "arrowword") or (z["kind"] == "variety" and e.get("letters") is True),
               **({"letters": e.get("letters")} if z["kind"] == "variety" else {})}
        records.append(rec)
        folders.append({"format": F.FORMAT, "id": pid, "publication": rules["publication"], "issue": issue,
                        "kind": z["kind"],
                        **({"out": why} if state == "out" else {}),
                        "grid_size": {"cols": g["cols"], "rows": g["rows"]} if g else None,
                        "title_printed": e.get("title", ""), "pages": pz_pages,
                        "located_by": {"how": "the harvest's issue map (blitz harvest count)", "version": VERSION,
                                       "pages_json": P.pages_sha(idir / "pages.json"), "map_json": F.text_sha(idir / "map.json"),
                                       "map_model": mp.get("model"), "map_rules": mp.get("rules"),
                                       "solution_pointer": e.get("solution") or {}, "doubts": doubts,
                                       **({"link_confirmed": {"by": lk["by"], "at": lk["at"]}} if lk else {}),
                                       **({"kind_from": kind_from} if kind_from else {}),
                                       **({"held": held} if held else {})},
                        "batches": [], "state": state, "log": []})
    count = {"format": FORMAT, "version": VERSION, "issue": issue, "publication": rules["publication"],
             "made": F.now(), "tool": F.TOOL,
             "inputs": {"pages.json": P.pages_hash(((F.load(idir, "count.json") or {}).get("inputs") or {}).get("pages.json"),
                                                    idir / "pages.json"), "map.json": F.text_sha(idir / "map.json"),
                        **({"decisions.jsonl": F.text_sha(idir / V.DECISIONS)} if confirmed or unchecked_out or parts or links or kinds else {}),
                        **({"rules features": F.sha(json.dumps(rules["features"], sort_keys=True).encode())[:19]}
                           if rules.get("features") else {})},
             "repeats_confirmed": [{"grid": g, "same_as": d["same_as"], "by": d["by"], "at": d["at"]} for g, d in sorted(confirmed.items())],
             "parts_confirmed": [{"grid": g, "part_of": d["part_of"], "whole_pid": d.get("whole_pid", ""), "by": d["by"], "at": d["at"],
                                  "source": d.get("source", "")} for g, d in sorted(parts.items())],
             "puzzles": records, "answer_grids": answer_grids, "not_puzzles": not_puzzles, "doubts": mp.get("doubts", []),
             "counts": {"printed": len(records), "by_kind": {k: sum(1 for r in records if r["kind"] == k) for k in PUZZLE_KINDS},
                        "in_scope": sum(1 for r in records if r["in_scope"]),
                        # every letter-grid puzzle printed (the owner's count); a variety the map did not say of
                        # (map rules before v3) is not counted here and is listed in letter_grid_unknown
                        "letter_grid": sum(1 for r in records if r["letter_grid"]),
                        "letter_grid_unknown": sum(1 for r in records if r["kind"] == "variety" and r.get("letters") is None),
                        "by_state": {s: sum(1 for r in records if r["state"] == s) for s in ("located", "counted", "held", "out")},
                        "answer_grids": len(answer_grids), "not_puzzles": len(not_puzzles),
                        "doubts": len(mp.get("doubts", []))}}
    return count, folders


LINK = "link confirmed by "   # the doubt line that names who confirmed a clue link (build)


def relink(old: dict, new: dict) -> bool:
    """A folder already worked on keeps everything count would write, but who confirmed its clue link is a label: when
    the latest `link confirmed` decision on the same grid is another's (an agent's, then the owner's word on it), the
    folder's located_by.link_confirmed and its doubt line are brought to it, with a log line, and nothing else. The
    Herald Tribune's December 1925: six waiting folders still named the agent after the owner confirmed. A link
    taken back is not a label: it stays as it was. Returns whether it changed the folder."""
    lb, now = old.get("located_by") or {}, new["located_by"]
    if not lb.get("link_confirmed") or not now.get("link_confirmed") or lb["link_confirmed"] == now["link_confirmed"]:
        return False
    line = next((x for x in now.get("doubts", []) if x.startswith(LINK)), None)
    was = lb["link_confirmed"]
    lb["link_confirmed"] = now["link_confirmed"]
    if line is not None:
        lb["doubts"] = [line if x.startswith(LINK) else x for x in lb.get("doubts", [])]
    old.setdefault("log", []).append({"at": F.now(), "step": "count", "tool": F.TOOL,
                                      "says": f"label brought to the latest decision: link confirmed by {now['link_confirmed']['by']} "
                                              f"{now['link_confirmed']['at'][:10]} (was: {was.get('by')} {str(was.get('at'))[:10]})"})
    return True


def write(rules: dict, issue: str, repo: Path, dry: bool = False) -> dict:
    """Write count.json and the puzzles' folders. A folder already past `located` (read, settled, ...) is kept as
    it is; one this step wrote before is rewritten only when its tier-one or map input changed."""
    count, folders = build(rules, issue, repo)
    idir = Path(repo) / "issues" / issue
    kept = []
    for pz, rec in zip(folders, count["puzzles"]):
        d = Path(repo) / "puzzles" / pz["id"]
        old = F.load(d, "puzzle.json")
        if old is not None:
            lb = old.get("located_by") or {}
            if old.get("state") not in ("counted", "located", "held", "out") or lb.get("version") != VERSION:
                rec["kept"] = f"a folder already worked on ({old.get('state')}, located by {lb.get('how', '?')}): left as it is"
                kept.append(pz["id"])
                if relink(old, pz) and not dry:
                    F.save(d, "puzzle.json", old)
                continue
            # a folder sent out as a confirmed repeat is back in the count once the latest decision undoes it
            back = old.get("state") == "out" and bool(old.get("out_from"))
            if not back and P.pages_fresh(lb.get("pages_json"), idir / "pages.json") and lb.get("map_json") == pz["located_by"]["map_json"] \
                    and lb.get("link_confirmed") == pz["located_by"].get("link_confirmed") \
                    and lb.get("kind_from") == pz["located_by"].get("kind_from") \
                    and lb.get("doubts") == pz["located_by"]["doubts"]:   # (a decision's doubt: an unchecked reprint)
                rec["kept"] = "written before from the same inputs"
                continue
            pz["log"] = old.get("log", [])
            pz["batches"] = old.get("batches", [])
        pz["log"].append({"at": F.now(), "step": "count", "tool": F.TOOL, "state": pz["state"],
                          "says": f"{pz['kind']}, {pz['state']}" + (f" ({'; '.join(pz['located_by']['doubts'])})"
                                                                     if pz["located_by"]["doubts"] else "")
                                  + f"; {len(pz['pages'])} page(s)"})
        if not dry:
            F.save(d, "puzzle.json", pz)
    from . import views as V
    # a folder counted before for a grid a person has since confirmed is a repeat: not a puzzle of its own, so out
    emitted = {pz["id"] for pz in folders}
    for rc in count.get("repeats_confirmed") or []:
        for d in sorted((Path(repo) / "puzzles").glob(f"*{issue}*")):
            old = F.load(d, "puzzle.json")
            # (held too: a reprint's pairing may have held it, with no key fitting in the window)
            if not old or d.name in emitted or old.get("issue") != issue or old.get("state") not in ("counted", "located", "held"):
                continue
            if not any(g.get("grid") == rc["grid"] for g in old.get("pages") or []):
                continue
            was = old["state"]
            old["state"] = "out"
            old["out_from"] = {"repeat_confirmed": rc["grid"], "same_as": rc["same_as"], "by": rc["by"], "at": rc["at"],
                               "was": was, **({"held": (old.get("located_by") or {}).get("held")}
                                              if was == "held" and (old.get("located_by") or {}).get("held") else {})}
            old["out"] = ((f"a reprint of {rc['same_as']}: the same puzzle printed again in a later issue" if "/" in rc["same_as"]
                           else f"a reprint of {rc['same_as']} (outside this publication): a puzzle printed before, "
                                "printed again here" if V.outside(rc["same_as"])
                           else f"a repeat of {rc['same_as']}: the same printed page photographed again")
                          + f", confirmed by {rc['by']} {rc['at'][:10]} (issues/{issue}/decisions.jsonl)")
            old.setdefault("log", []).append({"at": F.now(), "step": "count", "tool": F.TOOL, "state": "out", "says": old["out"]})
            count.setdefault("repeats_out", []).append(d.name)
            if not dry:
                F.save(d, "puzzle.json", old)
    for pc in count.get("parts_confirmed") or []:   # likewise a part of a split grid
        for d in sorted((Path(repo) / "puzzles").glob(f"*{issue}*")):
            old = F.load(d, "puzzle.json")
            if not old or d.name in emitted or old.get("issue") != issue or old.get("state") not in ("counted", "located"):
                continue
            if not any(g.get("grid") == pc["grid"] for g in old.get("pages") or []):
                continue
            old["state"] = "out"
            old["out_from"] = {"part_confirmed": pc["grid"], "part_of": pc["part_of"], "whole_pid": pc["whole_pid"],
                               "by": pc["by"], "at": pc["at"]}
            old["out"] = (f"a part of {pc['whole_pid'] or pc['part_of']}'s grid: the grid finder split one printed grid in two, "
                          f"confirmed by {pc['by']} {pc['at'][:10]} (issues/{issue}/decisions.jsonl)")
            old.setdefault("log", []).append({"at": F.now(), "step": "count", "tool": F.TOOL, "state": "out", "says": old["out"]})
            count.setdefault("parts_out", []).append(d.name)
            if not dry:
                F.save(d, "puzzle.json", old)
    def same(c: dict | None) -> dict | None:  # count.json less when it was made and what this run kept
        if c is None:
            return None
        return {**{k: v for k, v in c.items() if k != "made"},
                "puzzles": [{k: v for k, v in z.items() if k != "kept"} for z in c.get("puzzles", [])]}
    if same(F.load(idir, "count.json")) == same(count):
        count["unchanged"] = "count.json made before from the same inputs, the same: not written again"
    elif not dry:
        F.save(idir, "count.json", count)
    return count
