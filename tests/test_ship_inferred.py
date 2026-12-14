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
