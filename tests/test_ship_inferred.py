"""A key letter illegible in the print ships as its crossing words give it, said in the xd's notes, with an edit record
of its own (class "inferred from the words"), and on the list to return to (owner, 2026-12-14, "yes go ahead with the
three-part solution for conflicts", part ii; xword-ocr records the square under review.json's `illegible`)."""

import json

from blitz.ship import INFERRED, INFERRED_HEAD, inferred_list, plan, provenance, write
from test_ship_edits import BOTH, P, PERSON, SITE, said, shipped, xd_of

NOTE = ("The answer key's square R2C2 is illegible in the print (three blind readers: ? in the square, B in the square, "
        "? in the square); its letter D is inferred from the crossing words A3 and D2, not read.")


def _illegible(repo, proofs, letter="D"):
    rv = proofs / P / "review.json"
    cur = json.loads(rv.read_text(encoding="utf-8")) if rv.exists() else {}
    cur["illegible"] = {"cell:r2c2": {"letter": letter, "was": "B", "by": "Claude (Collegian batch manager)", "at": "2026-12-14T23:00:00Z",
                                      "image": "answers.png", "box": [0, 0, 120, 120], "words": {"A3": "CDE", "D2": "BDF"}, "fits": [letter],
                                      "readings": [{"text": "?", "by": "A", "how": "square"}, {"text": "B", "by": "B", "how": "square"},
                                                   {"text": "?", "by": "C", "how": "square"}], "note": NOTE}}
    rv.write_text(json.dumps(cur), encoding="utf-8")
    return plan(repo, proofs, BOTH, "b")


def test_an_inferred_key_letter_ships_with_its_note_its_record_and_on_the_list(tmp_path):
    repo, proofs, _ = shipped(tmp_path, said(PERSON, SITE, {}))
    p = _illegible(repo, proofs)
    write(repo, p, "2026-12-14")
    xd = xd_of(repo)
    assert INFERRED_HEAD in xd and NOTE[:-1] in xd and "No person has confirmed it." in xd
    [h] = [h for h in provenance(repo)[0]["edits"]["records"] if h["class"] == INFERRED]
    assert (h["key"], h["before"], h["after"], h["what"]) == ("cell:r2c2", "B", "D", "key square")
    assert h["evidence"]["proof"].endswith(f"?p={P}&k=cell:r2c2") and len(h["evidence"]["readings"]) == 3
    [x] = inferred_list(repo)
    assert (x["pid"], x["key"], x["letter"], x["words"]) == (P, "cell:r2c2", "D", {"A3": "CDE", "D2": "BDF"})


def test_a_square_whose_shipped_letter_is_another_says_nothing(tmp_path):
    repo, proofs, _ = shipped(tmp_path, said(PERSON, SITE, {}))
    p = _illegible(repo, proofs, letter="Q")   # the xd has D there: not this inference's letter
    write(repo, p, "2026-12-14")
    assert INFERRED_HEAD not in xd_of(repo) and inferred_list(repo) == []


def test_the_proof_page_shows_the_block():
    from pathlib import Path
    page = (Path(__file__).resolve().parents[1] / "src" / "blitz" / "proof.html").read_text(encoding="utf-8")
    assert "xdnote-inferred" in page and ".inferred || []" in page


def _rd(by, text, how="square"):
    return {"text": text, "by": by, "how": how}


def test_check_format_takes_a_two_of_three_read_and_an_illegible_row():
    from blitz.formats import check_cell_read, check_cell_changes, check_illegible
    row = {"kind": "corrected", "says": "s", "sourced": True, "sourced_by": "named", "box": [0, 0, 120, 120], "image": "answers.png",
           "by": "rec", "readings": [_rd("A", "E"), _rd("B", "B"), _rd("C", "E")], "decided": "2 of 3", "text": "E", "agree": False,
           "key_read": "B", "was": "B"}
    assert [m for lvl, m in check_cell_read("x", row) if lvl == "problem"] == []
    assert check_cell_read("x", {**row, "readings": [_rd("A", "E"), _rd("B", "B"), _rd("C", "E", "word")]})  # one in the square
    ill = {"image": "answers.png", "box": [0, 0, 120, 120], "readings": [_rd("A", "?"), _rd("B", "B", "word"), _rd("C", "?")],
           "letter": "D", "words": {"A3": "CDE"}, "fits": ["D"], "note": "n", "by": "rec", "at": "t", "was": "B"}
    xd = "Title: T\n\n\nAB#\nCDE\n#FG\n\n\nA1. x ~ AB\n"
    rv = {"illegible": {"cell:r2c2": ill}, "corrections": {"cell:r2c2": "D"},
          "cell_changes": [{"cell": "r2c2", "was": "B", "now": "D", "by": "rec", "why": "w", "at": "t"}]}
    assert check_illegible(rv, xd) == [] and check_cell_changes(rv) == []
    assert check_illegible({"illegible": {"cell:r2c2": {**ill, "letter": "Q"}}}, xd)          # the xd doesn't have it
    conflict = {**ill, "readings": [_rd("A", "?"), _rd("B", "N"), _rd("C", "?")]}
    assert check_illegible({"illegible": {"cell:r2c2": conflict}}, xd)                        # inferred over a reading
    assert check_illegible({"illegible": {"cell:r2c2": {**conflict, "letter": None, "word_letter": "D", "against": [_rd("B", "N")]}}}) == []
    two = {**ill, "readings": [_rd("A", "B"), _rd("B", "B"), _rd("C", "?")]}
    assert check_illegible({"illegible": {"cell:r2c2": two}})                                 # two alike: a reading


def test_the_proof_page_draws_illegible_squares_and_three_readings():
    from pathlib import Path
    page = (Path(__file__).resolve().parents[1] / "src" / "blitz" / "proof.html").read_text(encoding="utf-8")
    assert "illegibleRows()" in page and "rev.illegible" in page and "A conflict for a person" in page
    assert "const readLetter = v => String(v.text ||" in page


def test_a_shipped_puzzle_takes_the_note_only_with_reform_and_says_why(tmp_path):
    """blitz #228 review, must-fix 1: an already-shipped puzzle whose packet gains an illegible row isn't rewritten by
    the next ship --write; it stays as shipped and says what --reform would do. With --reform it ships again, the
    reason in its provenance row (`inferred_added`, and the reform's why)."""
    repo, proofs, p = shipped(tmp_path, said(PERSON, SITE, {}))
    write(repo, p, "2026-12-13")
    first, was = xd_of(repo), provenance(repo)[0]["xd"]
    p = _illegible(repo, proofs)
    [row] = [r for r in p["rows"] if r["pid"] == P]
    assert row["status"] == "shipped" and row["reform"]["pending"] and "ship with --reform" in row["why"]
    assert INFERRED_HEAD in row["reform"]["why"] and "R2C2" in row["reform"]["why"]
    assert row["reform"]["inferred"] == ["cell:r2c2"] and "inferred" not in row   # what ships is the shipped xd
    assert not [h for h in p["passing"][P]["edit_records"] if h["class"] == INFERRED]
    write(repo, p, "2026-12-14")
    assert xd_of(repo) == first and len(provenance(repo)) == 1     # nothing re-shipped without --reform
    p = plan(repo, proofs, BOTH, "b", reform=True)
    [row] = [r for r in p["rows"] if r["pid"] == P]
    assert row["status"] == "shippable" and "shipped again (--reform)" in row["why"]
    write(repo, p, "2026-12-15")
    assert INFERRED_HEAD in xd_of(repo) and xd_of(repo).startswith(first.rstrip("\n"))
    last = provenance(repo)[-1]
    assert last["inferred_added"]["keys"] == ["cell:r2c2"] and last["inferred_added"]["reform"]
    assert "reform" not in last                                        # no rule changed it: the note has its own record
    assert last["inferred_added"]["was"] == was and last["xd"] != was
    p = plan(repo, proofs, BOTH, "b")                                  # shipped with the note: nothing new
    [row] = [r for r in p["rows"] if r["pid"] == P]
    assert row["status"] == "shipped" and "reform" not in row


def test_a_rules_note_already_shipped_isnt_named_again_and_its_record_is_carried(tmp_path):
    """The Collegian's case (1980-05-15, scratch check of #228): the rule's printed note is in the shipped xd already
    (a --reform ship); the inferred note is all that's new, and all the reason names."""
    from blitz.ship import AGENT
    from test_ship import CHECK
    from test_ship_edits import AI_BY
    from test_ship_rule_notes import NOTE as RULE_NOTE, _ruled
    repo, proofs, p = shipped(tmp_path, said(AI_BY, AGENT, {}), CHECK)
    write(repo, p, "2026-11-16")
    _ruled(proofs)
    write(repo, plan(repo, proofs, BOTH, "b", reform=True), "2026-12-13")
    p = _illegible(repo, proofs)
    [row] = [r for r in p["rows"] if r["pid"] == P]
    assert row["status"] == "shipped" and row["reform"]["pending"] and RULE_NOTE["text"] not in row["reform"]["why"]
    write(repo, plan(repo, proofs, BOTH, "b", reform=True), "2026-12-15")
    last = provenance(repo)[-1]
    assert last["inferred_added"]["reform"] and last["reform"]["carried"]["from"] == "2026-12-13"
    assert RULE_NOTE["text"] in xd_of(repo) and INFERRED_HEAD in xd_of(repo)


def test_a_second_square_on_a_shipped_note_waits_for_reform_and_names_only_itself(tmp_path):
    """blitz #228 review: a puzzle shipped with the note for R2C2 that gains R1C1 changes the note: that too waits for
    --reform, and the reason names only the new square."""
    repo, proofs, p = shipped(tmp_path, said(PERSON, SITE, {}))
    write(repo, p, "2026-12-13")
    _illegible(repo, proofs)
    write(repo, plan(repo, proofs, BOTH, "b", reform=True), "2026-12-14")
    first, rows = xd_of(repo), len(provenance(repo))
    rv = proofs / P / "review.json"
    cur = json.loads(rv.read_text(encoding="utf-8"))
    cur["illegible"]["cell:r1c1"] = {**cur["illegible"]["cell:r2c2"], "letter": "A", "was": "A", "words": {"A1": "AB", "D1": "AC"},
                                     "fits": ["A"], "note": "The answer key's square R1C1 is illegible in the print; its letter A is "
                                     "inferred from the crossing words A1 and D1, not read."}
    rv.write_text(json.dumps(cur), encoding="utf-8")
    p = plan(repo, proofs, BOTH, "b")
    [row] = [r for r in p["rows"] if r["pid"] == P]
    assert row["status"] == "shipped" and row["reform"]["inferred"] == ["cell:r1c1"]
    assert "R1C1" in row["reform"]["why"] and "R2C2" not in row["reform"]["why"] and "said in its" in row["reform"]["why"]
    assert [h["key"] for h in row["inferred"]] == ["cell:r2c2"]                 # the shipped note's square, as shipped
    write(repo, p, "2026-12-15")
    assert xd_of(repo) == first and len(provenance(repo)) == rows              # nothing re-shipped without --reform
    write(repo, plan(repo, proofs, BOTH, "b", reform=True), "2026-12-16")
    last = provenance(repo)[-1]
    assert last["inferred_added"]["keys"] == ["cell:r1c1"] and "R1C1" in xd_of(repo) and "R2C2" in xd_of(repo)
