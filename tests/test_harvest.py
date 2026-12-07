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

