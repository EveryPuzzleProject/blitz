"""The audit of a batch (run/audit.py, rethink slice 6): a seeded draw, check-mode marks, the score and its bound."""
from __future__ import annotations

import pytest

from blitz.run import audit as AU, calls as C, folder as F, results, ship as SH
from test_calls import shown_now
from test_ship_folder import PID, repo_with_puzzle, row


def shipped(tmp_path):
    repo, d = repo_with_puzzle(tmp_path)
    (repo / "batches").mkdir()
    (repo / "batches" / "b1.tsv").write_text(f"pid\tadded\tby\tnote\n{PID}\t2026-12-07\tt\t\n", encoding="utf-8")
    SH.ship(d, repo, batch="b1", pub="tst")
    return repo, d


def test_the_draw_is_seeded_recorded_and_run_once(tmp_path):
    repo, d = shipped(tmp_path)
    out = AU.draw(repo, "b1", [PID], seed=7, lines=3, grids=1)
    s = F.load(repo / "batches", "b1.audit.json")
    assert out["changed"] and s["seed"] == 7 and s["drawn"]["lines"] == 3 and s["grids"] == [PID]
    a = F.load(d, "audit.json")
    assert len(a["values"]) == 3 and a["grid"] is True and all(v.startswith("clue:") for v in a["values"])
    again = F.load(repo / "batches", "b1.audit.json")
    assert AU.draw(repo, "b1", [PID], seed=7, lines=3, grids=1)["changed"] is False
    assert F.load(repo / "batches", "b1.audit.json") == again
    with pytest.raises(SystemExit):   # another seed after a draw: refused unless asked
        AU.draw(repo, "b1", [PID], seed=8, lines=3, grids=1)
    # the same seed over the same population draws the same values
    (repo / "batches" / "b1.audit.json").unlink()
    AU.draw(repo, "b1", [PID], seed=7, lines=3, grids=1)
    assert [x["value"] for x in F.load(repo / "batches", "b1.audit.json")["lines"]] == [x["value"] for x in s["lines"]]


def test_marks_score_by_fault_with_a_bound(tmp_path):
    repo, d = shipped(tmp_path)
    AU.draw(repo, "b1", [PID], seed=7, lines=3, grids=1)
    vs = F.load(d, "audit.json")["values"]
    C.take_in(d.parent, [shown_now(d, row(1, vs[0], "right", via="check")),
                         shown_now(d, row(2, vs[1], "wrong", via="check", note="[punctuation] a comma dropped")),
                         shown_now(d, row(3, "grid", "right", via="check"))], "supabase:test")
    a = results.make(repo)["batches"][0]["audit"]
    assert a["lines"]["marked"] == 2 and a["lines"]["wrong"] == 1 and a["lines"]["by_fault"]["punctuation"] == 1
    assert a["grids"]["marked"] == 1 and a["grids"]["wrong"] == 0
    assert a["wrong_lines"][0]["value"] == vs[1] and a["puzzles"][0]["link"].endswith("&check=1")
    lo, hi = a["lines"]["bound95"]
    assert 0 < lo < 0.5 < hi < 1


def test_the_bound():
    lo, hi = AU.bound(0, 600)
    assert lo == 0 and abs(hi - 0.00613) < 0.0002   # the rule of three, about 3.7/600 two-sided
    lo, hi = AU.bound(9, 600)
    assert lo < 1 / 70 < hi


def test_a_local_audit_mark_counts_as_the_named_person_only_in_check_mode(tmp_path):
    repo, d = shipped(tmp_path)
    AU.draw(repo, "b1", [PID], seed=7, lines=3, grids=1)
    vs = F.load(d, "audit.json")["values"]
    rows = [shown_now(d, row(1, vs[0], "right", via="check")), shown_now(d, row(2, vs[1], "typed", typed="X"))]
    C.take_in(d.parent, rows, "local:calls.jsonl", local_ok=True, person="Alex")
    got = {c["value"]: c for c in C.read(d)}
    assert got[vs[0]]["who"] == {"kind": "person", "name": "Alex", "account": "u1"} and got[vs[0]]["site"]["attested"]
    assert got[vs[1]]["who"]["kind"] == "local test"   # anything but an audit mark stays a test
    assert results.make(repo)["batches"][0]["audit"]["lines"]["marked"] == 1
