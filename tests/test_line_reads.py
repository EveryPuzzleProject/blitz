"""A printed line read again from its crop (xword-ocr record-reads, a `line` read; the owner, 2026-12-14: "Yes correct
ocr errors."): the packet keeps the line as read in ocr.json, its correction in review.json's corrections, the crop and
readings in supplied['line:B<n>'], each change in line_changes. check-format knows the row; ship takes the correction
into the shipped xd's printed block as a reading fix (case 1), credited to whoever recorded it, and a shipped puzzle the
reads alone change ships again on their own reason (`reread`), not under --reform."""

import json

from blitz.formats import check_line_changes, check_supplied
from blitz.ship import AGENT, PRINTED_HEAD, READING, line_reads, plan, provenance, read_records, undo_reads, write

from test_ship import CHECK
from test_ship_edits import AI_BY, BOTH, P, said, shipped, xd_of
from test_ship_rule_notes import NOTE, _ruled, _tree

READ_AS = "(Answers in tomorrow's Colleglan Classifieds)"
RIGHT = "(Answers in tomorrow's Collegian Classifieds)"
OWNER = 'Claude for the owner (the owner: "Yes correct ocr errors.", 2026-12-14)'
A, B, C = "Claude (blind crop reader A)", "Claude (blind crop reader B)", "Claude (blind crop reader C)"
WHY = 'the note line read blind from its crop (the owner, 2026-12-14: "Yes correct ocr errors.")'


def _row(readings=(RIGHT, RIGHT), **kw):
    rd = [{"text": t, "by": b} for t, b in zip(readings, (A, B, C))]
    row = {"kind": "corrected", "sourced": True, "sourced_by": "named", "from": "B1's crop", "box": [10, 20, 300, 60],
           "image": "page.jpg", "by": OWNER, "readings": rd, "agree": len(set(readings)) == 1, "why": WHY,
           "at": "2026-12-14T12:00:00Z", "says": "read from the crop above, twice blind, the same"}
    if len(set(readings)) > 1:
        row["decided"] = "2 of 3"
    return {**row, **kw}


def _review(n=1, was=READ_AS, now=RIGHT, **row):
    return {"corrections": {f"line:B{n}": now}, "supplied": {f"line:B{n}": _row(**row)},
            "line_changes": [{"line": f"B{n}", "was": was, "now": now, "by": OWNER, "why": WHY, "at": "2026-12-14T12:00:00Z"}]}


# ---- check-format ----

def test_a_line_read_row_passes_two_or_three_readings():
    assert check_supplied({"line:B1": _row()}) == []
    assert check_supplied({"line:B1": _row(readings=(RIGHT, RIGHT.replace("in", "In", 1), RIGHT))}) == []
    assert check_line_changes(_review()) == []


def test_a_line_read_row_that_says_the_wrong_thing_is_a_problem():
    bad = [_row(by=A),  # the recorder is a reader
           _row(agree=False),  # two the same, said to differ
           _row(readings=(RIGHT, READ_AS, RIGHT.replace("in", "In", 1))),  # three, none the same: nothing decided
           _row(sourced=False), _row(box=[1, 2]), _row(cut=""), _row(readings=(RIGHT,))]
    for row in bad:
        assert check_supplied({"line:B1": row}), row
    # a letters-only correction needs no added or dropped (a clue's corrected row does)
    assert check_supplied({"clue:A1": {**_row(), "sourced_by": "named"}}) != []


def test_line_changes_must_match_the_correction_and_have_a_row():
    rv = _review()
    rv["corrections"]["line:B1"] = "something else"
    assert "isn't that" in check_line_changes(rv)[0][1]
    rv = _review()
    del rv["supplied"]
    assert "no supplied" in check_line_changes(rv)[0][1]


# ---- ship: the pieces ----

def test_line_reads_take_the_first_was_and_the_last_now():
    rv = _review()
    rv["line_changes"].append({"line": "B1", "was": RIGHT, "now": RIGHT + ".", "by": OWNER, "why": WHY, "at": "x"})
    rv["corrections"]["line:B1"] = RIGHT + "."
    (r,) = line_reads(rv)
    assert (r["was"], r["now"]) == (READ_AS, RIGHT + ".")
    rv["corrections"]["line:B1"] = "a reviewer's own text"  # a later correction by anything else is that thing's
    assert line_reads(rv) == []


def test_a_read_record_only_where_the_shipped_block_takes_it():
    packet = "Title: x\n\n\nAB\n\n\nA1. x ~ AB\n"
    shipped_xd = packet + f"\n\n{PRINTED_HEAD}\n{RIGHT}\n"
    (h,) = read_records(_review(), packet, shipped_xd, "p")
    assert (h["key"], h["class"], h["before"], h["after"], h["by"]) == ("line:B1", READING, READ_AS, RIGHT, OWNER)
    assert h["evidence"]["box"] == [10, 20, 300, 60] and len(h["evidence"]["readings"]) == 2
    assert read_records(_review(), shipped_xd, shipped_xd, "p") == []  # the packet's xd holds it: in its version
    assert read_records(_review(), packet, packet, "p") == []  # the shipped xd doesn't take it
    assert read_records(_review(), packet, shipped_xd, "p", {"line:B1"}) == []  # a Ready's own edit records it


def test_undo_reads_puts_the_line_back():
    xd = f"Title: x\n\n\nAB\n\n\nA1. x ~ AB\n\n\n{PRINTED_HEAD}\nby someone\n{RIGHT}\n"
    back, undone = undo_reads(xd, _review())
    assert back == xd.replace(RIGHT, READ_AS) and [r["key"] for r in undone] == ["line:B1"]
    assert undo_reads(xd.replace(RIGHT, READ_AS), _review()) == (xd.replace(RIGHT, READ_AS), [])


# ---- ship: a shipped puzzle ----

def _note_shipped(tmp_path):
    """A shipped puzzle whose shipped xd carries the rule's note as the OCR read it (re-shipped with --reform)."""
    repo, proofs, p = shipped(tmp_path, said(AI_BY, AGENT, {}), CHECK)
    write(repo, p, "2026-11-16")
    _ruled(proofs)
    f = proofs / P / "ocr.json"
    ocr = json.loads(f.read_text(encoding="utf-8"))
    ocr["lines"][0]["text"] = READ_AS
    f.write_text(json.dumps(ocr), encoding="utf-8")
    write(repo, plan(repo, proofs, BOTH, "b", reform=True), "2026-12-13")
    assert f"{PRINTED_HEAD}\n{READ_AS}\n" in xd_of(repo)
    return repo, proofs


def _record_read(proofs):
    f = proofs / P / "review.json"
    rv = json.loads(f.read_text(encoding="utf-8"))
    rv.update({k: {**rv.get(k, {}), **v} if isinstance(v, dict) else v for k, v in _review().items()})
    f.write_text(json.dumps(rv), encoding="utf-8")


def test_a_shipped_note_read_again_ships_again_on_its_own_reason_with_its_record(tmp_path):
    repo, proofs = _note_shipped(tmp_path)
    packet_xd = (proofs / P / "puzzle.xd").read_bytes()
    _record_read(proofs)
    p = plan(repo, proofs, BOTH, "b")  # no --reform: a reading fix is not a rule's
    (row,) = [r for r in p["rows"] if r["pid"] == P]
    assert row["status"] == "shippable" and "reform" not in row
    assert "shipped again: printed line(s) read again from the crop and corrected: B1" in row["why"] and OWNER in row["why"]
    write(repo, p, "2026-12-14")
    xd = xd_of(repo)
    assert f"{PRINTED_HEAD}\n{RIGHT}\n" in xd and READ_AS not in xd
    assert (proofs / P / "puzzle.xd").read_bytes() == packet_xd  # the packet, and its version, as they were
    last = provenance(repo)[-1]
    assert last["reread"]["lines"] == [{"key": "line:B1", "was": READ_AS, "now": RIGHT, "by": OWNER, "at": "2026-12-14T12:00:00Z"}]
    assert last["reread"]["was"]
    # the earlier row's record of what the rules gave (its --reform) is carried, so the standing row keeps it
    assert last["reform"]["carried"]["from"] == "2026-12-13" and last["reform"]["notes"][0]["text"] == RIGHT
    rows = [json.loads(ln) for ln in (repo / "provenance.jsonl").read_text(encoding="utf-8").splitlines() if ln.strip()]
    assert last["reform"]["was"] == rows[-2]["reform"]["was"]
    (h,) = [h for h in last["edits"]["records"] if h["key"] == "line:B1"]
    assert (h["class"], h["before"], h["after"], h["by"], h["stage"]) == (READING, READ_AS, RIGHT, OWNER, "read from the crop")
    assert "AI" not in h["by"] and h["evidence"]["readings"][0]["by"] == A

    # shipped twice with nothing changed: nothing written
    done = _tree(repo)
    p = plan(repo, proofs, BOTH, "b")
    assert [r["status"] for r in p["rows"] if r["pid"] == P] == ["shipped"]
    write(repo, p, "2026-12-15")
    assert _tree(repo) == done


def test_a_read_on_a_note_a_rule_has_yet_to_place_waits_for_reform_with_it(tmp_path):
    repo, proofs, p = shipped(tmp_path, said(AI_BY, AGENT, {}), CHECK)
    write(repo, p, "2026-11-16")
    first = xd_of(repo)
    _ruled(proofs)
    f = proofs / P / "ocr.json"
    ocr = json.loads(f.read_text(encoding="utf-8"))
    ocr["lines"][0]["text"] = READ_AS
    f.write_text(json.dumps(ocr), encoding="utf-8")
    _record_read(proofs)
    p = plan(repo, proofs, BOTH, "b")
    (row,) = [r for r in p["rows"] if r["pid"] == P]
    assert row["status"] == "shipped" and row["reform"]["pending"]
    write(repo, p, "2026-12-14")
    assert xd_of(repo) == first
    p = plan(repo, proofs, BOTH, "b", reform=True)
    (row,) = [r for r in p["rows"] if r["pid"] == P]
    assert row["status"] == "shippable" and "(--reform)" in row["why"] and "read again from the crop" in row["why"]
    write(repo, p, "2026-12-14")
    assert f"{PRINTED_HEAD}\n{RIGHT}\n" in xd_of(repo)
    last = provenance(repo)[-1]
    assert last["reform"] and last["reread"]["lines"][0]["now"] == RIGHT
    assert NOTE["label"] == "instructions"


# ---- doubts (xword-ocr #111; the PM, 2026-12-14: a case-only change on a letter the readers doubted is not made) ----

KEPT = {"words": [{"word": "in", "read": ["in", "In", "In"]}], "by": "Claude (PM), 2026-12-14",
        "why": "in this face the i of 'in' prints like an I: the print can't decide its case"}


def _doubting(texts, unsure):
    return [{"text": t, "by": b, "doubts": "the i has lost its dot", **({"unsure_of": u} if u else {})}
            for t, b, u in zip(texts, (A, B, C), unsure)]


def test_a_kept_case_row_is_the_same_apart_from_the_doubted_case():
    up = RIGHT.replace(" in ", " In ")
    rd = _doubting((RIGHT, up, up), ([{"word": "in", "what": "case"}], [{"word": "In", "what": "case"}], []))
    row = {**_row(), "readings": rd, "agree": True, "kind": "confirmed", "kept_case": KEPT}
    assert check_supplied({"line:B1": row}) == []
    assert check_supplied({"line:B1": {**row, "kept_case": None} | {"kept_case": {"words": []}}})  # its shape
    no_kept = {k: v for k, v in row.items() if k != "kept_case"}
    assert check_supplied({"line:B1": no_kept})  # without it the readings differ: agree is wrong


def test_a_row_with_a_letter_doubt_is_a_problem():
    rd = _doubting(("(answers on page 6)", "(answers on page 6)"), ([], [{"word": "6", "what": "letter"}]))
    assert "settles nothing" in check_supplied({"line:B1": {**_row(), "readings": rd}})[0][1]


def test_ship_records_a_kept_case_in_the_reads_evidence():
    rv = _review()
    rv["supplied"]["line:B1"]["kept_case"] = KEPT
    (r,) = read_records(rv, "Title: T\n\n\nAB\n\n\nA1. x ~ AB\n", f"Title: T\n\n\nAB\n\n\nA1. x ~ AB\n\n\n{PRINTED_HEAD}\n{RIGHT}\n", P, [])
    assert r["evidence"]["kept_case"] == KEPT and r["evidence"]["box"] == [10, 20, 300, 60]
