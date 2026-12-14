"""An answer square read from the key's crop (xword-ocr record-reads, a `cell` read; the owner, 2026-12-13): the packet's
row passes check-format only as the record says it must be, its change matches the correction, and a square it changed is
credited at ship to its reader, not to the text review."""

from blitz.formats import check_cell_changes, check_supplied
from blitz.ship import READ_STAGE, READ_VIA, packet_edits

A, B = "Claude (blind square reader A, claude-opus-5-5)", "Claude (blind square reader B, claude-opus-5-5)"
BY = "Claude for the owner (PM, 2026-12-14: key-square reads)"


def _row(**kw):
    return {"kind": "corrected", "sourced": True, "sourced_by": "named", "from": "square r1c3, cut from answers.png",
            "box": [76, 0, 124, 44], "image": "answers.png", "by": BY, "agree": True, "key_read": "B", "was": "B",
            "readings": [{"text": "E", "by": A, "how": "square"}, {"text": "E", "by": B, "how": "square"}], "why": "read blind from the key's crop",
            "at": "2026-12-14T20:00:00Z", "says": "read from the crop above, twice blind, the same (E)", **kw}


def test_a_square_read_row_passes():
    assert check_supplied({"cell:r1c3": _row()}) == []
    assert check_supplied({"cell:r2c2": _row(kind="confirmed", readings=[{"text": "#", "by": A, "how": "square"}, {"text": "#", "by": B, "how": "square"}])}) == []


def test_a_square_read_row_that_says_the_wrong_thing_is_a_problem():
    for row in (_row(kind="supplied"), _row(image="page.jpg"), _row(sourced=False), _row(by=A),
                _row(readings=[{"text": "E", "by": A}, {"text": "F", "by": B}]),
                _row(readings=[{"text": "E", "by": A}, {"text": "E", "by": A}]),
                _row(readings=[{"text": "EE", "by": A}, {"text": "EE", "by": B}]),
                _row(readings=[{"text": "E", "by": A, "unsure": True}, {"text": "E", "by": B}]),
                _row(agree=False)):
        assert check_supplied({"cell:r1c3": row}), row


def test_cell_changes_must_match_the_correction_and_have_a_row():
    ch = [{"cell": "r1c3", "was": "B", "now": "E", "by": BY, "why": "w", "at": "2026-12-14T20:00:00Z"}]
    assert check_cell_changes({"cell_changes": ch, "corrections": {"cell:r1c3": "E"}, "supplied": {"cell:r1c3": _row()}}) == []
    assert check_cell_changes({"cell_changes": ch, "corrections": {"cell:r1c3": "B"}, "supplied": {"cell:r1c3": _row()}})
    assert check_cell_changes({"cell_changes": ch, "corrections": {"cell:r1c3": "E"}, "supplied": {}})
    assert check_cell_changes({"cell_changes": [{"cell": "A1"}]})


def test_a_square_a_read_changed_is_credited_to_its_reader():
    ocr = {"clues": {}, "lines": [], "answers": ["DUBT", "O#AE"]}
    review = {"reviewer_line": "AI reviewer · m", "corrections": {"cell:r1c3": "E", "cell:r2c4": "F"},
              "cell_changes": [{"cell": "r1c3", "was": "B", "now": "E", "by": BY, "why": "w", "at": "t"}]}
    by = {e["key"]: e for e in packet_edits(ocr, review)}
    assert (by["cell:r1c3"]["what"], by["cell:r1c3"]["before"], by["cell:r1c3"]["after"]) == ("key square", "B", "E")
    assert (by["cell:r1c3"]["by"], by["cell:r1c3"]["stage"], by["cell:r1c3"]["via"]) == (BY, READ_STAGE, READ_VIA)
    assert (by["cell:r2c4"]["by"], by["cell:r2c4"]["stage"]) == ("AI reviewer · m", "text review")


def test_a_square_read_row_says_what_the_readers_saw_and_how_each_read_it():
    ok = _row(kind="inferred", context="the square outlined, with its neighbours' print in view",
              readings=[{"text": "E", "by": A, "how": "square"}, {"text": "E", "by": B, "how": "word"}])
    assert check_supplied({"cell:r1c3": ok}) == []
    assert check_supplied({"cell:r1c3": {**ok, "context": ""}})
    assert check_supplied({"cell:r1c3": {**ok, "readings": [{"text": "E", "by": A, "how": "guess"}, ok["readings"][1]]}})


def test_a_square_changes_only_when_both_readers_read_it_in_the_square_itself():
    sq = [{"text": "E", "by": A, "how": "square"}, {"text": "E", "by": B, "how": "square"}]
    wd = [{"text": "E", "by": A, "how": "square"}, {"text": "E", "by": B, "how": "word"}]
    assert check_supplied({"cell:r1c3": _row(kind="corrected", readings=sq)}) == []
    assert check_supplied({"cell:r1c3": _row(kind="corrected", readings=wd)})
    assert check_supplied({"cell:r1c3": _row(kind="inferred", readings=wd)}) == []
    assert check_supplied({"cell:r1c3": _row(kind="inferred", readings=sq)})


def test_a_square_read_holds_what_the_square_holds():
    from blitz.formats import check_cell_reads_hold

    xd = "Title: t\n\n\nDUET\nO#AE\n\n\nA1. x ~ DUET\n"
    ok = {"supplied": {"cell:r1c3": _row()}, "corrections": {"cell:r1c3": "E"}}
    assert check_cell_reads_hold(ok, xd) == []
    assert check_cell_reads_hold({**ok, "corrections": {}}, xd)
    assert check_cell_reads_hold(ok, xd.replace("DUET\n", "DUBT\n"))
    conf = {"supplied": {"cell:r1c3": _row(kind="confirmed", was="E")}}
    assert check_cell_reads_hold(conf, xd) == []
    assert check_cell_reads_hold({"supplied": {"cell:r1c3": _row(kind="confirmed", was="B")}}, xd)
    assert check_supplied({"cell:r1c3": _row(square=[80, 0, 120, 40])}) == []
    assert check_supplied({"cell:r1c3": _row(square="r1c3")})


def test_the_xd_comparison_reads_a_real_packets_crlf_puzzle_xd():
    # a packet's puzzle.xd is written with CRLF (all 400 checked under blitz-work/runs, 2026-12-14): the grid must
    # still be found, so a read the xd doesn't hold is a problem either way
    from blitz.formats import check_cell_reads_hold

    lf = "Title: t\n\n\nDUBT\nO#AE\n\n\nA1. x ~ DUBT\n"
    bad = {"supplied": {"cell:r1c3": _row()}, "corrections": {"cell:r1c3": "E"}}
    assert check_cell_reads_hold(bad, lf)
    assert check_cell_reads_hold(bad, lf.replace("\n", "\r\n")) == check_cell_reads_hold(bad, lf)
    good = lf.replace("DUBT", "DUET").replace("\n", "\r\n")
    assert check_cell_reads_hold(bad, good) == []


def test_a_confirmation_taken_from_the_word_is_inferred_not_confirmed():
    wd = [{"text": "E", "by": A, "how": "square"}, {"text": "E", "by": B, "how": "word"}]
    none = [{"text": "E", "by": A}, {"text": "E", "by": B}]
    assert check_supplied({"cell:r1c3": _row(kind="confirmed", was="E", readings=wd)})
    assert check_supplied({"cell:r1c3": _row(kind="confirmed", was="E", readings=none)})
    assert check_supplied({"cell:r1c3": _row(kind="inferred", was="E", readings=wd)}) == []
