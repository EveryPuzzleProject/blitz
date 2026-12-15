"""The harvest (slice 3, formats/issue-folder.md): rules, tier one's text blocks and pointers, the map's link checks,
key pairing's grid fits and eras, and the count page's marks."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from blitz.harvest import map as M
from blitz.harvest import pages as P
from blitz.harvest import pair as PR
from blitz.harvest import rules as R
from blitz.harvest import views as V

RULES = {"format": R.FORMAT, "publication": "games", "scans": {"from": "sources.tsv"}, "pid": "{pub}{issue}-L{leaf:03d}",
         "keys": [{"to": "1978-08-31", "where": ["same issue", "next issue"], "window": 1},
                  {"from": "1978-09-01", "where": ["next issue", "same issue", "later issue"], "window": 2}],
         "scope": {"crossword": {"in": True, "why": "x"}, "variety": {"in": False, "why": "not a crossword"}},
         "count_issues": ["1980-01-01"]}


def test_rules_check_and_helpers():
    assert R.check(RULES) == []
    bad = dict(RULES, keys=[{"where": ["tomorrow"]}], scope={"puzzle": {}})
    probs = R.check(bad)
    assert any("where" in p for p in probs) and any("unknown kind" in p for p in probs)
    assert R.check(dict(RULES, pattern_fit="named")) == []
    assert any("pattern_fit" in p for p in R.check(dict(RULES, pattern_fit="some")))
    assert R.pid(RULES, "1980-01-01", 38) == "games1980-01-01-L038"
    assert R.pid(RULES, "1980-01-01", 42, 1) == "games1980-01-01-L042b"
    assert R.key_rule(RULES, "1977-05-02")["where"][0] == "same issue"
    assert R.key_rule(RULES, "1979-05-02")["where"][0] == "next issue"
    assert R.scope(RULES, "variety") == (False, "not a crossword")
    assert R.scope(RULES, "cryptic")[0] is False


def test_numbers():
    assert P.numbers("62") == [62]
    assert P.numbers("62-63") == [62, 63]
    assert P.numbers("12, 14 and 60") == [12, 14, 60]
    assert P.numbers("10-90") == [10, 90]  # a wide range is two pages, not 81


def line(text, x0, y0, x1=None, h=20):
    return [text, x0, y0, x1 if x1 is not None else x0 + 10 * len(text), y0 + h, 0.9]


def test_blocks_columns_and_clue_lines():
    left = [line("ACROSS", 0, 0)] + [line(f"{n} Clue word", 0, 25 * (k + 1)) for k, n in enumerate((1, 5, 9, 13))]
    right = [line("DOWN", 600, 0)] + [line(f"{n} Other clue", 600, 25 * (k + 1)) for k, n in enumerate((1, 2, 3))]
    b = P.blocks(left + right)
    assert len(b) == 2
    assert b[0]["box"][0] < b[1]["box"][0]  # reading order: left column first
    assert b[0]["heading"] and b[0]["clue_lines"] == 4 and b[0]["numbers"] == [1, 5, 9, 13]


def test_pointers():
    page = {"lines": [line("Answers on page 62", 0, 0), line("Continued on page 70", 0, 400)]}
    got = {p["kind"]: p for p in P.pointers(page)}
    assert "answers-at" in got and got["answers-at"]["folios"] == [62]
    assert any(k.startswith("continued") for k in got)


def test_numbering():
    cells = ["...", ".#.", "..."]
    n = M.numbering(cells)
    assert n["A"] == {1, 3} and n["D"] == {1, 2}


def test_check_links_accepts_clues_and_refuses_unknown_blocks():
    cells = ["." * 5] * 5
    grid = {"cells": cells, "filled": False}
    nums = sorted(M.numbering(cells)["A"] | M.numbering(cells)["D"])
    blk = {"id": "b1", "n": len(nums) + 1, "clue_lines": len(nums), "numbers": nums, "heading": "ACROSS"}
    pages = {"s0-L010": {"id": "s0-L010", "blocks": [blk]}}
    ok = M.check_links({"clues": [{"page": "s0-L010", "blocks": ["b1"]}], "solution": {"page": "s0-L062"}}, grid, pages,
                       lambda p: [])
    by = {c["check"]: c for c in ok}
    assert by["clues-text"]["ok"] and by["numbers-fit"]["ok"]
    assert by["solution-page"]["ok"] is False  # not a page of the issue
    bad = M.check_links({"clues": [{"page": "s0-L010", "blocks": ["b9"]}]}, grid, pages, lambda p: [])
    assert bad[0]["check"] == "clues-blocks" and not bad[0]["ok"]


def test_quote_on_page():
    ok, _ = M.quote_on_page("Answers on page 62", {}, [line("Solution: Answers on", 0, 0), line("page 62.", 0, 30)])
    assert ok


def test_fit_grid_window_and_limit():
    puz = PR.blacks(["..#", "...", "#.."])
    key = PR.blacks(["#####", "#..#.", "#....", "##..."])
    m, r0, c0 = PR.fit_grid(puz, key)
    assert (m, r0, c0) == (0, 1, 1)
    assert PR.fit_grid(key, puz) is None
    assert PR.near_limit(15, 15) == 28 and PR.near_limit(5, 5) == 8


def test_eras_and_relations():
    order = ["1978-08-30", "1978-08-31", "1978-09-01", "1978-09-04", "1978-09-05"]
    assert PR.relation("1978-09-01", "1978-09-04", order) == "next issue"
    assert PR.relation("1978-09-01", "1978-09-05", order) == "later issue"
    old, new = R.key_rule(RULES, "1978-08-30"), R.key_rule(RULES, "1978-09-01")
    assert PR.era_rank(old, "same issue") < PR.era_rank(old, "next issue")
    assert PR.era_rank(new, "next issue") < PR.era_rank(new, "same issue")
    r = dict(RULES, _repo=".")
    assert PR.window(r, "1978-08-30", order) == ["1978-08-30", "1978-08-31"]
    assert PR.window(r, "1978-09-01", order) == ["1978-09-01", "1978-09-04", "1978-09-05"]


def test_marks(tmp_path: Path):
    repo = tmp_path
    (repo / "rules").mkdir()
    (repo / "rules" / "harvest.json").write_text(json.dumps(RULES), encoding="utf-8")
    idir = repo / "issues" / "1980-01-01"
    idir.mkdir(parents=True)
    (idir / "pages.json").write_text(json.dumps({"pages": [{"id": "s0-L001", "s": 0}, {"id": "s0-L002", "s": 0},
                                                           {"id": "s1-L001", "s": 1}]}), encoding="utf-8")
    V.add_mark(repo, "1980-01-01", {"page": "s0-L001", "crosswords": 1, "by": "owner"})
    V.add_mark(repo, "1980-01-01", {"page": "s0-L001", "crosswords": 2, "by": "owner", "note": "two grids"})
    V.add_mark(repo, "1980-01-01", {"pages": ["s0-L002"], "crosswords": 0, "by": "owner", "bulk": True})
    latest = V.latest_marks(V.marks(repo, "1980-01-01"))
    assert latest["s0-L001"]["crosswords"] == 2 and "every page" in latest["s0-L002"]["source"]
    for bad in ({"page": "s1-L001", "crosswords": 1, "by": "x"}, {"page": "s0-L001", "crosswords": 99, "by": "x"},
                {"page": "s0-L001", "crosswords": 1, "by": " "}):
        with pytest.raises(ValueError):
            V.add_mark(repo, "1980-01-01", bad)
    with pytest.raises(ValueError):
        V.add_mark(repo, "1999-01-01", {"page": "s0-L001", "crosswords": 1, "by": "x"})



def test_same_as_is_checked():
    """A repeat must be the same printed grid: two different crosswords joined by `same_as` fail the check."""
    a = {"id": "s0-L010-g1", "rows": 5, "cols": 5, "cells": ["..#..", ".....", "#...#", ".....", "..#.."]}
    frag = {"id": "s1-L010-g1", "rows": 3, "cols": 5, "cells": ["..#..", ".....", "#...#"]}
    other = {"id": "s0-L030-g1", "rows": 5, "cols": 5, "cells": ["#...#", "..#..", ".#.#.", "..#..", "#...#"]}
    pa = {"id": "s0-L010", "size": [1000, 1000]}
    pb = {"id": "s1-L010", "size": [1000, 1000]}
    pc = {"id": "s0-L030", "size": [1000, 1000]}
    lines = {"s0-L010": [line("12", 500, 980)], "s1-L010": [line("12", 500, 980)], "s0-L030": [line("31", 500, 980)]}
    ok = M.check_repeat(frag, a, pb, pa, lambda p: lines[p["id"]])
    assert all(c["ok"] for c in ok)  # a fragment inside the whole, the same folio
    bad = M.check_repeat(other, a, pc, pa, lambda p: lines[p["id"]])
    by = {c["check"]: c for c in bad}
    assert by["repeat-pattern"]["ok"] is False and by["repeat-folio"]["ok"] is False
    unread = M.check_repeat(frag, a, pb, pa, lambda p: [])
    assert {c["check"]: c["ok"] for c in unread}["repeat-folio"] is None  # not read: not checked, not failed


def test_exclusions_are_doubts_until_confirmed(tmp_path: Path):
    """Outs and not-puzzles are listed with kind and reason; a confirmation names each with its kind."""
    (tmp_path / "rules").mkdir()
    (tmp_path / "rules" / "harvest.json").write_text(json.dumps(RULES), encoding="utf-8")
    idir = tmp_path / "issues" / "1980-03-01"
    idir.mkdir(parents=True)
    g = {"id": "s0-L010-g1", "box": [10, 10, 100, 100]}
    (idir / "pages.json").write_text(json.dumps({"pages": [{"id": "s0-L010", "s": 0, "scan": "x", "leaf": 10, "folio": 9,
                                                             "grids": [g]}]}), encoding="utf-8")
    (idir / "count.json").write_text(json.dumps({
        "puzzles": [{"pid": "games1980-03-01-L010", "kind": "variety", "state": "out", "scope_why": "not a crossword",
                     "page": "s0-L010", "grid": "s0-L010-g1", "title": "Maze"}],
        "not_puzzles": [{"id": "s0-L010-g2", "page": "s0-L010", "kind": "advertisement", "box": [0, 0, 5, 5]}]}), encoding="utf-8")
    ex = V.exclusions(tmp_path, "1980-03-01")
    assert [(x["id"], x["kind"], x["confirmed"]) for x in ex] == [("games1980-03-01-L010", "variety", False),
                                                                  ("s0-L010-g2", "advertisement", False)]
    with pytest.raises(ValueError):  # a kind the count does not give
        V.confirm_exclusions(tmp_path, "1980-03-01", {"by": "a", "items": [{"id": "s0-L010-g2", "kind": "other"}]})
    with pytest.raises(ValueError):  # no name
        V.confirm_exclusions(tmp_path, "1980-03-01", {"items": [{"id": "s0-L010-g2", "kind": "advertisement"}]})
    V.confirm_exclusions(tmp_path, "1980-03-01", {"by": "a", "items": [{"id": "s0-L010-g2", "kind": "advertisement"}]})
    assert [x["confirmed"] for x in V.exclusions(tmp_path, "1980-03-01")] == [False, True]
    d = V.decisions(tmp_path, "1980-03-01")[0]
    assert d["by"] == "a" and d["at"] and d["source"] and d["what"] == "exclusions confirmed"
    V.confirm_correction(tmp_path, {"by": "b", "pid": "p1", "field": "clue_pages+", "value": ["s", 1]})
    assert V.decisions(tmp_path)[0]["agree"] is True


def test_count_trusts_only_a_checked_repeat(tmp_path: Path):
    """A same_as with no repeat_ok (a map collected before the check) is counted on its own, with a doubt."""
    from blitz.harvest import count as C
    idir = tmp_path / "issues" / "1980-03-01"
    idir.mkdir(parents=True)
    cells = ["..#..", ".....", "#...#", ".....", "..#.."]

    def grid(gid):
        return {"id": gid, "box": [0, 0, 50, 50], "rows": 5, "cols": 5, "cells": cells, "filled": False, "from": "layout"}
    pages = [{"id": f"s0-L0{n}", "s": 0, "scan": "x", "leaf": n, "folio": n, "records": {}, "blocks": [],
              "grids": [grid(f"s0-L0{n}-g1")]} for n in (10, 11)]
    (idir / "pages.json").write_text(json.dumps({"version": "pages/1", "scans": [{"n": 0, "scan": "x"}], "pages": pages}),
                                     encoding="utf-8")
    first = {"grid": "s0-L010-g1", "page": "s0-L010", "kind": "crossword", "checks": []}
    for rep, n_puzzles, doubt in (({"repeat_ok": True}, 1, None), ({"repeat_ok": False}, 2, "repeat unchecked:"),
                                  ({}, 2, "repeat unchecked (map collected before the check)")):
        e = {"grid": "s0-L011-g1", "page": "s0-L011", "kind": "crossword", "same_as": "s0-L010-g1", "checks": [], **rep}
        (idir / "map.json").write_text(json.dumps({"grids": [first, e], "doubts": []}), encoding="utf-8")
        ct, _ = C.build(RULES, "1980-03-01", tmp_path)
        assert len(ct["puzzles"]) == n_puzzles
        if doubt:
            assert ct["puzzles"][1]["doubts"][0].startswith(doubt)


def test_count_data_withholds_the_harvest_until_marked(tmp_path: Path):
    (tmp_path / "rules").mkdir()
    (tmp_path / "rules" / "harvest.json").write_text(json.dumps(RULES), encoding="utf-8")
    idir = tmp_path / "issues" / "1980-01-01"
    idir.mkdir(parents=True)
    g = {"id": "s0-L001-g1", "box": [0, 0, 9, 9], "filled": False, "rows": 5, "cols": 5}
    (idir / "pages.json").write_text(json.dumps({"scans": [{"n": 0, "scan": "x"}], "pages": [
        {"id": "s0-L001", "s": 0, "scan": "x", "leaf": 1, "folio": 1, "size": [10, 10], "grids": [g]}]}), encoding="utf-8")
    (idir / "count.json").write_text(json.dumps({"puzzles": [{"pid": "p", "kind": "crossword", "title": "", "state": "located",
                                                             "page": "s0-L001", "grid": "s0-L001-g1"}], "not_puzzles": []}),
                                     encoding="utf-8")
    d = V.count_data(tmp_path, "1980-01-01")
    assert d["to_count"] and not d["harvest_shown"] and d["pages"][0]["harvest"] == [] and d["pages"][0]["grids"] == []
    V.add_mark(tmp_path, "1980-01-01", {"page": "s0-L001", "crosswords": 1, "by": "a"})
    d = V.count_data(tmp_path, "1980-01-01")
    assert d["harvest_shown"] and d["pages"][0]["harvest"][0]["pid"] == "p"


def test_pattern_fit_window_fits_every_page_of_the_window(tmp_path: Path, monkeypatch):
    """pattern_fit "window": the fit runs on every main-scan page of every issue in the key window, even where OCR
    read no key heading or pointer; true runs it only on answer pages; the same puzzle, the same pages."""
    (tmp_path / "rules").mkdir()
    (tmp_path / "rules" / "issues.tsv").write_text("date\n1978-08-30\n1978-08-31\n", encoding="utf-8")
    cells = ["..#..", ".....", "#...#", ".....", "..#.."]
    for issue in ("1978-08-30", "1978-08-31"):
        idir = tmp_path / "issues" / issue
        idir.mkdir(parents=True)
        pages = [{"id": f"s0-L00{n}", "s": 0, "scan": f"x{issue}", "leaf": n, "folio": n, "pointers": [], "blocks": [],
                  "grids": [{"id": f"s0-L00{n}-g1", "box": [0, 0, 50, 50], "rows": 5, "cols": 5, "cells": cells,
                             "filled": False}] if (issue, n) == ("1978-08-30", 1) else []} for n in (1, 2, 3)]
        (idir / "pages.json").write_text(json.dumps({"scans": [{"n": 0, "scan": f"x{issue}"}], "pages": pages}), encoding="utf-8")
        pz = [{"pid": "p1", "kind": "crossword", "in_scope": True, "grid": "s0-L001-g1", "page": "s0-L001", "title": "",
               "size": "5x5"}] if issue == "1978-08-30" else []
        (idir / "count.json").write_text(json.dumps({"puzzles": pz, "answer_grids": []}), encoding="utf-8")
    (tmp_path / "rules" / "harvest.json").write_text("{}", encoding="utf-8")
    seen = {}

    def fake_fits(jobs, *a):
        seen["jobs"] = sorted(j["id"] for j in jobs)
        return {}
    monkeypatch.setattr(PR, "run_fits", fake_fits)
    for mode, want in ((True, []), ("window", ["p1@1978-08-30/s0-L002", "p1@1978-08-30/s0-L003",
                                                 "p1@1978-08-31/s0-L001", "p1@1978-08-31/s0-L002", "p1@1978-08-31/s0-L003"])):
        seen.clear()
        for f in (tmp_path / "issues").glob("*/pairing.json"):
            f.unlink()
        rules = dict(RULES, _repo=str(tmp_path), issue_list="rules/issues.tsv", pattern_fit=mode)
        assert R.check(rules) == []
        out = PR.pair(rules, tmp_path, ["1978-08-30"], Path("."), Path("."))
        assert out["1978-08-30"]["puzzles"][0]["decision"] == "none"
        # the puzzle's own page is fitted too in "window" mode, but its own grid is never a candidate
        got = [j for j in seen.get("jobs", []) if j != "p1@1978-08-30/s0-L001"] if want else seen["jobs"]
        assert got == want


def test_run_fits_asks_for_the_gpu_only_where_xword_ocr_has_it(tmp_path, monkeypatch):
    """pair's fits run on xword-ocr's gpu extra when that xword-ocr has one (and --device isn't cpu); an older
    xword-ocr gets neither the extra nor --device."""
    import subprocess
    calls = []

    def fake_run(args, **kw):
        calls.append(args)
        out = Path(args[args.index("--out") + 1])
        out.write_text(json.dumps({"fits": [{"id": "j1", "found": False}], "seconds": 1, "device": "cpu"}), encoding="utf-8")
        return subprocess.CompletedProcess(args, 0, "", "")
    monkeypatch.setattr(PR.subprocess, "run", fake_run)
    rules = {"_repo": str(tmp_path), "publication": "pub"}
    old, new = tmp_path / "old", tmp_path / "new"
    old.mkdir(), new.mkdir()
    (old / "pyproject.toml").write_text('[project]\nname = "xword-ocr"\n', encoding="utf-8")
    (new / "pyproject.toml").write_text('[project]\nname = "xword-ocr"\n[project.optional-dependencies]\ngpu = ["torch"]\n',
                                        encoding="utf-8")
    jobs = [{"id": "j1"}]
    assert PR.run_fits(jobs, rules, old, tmp_path, None) == {"j1": {"id": "j1", "found": False}}
    assert "--extra" not in calls[-1] and "--device" not in calls[-1]
    PR.run_fits(jobs, rules, new, tmp_path, None)
    assert calls[-1][4:6] == ["--extra", "gpu"] and calls[-1][-2:] == ["--device", "auto"]
    PR.run_fits(jobs, rules, new, tmp_path, None, "cpu")
    assert "--extra" not in calls[-1] and calls[-1][-2:] == ["--device", "cpu"]


def test_a_person_confirms_a_repeat_whose_check_failed(tmp_path: Path):
    """An insert over the page fails the repeat check: the grid is counted on its own, and the results page lists it
    with a button; a person's `repeat confirmed` decision makes count treat it as a repeat and the counted folder out."""
    from blitz.harvest import count as C
    from blitz.run import results as RS
    (tmp_path / "rules").mkdir()
    (tmp_path / "rules" / "harvest.json").write_text(json.dumps(RULES), encoding="utf-8")
    idir = tmp_path / "issues" / "1980-03-01"
    idir.mkdir(parents=True)
    cells = ["..#..", ".....", "#...#", ".....", "..#.."]
    pages = [{"id": f"s0-L0{n}", "s": 0, "scan": "x", "leaf": n, "folio": n, "records": {}, "blocks": [],
              "grids": [{"id": f"s0-L0{n}-g1", "box": [0, 0, 50, 50], "rows": 5, "cols": 5, "cells": cells, "filled": False,
                         "from": "layout"}]} for n in (10, 11)]
    (idir / "pages.json").write_text(json.dumps({"version": "pages/1", "scans": [{"n": 0, "scan": "x"}], "pages": pages}),
                                     encoding="utf-8")
    first = {"grid": "s0-L010-g1", "page": "s0-L010", "kind": "crossword", "checks": []}
    e = {"grid": "s0-L011-g1", "page": "s0-L011", "kind": "crossword", "same_as": "s0-L010-g1", "checks": [], "repeat_ok": False}
    (idir / "map.json").write_text(json.dumps({"grids": [first, e], "doubts": []}), encoding="utf-8")
    ct = C.write(RULES, "1980-03-01", tmp_path)
    pid = "games1980-03-01-L011"
    assert [z["pid"] for z in ct["puzzles"]] == ["games1980-03-01-L010", pid]
    (tmp_path / "batches").mkdir()
    (tmp_path / "batches" / "b.tsv").write_text(f"pid\tadded\tby\tnote\n{pid}\tx\tt\t\n", encoding="utf-8")
    w = [x for x in RS.make(tmp_path)["batches"][0]["waits"] if x["pid"] == pid]
    assert w and all(x["why"].startswith("counted, not located: ") for x in w) and "/review/count/?" in w[0]["link"]
    rep = next(x["repeat"] for x in w if x.get("repeat"))
    assert rep == {"pub": "games", "issue": "1980-03-01", "grid": "s0-L011-g1", "same_as": "s0-L010-g1"}
    with pytest.raises(ValueError):   # only a repeat the map named
        V.confirm_repeat(tmp_path, {**rep, "same_as": "s0-L099-g1", "by": "a"})
    V.confirm_repeat(tmp_path, {**rep, "by": "a"})
    ct = C.write(RULES, "1980-03-01", tmp_path)
    assert [z["pid"] for z in ct["puzzles"]] == ["games1980-03-01-L010"] and ct["repeats_out"] == [pid]
    p = json.loads((tmp_path / "puzzles" / pid / "puzzle.json").read_text(encoding="utf-8"))
    assert p["state"] == "out" and "a repeat of s0-L010-g1" in p["out"] and "confirmed by a" in p["out"]
    # the results page lists it with an Undo; an undo is a later decision, never a deletion
    out = RS.make(tmp_path)["batches"][0]["repeats_out"]
    assert [(x["pid"], x["grid"], x["same_as"]) for x in out] == [(pid, "s0-L011-g1", "s0-L010-g1")]
    V.confirm_repeat(tmp_path, {**rep, "by": "b", "agree": False})   # count.json no longer lists the grid: still accepted
    ds = [d for d in V.decisions(tmp_path, "1980-03-01") if d["what"] == "repeat confirmed"]
    assert [d["agree"] for d in ds] == [True, False] and ds[1]["undoes"] == ds[0]["at"]
    ct = C.write(RULES, "1980-03-01", tmp_path)
    assert [z["pid"] for z in ct["puzzles"]] == ["games1980-03-01-L010", pid] and not ct.get("repeats_out")
    p = json.loads((tmp_path / "puzzles" / pid / "puzzle.json").read_text(encoding="utf-8"))
    assert p["state"] == "counted" and "out" not in p and "out_from" not in p
    b = RS.make(tmp_path)["batches"][0]
    assert not b["repeats_out"] and any(x["pid"] == pid and x.get("repeat") for x in b["waits"])
    # and it can be confirmed again: the latest decision stands
    V.confirm_repeat(tmp_path, {**rep, "by": "c"})
    C.write(RULES, "1980-03-01", tmp_path)
    assert json.loads((tmp_path / "puzzles" / pid / "puzzle.json").read_text(encoding="utf-8"))["state"] == "out"


def test_a_person_says_a_split_grid_is_one_puzzle(tmp_path: Path):
    """The finder split one printed grid in two: count counts two puzzles on one page. A person's `part confirmed`
    decision leaves the part out of the count (and the results page's share); an undo is a later decision."""
    from blitz.harvest import count as C
    from blitz.run import results as RS
    (tmp_path / "rules").mkdir()
    (tmp_path / "rules" / "harvest.json").write_text(json.dumps(RULES), encoding="utf-8")
    idir = tmp_path / "issues" / "1980-03-01"
    idir.mkdir(parents=True)
    cells = ["..#..", ".....", "#...#", ".....", "..#.."]
    grids = [{"id": f"s0-L010-g{n}", "box": [0, 60 * n, 50, 50], "rows": 5, "cols": 5, "cells": cells, "filled": False,
              "from": "layout"} for n in (1, 2)]
    (idir / "pages.json").write_text(json.dumps({"version": "pages/1", "scans": [{"n": 0, "scan": "x"}], "pages": [
        {"id": "s0-L010", "s": 0, "scan": "x", "leaf": 10, "folio": 10, "records": {}, "blocks": [], "grids": grids}]}),
        encoding="utf-8")
    es = [{"grid": g["id"], "page": "s0-L010", "kind": "crossword", "checks": []} for g in grids]
    (idir / "map.json").write_text(json.dumps({"grids": es, "doubts": []}), encoding="utf-8")
    ct = C.write(RULES, "1980-03-01", tmp_path)
    whole, part = "games1980-03-01-L010", "games1980-03-01-L010b"
    assert [z["pid"] for z in ct["puzzles"]] == [whole, part]
    (tmp_path / "batches").mkdir()
    (tmp_path / "batches" / "b.tsv").write_text(f"pid\tadded\tby\tnote\n{whole}\tx\tt\t\n{part}\tx\tt\t\n", encoding="utf-8")
    with pytest.raises(ValueError):   # only two grids counted on the same page
        V.confirm_part(tmp_path, {"issue": "1980-03-01", "grid": "s0-L010-g2", "part_of": "s0-L099-g1", "by": "a"})
    V.confirm_part(tmp_path, {"issue": "1980-03-01", "grid": "s0-L010-g2", "part_of": "s0-L010-g1", "by": "a",
                              "source": "relayed"})
    ct = C.write(RULES, "1980-03-01", tmp_path)
    assert [z["pid"] for z in ct["puzzles"]] == [whole] and ct["parts_out"] == [part]
    assert ct["parts_confirmed"][0]["source"] == "relayed"
    p = json.loads((tmp_path / "puzzles" / part / "puzzle.json").read_text(encoding="utf-8"))
    assert p["state"] == "out" and f"a part of {whole}" in p["out"]
    b = RS.make(tmp_path)["batches"][0]
    assert [(x["pid"], x["part_of"]) for x in b["parts_out"]] == [(part, "s0-L010-g1")]
    assert all(x["pid"] != part for x in b["waits"])
    V.confirm_part(tmp_path, {"issue": "1980-03-01", "grid": "s0-L010-g2", "part_of": "s0-L010-g1", "by": "b", "agree": False})
    ct = C.write(RULES, "1980-03-01", tmp_path)
    assert [z["pid"] for z in ct["puzzles"]] == [whole, part]
    assert json.loads((tmp_path / "puzzles" / part / "puzzle.json").read_text(encoding="utf-8"))["state"] == "counted"


def test_pages_join_a_grid_the_finder_split():
    """GAMES 1984-09-01 "R-r-r-rip!": a 15x15 found as 15x10 and 15x5, 0.18 squares apart: joined. Separate grids
    printed apart (1983-05-01's four 7x7 game grids, 0.4 squares apart) and filled answer grids edge to edge are not."""
    from blitz.harvest import pages as P

    def g(id_, box, rows, cols, filled=False, quad=None):
        return {"id": id_, "box": box, "quad": quad or [[box[0], box[1]], [box[2], box[1]], [box[2], box[3]], [box[0], box[3]]],
                "rows": rows, "cols": cols, "filled": filled, "cells": [("." * (cols - 1)) + ("#" if filled else ".")] * rows,
                "pitch": 145.0, "from": "layout"}
    right = g("s0-L030-g1", [3109, 608, 4567, 2785], 15, 10)
    left = g("s0-L030-g2", [2338, 629, 3083, 2793], 15, 5)
    out = P.join_split([right, left])
    assert len(out) == 1
    j = out[0]
    assert (j["id"], j["rows"], j["cols"], j["box"]) == ("s0-L030-g2", 15, 15, [2338, 608, 4567, 2793])
    assert j["cells"][0] == left["cells"][0] + right["cells"][0] and j["joined"]["with"] == "s0-L030-g1"
    assert j["quad"] == [left["quad"][0], right["quad"][1], right["quad"][2], left["quad"][3]]
    apart = [g("a", [0, 0, 1015, 1015], 7, 7), g("b", [1080, 0, 2095, 1015], 7, 7)]   # 0.45 squares apart
    assert P.join_split(apart) == apart
    keys = [g("k1", [0, 0, 725, 725], 5, 5, filled=True), g("k2", [725, 0, 1450, 725], 5, 5, filled=True)]
    assert P.join_split(keys) == keys
    # GAMES 1985-11-01 leaf 85: a 15x15 answer key found as 6x15 over 9x15, edge to edge: joined into a square key.
    top = g("s0-L085-g2", [0, 0, 2175, 870], 6, 15, filled=True)
    bottom = g("s0-L085-g1", [0, 861, 2175, 2166], 9, 15, filled=True)
    out = P.join_split([bottom, top])
    assert [(j["id"], j["rows"], j["cols"], j["joined"]["how"]) for j in out] == [("s0-L085-g2", 15, 15, "stacked")]
    # filled halves that would not make a square key at least 13 wide stay apart (1984-04 leaf 70: 15x6 + 15x3)
    narrow = [g("n1", [0, 0, 870, 2175], 15, 6, filled=True), g("n2", [880, 0, 1315, 2175], 15, 3, filled=True)]
    assert P.join_split(narrow) == narrow
    small = [g("s1", [0, 0, 1595, 290], 2, 11, filled=True), g("s2", [0, 300, 1595, 590], 2, 11, filled=True)]
    assert P.join_split(small) == small
    # the threshold sits between 1984-09's 0.18 and 1983-05's 0.38: two blank halves 0.35 squares apart stay apart
    gap = [g("h1", [0, 0, 1450, 2175], 15, 10), g("h2", [1501, 0, 2226, 2175], 15, 5)]
    assert P.join_split(gap) == gap


def test_harvest_leaves_shipped_issues_alone_unless_named(tmp_path):
    """A run with no --issues covers every issue; an issue with a shipped puzzle is not rewritten by pages or pair
    unless --issues names it or --force is given, and a rebuild that changes only version and made keeps the old file."""
    from types import SimpleNamespace
    from blitz.harvest import cli as HC
    for pid, issue, state in [("p1", "1984-09-01", "shipped"), ("p2", "1985-11-01", "waiting")]:
        (tmp_path / "puzzles" / pid).mkdir(parents=True)
        (tmp_path / "puzzles" / pid / "puzzle.json").write_text(json.dumps({"issue": issue, "state": state}), encoding="utf-8")
    (tmp_path / "shipped.tsv").write_text("xdid\tdate\tnumber\tstatus\ngames1982-12-01\t1982-12-01\t\tpublished\n"
                                          "games1980-01-01\t1980-01-01\t\twithdrawn\n", encoding="utf-8")
    a = SimpleNamespace(force=False, issues=[], issues_file=None)
    assert HC.guarded(a, tmp_path) == {"1984-09-01", "1982-12-01"}
    assert HC.guarded(SimpleNamespace(force=False, issues=["1984-09-01"], issues_file=None), tmp_path) == {"1982-12-01"}
    assert HC.guarded(SimpleNamespace(force=True, issues=[], issues_file=None), tmp_path) == set()
    old = {"version": "issue-pages/3", "made": "x", "tool": "t", "pages": [1]}
    assert HC.same_content(old, {**old, "version": "issue-pages/4", "made": "y"})
    assert not HC.same_content(old, {**old, "pages": [2]}) and not HC.same_content(None, old)


def _grid(gid, seed, size=15, filled=False, box=(100, 100, 900, 900), blank=False):
    """A size x size grid whose black squares come from `seed` (one pattern a seed)."""
    import random
    r = random.Random(seed)
    cells = ["".join("." if blank or r.random() > 0.17 else "#" for _ in range(size)) for _ in range(size)]
    if filled:
        cells = [row.replace(".", "A") for row in cells]
    return {"id": gid, "box": list(box), "rows": size, "cols": size, "filled": filled, "cells": cells}


def _page(s, leaf, folio, grids):
    return {"id": P.page_id(s, leaf), "s": s, "leaf": leaf, "folio": folio, "size": [1000, 1400], "grids": grids}


def test_duplicates_align_scans_whose_folios_disagree():
    """GAMES 1986-01: the backup's folio map goes wrong mid-issue and its leaves drift from the main's (an insert it
    lacks), so the folio rule found one copy of six. Aligned, each puzzle meets its copy, a puzzle never meets its own
    key (pages later in both scans, the same black squares), and a blank grid meets nothing."""
    main = [_page(0, 30, 25, [_grid("s0-L030-g1", 1)]),
            _page(0, 36, 31, [_grid("s0-L036-g1", 2)]),
            _page(0, 38, 33, [_grid("s0-L038-g1", 3, size=21, filled=True)]),   # the finder calls a dense grid filled
            _page(0, 44, 39, [_grid("s0-L044-g1", 4, box=(100, 800, 900, 1300)),   # two on a page, the finder's
                              _grid("s0-L044-g2", 5, box=(100, 100, 900, 700))]),  # order the other way about
            _page(0, 50, 45, [_grid("s0-L050-g1", 0, blank=True)]),
            _page(0, 77, 72, [_grid("s0-L077-g1", 3, size=21, filled=True), _grid("s0-L077-g2", 2, filled=True,
                                                                                     box=(100, 950, 500, 1350))])]
    other = [_page(1, 26, 25, [_grid("s1-L026-g1", 1)]),          # folio right: the folio rule's
             _page(1, 30, 6, [_grid("s1-L030-g1", 2)]),           # folio wrong from here on
             _page(1, 32, 8, [_grid("s1-L032-g1", 3, size=21)]),
             _page(1, 36, 12, [_grid("s1-L036-g1", 5, box=(100, 100, 900, 700)),
                               _grid("s1-L036-g2", 4, box=(100, 800, 900, 1300))]),
             _page(1, 40, 16, [_grid("s1-L040-g1", 0, blank=True)]),
             _page(1, 65, 60, [_grid("s1-L065-g1", 3, size=21, filled=True)])]
    dups = dict(map(tuple, P.duplicates(main + other)))
    assert dups == {"s1-L026-g1": "s0-L030-g1", "s1-L030-g1": "s0-L036-g1", "s1-L032-g1": "s0-L038-g1",
                    "s1-L036-g1": "s0-L044-g2", "s1-L036-g2": "s0-L044-g1", "s1-L065-g1": "s0-L077-g1"}
    by = {g["id"]: g.get("same_by") for p in other for g in p["grids"]}
    assert by["s1-L026-g1"] == "folio" and by["s1-L030-g1"] == "align" and by["s1-L040-g1"] is None


def test_duplicates_keep_the_folio_rule_when_a_page_is_photographed_twice():
    """GAMES 1983-05: the backup has one 15x15 on leaves 32 and 34; both stay duplicates of the main's one grid."""
    main = [_page(0, 32, None, [_grid("s0-L032-g1", 7)])]
    other = [_page(1, 32, 31, [_grid("s1-L032-g1", 7)]), _page(1, 34, 43, [_grid("s1-L034-g1", 7)])]
    assert sorted(map(tuple, P.duplicates(main + other))) == [("s1-L032-g1", "s0-L032-g1"), ("s1-L034-g1", "s0-L032-g1")]


def test_duplicates_never_take_the_only_copy_of_a_puzzle_for_its_key():
    """A puzzle and its answer key have the same black squares. Where one scan lacks the puzzle's page (a failed fetch,
    a gap), the other scan's puzzle must not be marked a copy of the key: it is the puzzle's only copy."""
    # the main has the key only; the backup the puzzle only, its folios wrong
    assert P.duplicates([_page(0, 80, 74, [_grid("m-key", 9, filled=True)]),
                         _page(1, 31, 6, [_grid("b-puz", 9)])]) == []
    # the main, with no folios, has another puzzle and this puzzle's key; the backup has this puzzle
    assert P.duplicates([_page(0, 30, None, [_grid("m-puzQ", 8)]), _page(0, 80, None, [_grid("m-keyP", 9, filled=True)]),
                         _page(1, 31, 6, [_grid("b-puzP", 9)])]) == []
    # the same blank-and-filled pair, anchored by its neighbours' offset, is a copy (the finder's flag misread)
    dups = P.duplicates([_page(0, 36, None, [_grid("m-a", 1)]), _page(0, 38, None, [_grid("m-dense", 9, filled=True)]),
                         _page(0, 42, None, [_grid("m-b", 2)]),
                         _page(1, 30, 6, [_grid("b-a", 1)]), _page(1, 32, 8, [_grid("b-dense", 9)]),
                         _page(1, 36, 12, [_grid("b-b", 2)])])
    assert sorted(map(tuple, dups)) == [("b-a", "m-a"), ("b-b", "m-b"), ("b-dense", "m-dense")]


def test_map_task_follows_a_clue_list_over_several_pages():
    """GAMES 1986-01's 25x25 (its grid filled in by a previous owner, so the finder calls it filled): the grid page
    says "Continued", the page before holds the Easy clues and the one before that the Hard Across clues. The task
    gets all three, and stops at a page with no clue list."""
    def pg_(leaf, grids=(), blocks=(), pointers=()):
        return {"id": P.page_id(0, leaf), "s": 0, "leaf": leaf, "folio": None, "grids": list(grids),
                "blocks": list(blocks), "pointers": list(pointers)}
    clues = {"id": "b1", "heading": "ACROSS", "clue_lines": 60}
    pg = {"pages": [pg_(44), pg_(45, blocks=[{"id": "b1", "heading": None, "clue_lines": 2}]),
                    pg_(46, blocks=[clues]), pg_(47, blocks=[clues]),
                    pg_(48, grids=[{"id": "s0-L048-g1", "filled": True}],
                        pointers=[{"kind": "continued", "quote": "(Continued)", "leaves": []}]),
                    pg_(49)]}
    got = {p["id"]: p["why"] for p in M.task_pages(pg)}
    assert set(got) == {"s0-L046", "s0-L047", "s0-L048", "s0-L049"}
    assert got["s0-L046"][0].startswith("past s0-L047")


def test_a_map_task_made_again_sets_the_last_agents_answer_aside(tmp_path):
    from PIL import Image
    repo = tmp_path / "games"
    F_ = __import__("blitz.run.folder", fromlist=["save"])
    cache = tmp_path / "cache"
    (cache / "s").mkdir(parents=True)
    Image.new("RGB", (100, 140), "white").save(cache / "s" / "leaf0001.jpg")
    page = {"id": "s0-L001", "scan": "s", "s": 0, "leaf": 1, "folio": 1, "size": [100, 140], "lines": 0,
            "grids": [{"id": "s0-L001-g1", "box": [10, 10, 90, 90], "rows": 3, "cols": 3, "filled": False,
                       "cells": ["...", ".#.", "..."]}], "blocks": [], "pointers": []}
    F_.save(repo / "issues" / "2000-01-01", "pages.json", {"pages": [page], "scans": []})
    out = tmp_path / "task"
    M.task({"publication": "test"}, "2000-01-01", repo, cache, out)
    (out / "map.json").write_text("{}", encoding="utf-8")
    (out / ".drive-task.json").write_text("{}", encoding="utf-8")
    M.task({"publication": "test"}, "2000-01-01", repo, cache, out)
    assert not (out / "map.json").exists() and not (out / ".drive-task.json").exists()
    assert len(list((out / "previous").glob("*/map.json"))) == 1


def test_scan_env_passes_the_publications_ocr_tiles(monkeypatch):
    from blitz.harvest.cli import scan_env
    monkeypatch.setenv("XWORD_OCR_TILES", "3")
    assert scan_env({"ocr": {"tiles": 2}})["XWORD_OCR_TILES"] == "2"
    assert "XWORD_OCR_TILES" not in scan_env({})                  # no rule: read whole, whatever the shell had
    assert "XWORD_OCR_TILES" not in scan_env({"ocr": {"tiles": 1}})
    assert scan_env({"grid": {"shaded_blocks": True}})["XWORD_SHADED_BLOCKS"] == "1"   # the World's blocks
    assert "XWORD_SHADED_BLOCKS" not in scan_env({})


def test_word_list_era_names_the_page_of_the_issue_its_rule_says():
    order = ["1924-12-13", "1924-12-20", "1924-12-27"]
    page = {"id": "s0-L000", "s": 0, "scan": "afro-american-1924-12-27", "leaf": 0, "pointers": []}
    pagess = {i: {"scans": [{"n": 0, "source": "folder"}], "pages": [dict(page, scan=f"afro-american-{i}")]} for i in order}
    rule = {"where": ["later issue"], "window": 2, "form": "word list", "at": 2}
    wl = PR.word_list(rule, "1924-12-13", order, pagess)
    assert wl["issue"] == "1924-12-27" and wl["box"] is None and wl["form"] == "word list" and wl["source"] == "folder"
    assert wl["relation"] == "later issue"
    assert PR.word_list(rule, "1924-12-20", order, pagess) is None          # past the issue list
    assert PR.word_list({"where": ["later issue"], "window": 2}, "1924-12-13", order, pagess) is None   # a grid era
    two = {**pagess, "1924-12-27": {"scans": pagess["1924-12-27"]["scans"],
                                    "pages": [page, dict(page, id="s0-L001", leaf=1)]}}
    assert PR.word_list(rule, "1924-12-13", order, two) is None             # two pages, neither headed as answers


def test_a_word_list_solution_tells_the_readers_it_is_a_list():
    from blitz.run import read as RD
    p = {"pages": [{"scan": "a", "leaf": 0, "role": "grid", "area": [0, 0, 1, 1]},
                   {"scan": "b", "leaf": 0, "role": "solution", "area": None, "form": "word list"}]}
    t = RD.task_text(p, {"a/0": "page1", "b/0": "page2"})
    assert "list of words" in t and "page2" in t and "_where" not in t.split("page2")[1].split("\n")[0]


def test_map_clue_pages_shows_a_clue_page_whose_grid_the_finder_missed():
    from blitz.harvest import map as M
    clue_page = {"id": "s0-L000", "s": 0, "leaf": 0, "grids": [], "pointers": [],
                 "blocks": [{"heading": "DOWN", "clue_lines": 10}]}
    prose = {"id": "s0-L001", "s": 0, "leaf": 1, "grids": [], "pointers": [], "blocks": [{"clue_lines": 1}]}
    pg = {"pages": [clue_page, prose]}
    assert M.task_pages(pg) == []                                   # unchanged without the rule (GAMES, the Collegian)
    shown = M.task_pages(pg, {"map_clue_pages": True})
    assert [p["id"] for p in shown] == ["s0-L000"] and "may have missed" in shown[0]["why"][0]


def test_clue_number_dash_is_a_rule():
    lines = [[t, 10, 10 + 20 * k, 200, 28 + 20 * k, 0.9] for k, t in
             enumerate(["1-The end", "12—To explore pryingly", "17--Herb used", "20 Toward", "3-4 not a clue"])]
    plain = P.blocks(lines)
    assert sum(b["clue_lines"] for b in plain) == 1 and [n for b in plain for n in b["numbers"]] == [20]
    dash = P.blocks(lines, dash=True)
    assert sum(b["clue_lines"] for b in dash) == 4
    assert sorted(n for b in dash for n in b["numbers"]) == [1, 12, 17, 20]


def test_an_unsolved_pin_sends_a_keyless_puzzle_to_the_readers(tmp_path):
    (tmp_path / "rules").mkdir()
    (tmp_path / "rules" / "pins.tsv").write_text(
        "issue\tleaf\tkey_issue\tkey_scan\tkey_leaf\tkey_box\tby\tnote\n"
        "1925-03-21\t0\tunsolved\t\t\t\towner\tkey on an April page not saved yet\n", encoding="utf-8")
    pin = PR.pins({"_repo": str(tmp_path)})[("1925-03-21", 0)]
    assert pin["key_issue"] == "unsolved" and pin["key_leaf"] == -1
    d = tmp_path / "puzzles" / "afro1925-03-21"
    d.mkdir(parents=True)
    held = {"state": "held", "pages": [{"scan": "a", "leaf": 0, "role": "grid", "area": [0, 0, 1, 1]}],
            "located_by": {"held": ["pages (solution): no printed key in the window fits the puzzle's black squares"]}, "log": []}
    (d / "puzzle.json").write_text(json.dumps(held), encoding="utf-8")
    PR.apply(tmp_path, {"issue": "1925-03-21", "puzzles": [
        {"pid": "afro1925-03-21", "decision": "unsolved", "pinned_unsolved": "a person said to read it unsolved (owner): later"}]})
    p = json.loads((d / "puzzle.json").read_text(encoding="utf-8"))
    assert p["state"] == "located" and "held" not in p["located_by"]
    assert not any(pg["role"] == "solution" for pg in p["pages"]) and "unsolved" in p["located_by"]["unsolved"]


def test_drawn_grids_are_added_to_their_page_and_named(tmp_path):
    from blitz.harvest import drawn as D
    (tmp_path / "rules").mkdir()
    (tmp_path / "rules" / "grids.tsv").write_text(
        "issue\tscan\tleaf\tcorners\trows\tcols\tby\tat\tnote\n"
        "1925-01-10\tafro-american-1925-01-10\t0\t[[0,0],[70,0],[70,70],[0,70]]\t7\t7\tClaude for the owner\t2026-12-13\thand-ruled\n", encoding="utf-8")
    rows = D.rows_of(tmp_path)
    assert rows[0]["corners"] == [[0, 0], [70, 0], [70, 70], [0, 70]] and rows[0]["rows"] == 7
    made = {D.key(rows[0]): {"rows": 7, "cols": 7, "quad": [], "box": [0, 0, 70, 70], "cells": ["." * 7] * 7,
                             "filled": False, "pitch": 10.0}}
    got = D.for_page(rows, made, "afro-american-1925-01-10", 0)
    # who drew it is named as the row says (here an agent), never "a person" by default, with when
    assert len(got) == 1 and got[0]["from"] == "drawn by Claude for the owner (rules/grids.tsv, 2026-12-13: hand-ruled)"
    assert D.for_page(rows, made, "afro-american-1925-01-10", 1) == []
    # a file from before the `at` column still reads
    (tmp_path / "rules" / "grids.tsv").write_text(
        "issue\tscan\tleaf\tcorners\trows\tcols\tby\tnote\n"
        "1925-01-10\tafro-american-1925-01-10\t0\t[[0,0],[70,0],[70,70],[0,70]]\t7\t7\towner\thand-ruled\n", encoding="utf-8")
    old = D.rows_of(tmp_path)
    assert D.for_page(old, made, "afro-american-1925-01-10", 0)[0]["from"] == "drawn by owner (rules/grids.tsv: hand-ruled)"


def test_drawn_grids_are_read_again_by_a_new_xword_ocr(tmp_path, monkeypatch):
    from blitz.harvest import drawn as D
    (tmp_path / "rules").mkdir()
    (tmp_path / "rules" / "grids.tsv").write_text(
        "issue\tscan\tleaf\tcorners\trows\tcols\tby\tat\tnote\n"
        "1925-01-10\tafro-american-1925-01-10\t0\t[[0,0],[70,0],[70,70],[0,70]]\t7\t7\towner\t2026-12-13\thand-ruled\n",
        encoding="utf-8")
    folder = tmp_path / "scans"
    folder.mkdir()
    (folder / "pages.tsv").write_text("file\tissue\np.jpg\tafro-american-1925-01-10\n", encoding="utf-8")
    (folder / "p.jpg").write_bytes(b"page")
    runs = []

    def fake_run(cmd, check, env):   # the pinned xword-ocr's grid_from_corners, as a stand-in
        runs.append(cmd)
        jobs = json.loads(open(cmd[-2], encoding="utf-8").read())
        out = {j["key"]: {"rows": 7, "cols": 7, "quad": [], "box": [0, 0, 70, 70], "cells": ["#" * 7] * 7,
                          "filled": False, "pitch": 10.0} for j in jobs}
        open(cmd[-1], "w", encoding="utf-8").write(json.dumps(out))
    monkeypatch.setattr(D.subprocess, "run", fake_run)
    run = tmp_path / "run"
    got = D.cells(tmp_path, run, folder, tmp_path, code="xword-ocr==1.0.1")
    assert len(runs) == 1 and list(got.values())[0]["code"] == "xword-ocr==1.0.1"
    D.cells(tmp_path, run, folder, tmp_path, code="xword-ocr==1.0.1")
    assert len(runs) == 1   # same row, same image, same code: kept
    got = D.cells(tmp_path, run, folder, tmp_path, code="xword-ocr==1.1.0")
    assert len(runs) == 2 and list(got.values())[0]["code"] == "xword-ocr==1.1.0"   # a new release reads it again
    store = json.loads((run / "pages" / "drawn.json").read_text(encoding="utf-8"))
    assert [v["code"] for v in store.values()] == ["xword-ocr==1.1.0"]
    # the publication's grid settings: a changed one reads the squares again, with it set, and is recorded
    (tmp_path / "rules" / "harvest.json").write_text('{"grid": {"shaded_blocks": true}}', encoding="utf-8")
    envs = []
    monkeypatch.setattr(D.subprocess, "run", lambda cmd, check, env: (envs.append(env), fake_run(cmd, check, env)))
    got = D.cells(tmp_path, run, folder, tmp_path, code="xword-ocr==1.1.0")
    assert len(runs) == 3 and envs[-1].get("XWORD_SHADED_BLOCKS") == "1"
    assert list(got.values())[0]["settings"] == {"shaded_blocks": True}
    D.cells(tmp_path, run, folder, tmp_path, code="xword-ocr==1.1.0")
    assert len(runs) == 3   # same settings: kept


def test_a_confirmed_link_is_recorded_and_reversible(tmp_path):
    from blitz.harvest import views as V
    idir = tmp_path / "issues" / "1925-01-10"
    idir.mkdir(parents=True)
    (idir / "count.json").write_text(json.dumps({"puzzles": [{"grid": "s0-L000-g1", "pid": "afro1925-01-10"}]}), encoding="utf-8")
    with pytest.raises(ValueError):
        V.confirm_link(tmp_path, {"issue": "1925-01-10", "grid": "s0-L000-g1", "by": ""})
    with pytest.raises(ValueError):
        V.confirm_link(tmp_path, {"issue": "1925-01-10", "grid": "s0-L000-g9", "by": "owner"})
    V.confirm_link(tmp_path, {"issue": "1925-01-10", "grid": "s0-L000-g1", "by": "owner", "note": "home-made numbering"})
    d = V.confirmed_links(tmp_path, "1925-01-10")["s0-L000-g1"]
    assert d["agree"] and d["pid"] == "afro1925-01-10" and d["by"] == "owner"
    V.confirm_link(tmp_path, {"issue": "1925-01-10", "grid": "s0-L000-g1", "by": "owner", "agree": False})
    assert V.confirmed_links(tmp_path, "1925-01-10")["s0-L000-g1"]["agree"] is False


def test_pairing_lifts_only_its_own_hold(tmp_path):
    d = tmp_path / "puzzles" / "afro1925-02-21"
    d.mkdir(parents=True)
    p = {"state": "held", "pages": [{"scan": "a", "leaf": 0, "role": "grid", "area": [0, 0, 1, 1]}],
         "located_by": {}, "decision": {"decision": "hold", "held": ["shape: nonstandard numbering"]}, "log": []}
    (d / "puzzle.json").write_text(json.dumps(p), encoding="utf-8")
    PR.apply(tmp_path, {"issue": "1925-02-21", "puzzles": [
        {"pid": "afro1925-02-21", "decision": "unsolved", "pinned_unsolved": "a person said to read it unsolved (owner)"}]})
    assert json.loads((d / "puzzle.json").read_text(encoding="utf-8"))["state"] == "held"


def test_word_list_key_issue_is_counted_by_date_across_a_gap():
    order = ["1924-12-13", "1924-12-20", "1925-01-03", "1925-01-10"]   # 1924-12-27 missing from the list
    page = {"id": "s0-L000", "s": 0, "scan": "x", "leaf": 0, "pointers": []}
    pagess = {i: {"scans": [{"n": 0, "source": "folder"}], "pages": [dict(page, scan=f"afro-american-{i}")]} for i in order}
    rule = {"where": ["later issue"], "window": 2, "form": "word list", "at": 2}
    assert PR.word_list(rule, "1924-12-20", order, pagess)["issue"] == "1925-01-03"   # 14 days on, not 2 places on
    assert PR.word_list(rule, "1924-12-13", order, pagess) is None                  # its key issue (12-27) is missing


def test_pages_stand_only_while_dash_and_drawn_are_the_same():
    from blitz.harvest import cli as HC
    rec = {"scans": [{"page_scan": "sha256:a"}], "version": "issue-pages/5"}
    assert HC.pages_stand(dict(rec), dict(rec))
    assert not HC.pages_stand(dict(rec), {**rec, "clue_number_dash": True})
    assert not HC.pages_stand(dict(rec), {**rec, "drawn": ["afro/0/[[0,0]]/7x7"]})
    assert not HC.pages_stand(dict(rec), {**rec, "clue_number_column": True})
    assert not HC.pages_stand(dict(rec), {**rec, "clue_headings": ["ACROSS"]})
    pg = {**rec, "pages": [{"id": "s0-L000"}]}
    assert not HC.pages_stand(pg, {**rec, "pages": [{"id": "s0-L000", "covered_by_drawn": ["g1"]}]})
    # a drawn grid read again by a new xword-ocr: same row, same from, other squares
    drawn = {"from": "drawn by owner (rules/grids.tsv: hand-ruled)", "cells": [".#", "#."], "filled": False}
    pg = {**rec, "pages": [{"id": "s0-L000", "grids": [drawn]}]}
    assert HC.pages_stand(pg, {**rec, "pages": [{"id": "s0-L000", "grids": [dict(drawn)]}]})
    assert not HC.pages_stand(pg, {**rec, "pages": [{"id": "s0-L000", "grids": [{**drawn, "cells": ["##", "##"]}]}]})
    assert not HC.pages_stand(None, rec)


def test_a_scan_is_done_again_when_the_tiles_change(tmp_path):
    from blitz.harvest import cli as HC
    (tmp_path / "a.json").write_text("{}", encoding="utf-8")
    assert HC.scans_to_do(["a", "b"], tmp_path, 1) == ["b"]
    assert HC.scans_to_do(["a"], tmp_path, 2) == ["a"]        # scanned before the note: taken as 1
    HC.note_tiles(["a"], tmp_path, 2)
    assert HC.scans_to_do(["a"], tmp_path, 2) == [] and HC.scans_to_do(["a"], tmp_path, 1) == ["a"]


def test_a_blank_pattern_pairs_only_with_an_answer_grid_of_its_own_size():
    blank4 = [[False] * 4 for _ in range(4)]
    key4 = [[False] * 4 for _ in range(4)]
    key8 = [[c == 0 for c in range(8)] for _ in range(8)]
    assert PR.answer_fit(blank4, key4) == (0, 0, 0)
    assert PR.answer_fit(blank4, key8) is None             # it would fit at 0 off inside the 8x8
    some = [[r == c for c in range(4)] for r in range(4)]
    assert PR.answer_fit(some, key8) is not None           # a pattern with black squares still fits a window


def test_a_blank_pattern_fits_only_named_pages_and_only_one():
    # GAMES 1980-01-01 Picturegram (12x12, no black square): its pointer names s0-L062, where the key finder's fit
    # pairs it; with a pointer, no other page is fitted. Without one, pages headed as answers, and a single fit only.
    pagess = {"1980-01-01": {"pages": [{"id": "s0-L062", "s": 0, "pointers": []},
                                       {"id": "s0-L070", "s": 0, "pointers": []},
                                       {"id": "s0-L071", "s": 0, "pointers": [{"kind": "answer-heading"}]}]}}
    assert PR.blank_pages({("1980-01-01", "s0-L062")}, ["1980-01-01"], pagess) == {("1980-01-01", "s0-L062")}
    assert PR.blank_pages(set(), ["1980-01-01"], pagess) == {("1980-01-01", "s0-L071")}
    one, two = [("j1", "1980-01-01", {})], [("j1", "1980-01-01", {}), ("j2", "1980-01-01", {})]
    assert PR.blank_fits(one, True) == one and PR.blank_fits(two, True) == []
    assert PR.blank_fits(two, False) == two


def test_a_named_page_wins_over_lettered_answer_pages_in_a_later_issue():
    # GAMES 1986-12-01 Four-Mid-Able (16x19, no black square, shipped): its pointer names s0-L067 of its own issue;
    # 1987-01-01's answer pages hold lettered keys a blank pattern also fits. Only the named page is fitted.
    pagess = {"1986-12-01": {"pages": [{"id": "s0-L067", "s": 0, "pointers": []}]},
              "1987-01-01": {"pages": [{"id": f"s0-L06{k}", "s": 0, "pointers": [{"kind": "answer-heading"}]} for k in range(4)]}}
    pages = PR.blank_pages({("1986-12-01", "s0-L067")}, ["1986-12-01", "1987-01-01"], pagess)
    assert pages == {("1986-12-01", "s0-L067")}
    assert PR.blank_fits([("j", "1986-12-01", {})], True) == [("j", "1986-12-01", {})]


def test_a_drawn_grid_replaces_the_finder_grids_it_covers():
    # the Richmond Planet, 1924-11-29: the finder found the puzzle a row short (11x13); the drawn grid is 12x13.
    # The key beside it, which no drawn grid covers, stays.
    from blitz.harvest import pages as P
    short = {"k": 0, "box": [1575, 3545, 2352, 4095], "rows": 11, "cols": 13, "from": "answer-layout"}
    key = {"k": 1, "box": [400, 3500, 1200, 4100], "rows": 12, "cols": 13, "from": "answer-layout"}
    drawn = [{"box": [1575, 3500, 2352, 4095], "rows": 12, "cols": 13, "from": "drawn by a person"}]
    kept, covered = P.covered_by_drawn([short, key], drawn)
    assert kept == [key]
    assert covered == [{"k": 0, "box": short["box"], "rows": 11, "cols": 13, "from": "answer-layout", "drawn": 0, "share": 1.0}]
    # a finder grid only touching a drawn one stays
    edge = {"k": 2, "box": [2300, 3500, 2700, 4095], "rows": 5, "cols": 5, "from": "answer-layout"}
    assert P.covered_by_drawn([edge], drawn) == ([edge], [])
    # the finder's size and pitch are its misreading of the same lattice, not compared: the Planet's 1925-02-28
    # figure, drawn 13x13, was found 14x20 (99% inside); it is a duplicate all the same
    misread = {**short, "k": 3, "rows": 14, "cols": 20, "pitch": 30.0}
    assert P.covered_by_drawn([misread], [{**drawn[0], "pitch": 60.0}])[1][0]["k"] == 3
    # under the share (0.8): 70% inside stays
    part = {"k": 6, "box": [1575, 3500, 2352, 3500 + 595 * 10 // 7], "rows": 5, "cols": 13, "from": "answer-layout"}
    assert P.covered_by_drawn([part], drawn)[0] == [part]


def test_clue_number_column_is_a_rule():
    # the Richmond Planet, 1924-11-22: numbers set in a column apart, read by the OCR as lines of their own
    lines = [["HORIZONTAL", 2024, 4336, 2201, 4370, 0.9],
             ["A degree (abbre)", 1956, 4383, 2173, 4422, 0.9],
             ["Southern State (abbre)", 1950, 4412, 2233, 4447, 0.9], ["2", 1919, 4420, 1935, 4442, 0.9],
             ["Insect", 1955, 4442, 2031, 4470, 0.9], ["6", 1916, 4443, 1938, 4468, 0.9],
             ["Not make-believe", 1948, 4460, 2153, 4494, 0.9], ["9", 1915, 4467, 1937, 4492, 0.9],
             ["Endeavors", 1948, 4488, 2076, 4518, 0.9], ["11", 1898, 4490, 1935, 4517, 0.9],
             ["Exclamation of pain", 1947, 4508, 2192, 4542, 0.9], ["14", 1897, 4514, 1937, 4543, 0.9],
             ["Famous criminal", 1951, 4532, 2160, 4565, 0.9], ["16", 1895, 4536, 1935, 4563, 0.9],
             ["174", 600, 4536, 640, 4563, 0.9]]
    plain = P.blocks(lines)
    assert sum(b["clue_lines"] for b in plain) == 0 and not any(b["heading"] for b in plain)   # unchanged without the rules
    j = P.join_number_column(lines)
    assert len(j) == len(lines) - 6
    assert ["2 Southern State (abbre)", 1919, 4412, 2233, 4447, 0.9] in j
    assert any(l[0] == "174" for l in j)                         # a number with no text beside it stays
    bl = P.blocks(j, headings=["horizontal", "vertical"])
    assert sum(b["clue_lines"] for b in bl) == 6 and any(b["heading"] == "HORIZ" for b in bl)
    assert sorted(n for b in bl for n in b["numbers"]) == [2, 6, 9, 11, 14, 16]


def test_a_from_only_change_to_pages_json_leaves_maps_fresh(tmp_path):
    # blitz #181: "drawn by a person" became "drawn by <by>"; the views must say so without re-mapping anything
    import json as J
    from blitz.harvest import pages as P
    from blitz.run import folder as F
    rec = {"version": "pages/9", "made": "2026-12-13T00:00:00Z", "tool": "blitz 0.1.0",
           "pages": [{"id": "p0", "grids": [{"id": "g1", "box": [0, 0, 10, 10], "from": "drawn by a person (rules/grids.tsv, x: n)"}]}]}
    f = tmp_path / "pages.json"
    f.write_text(J.dumps(rec), encoding="utf-8")
    legacy, content = F.text_sha(f), P.pages_sha(f)   # a map task from before content hashes stored the text's
    reworded = J.loads(J.dumps(rec))
    reworded["pages"][0]["grids"][0]["from"] = "drawn by Claude for the owner (rules/grids.tsv, 2026-12-13: n)"
    reworded["made"] = "2026-12-14T00:00:00Z"
    assert P.content_sha(reworded) == P.content_sha(rec)
    # the pages step marks the old text as stood for when only provenance changed
    reworded["provenance_only_since"] = [legacy]
    f.write_text(J.dumps(reworded), encoding="utf-8")
    assert P.pages_fresh(content, f) and P.pages_fresh(legacy, f)
    # a change of content (a grid's box) is stale under either hash
    moved = J.loads(J.dumps(rec))
    moved["pages"][0]["grids"][0]["box"] = [0, 0, 12, 10]
    f.write_text(J.dumps(moved), encoding="utf-8")
    assert not P.pages_fresh(content, f) and not P.pages_fresh(legacy, f)


def test_a_pins_reason_names_who_said_it():
    # rules/pins.tsv rows by an agent must not read as a person's (the Afro-American's 03-07, 03-21, 03-28)
    from blitz.harvest import pair as PR
    pin = {"by": "Claude for the owner", "note": "2026-12-13: read it unsolved; its key is added when found"}
    assert PR.pin_said("to read it unsolved", pin) == \
        "said to read it unsolved by Claude for the owner: 2026-12-13: read it unsolved; its key is added when found"
    assert PR.pin_said("that no key was printed", {"by": "owner", "note": ""}) == "said that no key was printed by owner"
    assert "person" not in PR.pin_said("to read it unsolved", {"by": "", "note": ""})


def test_a_puzzle_held_for_no_key_keeps_its_reason_when_pairing_runs_again(tmp_path):
    # the Journal and Guide, 1925-01-31: held by the first pair, then paired again: held with no reason left
    d = tmp_path / "puzzles" / "jguide1925-01-31"
    d.mkdir(parents=True)
    p = {"state": "located", "pages": [{"scan": "a", "leaf": 0, "role": "grid", "area": [0, 0, 1, 1]}], "located_by": {}, "log": []}
    (d / "puzzle.json").write_text(json.dumps(p), encoding="utf-8")
    none = {"issue": "1925-01-31", "puzzles": [{"pid": "jguide1925-01-31", "decision": "none"}]}
    for _ in range(2):
        PR.apply(tmp_path, none)
        got = json.loads((d / "puzzle.json").read_text(encoding="utf-8"))
        assert got["state"] == "held" and got["located_by"]["held"] == [
            "pages (solution): no printed key in the window fits the puzzle's black squares"]


def test_a_held_puzzle_says_where_the_nearest_key_was():
    from blitz.harvest import pair as PR
    m = {"issue": "1925-02-07", "scan": "journal-and-guide-1925-02-07", "leaf": 0, "box": [1984, 1755, 2328, 2103],
         "mismatches": 31, "limit": 6, "from": "drawn by Claude for the owner (rules/grids.tsv, 2026-12-13: mottled blacks)"}
    says = PR.nearest_says(m)
    assert "1925-02-07" in says and "drawn by Claude for the owner" in says and "31 squares disagree, at most 6" in says
    assert PR.nearest_says(None) == ""


def test_a_share_just_under_its_bar_does_not_print_as_the_bar():
    from blitz.harvest import map as M
    assert M.pct(43 / 48, 0.9) == "89.6%" and M.pct(0.95, 0.9) == "95%" and M.pct(0.9, 0.9) == "90.0%"


def test_a_pairing_with_a_drawn_key_that_disagrees_is_held_for_a_person(tmp_path):
    # the Courier, 1925-04-04: its key on 04-11 was drawn, only 3 blacks read from the pixels; 9 squares off
    d = tmp_path / "puzzles" / "courier1925-04-04"
    d.mkdir(parents=True)
    p = {"state": "located", "pages": [{"scan": "a", "leaf": 0, "role": "grid", "area": [0, 0, 1, 1]}], "located_by": {}, "log": []}
    (d / "puzzle.json").write_text(json.dumps(p), encoding="utf-8")
    paired = {"issue": "1925-04-11", "source": "scan", "scan": "k", "leaf": 0, "page": "s0-L000", "box": [1, 2, 3, 4],
              "by": "drawn grid", "drawn": "drawn by Claude for the owner (rules/grids.tsv, 2026-12-13: x)", "key": "s0-L000-g2",
              "mismatches": 9, "relation": "next issue", "pointer": False, "title_match": True}
    PR.apply(tmp_path, {"issue": "1925-04-04", "puzzles": [{"pid": "courier1925-04-04", "decision": "paired", "paired": paired}]})
    got = json.loads((d / "puzzle.json").read_text(encoding="utf-8"))
    assert got["state"] == "held" and "drawn by Claude for the owner" in got["located_by"]["held"][0]
    assert "the drawn grid (s0-L000-g2)" in [pg for pg in got["pages"] if pg["role"] == "solution"][0]["area_from"]
    # exact: no hold
    PR.apply(tmp_path, {"issue": "1925-04-04", "puzzles": [{"pid": "courier1925-04-04", "decision": "paired", "paired": {**paired, "mismatches": 0}}]})
    assert json.loads((d / "puzzle.json").read_text(encoding="utf-8"))["state"] == "located"


def test_a_key_window_names_the_issues_not_saved():
    from blitz.harvest import pair as PR
    order = ["1924-10-18", "1924-10-25", "1924-11-01", "1924-11-15", "1924-11-22"]
    rules = {"keys": [{"from": "1924-10-18", "where": ["next issue"], "window": 1}]}
    assert PR.not_saved(rules, "1924-11-01", order) == ["1924-11-08"]
    assert PR.not_saved(rules, "1924-10-18", order) == []
    assert PR.not_saved(rules, "x", ["x", "y"]) == []


def test_a_from_only_change_keeps_a_shipped_puzzles_pairing(tmp_path: Path, monkeypatch):
    """Afro-American 1925-01-24 (shipped) and 02-07 (waiting): pages.json changed only in a drawn grid's `from`
    (blitz #181's wording), count re-marked the worked-on folders and pair wrote their pairing.json empty. Now
    count's inputs hash pages.json without provenance (nothing to rewrite), and a re-count that does happen leaves
    the shipped puzzle's standing pairing in pairing.json, carried forward."""
    from blitz.harvest import count as C
    (tmp_path / "rules").mkdir()
    (tmp_path / "rules" / "issues.tsv").write_text("date\n1980-03-01\n", encoding="utf-8")
    rules = dict(RULES, _repo=str(tmp_path), issue_list="rules/issues.tsv")
    (tmp_path / "rules" / "harvest.json").write_text(json.dumps(rules), encoding="utf-8")
    idir = tmp_path / "issues" / "1980-03-01"
    idir.mkdir(parents=True)
    cells = ["..#..", ".....", "#...#", ".....", "..#.."]

    def write_pages(frm):
        pages = [{"id": "s0-L010", "s": 0, "scan": "x", "leaf": 10, "folio": 10, "records": {}, "blocks": [], "pointers": [],
                  "grids": [{"id": "s0-L010-g1", "box": [0, 0, 50, 50], "rows": 5, "cols": 5, "cells": cells,
                             "filled": False, "from": frm}]}]
        (idir / "pages.json").write_text(json.dumps({"version": "pages/1", "made": frm, "scans": [{"n": 0, "scan": "x"}],
                                                     "pages": pages}), encoding="utf-8")
    write_pages("drawn by a person (rules/grids.tsv, Claude for the owner: x)")
    (idir / "map.json").write_text(json.dumps({"grids": [{"grid": "s0-L010-g1", "page": "s0-L010", "kind": "crossword",
                                                          "checks": []}], "doubts": []}), encoding="utf-8")
    monkeypatch.setattr(PR, "run_fits", lambda jobs, *a: {})
    C.write(rules, "1980-03-01", tmp_path)
    PR.pair(rules, tmp_path, ["1980-03-01"], Path("."), Path("."))
    pid = "games1980-03-01-L010"
    before = json.loads((idir / "pairing.json").read_text(encoding="utf-8"))
    assert [r["pid"] for r in before["puzzles"]] == [pid]
    pf = tmp_path / "puzzles" / pid / "puzzle.json"
    p = json.loads(pf.read_text(encoding="utf-8"))
    pf.write_text(json.dumps({**p, "state": "shipped"}), encoding="utf-8")
    # a: a from-only change: count.json is not written again, so pairing stands as it was
    write_pages("drawn by Claude for the owner (rules/grids.tsv, 2026-12-13: x)")
    count_text = (idir / "count.json").read_text(encoding="utf-8")
    assert C.write(rules, "1980-03-01", tmp_path).get("unchanged")
    assert (idir / "count.json").read_text(encoding="utf-8") == count_text
    PR.pair(rules, tmp_path, ["1980-03-01"], Path("."), Path("."))
    assert json.loads((idir / "pairing.json").read_text(encoding="utf-8")) == before
    # b: a re-count that is written (here: count.json made afresh) marks the folder kept; pair carries its record
    (idir / "count.json").unlink()
    ct = C.write(rules, "1980-03-01", tmp_path)
    assert ct["puzzles"][0]["kept"].startswith("a folder already worked on")
    PR.pair(rules, tmp_path, ["1980-03-01"], Path("."), Path("."))
    after = json.loads((idir / "pairing.json").read_text(encoding="utf-8"))
    assert [r["pid"] for r in after["puzzles"]] == [pid] and "carried" in after["puzzles"][0]
    assert {k: v for k, v in after["puzzles"][0].items() if k != "carried"} == before["puzzles"][0]
    assert after["counts"] == before["counts"]


def test_apply_leaves_a_carried_record_alone(tmp_path: Path):
    """A carried record (a folder already worked on) is not applied again: a held, read puzzle keeps its pages, its
    holds and its state, even when the old record would lift a pairing hold."""
    d = tmp_path / "puzzles" / "p1"
    d.mkdir(parents=True)
    p = {"state": "held", "pages": [{"role": "puzzle", "scan": "x", "leaf": 1}],
         "located_by": {"held": ["pages (solution): none found"]}, "log": []}
    (d / "puzzle.json").write_text(json.dumps(p), encoding="utf-8")
    rec = {"pid": "p1", "decision": "paired", "candidates": [],
           "paired": {"scan": "x", "leaf": 2, "box": None, "by": "key finder", "key": "k", "mismatches": 0,
                      "relation": "same issue", "pointer": False, "title_match": False}}
    PR.apply(tmp_path, {"issue": "1980-03-01", "puzzles": [{**rec, "carried": "a folder already worked on"}]})
    assert json.loads((d / "puzzle.json").read_text(encoding="utf-8")) == p
    PR.apply(tmp_path, {"issue": "1980-03-01", "puzzles": [rec]})   # the same record, not carried: applied
    q = json.loads((d / "puzzle.json").read_text(encoding="utf-8"))
    assert q["state"] == "located" and any(g["role"] == "solution" for g in q["pages"])


def test_an_old_scan_takes_its_tiles_from_its_ocr_records(tmp_path):
    from blitz.harvest import cli as HC
    pages, recs = tmp_path / "pages", tmp_path / "pipeline" / "scan"
    pages.mkdir(); recs.mkdir(parents=True)
    for s in ("a", "b", "c"):
        (pages / f"{s}.json").write_text("{}", encoding="utf-8")
    ocr = lambda t: {"ocr": {"settings": {"engine": "rapidocr", **({"tiles": t} if t > 1 else {})}}}
    (recs / "a.json").write_text(json.dumps({"scan:a/0000": ocr(2), "scan:a/0001": ocr(2),
                                             "scan:a/0000#fit-1": {"keyfit": {"settings": {}}}}), encoding="utf-8")
    (recs / "b.json").write_text(json.dumps({"scan:b/0000": ocr(1)}), encoding="utf-8")
    # a: read with 2, as the rules say: not read again; b: read whole; c: no record, taken as 1
    assert HC.scans_to_do(["a", "b", "c"], pages, 2, records=recs) == ["b", "c"]
    assert HC.scans_to_do(["a", "b", "c"], pages, 1, records=recs) == ["a"]
    # pages read with different tiles: no answer from the records, so taken as 1
    (recs / "a.json").write_text(json.dumps({"scan:a/0000": ocr(2), "scan:a/0001": ocr(1)}), encoding="utf-8")
    assert HC.recorded_tiles(recs, "a") is None and HC.scans_to_do(["a"], pages, 2, records=recs) == ["a"]
    # the note, once written, wins
    HC.note_tiles(["a"], pages, 2)
    assert HC.scans_to_do(["a"], pages, 2, records=recs) == []


def test_a_puzzle_printed_again_in_a_later_issue_is_a_confirmed_reprint(tmp_path: Path):
    """The Richmond Planet's 1924-10-25 printed 10-18's puzzle again under its answer: count counted it as a puzzle of
    its own (and pairing held it, no key fitting). A person's `repeat confirmed` with same_as <issue>/<grid> records the
    black-square check with the decision and sends the folder out; another size is refused; an undo brings it back."""
    from blitz.harvest import count as C
    (tmp_path / "rules").mkdir()
    (tmp_path / "rules" / "harvest.json").write_text(json.dumps(RULES), encoding="utf-8")
    cells = ["..#..", ".....", "#...#", ".....", "..#.."]
    for issue in ("1980-03-01", "1980-03-08"):
        idir = tmp_path / "issues" / issue
        idir.mkdir(parents=True)
        pages = [{"id": "s0-L010", "s": 0, "scan": "x" + issue, "leaf": 10, "folio": 10, "records": {}, "blocks": [],
                  "grids": [{"id": "s0-L010-g1", "box": [0, 0, 50, 50], "rows": 5, "cols": 5, "cells": cells,
                             "filled": False, "from": "layout"}]}]
        (idir / "pages.json").write_text(json.dumps({"version": "pages/1", "scans": [{"n": 0, "scan": "x"}], "pages": pages}),
                                         encoding="utf-8")
        (idir / "map.json").write_text(json.dumps({"grids": [{"grid": "s0-L010-g1", "page": "s0-L010", "kind": "crossword",
                                                              "checks": []}], "doubts": []}), encoding="utf-8")
        C.write(RULES, issue, tmp_path)
    pid = "games1980-03-08-L010"
    p = json.loads((tmp_path / "puzzles" / pid / "puzzle.json").read_text(encoding="utf-8"))
    p["state"] = "held"   # pair held it: no key in its window fits
    (tmp_path / "puzzles" / pid / "puzzle.json").write_text(json.dumps(p), encoding="utf-8")
    row = {"issue": "1980-03-08", "grid": "s0-L010-g1", "by": "a", "source": "t"}
    with pytest.raises(ValueError):   # a later issue is no source for a reprint
        V.confirm_repeat(tmp_path, {**row, "issue": "1980-03-01", "same_as": "1980-03-08/s0-L010-g1"})
    with pytest.raises(ValueError):   # a grid that is not a counted puzzle there
        V.confirm_repeat(tmp_path, {**row, "same_as": "1980-03-01/s0-L099-g1"})
    V.confirm_repeat(tmp_path, {**row, "same_as": "1980-03-01/s0-L010-g1"})
    d = [d for d in V.decisions(tmp_path, "1980-03-08") if d["what"] == "repeat confirmed"][-1]
    assert d["reprint"]["squares_differ"] == 0 and d["reprint"]["same_pid"] == "games1980-03-01-L010" and d["source"] == "t"
    assert d["reprint"]["ok"] is True and "the same pattern" in d["reprint"]["says"]
    ct = C.write(RULES, "1980-03-08", tmp_path)
    assert ct["puzzles"] == [] and ct["repeats_out"] == [pid]
    p = json.loads((tmp_path / "puzzles" / pid / "puzzle.json").read_text(encoding="utf-8"))
    assert p["state"] == "out" and p["out"].startswith("a reprint of 1980-03-01/s0-L010-g1: the same puzzle printed again")
    assert p["out_from"]["was"] == "held"   # the state it was sent out from
    V.confirm_repeat(tmp_path, {**row, "same_as": "1980-03-01/s0-L010-g1", "agree": False})
    assert [z["pid"] for z in C.write(RULES, "1980-03-08", tmp_path)["puzzles"]] == [pid]


def test_a_reprint_whose_check_failed_needs_a_note(tmp_path: Path):
    """A reprint whose squares differ by more than a repeat may (reprint_check's ok false) stands only on other
    evidence, so a decision over it is refused without a note saying what (#191's review). With a note it is recorded,
    the failed check beside it; an undo needs no note."""
    from blitz.harvest import count as C
    (tmp_path / "rules").mkdir()
    (tmp_path / "rules" / "harvest.json").write_text(json.dumps(RULES), encoding="utf-8")
    for issue, cells in (("1980-03-01", ["..#..", ".....", "#...#", ".....", "..#.."]),
                         ("1980-03-08", ["#####", ".....", ".....", ".....", "#####"])):
        idir = tmp_path / "issues" / issue
        idir.mkdir(parents=True)
        pages = [{"id": "s0-L010", "s": 0, "scan": "x" + issue, "leaf": 10, "folio": 10, "records": {}, "blocks": [],
                  "grids": [{"id": "s0-L010-g1", "box": [0, 0, 50, 50], "rows": 5, "cols": 5, "cells": cells,
                             "filled": False, "from": "layout"}]}]
        (idir / "pages.json").write_text(json.dumps({"version": "pages/1", "scans": [{"n": 0, "scan": "x"}], "pages": pages}),
                                         encoding="utf-8")
        (idir / "map.json").write_text(json.dumps({"grids": [{"grid": "s0-L010-g1", "page": "s0-L010", "kind": "crossword",
                                                              "checks": []}], "doubts": []}), encoding="utf-8")
        C.write(RULES, issue, tmp_path)
    row = {"issue": "1980-03-08", "grid": "s0-L010-g1", "same_as": "1980-03-01/s0-L010-g1", "by": "a", "source": "t"}
    for note in (None, "  "):
        with pytest.raises(ValueError, match="needs a note"):
            V.confirm_repeat(tmp_path, {**row, **({"note": note} if note is not None else {})})
    assert not [d for d in V.decisions(tmp_path, "1980-03-08") if d["what"] == "repeat confirmed"]
    V.confirm_repeat(tmp_path, {**row, "note": "the same title and clues, reprinted with a new border"})
    d = [d for d in V.decisions(tmp_path, "1980-03-08") if d["what"] == "repeat confirmed"][-1]
    assert d["reprint"]["ok"] is False and d["reprint"]["squares_differ"] == 10 and d["note"].startswith("the same title")
    C.write(RULES, "1980-03-08", tmp_path)
    # decided again on the grid now out: the failed check is carried (#205), and still needs a note
    with pytest.raises(ValueError, match="needs a note"):
        V.confirm_repeat(tmp_path, {**row, "by": "b"})
    V.confirm_repeat(tmp_path, {**row, "by": "b", "note": "seen again: the same clues"})
    d2 = [d for d in V.decisions(tmp_path, "1980-03-08") if d["what"] == "repeat confirmed"][-1]
    assert d2["reprint"]["ok"] is False and d2["reprint"]["carried_from"] == d["at"] and d2["note"] == "seen again: the same clues"
    V.confirm_repeat(tmp_path, {**row, "agree": False})   # an undo needs no note
    assert [d for d in V.decisions(tmp_path, "1980-03-08") if d["what"] == "repeat confirmed"][-1]["agree"] is False

def test_an_issue_counted_under_the_old_text_hash_is_not_counted_or_paired_again(tmp_path: Path, monkeypatch):
    """count and pair stored pages.json's text hash before #183, its content hash since. The first run under #183
    neither writes count.json again nor pairs again only because the hash's format changed (GAMES: every issue)."""
    from blitz.harvest import count as C
    from blitz.harvest import pages as P
    from blitz.run import folder as F
    (tmp_path / "rules").mkdir()
    (tmp_path / "rules" / "issues.tsv").write_text("date\n1980-03-01\n", encoding="utf-8")
    rules = dict(RULES, _repo=str(tmp_path), issue_list="rules/issues.tsv")
    (tmp_path / "rules" / "harvest.json").write_text(json.dumps(rules), encoding="utf-8")
    idir = tmp_path / "issues" / "1980-03-01"
    idir.mkdir(parents=True)
    cells = ["..#..", ".....", "#...#", ".....", "..#.."]
    pages = [{"id": "s0-L010", "s": 0, "scan": "x", "leaf": 10, "folio": 10, "records": {}, "blocks": [], "pointers": [],
              "grids": [{"id": "s0-L010-g1", "box": [0, 0, 50, 50], "rows": 5, "cols": 5, "cells": cells, "filled": False,
                         "from": "layout"}]}]
    (idir / "pages.json").write_text(json.dumps({"version": "pages/1", "scans": [{"n": 0, "scan": "x"}], "pages": pages}),
                                     encoding="utf-8")
    (idir / "map.json").write_text(json.dumps({"grids": [{"grid": "s0-L010-g1", "page": "s0-L010", "kind": "crossword",
                                                          "checks": []}], "doubts": []}), encoding="utf-8")
    monkeypatch.setattr(PR, "run_fits", lambda jobs, *a: {})
    C.write(rules, "1980-03-01", tmp_path)
    PR.pair(rules, tmp_path, ["1980-03-01"], Path("."), Path("."))
    # as the files were before #183: both store pages.json's text hash
    text = F.text_sha(idir / "pages.json")
    assert text != P.pages_sha(idir / "pages.json")
    ct = json.loads((idir / "count.json").read_text(encoding="utf-8"))
    ct["inputs"]["pages.json"] = text
    (idir / "count.json").write_text(json.dumps(ct, indent=1), encoding="utf-8")
    pr = json.loads((idir / "pairing.json").read_text(encoding="utf-8"))
    pr["inputs"]["1980-03-01/pages.json"] = text
    pr["inputs"]["1980-03-01/count.json"] = F.text_sha(idir / "count.json")
    (idir / "pairing.json").write_text(json.dumps(pr, indent=1), encoding="utf-8")
    count_text, pairing_text = (idir / "count.json").read_text(encoding="utf-8"), (idir / "pairing.json").read_text(encoding="utf-8")

    def no_fits(jobs, *a):
        raise AssertionError("paired again")
    monkeypatch.setattr(PR, "run_fits", no_fits)
    assert C.write(rules, "1980-03-01", tmp_path).get("unchanged")
    out = PR.pair(rules, tmp_path, ["1980-03-01"], Path("."), Path("."))
    assert out["1980-03-01"]["kept"].startswith("made before from the same inputs")
    assert (idir / "count.json").read_text(encoding="utf-8") == count_text
    assert (idir / "pairing.json").read_text(encoding="utf-8") == pairing_text


def _relabel_repo(tmp_path: Path) -> dict:
    (tmp_path / "rules").mkdir()
    (tmp_path / "rules" / "pins.tsv").write_text(
        "issue\tleaf\tkey_issue\tkey_scan\tkey_leaf\tkey_box\tby\tnote\n"
        "1925-03-28\t0\tunsolved\t\t\t\tClaude for the owner\tthe owner's rule\n", encoding="utf-8")
    for issue, gid, frm in (("1925-03-28", "s0-L000-g1", "drawn by Claude for the owner (rules/grids.tsv, 2026-12-13: missed)"),
                            ("1925-04-11", "s0-L001-g2", "drawn by Claude for the owner (rules/grids.tsv, 2026-12-13: key)")):
        (tmp_path / "issues" / issue).mkdir(parents=True)
        (tmp_path / "issues" / issue / "pages.json").write_text(json.dumps(
            {"pages": [{"id": gid[:7], "grids": [{"id": gid, "from": frm}]}]}), encoding="utf-8")
    return PR.pins({"_repo": str(tmp_path)})


def _folder(tmp_path: Path, name: str, rec: dict) -> Path:
    (tmp_path / "puzzles" / name).mkdir(parents=True)
    f = tmp_path / "puzzles" / name / "puzzle.json"
    f.write_text(json.dumps(rec), encoding="utf-8")
    return f


def test_an_unsolved_pins_reason_is_relabelled_on_a_shipped_folder(tmp_path: Path):
    """Afro-American 1925-03-28 (shipped) kept 'a person said ... (owner)' after the pin was reworded to name the
    agent who applied the owner's rule: relabel brings located_by.unsolved to the pin as it stands, adds a log line,
    and touches nothing else; once only."""
    pinned = _relabel_repo(tmp_path)
    base = {"id": "afro1925-03-28", "issue": "1925-03-28", "pages": [{"role": "grid", "leaf": 0, "scan": "x"}], "log": [],
            "located_by": {"unsolved": "a person said to read it unsolved (owner): old note"}, "state": "shipped"}
    f = _folder(tmp_path, "afro1925-03-28", base)
    assert PR.relabel(tmp_path, ["1925-03-28"], pinned) == ["afro1925-03-28"]
    p = json.loads(f.read_text(encoding="utf-8"))
    assert p["located_by"]["unsolved"] == "said to read it unsolved by Claude for the owner: the owner's rule"
    assert p["state"] == "shipped" and p["pages"] == base["pages"] and len(p["log"]) == 1 and "was: a person said" in p["log"][0]["says"]
    assert PR.relabel(tmp_path, ["1925-03-28"], pinned) == []


def test_a_grid_pages_area_from_is_relabelled_from_the_grids_from(tmp_path: Path):
    """Richmond Planet: a grid page's area_from quotes the drawn grid's old `from` ('drawn by a person ...'); relabel
    takes the grid's `from` from pages.json as it stands and keeps the rest (record, box, size); area untouched."""
    pinned = _relabel_repo(tmp_path)
    page = {"role": "grid", "leaf": 0, "scan": "x", "grid": "s0-L000-g1", "area": [1, 2, 3, 4],
            "area_from": "the grid finder (drawn by a person (rules/grids.tsv, Claude for the owner: missed) stage, "
                         "record ?): its quad's bounding box, grid s0-L000-g1 11x16"}
    clues = {"role": "clues", "area": [5, 6, 7, 8], "area_from": "OCR text blocks b1"}
    f = _folder(tmp_path, "planet1925-03-28", {"id": "planet1925-03-28", "issue": "1925-03-28", "state": "waiting",
                                               "pages": [page, clues], "located_by": {}, "log": []})
    assert PR.relabel(tmp_path, ["1925-03-28"], pinned) == ["planet1925-03-28"]
    p = json.loads(f.read_text(encoding="utf-8"))
    assert p["pages"][0]["area_from"] == ("the grid finder (drawn by Claude for the owner (rules/grids.tsv, 2026-12-13: "
                                          "missed) stage, record ?): its quad's bounding box, grid s0-L000-g1 11x16")
    assert {k: v for k, v in p["pages"][0].items() if k != "area_from"} == {k: v for k, v in page.items() if k != "area_from"}
    assert p["pages"][1] == clues and p["state"] == "waiting" and "area_from of s0-L000-g1" in p["log"][0]["says"]
    assert PR.relabel(tmp_path, ["1925-03-28"], pinned) == []


def test_a_hold_that_quotes_a_drawn_key_is_relabelled(tmp_path: Path):
    """Pittsburgh Courier 1925-04-04: held because its drawn key (on 04-11) disagrees; the hold quotes the key grid's
    old `from`. relabel takes it from the key issue's pages.json, through the puzzle's pairing record."""
    pinned = _relabel_repo(tmp_path)
    (tmp_path / "issues" / "1925-04-04").mkdir(parents=True)
    (tmp_path / "issues" / "1925-04-04" / "pairing.json").write_text(json.dumps({"puzzles": [
        {"pid": "courier1925-04-04", "paired": {"issue": "1925-04-11", "key": "s0-L001-g2"}}]}), encoding="utf-8")
    old = "pages (solution): the key is a drawn grid (drawn by a person (rules/grids.tsv, Claude: key)); 3 squares disagree"
    shape = "shape: A1 is a one-letter slot"
    f = _folder(tmp_path, "courier1925-04-04", {"id": "courier1925-04-04", "issue": "1925-04-04", "state": "held", "pages": [],
                                                "located_by": {"held": [shape, old],
                                                               "pairing": {"pairing_json": "issues/1925-04-04/pairing.json"}},
                                                "log": []})
    assert PR.relabel(tmp_path, ["1925-04-04"], pinned) == ["courier1925-04-04"]
    p = json.loads(f.read_text(encoding="utf-8"))
    assert p["located_by"]["held"] == [shape, "pages (solution): the key is a drawn grid (drawn by Claude for the owner "
                                       "(rules/grids.tsv, 2026-12-13: key)); 3 squares disagree"]
    assert p["state"] == "held" and PR.relabel(tmp_path, ["1925-04-04"], pinned) == []


def test_a_relabel_leaves_trace_and_checks_fresh_on_a_shipped_folder(tmp_path: Path):
    """trace.json and checks.json record puzzle.json's pages; a relabelled area_from changes no output, so they stay
    fresh: one made under the whole-pages hash (before provenance was left out), one under the provenance-free hash.
    A real change of area still makes them stale."""
    from blitz.run import folder as RF
    pinned = _relabel_repo(tmp_path)
    page = {"role": "grid", "leaf": 0, "scan": "x", "grid": "s0-L000-g1", "area": [1, 2, 3, 4],
            "area_from": "the grid finder (drawn by a person (rules/grids.tsv, Claude for the owner: missed) stage, record ?): box"}
    f = _folder(tmp_path, "afro1925-03-28", {"id": "afro1925-03-28", "issue": "1925-03-28", "state": "shipped",
                                             "pages": [page], "located_by": {}, "log": []})
    d = f.parent
    (d / "trace.json").write_text(json.dumps({"inputs": {RF.PAGES: RF.pages_full_sha([page])}}), encoding="utf-8")
    (d / "checks.json").write_text(json.dumps({"inputs": {RF.PAGES: RF.input_sha(d, RF.PAGES)}}), encoding="utf-8")
    assert RF.stale(d, "trace.json") == [] and RF.stale(d, "checks.json") == []
    assert PR.relabel(tmp_path, ["1925-03-28"], pinned) == ["afro1925-03-28"]
    assert RF.stale(d, "trace.json") == [] and RF.stale(d, "checks.json") == []
    now = {RF.PAGES: RF.input_sha(d, RF.PAGES)}
    assert RF.inputs_stand(d, {RF.PAGES: RF.pages_full_sha([page])}, now)
    p = json.loads(f.read_text(encoding="utf-8"))
    p["pages"][0]["area"] = [1, 2, 3, 5]
    f.write_text(json.dumps(p), encoding="utf-8")
    assert RF.stale(d, "trace.json") and RF.stale(d, "checks.json")


def test_a_monthly_run_names_no_unsaved_issue():
    # GAMES, bimonthly then monthly: stepping by the commonest gap would name issues that never existed
    from blitz.harvest import pair as PR
    order = ["1979-11-01", "1980-01-01", "1980-03-01", "1980-05-01", "1980-07-01", "1980-08-01", "1980-09-01",
             "1980-10-01", "1980-11-01", "1980-12-01", "1981-01-01"]
    rules = {"keys": [{"where": ["next issue"], "window": 1}]}
    assert all(PR.not_saved(rules, i, order) == [] for i in order)
    # a weekly run with a few weeks not saved still names them
    weekly = ["1925-01-03", "1925-01-10", "1925-01-24", "1925-01-31", "1925-02-14", "1925-02-21", "1925-02-28"]
    assert PR.not_saved(rules, "1925-01-10", weekly) == ["1925-01-17"] and PR.not_saved(rules, "1925-02-14", weekly) == []


def test_a_reprint_of_a_puzzle_outside_the_publication_names_its_gxd_file(tmp_path: Path):
    """GAMES 1988-11's FUN's Word-Cross Puzzle is Arthur Wynne's New York World puzzle of 1913-12-21, reprinted. A
    `repeat confirmed` with same_as gxd:<xdid> records the shape check against the gxd file (squares in or out of the
    grid, and black squares inside it, apart: GAMES's copy reads its border squares black) and sends the folder out of
    the count; another size is refused, and so is an xdid the corpus does not hold (a typo) or a pattern; undo brings it
    back; a corpus not on the machine is recorded as not checked, and the puzzle stays counted, with a doubt, until the
    decision is made again where the corpus is."""
    from blitz.harvest import count as C
    (tmp_path / "rules").mkdir()
    (tmp_path / "rules" / "harvest.json").write_text(json.dumps(RULES), encoding="utf-8")
    gxd = tmp_path / "gxd"
    (gxd / "nyworld" / "1913").mkdir(parents=True)
    (gxd / "nyworld" / "1913" / "nyw1913-12-21.xd").write_text(
        "Title: FUN'S Word-Cross Puzzle.\nAuthor: Arthur Wynne\n\n\n__R__\n_FUN_\nSA#ES\n_ARE_\n__D__\n\n\nA1. x ~ FUN\n",
        encoding="utf-8")
    cells = ["__.__", "_#.#_", "..#..", "_..._", "__.__"]   # F and N read black, as GAMES's numbered border squares
    issue = "1988-11-01"
    idir = tmp_path / "issues" / issue
    idir.mkdir(parents=True)
    pages = [{"id": "s0-L057", "s": 0, "scan": "x", "leaf": 57, "folio": 30, "records": {}, "blocks": [],
              "grids": [{"id": "s0-L057-g1", "box": [0, 0, 50, 50], "rows": 5, "cols": 5, "cells": cells, "filled": False,
                         "from": "layout"}]}]
    (idir / "pages.json").write_text(json.dumps({"version": "pages/1", "scans": [{"n": 0, "scan": "x"}], "pages": pages}),
                                     encoding="utf-8")
    (idir / "map.json").write_text(json.dumps({"grids": [{"grid": "s0-L057-g1", "page": "s0-L057", "kind": "crossword",
                                                          "title": "FUN'S Word-Cross Puzzle.", "checks": []}], "doubts": []}),
                                   encoding="utf-8")
    pid = C.write(RULES, issue, tmp_path)["puzzles"][0]["pid"]
    row = {"issue": issue, "grid": "s0-L057-g1", "by": "a", "source": "the map's note", "gxd": str(gxd)}
    assert V.outside("gxd:nyw1913-12-21") and not V.outside("gxd:") and not V.outside("1913-12-21/s0-L001-g1")
    with pytest.raises(ValueError):   # a gxd puzzle of another size is no reprint
        (gxd / "nyworld" / "1913" / "nyw1913-12-28.xd").write_text("Title: x\n\n\nAB\nCD\n\n\nA1. x ~ AB\n", encoding="utf-8")
        V.confirm_repeat(tmp_path, {**row, "same_as": "gxd:nyw1913-12-28"})
    for bad in ("gxd:nyw1913-12-12", "gxd:nyw1913-12-2*", "gxd:nyw1913-12-2?"):   # a typo, or a pattern: refused
        with pytest.raises(ValueError):
            V.confirm_repeat(tmp_path, {**row, "same_as": bad})
    assert not V.outside("gxd:nyw*") and not [d for d in V.decisions(tmp_path, issue) if d["what"] == "repeat confirmed"]
    V.confirm_repeat(tmp_path, {**row, "same_as": "gxd:nyw1913-12-21"})
    d = [d for d in V.decisions(tmp_path, issue) if d["what"] == "repeat confirmed"][-1]
    ck = d["reprint"]
    assert (ck["shape_differ"], ck["black_differ"], ck["ok"], ck["file"]) == (0, 2, True, "nyworld/1913/nyw1913-12-21.xd")
    assert ck["title"] == "FUN'S Word-Cross Puzzle."
    ct = C.write(RULES, issue, tmp_path)
    assert ct["puzzles"] == [] and ct["repeats_out"] == [pid] and ct["repeats_confirmed"][0]["same_as"] == "gxd:nyw1913-12-21"
    p = json.loads((tmp_path / "puzzles" / pid / "puzzle.json").read_text(encoding="utf-8"))
    assert p["state"] == "out" and p["out"].startswith("a reprint of gxd:nyw1913-12-21 (outside this publication)")
    V.confirm_repeat(tmp_path, {**row, "same_as": "gxd:nyw1913-12-21", "agree": False})
    assert [z["pid"] for z in C.write(RULES, issue, tmp_path)["puzzles"]] == [pid]
    nowhere = V.outside_check(tmp_path, issue, {"grid": "s0-L057-g1"}, "gxd:nyw1913-12-21", tmp_path / "no-gxd")
    assert nowhere["ok"] is None and nowhere["says"].startswith("not checked")
    (tmp_path / "empty-gxd").mkdir()   # an empty folder is no corpus: not checked, not "a typo"
    assert V.outside_check(tmp_path, issue, {"grid": "s0-L057-g1"}, "gxd:nyw1913-12-21", tmp_path / "empty-gxd")["ok"] is None
    # decided on a machine with no corpus: recorded, not checked, and the puzzle stays counted with a doubt
    V.confirm_repeat(tmp_path, {**row, "same_as": "gxd:nyw1913-12-21", "gxd": str(tmp_path / "no-gxd")})
    z = C.write(RULES, issue, tmp_path)["puzzles"][0]
    assert z["pid"] == pid and z["state"] != "out" and z["doubts"][0].startswith("reprint unchecked: a ")
    assert "not checked: no gxd corpus" in z["doubts"][0]
    p = json.loads((tmp_path / "puzzles" / pid / "puzzle.json").read_text(encoding="utf-8"))
    assert p["state"] != "out" and p["located_by"]["doubts"][0].startswith("reprint unchecked")
    # made again where the corpus is: checked, and out
    V.confirm_repeat(tmp_path, {**row, "same_as": "gxd:nyw1913-12-21"})
    assert C.write(RULES, issue, tmp_path)["puzzles"] == []
    assert json.loads((tmp_path / "puzzles" / pid / "puzzle.json").read_text(encoding="utf-8"))["state"] == "out"
    # decided again on the grid already out: count no longer lists it, so the check made before is carried (#197)
    first = [d for d in V.decisions(tmp_path, issue) if d["what"] == "repeat confirmed"][-1]
    V.confirm_repeat(tmp_path, {**row, "same_as": "gxd:nyw1913-12-21", "by": "b"})
    d = [d for d in V.decisions(tmp_path, issue) if d["what"] == "repeat confirmed"][-1]
    assert d["by"] == "b" and d["reprint"]["ok"] is True and d["reprint"]["carried_from"] == first["at"]
    assert C.write(RULES, issue, tmp_path)["puzzles"] == []
    assert json.loads((tmp_path / "puzzles" / pid / "puzzle.json").read_text(encoding="utf-8"))["state"] == "out"


def _diagramless_issue(tmp_path: Path, title: str, keys: list[tuple[str, str, int, int]]) -> dict:
    """An issue with a blank 5x5 printed grid the map called a crossword (clue blocks named, numbers-fit failed, as a
    map before rules v4 saw GAMES 1988's diagramlesses) and answer grids (id, title, rows, cols) on its answer page."""
    (tmp_path / "rules").mkdir(exist_ok=True)
    (tmp_path / "rules" / "issues.tsv").write_text("date\n1980-03-01\n", encoding="utf-8")
    rules = dict(RULES, _repo=str(tmp_path), issue_list="rules/issues.tsv",
                 scope={**RULES["scope"], "diagramless": {"in": True, "why": "d"}})
    (tmp_path / "rules" / "harvest.json").write_text(json.dumps(rules), encoding="utf-8")
    key_cells = lambda r, c: ["#" + "A" * (c - 2) + "#" if i % 2 else "A" * c for i in range(r)]
    for issue in ("1980-03-01",):
        idir = tmp_path / "issues" / issue
        idir.mkdir(parents=True)
        grids = [] if issue != "1980-03-01" else [{"id": "s0-L010-g1", "box": [0, 0, 50, 50], "rows": 5, "cols": 5,
                                                    "cells": ["....."] * 5, "filled": False, "from": "layout"}]
        ans = [{"id": k, "box": [0, 60 * n, 50, 60 * n + 50], "rows": r, "cols": c, "cells": key_cells(r, c), "filled": True,
                "from": "answer-layout"} for n, (k, _, r, c) in enumerate(keys)] if issue == "1980-03-01" else []
        pages = [{"id": "s0-L010", "s": 0, "scan": "x", "leaf": 10, "folio": 10, "records": {}, "pointers": [],
                  "blocks": [{"id": "b1", "box": [0, 60, 50, 99], "n": 30, "clue_lines": 30, "heading": "ACROSS",
                              "numbers": [1, 2, 3], "first": "1 x"}], "grids": grids},
                 {"id": "s0-L050", "s": 0, "scan": "x", "leaf": 50, "folio": 50, "records": {}, "pointers": [], "blocks": [],
                  "grids": ans}]
        (idir / "pages.json").write_text(json.dumps({"version": "pages/1", "scans": [{"n": 0, "scan": "x"}], "pages": pages}),
                                         encoding="utf-8")
        entries = ([{"grid": "s0-L010-g1", "page": "s0-L010", "kind": "crossword", "title": title,
                     "clues": [{"page": "s0-L010", "blocks": ["b1"], "set": ""}],
                     "checks": [{"check": "clues-text", "ok": True, "says": "30 of 30"},
                                {"check": "numbers-fit", "ok": False, "says": "3 of the 9 numbers read are start squares"}]}]
                   if grids else []) + [{"grid": k, "page": "s0-L050", "kind": "answer grid", "title": t, "checks": []}
                                        for k, t, _, _ in keys]
        (idir / "map.json").write_text(json.dumps({"grids": entries, "doubts": []}), encoding="utf-8")
    return rules


def test_a_diagramless_with_a_blank_grid_takes_its_grid_from_its_key(tmp_path: Path, monkeypatch):
    """GAMES 1988's six 19x19 diagramlesses: a blank printed grid the map called a crossword, so numbers-fit failed and
    count left them counted, never located. Count flags the blank grid; a `kind confirmed` decision makes it a
    diagramless, located (numbers-fit is not its check); pair takes the key headed with its title at its own size
    (never a titled key of another size: Chance Encounters' key was read 19x37, joined to its neighbour's), and records
    that the grid is the key's."""
    from blitz.harvest import count as C
    rules = _diagramless_issue(tmp_path, "Chance Encounters", [("s0-L050-g1", "Chance Encounters", 5, 11),
                                                                ("s0-L050-g2", "Food Stop!", 5, 5),
                                                                ("s0-L050-g3", "Chance Encounters", 5, 5)])
    monkeypatch.setattr(PR, "run_fits", lambda jobs, *a: {})
    ct = C.write(rules, "1980-03-01", tmp_path)
    z = ct["puzzles"][0]
    assert z["kind"] == "crossword" and z["state"] == "counted" and z["doubts"][0].startswith("blank grid:")
    with pytest.raises(ValueError):   # only a puzzle kind
        V.confirm_kind(tmp_path, {"issue": "1980-03-01", "grid": "s0-L010-g1", "kind": "answer grid", "by": "a"})
    V.confirm_kind(tmp_path, {"issue": "1980-03-01", "grid": "s0-L010-g1", "kind": "diagramless", "by": "Claude for the owner",
                              "source": "the map's note: 'Diagramless 19x19: the printed grid is blank'"})
    ct = C.write(rules, "1980-03-01", tmp_path)
    z = ct["puzzles"][0]
    assert (z["kind"], z["state"], z["map_kind"]) == ("diagramless", "located", "crossword") and ct["counts"]["by_kind"]["diagramless"] == 1
    pid = z["pid"]
    p = json.loads((tmp_path / "puzzles" / pid / "puzzle.json").read_text(encoding="utf-8"))
    assert p["kind"] == "diagramless" and p["state"] == "located" and "decided by Claude for the owner" in p["located_by"]["kind_from"]
    PR.pair(rules, tmp_path, ["1980-03-01"], Path("."), Path("."))
    pr = json.loads((tmp_path / "issues" / "1980-03-01" / "pairing.json").read_text(encoding="utf-8"))["puzzles"][0]
    assert pr["decision"] == "paired" and pr["paired"]["key"] == "s0-L050-g3" and pr["paired"]["grid_from"] == PR.GRID_FROM_KEY
    assert [c["key"] for c in pr["candidates"]] == ["s0-L050-g3"]   # not Food Stop!, nor the titled 5x11
    p = json.loads((tmp_path / "puzzles" / pid / "puzzle.json").read_text(encoding="utf-8"))
    gf = p["located_by"]["grid_from"]
    assert gf["from"] == PR.GRID_FROM_KEY and gf["key"] == "s0-L050-g3" and gf["key_size"] == "5x5" and p["state"] == "located"
    grid = next(pg for pg in p["pages"] if pg["role"] == "grid")
    assert grid["how"].count(PR.GRID_FROM_KEY) == 1
    PR.apply(tmp_path, json.loads((tmp_path / "issues" / "1980-03-01" / "pairing.json").read_text(encoding="utf-8")))
    grid = next(pg for pg in json.loads((tmp_path / "puzzles" / pid / "puzzle.json").read_text(encoding="utf-8"))["pages"]
                if pg["role"] == "grid")
    assert grid["how"].count(PR.GRID_FROM_KEY) == 1   # applied again: said once
    from blitz.run import read as RD
    text = RD.task_text(p, {"x/10": "page", "x/50": "solution"})
    assert "diagramless crossword: its printed grid is blank by design" in text and "add no `shape` doubt" in text
    # undone: a crossword again, counted, and pairing no longer says the grid is the key's
    V.confirm_kind(tmp_path, {"issue": "1980-03-01", "grid": "s0-L010-g1", "kind": "diagramless", "by": "a", "agree": False})
    assert C.write(rules, "1980-03-01", tmp_path)["puzzles"][0]["state"] == "counted"


def test_a_diagramless_with_no_key_of_its_title_is_held_saying_so(tmp_path: Path, monkeypatch):
    """A blank grid fits any key of its size: without the key's title nothing says which is its key, so it is held,
    and the reason says why; a pointer to the answer page does not say which key on it is the puzzle's. A title of
    punctuation only ("!!!", GAMES 1988-07) still matches as printed."""
    from blitz.harvest import count as C
    rules = _diagramless_issue(tmp_path, "!!!", [("s0-L050-g1", "Food Stop!", 5, 5), ("s0-L050-g2", "???", 5, 5)])
    mp = tmp_path / "issues" / "1980-03-01" / "map.json"
    m = json.loads(mp.read_text(encoding="utf-8"))
    m["grids"][0]["solution"] = {"page": "s0-L050"}   # it points to the answer page: still not enough
    mp.write_text(json.dumps(m), encoding="utf-8")
    monkeypatch.setattr(PR, "run_fits", lambda jobs, *a: {})
    C.write(rules, "1980-03-01", tmp_path)
    V.confirm_kind(tmp_path, {"issue": "1980-03-01", "grid": "s0-L010-g1", "kind": "diagramless", "by": "a"})
    pid = C.write(rules, "1980-03-01", tmp_path)["puzzles"][0]["pid"]
    PR.pair(rules, tmp_path, ["1980-03-01"], Path("."), Path("."))
    p = json.loads((tmp_path / "puzzles" / pid / "puzzle.json").read_text(encoding="utf-8"))
    assert p["state"] == "held" and "no answer key headed with its title" in p["located_by"]["held"][0]
    r = json.loads((tmp_path / "issues" / "1980-03-01" / "pairing.json").read_text(encoding="utf-8"))["puzzles"][0]
    assert r["decision"] == "none" and not r["candidates"] and "nearest" not in r
    assert PR.same_title("!!!", "!!!") and not PR.same_title("!!!", "???") and not PR.same_title("", "")
    assert M.rules_number() >= 4   # map rules v4: a diagramless is a grid kind


def test_a_diagramless_whose_titled_key_is_read_at_another_size_is_held_naming_it(tmp_path: Path, monkeypatch):
    """GAMES 1988-03's Chance Encounters: the blank grid 19x19, the only key headed with its title read 19x37 (the key
    finder joined it to its neighbour's). Readers would take every black square from that key, so it is never taken:
    the puzzle is held, and the hold names the key with both sizes, for a person to check and pin."""
    from blitz.harvest import count as C
    rules = _diagramless_issue(tmp_path, "Chance Encounters", [("s0-L050-g1", "Chance Encounters", 5, 11),
                                                                ("s0-L050-g2", "Food Stop!", 5, 5)])
    monkeypatch.setattr(PR, "run_fits", lambda jobs, *a: {})
    C.write(rules, "1980-03-01", tmp_path)
    V.confirm_kind(tmp_path, {"issue": "1980-03-01", "grid": "s0-L010-g1", "kind": "diagramless", "by": "a"})
    pid = C.write(rules, "1980-03-01", tmp_path)["puzzles"][0]["pid"]
    PR.pair(rules, tmp_path, ["1980-03-01"], Path("."), Path("."))
    r = json.loads((tmp_path / "issues" / "1980-03-01" / "pairing.json").read_text(encoding="utf-8"))["puzzles"][0]
    assert r["decision"] == "none" and not r["candidates"] and r["diagramless"]
    assert (r["nearest"]["key"], r["nearest"]["key_size"], r["nearest"]["grid_size"]) == ("s0-L050-g1", "5x11", "5x5")
    p = json.loads((tmp_path / "puzzles" / pid / "puzzle.json").read_text(encoding="utf-8"))
    h = p["located_by"]["held"][0]
    assert p["state"] == "held" and "grid_from" not in p["located_by"]
    assert "headed “Chance Encounters”" in h and "read 5x11 against the puzzle's 5x5" in h and "pin it" in h
    assert "disagree" not in h   # a blank grid: no squares to compare


def test_a_key_with_the_puzzles_title_read_at_another_size_is_named_not_paired(tmp_path: Path, monkeypatch):
    """GAMES 1988-03's Quizword Puzzle: the grid reads 8x15, its key (printed twice) 8x14 and 8x13, the key finder having
    lost columns. Pair drops them on size and held it as having no key, naming a stranger 29 squares off as nearest.
    The size is still never loosened (no pairing), but the hold names the titled key nearest in size, with both sizes
    and how its squares lie inside the puzzle's."""
    from blitz.harvest import count as C
    (tmp_path / "rules").mkdir()
    (tmp_path / "rules" / "issues.tsv").write_text("date\n1980-03-01\n", encoding="utf-8")
    rules = dict(RULES, _repo=str(tmp_path), issue_list="rules/issues.tsv")
    (tmp_path / "rules" / "harvest.json").write_text(json.dumps(rules), encoding="utf-8")
    puz = ["........#.#.#.#", "#.#.#.#........"] * 4
    key = lambda c0, c1: [r[c0:c1].replace(".", "A") for r in puz]
    stranger = ["#" * 16] + ["A" * 16] * 8
    idir = tmp_path / "issues" / "1980-03-01"
    idir.mkdir(parents=True)
    grids = [{"id": "s0-L010-g1", "box": [0, 0, 150, 80], "rows": 8, "cols": 15, "cells": puz, "filled": False, "from": "layout"}]
    ans = [{"id": k, "box": [0, 100 * n, 140, 100 * n + 80], "rows": len(c), "cols": len(c[0]), "cells": c, "filled": True,
            "from": "answer-layout"} for n, (k, c) in enumerate([("s0-L050-g1", key(0, 14)), ("s0-L050-g2", key(2, 15)),
                                                                   ("s0-L050-g3", stranger)])]
    pages = [{"id": "s0-L010", "s": 0, "scan": "x", "leaf": 10, "folio": 10, "records": {}, "pointers": [], "blocks": [],
              "grids": grids},
             {"id": "s0-L050", "s": 0, "scan": "x", "leaf": 50, "folio": 50, "records": {}, "pointers": [], "blocks": [],
              "grids": ans}]
    (idir / "pages.json").write_text(json.dumps({"version": "pages/1", "scans": [{"n": 0, "scan": "x"}], "pages": pages}),
                                     encoding="utf-8")
    entries = [{"grid": "s0-L010-g1", "page": "s0-L010", "kind": "crossword", "title": "Quizword Puzzle", "checks": [],
                "clues": [{"page": "s0-L010", "blocks": [], "set": ""}]},
               {"grid": "s0-L050-g1", "page": "s0-L050", "kind": "answer grid", "title": "Quizword Puzzle", "checks": []},
               {"grid": "s0-L050-g2", "page": "s0-L050", "kind": "answer grid", "title": "", "checks": [],
                "answers": {"title": "Quizword Puzzle"}},
               {"grid": "s0-L050-g3", "page": "s0-L050", "kind": "answer grid", "title": "Something Else", "checks": []}]
    (idir / "map.json").write_text(json.dumps({"grids": entries, "doubts": []}), encoding="utf-8")
    monkeypatch.setattr(PR, "run_fits", lambda jobs, *a: {})
    pid = C.write(rules, "1980-03-01", tmp_path)["puzzles"][0]["pid"]
    PR.pair(rules, tmp_path, ["1980-03-01"], Path("."), Path("."))
    r = json.loads((idir / "pairing.json").read_text(encoding="utf-8"))["puzzles"][0]
    assert r["decision"] == "none" and not r["candidates"]
    assert (r["nearest"]["key"], r["nearest"]["key_size"], r["nearest"]["mismatches"]) == ("s0-L050-g1", "8x14", 0)
    p = json.loads((tmp_path / "puzzles" / pid / "puzzle.json").read_text(encoding="utf-8"))
    h = p["located_by"]["held"][0]
    assert p["state"] == "held" and "headed “Quizword Puzzle”" in h and "read 8x14 against the puzzle's 8x15" in h
    assert "0 disagree" in h and "pin it" in h


def test_a_features_rule_gives_a_series_one_kind(tmp_path: Path, monkeypatch):
    """GAMES's Pencil Pointers (an arrow-word: clues printed inside the squares) was mapped crossword in three 1988
    issues and variety in three, so the in-scope count moved with the map's mood. A publication rule names the
    feature by title: every printing is an arrowword, counted as a letter grid, in scope where the scope rule says so,
    and held for shape (no reader rule or trace holds it yet), not paired; kind_from says which rule and what the map said."""
    from blitz.harvest import count as C
    assert R.check({**RULES, "features": [{"title": "", "kind": "arrowword"}]})
    assert R.check({**RULES, "features": [{"title": "Pencil Pointers", "kind": "answer grid"}]})
    cells = ["..#..", ".....", "#...#", ".....", "..#.."]
    (tmp_path / "rules").mkdir()
    (tmp_path / "rules" / "issues.tsv").write_text("date\n1980-03-01\n1980-05-01\n", encoding="utf-8")
    rules = dict(RULES, _repo=str(tmp_path), issue_list="rules/issues.tsv", keys=[{"where": ["same issue"], "window": 0}],
                 features=[{"title": "Pencil Pointers", "kind": "arrowword", "why": "an arrow-word: clues in the squares"}],
                 scope={**RULES["scope"], "arrowword": {"in": True, "why": "a letter grid"}})
    assert not R.check(rules)
    (tmp_path / "rules" / "harvest.json").write_text(json.dumps(rules), encoding="utf-8")
    for issue, kind in (("1980-03-01", "crossword"), ("1980-05-01", "variety")):
        idir = tmp_path / "issues" / issue
        idir.mkdir(parents=True)
        pages = [{"id": "s0-L010", "s": 0, "scan": "x", "leaf": 10, "folio": 10, "records": {}, "blocks": [], "pointers": [],
                  "grids": [{"id": "s0-L010-g1", "box": [0, 0, 50, 50], "rows": 5, "cols": 5, "cells": cells,
                             "filled": False, "from": "layout"}]}]
        (idir / "pages.json").write_text(json.dumps({"version": "pages/1", "scans": [{"n": 0, "scan": "x"}], "pages": pages}),
                                         encoding="utf-8")
        (idir / "map.json").write_text(json.dumps({"grids": [{"grid": "s0-L010-g1", "page": "s0-L010", "kind": kind,
                                                              "title": "PENCIL POINTERS", "checks": [],
                                                              **({"letters": True} if kind == "variety" else {})}],
                                                   "doubts": []}), encoding="utf-8")
        ct = C.write(rules, issue, tmp_path)
        z = ct["puzzles"][0]
        assert (z["kind"], z["in_scope"], z["state"], z["letter_grid"], z["map_kind"]) == ("arrowword", True, "held", True, kind)
        assert z["held"][0].startswith("shape: an arrow-word") and "the map said " + kind in z["kind_from"]
        assert ct["counts"]["by_kind"]["arrowword"] == 1 and "rules features" in ct["inputs"]
        p = json.loads((tmp_path / "puzzles" / z["pid"] / "puzzle.json").read_text(encoding="utf-8"))
        assert p["state"] == "held" and p["located_by"]["kind_from"] == z["kind_from"]
    monkeypatch.setattr(PR, "run_fits", lambda jobs, *a: {})
    out = PR.pair(rules, tmp_path, ["1980-03-01"], Path("."), Path("."))
    assert out["1980-03-01"]["puzzles"] == []   # held for shape: not paired
    # without a scope entry for the kind, the feature is out, as any kind the scope rule does not name
    rules2 = {**rules, "scope": RULES["scope"]}
    z = C.build(rules2, "1980-03-01", tmp_path)[0]["puzzles"][0]
    assert (z["kind"], z["state"], z["letter_grid"]) == ("arrowword", "out", True)


def _shipped_folder(tmp_path: Path, pid: str = "p1", extra_lb: dict | None = None) -> tuple[Path, dict]:
    d = tmp_path / "puzzles" / pid
    d.mkdir(parents=True)
    p = {"id": pid, "state": "shipped", "decision": {"decision": "ship", "grade": "clean"},
         "pages": [{"role": "grid", "scan": "x", "leaf": 28, "area": [1, 2, 3, 4]},
                   {"role": "clues", "scan": "x", "leaf": 28, "area": [5, 6, 7, 8]}],
         "located_by": {"pairing": {"decision": "choose"}, **(extra_lb or {})},
         "shipped": {"xdid": "x1992-02-01c"}, "log": []}
    (d / "puzzle.json").write_text(json.dumps(p), encoding="utf-8")
    return d, p


PIN = {"pid": "p1", "decision": "pinned",
       "paired": {"issue": "1992-02-01", "source": "ia", "scan": "x", "leaf": 39, "box": [3080, 740, 4361, 2035],
                  "how": "said which key this is (a pin) by someone", "pinned": True}}


def test_a_pin_reaches_a_shipped_folder_and_changes_only_its_solution_page(tmp_path: Path):
    """A pin for a folder already shipped (a `choose` pairing the readers settled by eye) gives it the pinned key as
    its solution page; its state, decision, shipped record and other pages stand, and the candidates go."""
    d, p = _shipped_folder(tmp_path, extra_lb={"solution_candidates": [{"scan": "x", "leaf": 39, "box": [1, 1, 9, 9]}]})
    PR.apply(tmp_path, {"issue": "1992-02-01", "puzzles": [PIN]})
    q = json.loads((d / "puzzle.json").read_text(encoding="utf-8"))
    assert q["state"] == "shipped" and q["decision"] == p["decision"] and q["shipped"] == p["shipped"]
    assert [g for g in q["pages"] if g["role"] != "solution"] == p["pages"]
    sol = [g for g in q["pages"] if g["role"] == "solution"]
    assert len(sol) == 1 and sol[0]["leaf"] == 39 and sol[0]["area"] == [3080, 740, 4361, 2035]
    assert sol[0]["area_from"] == "pinned in rules/pins.tsv"
    assert "solution_candidates" not in q["located_by"] and q["located_by"]["pairing"]["decision"] == "pinned"
    assert len(q["log"]) == 1 and "trace runs again" in q["log"][0]["says"] and "state" not in q["log"][0]
    PR.apply(tmp_path, {"issue": "1992-02-01", "puzzles": [PIN]})   # the same pin again: no write, no log line
    assert json.loads((d / "puzzle.json").read_text(encoding="utf-8")) == q


def test_a_pin_replaces_a_wrong_solution_page_of_a_shipped_folder(tmp_path: Path):
    """A shipped folder paired to the wrong key (a window of one box drawn over three keys) gets the pinned key in its
    place: one solution page, the pinned one."""
    d, p = _shipped_folder(tmp_path)
    p["pages"].append({"role": "solution", "scan": "x", "leaf": 40, "area": [1731, 859, 4317, 3460], "area_from": "finder"})
    (d / "puzzle.json").write_text(json.dumps(p), encoding="utf-8")
    PR.apply(tmp_path, {"issue": "1992-02-01", "puzzles": [PIN]})
    q = json.loads((d / "puzzle.json").read_text(encoding="utf-8"))
    sol = [g for g in q["pages"] if g["role"] == "solution"]
    assert len(sol) == 1 and sol[0]["area"] == PIN["paired"]["box"] and "was x leaf 40" in q["log"][-1]["says"]


def test_a_pairing_that_is_not_a_pin_never_reaches_a_shipped_folder(tmp_path: Path):
    """Only a pin (a person's word on which key) reaches a folder past `located`: a fitted pairing leaves it alone."""
    d, p = _shipped_folder(tmp_path)
    rec = {"pid": "p1", "decision": "paired", "candidates": [],
           "paired": {"scan": "x", "leaf": 2, "box": [1, 2, 3, 4], "by": "key finder", "key": "k", "mismatches": 0,
                      "relation": "same issue", "pointer": False, "title_match": False}}
    PR.apply(tmp_path, {"issue": "1992-02-01", "puzzles": [rec]})
    assert json.loads((d / "puzzle.json").read_text(encoding="utf-8")) == p
    PR.apply(tmp_path, {"issue": "1992-02-01", "puzzles": [{**PIN, "carried": "a folder already worked on"}]})
    assert json.loads((d / "puzzle.json").read_text(encoding="utf-8")) == p   # a carried pin record is not applied


def _pinned(area):
    return {"pages": [{"role": "solution", "area": area, "area_from": "pinned in rules/pins.tsv",
                       "how": "said which key this is (a pin) by Claude: why"},
                      {"role": "grid", "area": [0, 0, 10, 10], "area_from": "the grid finder"}]}


def test_a_pinned_key_box_names_the_pin_and_says_it_was_not_compared():
    """A pinned area divided evenly names the pin, not the key finder, and says its black squares were not compared
    with the grid (no key fit limited to a box yet); a grid page that is not pinned keeps the tool's words."""
    from blitz.run import trace as T
    pin = [100, 100, 400, 400]
    cells = T.even_boxes(pin, 3, 3)
    sq = {"solution": {"tightness": "loose", "from": T.FINDERS_OUTLINE + ", divided evenly", "cells": cells, "black_mismatches": None},
          "grid": {"tightness": "loose", "from": T.FINDERS_OUTLINE + ", divided evenly", "cells": T.even_boxes([0, 0, 10, 10], 3, 3)}}
    T.pinned_from(sq, _pinned(pin))
    f = sq["solution"]["from"]
    assert f.startswith("the area pinned in rules/pins.tsv (said which key this is (a pin) by Claude: why), divided evenly")
    assert T.PIN_UNCHECKED in f and "key finder" not in f and sq["solution"]["cells"] == cells
    assert sq["grid"]["from"] == T.FINDERS_OUTLINE + ", divided evenly"


def test_a_matching_grid_outside_the_pin_is_not_the_key():
    """xword-ocr's trace takes any grid on the page whose black squares match exactly, before the area: a twin grid
    below the pinned printed key (GAMES October 1992 leaf 44, the solver's handwritten grid) must not stand for the
    key. The pinned box is divided evenly instead, with no mismatch count from the other grid."""
    from blitz.run import trace as T
    pin, twin = [3097, 718, 4382, 2009], [3097, 2225, 4382, 3507]
    sq = {"solution": {"tightness": "tight", "black_mismatches": 0, "cells": T.even_boxes(twin, 15, 15),
                       "from": "the grid finder (layout/11 x): grid 15x15, every black square where the readings have one"}}
    T.pinned_from(sq, _pinned(pin))
    s = sq["solution"]
    assert s["tightness"] == "loose" and s["black_mismatches"] is None and s["cells"] == T.even_boxes(pin, 15, 15)
    assert s["from"].startswith("the area pinned in rules/pins.tsv") and "not used, outside the pinned box: the grid finder" in s["from"]
    # the same grid inside the pin stands, its words saying so
    sq = {"solution": {"tightness": "tight", "black_mismatches": 0, "cells": T.even_boxes([3110, 730, 4370, 2000], 15, 15),
                       "from": "the grid finder (layout/11 x): grid 15x15"}}
    T.pinned_from(sq, _pinned(pin))
    assert sq["solution"]["tightness"] == "tight" and sq["solution"]["cells"] == T.even_boxes([3110, 730, 4370, 2000], 15, 15)
    assert sq["solution"]["from"].endswith("the grid lies inside the area pinned in rules/pins.tsv (said which key this is (a pin) by Claude: why)")



def test_pinned_from_twice_is_pinned_from_once():
    """pinned_from on squares it already traced changes nothing (a carried trace runs it again): an evenly divided pin
    and a finder grid inside the pin each keep their words, with no second note and no nested brackets."""
    import copy
    from blitz.run import trace as T
    pin = [3097, 718, 4382, 2009]
    for sol in ({"tightness": "tight", "black_mismatches": 0, "cells": T.even_boxes([3097, 2225, 4382, 3507], 15, 15),
                 "from": "the grid finder (layout/11 x): grid 15x15"},
                {"tightness": "tight", "black_mismatches": 0, "cells": T.even_boxes([3110, 730, 4370, 2000], 15, 15),
                 "from": "the grid finder (layout/11 x): grid 15x15"},
                {"tightness": "loose", "cells": T.even_boxes(pin, 15, 15), "from": T.FINDERS_OUTLINE + ", divided evenly"}):
        sq = {"solution": sol}
        T.pinned_from(sq, _pinned(pin))
        once = copy.deepcopy(sq)
        T.pinned_from(sq, _pinned(pin))
        assert sq == once and sq["solution"]["from"].count("rules/pins.tsv") == 1

def test_xword_ocr_trace_words_and_division_are_the_ones_pinned_from_expects():
    """pinned_from recognises xword-ocr trace's words for an area divided evenly and divides a pinned box as it does:
    the pinned toolset's (xword-ocr 1.1.1) wording and numbers, read from its source."""
    from blitz import toolset
    from blitz.run import trace as T
    try:
        src = (toolset.pinned(None) / "src" / "xword_ocr" / "trace.py").read_text(encoding="utf-8")
    except Exception:
        pytest.skip("the pinned xword-ocr toolset is not at $XWORD_OCR (or ~/Projects/xword-ocr)")
    assert '"the key finder\'s outline (puzzle.json pages[].area), divided evenly"' in src
    ns: dict = {}
    body = src[src.index("def even_boxes"):src.index("def trace_squares")]
    exec(body, ns)
    assert ns["even_boxes"]([3097, 718, 4382, 2009], 15, 15) == T.even_boxes([3097, 718, 4382, 2009], 15, 15)


def test_a_form_only_reship_from_a_pin_says_which_pin():
    """A re-ship whose only change is the Solution-Source line a pinned key page brings says so in its provenance row,
    naming the pin, and carries decide's verdict (the transcription is the shipped one)."""
    from blitz.run import ship as S
    p = {"pages": [{"role": "solution", "scan": "x", "leaf": 39, "area": [1, 2, 3, 4], "area_from": "pinned in rules/pins.tsv",
                    "how": "said which key this is (a pin) by Claude: why"}]}
    drift = "--- a\n+++ b\n@@ -6,0 +7 @@\n+Solution-Source: https://archive.org/details/x/page/n39/mode/2up\n"
    fc = S.form_change(p, drift, {"xd_fp": "abc"})
    assert fc["why"].startswith("the key page came from a pin (x leaf 39 [1, 2, 3, 4]): said which key this is (a pin) by Claude")
    assert fc["added"] == ["Solution-Source: https://archive.org/details/x/page/n39/mode/2up"] and fc["removed"] == []
    assert fc["was"] == "abc" and fc["verdict"].startswith("carried")
    p["pages"][0]["area_from"] = "the key finder"
    assert S.form_change(p, drift, {})["why"].startswith("the form alone changed")


def _kept_waiting(tmp_path: Path, monkeypatch) -> tuple[dict, Path, Path]:
    """An issue counted and paired (no key fits), its puzzle read on the pages it had then and left waiting, then
    counted again (count.json made afresh), so count marks its folder kept: the Herald Tribune's 1925-12-05 and 12-12,
    re-counted for a confirmed link."""
    from blitz.harvest import count as C
    from blitz.run import read as RD
    (tmp_path / "rules").mkdir()
    (tmp_path / "rules" / "issues.tsv").write_text("date\n1980-03-01\n", encoding="utf-8")
    rules = dict(RULES, _repo=str(tmp_path), issue_list="rules/issues.tsv")
    (tmp_path / "rules" / "harvest.json").write_text(json.dumps(rules), encoding="utf-8")
    idir = tmp_path / "issues" / "1980-03-01"
    idir.mkdir(parents=True)
    pages = [{"id": "s0-L010", "s": 0, "scan": "x", "leaf": 10, "folio": 10, "records": {}, "blocks": [], "pointers": [],
              "grids": [{"id": "s0-L010-g1", "box": [0, 0, 50, 50], "rows": 5, "cols": 5,
                         "cells": ["..#..", ".....", "#...#", ".....", "..#.."], "filled": False, "from": "finder"}]}]
    (idir / "pages.json").write_text(json.dumps({"version": "pages/1", "made": "x", "scans": [{"n": 0, "scan": "x"}],
                                                 "pages": pages}), encoding="utf-8")
    (idir / "map.json").write_text(json.dumps({"grids": [{"grid": "s0-L010-g1", "page": "s0-L010", "kind": "crossword",
                                                          "checks": []}], "doubts": []}), encoding="utf-8")
    monkeypatch.setattr(PR, "run_fits", lambda jobs, *a: {})
    C.write(rules, "1980-03-01", tmp_path)
    PR.pair(rules, tmp_path, ["1980-03-01"], Path("."), Path("."))
    d = tmp_path / "puzzles" / "games1980-03-01-L010"
    p = json.loads((d / "puzzle.json").read_text(encoding="utf-8"))
    p["state"] = "waiting"
    (d / "puzzle.json").write_text(json.dumps(p), encoding="utf-8")
    (d / "readings").mkdir()
    for n in (1, 2):   # read on the pages it had: no key
        (d / "readings" / f"{n}.xd").write_text("", encoding="utf-8")
        (d / "readings" / f"{n}.json").write_text(json.dumps({"reading": n, "role": "reader",
                                                               "pages": {k: "sha" for k in RD.given(p)}}), encoding="utf-8")
    (idir / "count.json").unlink()
    assert C.write(rules, "1980-03-01", tmp_path)["puzzles"][0]["kept"].startswith("a folder already worked on")
    (tmp_path / "rules" / "pins.tsv").write_text(
        "issue\tleaf\tkey_issue\tkey_scan\tkey_leaf\tkey_box\tby\tnote\n"
        "1980-03-01\t10\t1980-03-08\tx\t12\t[1,2,3,4]\tClaude for the owner\tthe next issue's key\n", encoding="utf-8")
    return rules, idir, d


def _pinned_and_read_again(idir: Path, d: Path) -> None:
    rec = json.loads((idir / "pairing.json").read_text(encoding="utf-8"))["puzzles"][0]
    assert rec["decision"] == "pinned" and "carried" not in rec and rec["paired"]["leaf"] == 12
    assert rec["pinned_over"].startswith("a folder already worked on: its pairing of ")
    q = json.loads((d / "puzzle.json").read_text(encoding="utf-8"))
    sol = [g for g in q["pages"] if g["role"] == "solution"]
    assert len(sol) == 1 and sol[0]["leaf"] == 12 and sol[0]["area_from"] == "pinned in rules/pins.tsv"
    # read on other pages than the pinned key: back to located, so the drive reads it again; the readings stay
    assert q["state"] == "located" and "read again" in q["log"][-1]["says"] and q["log"][-1]["state"] == "located"
    assert (d / "readings" / "1.json").exists()


def test_a_pin_reaches_a_folder_count_kept(tmp_path: Path, monkeypatch):
    """A pin written after a re-count marked a waiting folder kept: pair pins it (it used to carry the old pairing
    forward and never apply the pin), and its readings, made without that key, are read again."""
    rules, idir, d = _kept_waiting(tmp_path, monkeypatch)
    PR.pair(rules, tmp_path, ["1980-03-01"], Path("."), Path("."))
    _pinned_and_read_again(idir, d)


def test_a_pin_over_a_carried_record_in_an_unchanged_pairing(tmp_path: Path, monkeypatch):
    """The Tribune's case as it stands: pair ran after the pin, but skipped the kept folder and carried its record. The
    pairing's inputs are unchanged since, so it is not paired again: that record alone becomes the pin's, with no key
    fitted again, and the pin reaches the folder."""
    rules, idir, d = _kept_waiting(tmp_path, monkeypatch)
    monkeypatch.setattr(PR, "keyed_pin", lambda pin: False)   # pair as it was: a kept folder never pinned
    PR.pair(rules, tmp_path, ["1980-03-01"], Path("."), Path("."))
    assert "carried" in json.loads((idir / "pairing.json").read_text(encoding="utf-8"))["puzzles"][0]
    monkeypatch.undo()
    fits = []
    monkeypatch.setattr(PR, "run_fits", lambda jobs, *a: fits.append(jobs) or {})
    PR.pair(rules, tmp_path, ["1980-03-01"], Path("."), Path("."))
    assert fits == []
    _pinned_and_read_again(idir, d)
    q = (d / "puzzle.json").read_text(encoding="utf-8")
    PR.pair(rules, tmp_path, ["1980-03-01"], Path("."), Path("."))   # again: nothing changes
    assert (d / "puzzle.json").read_text(encoding="utf-8") == q


def test_a_pin_on_a_folder_read_on_that_key_leaves_its_readings(tmp_path: Path):
    """A pin naming the key the readers already had (the pin only records it) sends nothing back to be read."""
    from blitz.run import read as RD
    d, p = _shipped_folder(tmp_path)
    p["state"] = "waiting"
    p["pages"].append({"role": "solution", "scan": "x", "leaf": 39, "area": [1, 1, 9, 9], "area_from": "finder"})
    (d / "puzzle.json").write_text(json.dumps(p), encoding="utf-8")
    (d / "readings").mkdir()
    for n in (1, 2):
        (d / "readings" / f"{n}.xd").write_text("", encoding="utf-8")
        (d / "readings" / f"{n}.json").write_text(json.dumps({"role": "reader", "pages": {k: "s" for k in RD.given(p)}}),
                                                  encoding="utf-8")
    PR.apply(tmp_path, {"issue": "1992-02-01", "puzzles": [PIN]})
    q = json.loads((d / "puzzle.json").read_text(encoding="utf-8"))
    assert q["state"] == "waiting" and [g["area"] for g in q["pages"] if g["role"] == "solution"] == [PIN["paired"]["box"]]


def test_a_recount_brings_a_kept_folders_link_confirmer_to_the_latest_decision():
    """The Tribune's six waiting folders named the agent who confirmed their clue link after the owner's word on it
    was recorded: count left them as they were. Now the label (and its doubt line) follows the latest decision;
    nothing else in the folder changes, and a link taken back is not a label."""
    from blitz.harvest import count as C
    agent = {"by": "Claude (Tribune Dec 1925 run, an agent)", "at": "2026-12-14T10:00:00Z"}
    owner = {"by": "Claude for the owner", "at": "2026-12-14T15:00:00Z"}
    def line(w):
        return f"link confirmed by {w['by']} {w['at'][:10]} over the failed checks below (issues/i/decisions.jsonl)"
    old = {"state": "waiting", "pages": [1], "located_by": {"link_confirmed": agent, "doubts": [line(agent), "clues: 40%"]},
           "log": []}
    new = {"located_by": {"link_confirmed": owner, "doubts": [line(owner), "clues: 41%"]}}
    assert C.relink(old, new)
    assert old["located_by"] == {"link_confirmed": owner, "doubts": [line(owner), "clues: 40%"]}
    assert old["state"] == "waiting" and old["pages"] == [1] and "Claude for the owner" in old["log"][-1]["says"]
    assert not C.relink(old, new)   # already so
    assert not C.relink(old, {"located_by": {"doubts": []}})   # taken back: not a label


def test_a_pin_already_in_place_sends_readings_made_on_another_key_back(tmp_path: Path):
    """The Tribune's 1925-12-04: its pin took (the 12-05 key) after it was read on 12-08's key, and both keys are leaf 0
    of a second scan (s2-leaf0000), so the page names agree. With the page cache the images are compared: the readings
    were made on another key, and the folder goes back to `located`."""
    from blitz.run import folder as F
    from blitz.run import read as RD
    from PIL import Image
    d, p = _shipped_folder(tmp_path)
    p["state"] = "waiting"
    p["pages"].append({"role": "solution", "scan": "k8", "leaf": 0, "area": [1, 1, 9, 9]})
    cache = tmp_path / "cache"
    for scan, colour in (("x", "white"), ("k8", "black"), ("k5", "gray")):
        (cache / scan).mkdir(parents=True)
        Image.new("RGB", (8, 8), colour).save(cache / scan / f"leaf{28 if scan == 'x' else 0:04d}.jpg")
    names = {RD.page_name(g, p["pages"]): F.sha(RD.image_of(cache, g)) for g in p["pages"]}
    p["pages"][-1] = {"role": "solution", "scan": "k5", "leaf": 0, "area": [1, 2, 3, 4], "area_from": "pinned in rules/pins.tsv",
                      "how": "pinned"}   # the pin, already in place
    (d / "puzzle.json").write_text(json.dumps(p), encoding="utf-8")
    (d / "readings").mkdir()
    for n in (1, 2):
        (d / "readings" / f"{n}.xd").write_text("", encoding="utf-8")
        (d / "readings" / f"{n}.json").write_text(json.dumps({"role": "reader", "pages": names}), encoding="utf-8")
    pin = {**PIN, "paired": {**PIN["paired"], "scan": "k5", "leaf": 0, "box": [1, 2, 3, 4], "how": "pinned"}}
    PR.apply(tmp_path, {"issue": "1992-02-01", "puzzles": [pin]})   # no cache: the names agree, it stands
    assert json.loads((d / "puzzle.json").read_text(encoding="utf-8"))["state"] == "waiting"
    PR.apply(tmp_path, {"issue": "1992-02-01", "puzzles": [pin]}, cache)
    q = json.loads((d / "puzzle.json").read_text(encoding="utf-8"))
    assert q["state"] == "located" and q["log"][-1]["says"].startswith("reading(s) 1, 2 made on other pages")
