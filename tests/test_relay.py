"""A person's call relayed from chat (calls.relay, blitz puzzle record-call): the same calls.jsonl line the call page
makes, the person's words as its note; a reading call on the grid overrules a reader's shape doubt."""
from blitz.run import calls as C, checks, compare, decide
from blitz.run import folder as F
from test_run import ALL, CLUES, GRID, HEAD, make, run_all, tight_trace

SRC = "owner, in chat with the PM session, 2026-12-08"


def test_a_relayed_reading_call_settles_a_clue_with_no_box(tmp_path):
    d = make(tmp_path, HEAD + GRID + CLUES, HEAD + GRID + CLUES)
    assert run_all(d, ["clue:A1", "clue:A3", "clue:D1"])["decision"] == "wait"   # D2 has no box
    r = C.relay(d, "clue:D2", "reading", "oops6498", SRC, "D2 looks fine to me.")
    assert r["taken"] == {"p1": 1} and not r["refused"]
    c = C.read(d)[-1]
    assert c["who"] == {"kind": "person", "name": "oops6498", "account": "oops6498"} and c["settles"] is True
    assert c["why"] == "D2 looks fine to me." and c["site"]["source"] == "relayed:" + SRC and SRC in c["site"]["attested"]
    assert c["how"] == "relayed" and c["crop"]["tightness"].startswith("none: relayed")   # no crop was looked at
    out = decide.run(d)
    assert out["decision"] == "ship" and "clue:D2" in out["called_by_person"]
    # a second relayed call from the same source gets the next id, not a duplicate refusal
    assert C.relay(d, "clue:D2", "reading", "oops6498", SRC, "again")["taken"] == {"p1": 1}


def test_a_reading_call_on_the_grid_overrules_a_shape_doubt_and_a_wrong_mark_undoes_it(tmp_path):
    d = make(tmp_path, HEAD + GRID + CLUES, HEAD + GRID + CLUES, "shape\t\tlikely\tsight\t\tacross slots hold no words\n")
    compare.run(d)
    tight_trace(d, ALL)
    checks.run(d)
    assert decide.run(d)["decision"] == "hold"
    C.relay(d, "grid", "reading", "oops6498", SRC, "a valid puzzle, just odd.")
    out = decide.run(d)
    assert out["decision"] == "ship" and out["shape_overruled"]["by"] == "oops6498"
    assert out["shape_overruled"]["why"] == "a valid puzzle, just odd." and not out["held"]
    # the page's own buttons undo it: a later wrong mark on the grid stands over the reading call
    C.relay(d, "grid", "wrong", "oops6498", SRC, "no, it is not")
    assert decide.run(d)["decision"] == "hold"
    assert F.load(d, "puzzle.json")["state"] == "held"


def test_the_ship_queue_says_what_to_decide():
    from blitz.run import results as RS
    assert "Both readings" in RS.ask_of("no box on the page")
    assert "overrules the hold" in RS.ask_of("held: shape: reading 2: gimmick")
    assert "No button" in RS.ask_of("check headers-present: no Author")
    assert "The same page as" in RS.ask_of("counted, not located: repeat unchecked: the map says it repeats s0-L048-g1")
    assert "guessed" in RS.ask_of("reading 2 guessed “X” (faint)")
    assert "guessed" not in RS.ask_of("reading 2's doubts.tsv names clue:A9, not in the reading")


def test_a_section_head_is_not_a_feature_by_the_publications_rule(tmp_path):
    import json
    from blitz.run import ship as SH
    head = "Title: Tiny\nFeature: Pencilwise\nAuthor: Ann Bee\nByline: by Ann Bee\n\n\n"
    d = make(tmp_path, head + GRID + CLUES, head + GRID + CLUES)
    out = run_all(d)
    assert out["decision"] == "ship" and "Feature: Pencilwise" in (d / "transcription.xd").read_text(encoding="utf-8")
    # an audit's wrong mark on the Feature waits for a person
    C.relay(d, "header:Feature", "wrong", "oops6498", SRC, "a section name, not a feature")
    assert decide.run(d)["decision"] == "wait"
    # the rule, added later, makes the decision stale-by-input and answers the mark: Feature is left out, with a note
    (tmp_path / "rules").mkdir()
    (tmp_path / "rules" / "run.json").write_text(json.dumps({"not_features": [
        {"name": "pencilwise", "why": "the magazine's section name", "source": "the owner, test"}]}), encoding="utf-8")
    out = decide.run(d)
    t = (d / "transcription.xd").read_text(encoding="utf-8")
    assert out["decision"] == "ship" and out["rule_applied"][0]["said"] == "Pencilwise" and "Feature:" not in t
    assert "Publication rule: Feature “Pencilwise” left out: the magazine's section name" in t
    assert "Publication rule" not in SH.without_provenance(t) and "../../rules/run.json" in out["inputs"]
    # the provenance row records the rule decide applied
    row = SH.provenance_row(d, F.load(d, "puzzle.json"), "x2000-01-01", "b1", SH.without_provenance(t), "2000-01-01T00:00:00Z", {}, [])
    assert row["rules_applied"][0]["rule"] == "not_features" and row["rules_applied"][0]["name"] == "pencilwise"
    # a Feature that only contains the name is kept
    assert decide.section_feature({"Feature": "Pencilwise Specials"}, {"not_features": [{"name": "Pencilwise"}]}) is None
