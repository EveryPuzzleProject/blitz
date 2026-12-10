"""The audit of a batch (run/audit.py, rethink slice 6): a seeded draw of clue lines, every header of each puzzle drawn,
check-mode marks by the named auditor, the score and its bound."""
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
    out = AU.draw(repo, "b1", [PID], seed=7, lines=3, grids=1, auditor="Alex")
    s = F.load(repo / "batches", "b1.audit.json")
    assert out["changed"] and s["seed"] == 7 and s["seed_from"].startswith("chosen") and s["auditor"] == "Alex"
    assert s["drawn"]["lines"] == 3 and s["grids"] == [PID]
    a = F.load(d, "audit.json")
    clues = [v for v in a["values"] if v.startswith("clue:")]
    # every header of a drawn puzzle is an item (B section 2's 1 in 70 counts header errors)
    assert len(clues) == 3 and a["headers"] == ["header:Title", "header:Author", "header:Byline"]
    assert s["drawn"]["headers"] == 3 and s["drawn"]["items"] == 6 and a["grid"] is True and a["auditor"] == "Alex"
    again = F.load(repo / "batches", "b1.audit.json")
    assert AU.draw(repo, "b1", [PID], seed=7, lines=3, grids=1, auditor="Alex")["changed"] is False
    assert F.load(repo / "batches", "b1.audit.json") == again
    with pytest.raises(SystemExit):   # another seed after a draw: refused unless asked
        AU.draw(repo, "b1", [PID], seed=8, lines=3, grids=1, auditor="Alex")
    with pytest.raises(SystemExit):   # asked, but with no reason: refused
        AU.draw(repo, "b1", [PID], seed=8, lines=3, grids=1, auditor="Alex", again=True)
    # the same seed over the same population draws the same values
    (repo / "batches" / "b1.audit.json").unlink()
    AU.draw(repo, "b1", [PID], seed=7, lines=3, grids=1, auditor="Alex")
    assert [x["value"] for x in F.load(repo / "batches", "b1.audit.json")["lines"]] == [x["value"] for x in s["lines"]]


def test_a_redraw_derives_its_seed_and_records_what_it_replaces(tmp_path):
    repo, d = shipped(tmp_path)
    AU.draw(repo, "b1", [PID], seed=7, lines=3, grids=1, auditor="Alex")
    out = AU.draw(repo, "b1", [PID], lines=3, grids=1, auditor="Alex", again=True, why="headers added")
    s = F.load(repo / "batches", "b1.audit.json")
    assert s["seed"] == AU.derived_seed("b1", s["population"]["sha"]) == out["seed"] and s["seed_from"].startswith("derived")
    assert s["replaces"]["seed"] == 7 and s["replaces"]["why"] == "headers added"
    assert F.load(d, "audit.json")["seed"] == s["seed"]


def test_marks_score_by_fault_with_a_bound(tmp_path):
    repo, d = shipped(tmp_path)
    AU.draw(repo, "b1", [PID], seed=7, lines=3, grids=1, auditor="u1")   # a site mark counts by its account (u1), not its typed name
    vs = [v for v in F.load(d, "audit.json")["values"] if v.startswith("clue:")]
    C.take_in(d.parent, [shown_now(d, row(1, vs[0], "right", via="check")),
                         shown_now(d, row(2, vs[1], "wrong", via="check", note="[punctuation] a comma dropped")),
                         shown_now(d, row(3, "grid", "right", via="check")),
                         shown_now(d, row(4, "header:Title", "wrong", via="check", note="[header] the feature, not the title"))],
              "supabase:test")
    a = results.make(repo)["batches"][0]["audit"]
    assert a["lines"]["marked"] == 3 and a["lines"]["wrong"] == 2
    assert a["lines"]["by_fault"]["punctuation"] == 1 and a["lines"]["by_fault"]["header"] == 1
    assert a["clue_lines"]["marked"] == 2 and a["headers"]["wrong"] == 1
    assert a["grids"]["marked"] == 1 and a["grids"]["wrong"] == 0
    assert a["task"]["marks"] == 7 and a["task"]["left"] == 3 and "Right or Wrong" in a["task"]["says"]   # 6 items + the grid
    assert {w["value"] for w in a["wrong_lines"]} == {vs[1], "header:Title"} and a["puzzles"][0]["link"].endswith("&check=1")
    # the results page's progress: each puzzle's taken-in marks by value, and whose marks count, to add the recorded ones to
    assert a["puzzles"][0]["taken"] == {vs[0]: "right", vs[1]: "wrong", "grid": "right", "header:Title": "wrong"}
    assert a["whose"] == {"auditor": "u1", "names": [], "accounts": []} and "grid" in a["drawn_values"][PID]
    lo, hi = a["lines"]["bound95"]
    assert 0 < lo < 0.7 < hi <= 1


def test_only_the_auditors_marks_are_scored(tmp_path):
    repo, d = shipped(tmp_path)
    AU.draw(repo, "b1", [PID], seed=7, lines=3, grids=1, auditor="Owner")
    vs = [v for v in F.load(d, "audit.json")["values"] if v.startswith("clue:")]
    # a site row's person is "Pat": not the auditor, so the mark is shown apart and never scored
    C.take_in(d.parent, [shown_now(d, row(1, vs[0], "wrong", via="check", note="[words] x"))], "supabase:test")
    a = results.make(repo)["batches"][0]["audit"]
    assert a["lines"]["marked"] == 0 and a["others"]["marks"] == 1 and a["others"]["people"] == ["Pat"]
    assert results.make(repo)["batches"][0]["accuracy"]["audited_values"] == 0
    (repo / "batches" / "b1.audit.json").unlink()
    AU.draw(repo, "b1", [PID], seed=7, lines=3, grids=1, auditor="Pat")   # on the site a typed name is not enough
    assert results.make(repo)["batches"][0]["audit"]["lines"]["wrong"] == 0
    AU.add_name(repo, "b1", "u1", "test", account=True)
    assert results.make(repo)["batches"][0]["audit"]["lines"]["wrong"] == 1


def test_how_the_grids_were_checked_shows_with_their_result(tmp_path):
    repo, d = shipped(tmp_path)
    AU.draw(repo, "b1", [PID], seed=7, lines=3, grids=1, auditor="u1")
    C.take_in(d.parent, [shown_now(d, row(1, "grid", "right", via="check"))], "supabase:test")
    g = results.make(repo)["batches"][0]["audit"]["grids"]
    assert g["says"] == "0 wrong of 1 grids marked" and g["how"] is None and "of 1" in g["backed"]
    AU.add_how(repo, "b1", "grids", "spot check", "I spot checked", "the owner, test")
    g = results.make(repo)["batches"][0]["audit"]["grids"]
    assert g["how"]["method"] == "spot check" and g["how"]["said"] == "I spot checked"
    assert "on a spot check; not a letter-by-letter audit" in g["says"] and "not fully measured" in g["says"]
    with pytest.raises(SystemExit):
        AU.add_how(repo, "b1", "grids", "spot check", "", "no words")


def test_the_bound():
    lo, hi = AU.bound(0, 600)
    assert lo == 0 and abs(hi - 0.00613) < 0.0002   # the rule of three, about 3.7/600 two-sided
    lo, hi = AU.bound(9, 600)
    assert lo < 1 / 70 < hi


def test_a_local_audit_mark_counts_as_the_named_person_only_in_check_mode(tmp_path):
    repo, d = shipped(tmp_path)
    AU.draw(repo, "b1", [PID], seed=7, lines=3, grids=1, auditor="Alex")
    vs = [v for v in F.load(d, "audit.json")["values"] if v.startswith("clue:")]
    rows = [shown_now(d, row(1, vs[0], "right", via="check", who="Alex")), shown_now(d, row(2, vs[1], "typed", typed="X"))]
    C.take_in(d.parent, rows, "local:calls.jsonl", local_ok=True, person="Alex")
    got = {c["value"]: c for c in C.read(d)}
    assert got[vs[0]]["who"] == {"kind": "person", "name": "Alex", "account": "u1"} and got[vs[0]]["site"]["attested"]
    assert got[vs[1]]["who"]["kind"] == "local test"   # anything but an audit mark stays a test
    assert results.make(repo)["batches"][0]["audit"]["lines"]["marked"] == 1


def test_unnamed_local_marks_are_the_persons_only_once_attributed(tmp_path):
    repo, d = shipped(tmp_path)
    AU.draw(repo, "b1", [PID], seed=7, lines=3, grids=1, auditor="Alex")
    vs = [v for v in F.load(d, "audit.json")["values"] if v.startswith("clue:")]
    f = tmp_path / "calls.jsonl"
    rows = [shown_now(d, row(1, vs[0], "right", via="check", who="")), shown_now(d, row(2, vs[1], "right", via="check", who="")),
            shown_now(d, row(3, vs[2], "right", via="check"))]   # row 3 names Pat: never Alex's
    f.write_text("".join(__import__("json").dumps(r) + "\n" for r in rows), encoding="utf-8")
    before = f.read_text(encoding="utf-8")
    with pytest.raises(SystemExit):   # a row that names someone is not attributed
        C.attribute_local(f, [3], "Alex", "x")
    added = C.attribute_local(f, [1], "Alex", "made on the local server before the page asked for a name")
    assert f.read_text(encoding="utf-8").startswith(before) and added[0]["ids"] == [1] and added[0]["id"] == 4
    C.take_in(d.parent, C.local_rows(f), "local:calls.jsonl", local_ok=True, person="Alex")
    got = {c["value"]: c for c in C.read(d)}
    assert got[vs[0]]["who"]["kind"] == "person" and "attributed by row 4" in got[vs[0]]["site"]["attested"]
    assert vs[1] not in got and vs[2] not in got   # unnamed, or named someone else: left pending, never spent as a test
    assert results.make(repo)["batches"][0]["audit"]["lines"]["marked"] == 1


def test_a_mark_under_another_name_stays_pending_until_the_name_is_recorded(tmp_path):
    repo, d = shipped(tmp_path)
    AU.draw(repo, "b1", [PID], seed=7, lines=3, grids=1, auditor="oops6498")
    vs = [v for v in F.load(d, "audit.json")["values"] if v.startswith("clue:")]
    rows = [shown_now(d, row(1, vs[0], "wrong", via="check", who="alex", note="[words] x")),
            shown_now(d, row(2, vs[1], "right", via="check", who="oops6498"))]
    r = C.take_in(d.parent, rows, "local:calls.jsonl", local_ok=True, person="oops6498")
    assert [p[1] for p in r["pending"]] == [1] and vs[0] not in {c["value"] for c in C.read(d)}
    assert results.make(repo)["batches"][0]["audit"]["lines"]["marked"] == 1
    out = AU.add_name(repo, "b1", "alex", "the owner, via the PM session, 2026-12-08")
    s = F.load(repo / "batches", "b1.audit.json")
    assert out["changed"] and s["names"][0]["source"].startswith("the owner") and F.load(d, "audit.json")["names"] == s["names"]
    assert s["seed"] == 7 and AU.add_name(repo, "b1", "alex", "again")["changed"] is False
    r = C.take_in(d.parent, rows, "local:calls.jsonl", local_ok=True, person="oops6498")
    got = {c["value"]: c for c in C.read(d)}
    assert r["pending"] == [] and r["already"] == 1
    assert got[vs[0]]["who"]["name"] == "oops6498" and "made as alex" in got[vs[0]]["site"]["attested"]
    a = results.make(repo)["batches"][0]["audit"]
    assert a["lines"]["marked"] == 2 and a["lines"]["wrong"] == 1 and a["task"]["names"] == ["alex"]
    src = next(iter(a["taken_in"]))
    assert sorted(a["taken_in"][src]) == [1, 2] and vs[0] in a["drawn_values"][PID]


def test_take_calls_without_a_person_never_spends_a_check_mark(tmp_path):
    repo, d = shipped(tmp_path)
    AU.draw(repo, "b1", [PID], seed=7, lines=3, grids=1, auditor="oops6498")
    AU.add_name(repo, "b1", "alex", "the owner, via the PM session, 2026-12-08")
    vs = [v for v in F.load(d, "audit.json")["values"] if v.startswith("clue:")]
    rows = [shown_now(d, row(1, vs[0], "right", via="check", who="alex")),
            shown_now(d, row(2, vs[1], "right", via="check", who="oops6498")),
            shown_now(d, row(3, vs[2], "wrong", via="check", who="Pat", note="[words] x")),
            shown_now(d, row(4, "grid", "right", via="check", who=""))]
    r = C.take_in(d.parent, rows, "local:calls.jsonl", local_ok=True)   # no --person
    got = {c["value"]: c for c in C.read(d)}
    assert sorted(p[1] for p in r["pending"]) == [3, 4] and vs[2] not in got and "grid" not in got
    assert got[vs[0]]["who"]["name"] == got[vs[1]]["who"]["name"] == "oops6498" and got[vs[0]]["who"]["kind"] == "person"
    assert "as the audit sample's auditor" in got[vs[1]]["site"]["attested"] and "made as alex" in got[vs[0]]["site"]["attested"]
    assert results.make(repo)["batches"][0]["audit"]["lines"]["marked"] == 2
    # a puzzle with no audit: its check marks wait too
    (d / "audit.json").unlink()
    r = C.take_in(d.parent, [shown_now(d, row(5, vs[2], "right", via="check", who="alex"))], "local:calls.jsonl", local_ok=True)
    assert [p[1] for p in r["pending"]] == [5]
