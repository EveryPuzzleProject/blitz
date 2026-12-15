"""Squares to settle (src/blitz/settle.py, formats/settle-squares.md): the list records only what packets and the
publication repo record; the page's answers come into the ledger as square: records; the owner's settles."""
import hashlib
import json

import pytest

from blitz import settle
from blitz.work import Stop

READ_AT = "2026-12-14T21:06:02Z"
A, B = "Claude (blind square reader A, claude-opus-5-5)", "Claude (blind square reader B, claude-opus-5-5)"
XD = "Title: T\nDate: 1979-04-10\n\n\nCAT\nOKE\nWED\n\n\nA1. Feline ~ CAT\nA4. Mineral ~ OKE\nA5. Married ~ WED\n\n" \
     "D1. Bovine ~ COW\nD2. Exist ~ AKE\nD3. Ted ~ TED\n"
PID = "pub1979-04-10-L001"


def cell_read(letters=("K", "K"), how=("square", "square"), at=READ_AT, was="E", key_read="E"):
    return {"kind": "corrected", "sourced": True, "box": [0, 0, 120, 120], "square": [40, 40, 80, 80], "image": "answers.png",
            "by": "Claude for the owner", "readings": [{"text": t, "by": b, "how": h} for t, b, h in zip(letters, (A, B), how)],
            "agree": len(set(letters)) == 1, "key_read": key_read, "was": was, "at": at, "context": "neighbours in view"}


def packet(root, pid=PID, cells=None, findings=None, xd=XD):
    d = root / "packets" / pid
    d.mkdir(parents=True)
    (d / "puzzle.xd").write_bytes(xd.replace("\n", "\r\n").encode("utf-8"))   # a packet's xd has CRLF line ends
    (d / "answers.png").write_bytes(b"png")
    rev = {"xd_fp": "95c4defc7f68", "supplied": {f"cell:{k}": v for k, v in (cells or {}).items()},
           "findings": findings if findings is not None else
           [{"n": 1, "target": "A4", "kind": "key-misread", "read": "OEE", "suggest": "ORE", "why": "'Mineral'; crossing D2 ARE",
             "source": "AI reviewer", "status": "key read again since", "cells": []}],
           "cell_changes": [{"cell": "r2c2", "was": "E", "now": "K", "by": "Claude for the owner", "at": READ_AT}]}
    (d / "review.json").write_text(json.dumps(rev), encoding="utf-8")
    return d


def repo(root, published=None, sha_ok=True):
    r = root / "pub"
    (r / "fixes").mkdir(parents=True)
    (r / "fixes" / "ship-rule.json").write_text(json.dumps({"owner": ["oops6498"], "owner_ids": ["u-oops6498"]}), encoding="utf-8")
    rows = ["xdid\tstatus\tedition\tedition_sha256\tshipped_at\tproof_url"]
    if published:
        (r / "edition").mkdir()
        f = r / "edition" / "pub1979-04-10.xd"
        f.write_text(published, encoding="utf-8")
        sha = hashlib.sha256(f.read_bytes()).hexdigest() if sha_ok else "0" * 64
        rows.append(f"pub1979-04-10\tpublished\tedition/pub1979-04-10.xd\t{sha}\t2026-12-13\thttps://x/review/?p={PID}")
    (r / "shipped.tsv").write_text("\n".join(rows) + "\n", encoding="utf-8")
    return r


def build(tmp_path, **kw):
    return settle.build(tmp_path / "packets", "pub", tmp_path / "pub", batch="b1", out=tmp_path / "list.json", **kw)


def test_a_read_the_crossings_disagree_with_is_listed_with_each_letters_source(tmp_path):
    packet(tmp_path, cells={"r2c2": cell_read()})
    repo(tmp_path)
    res = build(tmp_path)
    assert res["format"] == settle.FORMAT and res["counts"] == {"squares": 1, "puzzles": 1, "published": 0}
    s = res["squares"][0]
    assert (s["pid"], s["cell"], s["read"]["letter"], s["read"]["at"], s["now"]) == (PID, "r2c2", "K", READ_AT, "K")
    cands = {c["letter"]: c for c in s["candidates"]}
    assert [f["source"] for f in cands["K"]["from"]] == ["blind readers"]
    assert [f["source"] for f in cands["E"]["from"]] == ["key reader"]
    assert [f["source"] for f in cands["R"]["from"]] == ["AI review"]
    assert cands["R"]["words"] == {"A4": "ORE", "D2": "ARE"} and cands["K"]["words"] == {"A4": "OKE", "D2": "AKE"}
    assert s["across"]["clue"] == "Mineral" and s["down"]["i"] == 1
    assert s["proof"].endswith(f"?p={PID}&k=cell:r2c2") and s["box"] == [0, 0, 120, 120]
    assert all(f["cites"] for c in s["candidates"] for f in c["from"])   # every letter names the record it came from
    assert json.loads((tmp_path / "list.json").read_text(encoding="utf-8"))["squares"][0]["cell"] == "r2c2"


@pytest.mark.parametrize("read, why", [
    (cell_read(letters=("K", "H")), "did not agree"),
    (cell_read(how=("square", "word")), "inferred"),
])
def test_split_and_inferred_reads_are_not_squares_to_settle(tmp_path, read, why):
    packet(tmp_path, cells={"r2c2": read})
    repo(tmp_path)
    res = build(tmp_path)
    assert res["squares"] == [] and why in res["left_out"][0]


def test_a_read_nothing_else_disagrees_with_is_not_listed(tmp_path):
    packet(tmp_path, cells={"r2c2": cell_read()}, findings=[])   # only the key reader differs: an OCR misread, settled
    repo(tmp_path)
    assert build(tmp_path)["squares"] == []


def test_the_published_letter_counts_only_from_the_copy_shipped_tsv_records(tmp_path):
    packet(tmp_path, cells={"r2c2": cell_read()}, findings=[])
    repo(tmp_path, published=XD.replace("OKE", "ORE"))
    s = build(tmp_path)["squares"][0]
    assert s["published"] is True
    pub = next(c for c in s["candidates"] if c["letter"] == "R")["from"][0]
    assert pub["source"] == "published" and pub["cites"] == "edition/pub1979-04-10.xd"

    other = tmp_path / "x"
    packet(other, cells={"r2c2": cell_read()}, findings=[])
    repo(other, published=XD.replace("OKE", "ORE"), sha_ok=False)
    res = settle.build(other / "packets", "pub", other / "pub", batch="b1", out=other / "list.json")
    assert res["squares"] == []   # a file that is not the one shipped is not cited, and says so
    assert any("differs from the copy shipped.tsv records" in n for n in res["left_out"])


def row(who="oops6498", answer="misprint", correction="R", read="K", read_at=READ_AT, i=1, at="2026-12-15T10:00:00Z", **kw):
    return {"id": i, "pub": "pub", "batch": "b1", "pid": PID, "cell": "r2c2", "answer": answer, "correction": correction,
            "note": "", "who": who, "user_id": f"u-{who}", "at": at,
            "shown": {"read": read, "read_at": read_at, "xd": "95c4defc7f68", "letters": ["K", "E", "R"]}, **kw}


@pytest.fixture
def listed(tmp_path):
    packet(tmp_path, cells={"r2c2": cell_read()})
    r = repo(tmp_path)
    return r, build(tmp_path)


def test_the_owners_answer_settles_the_square_and_a_helpers_is_a_proposal(listed):
    r, lst = listed
    from blitz.ship import rule_of
    res = settle.take_in(r, lst, [row(who="helper1", answer="print", i=1), row(i=2)], "supabase:x", write=True)
    assert len(res["taken"]) == 2 and not res["refused"]
    rec = res["taken"][1]
    assert rec["id"] == f"square:{PID}:r2c2" and rec["via"] == "review site" and rec["by"] == "oops6498 (review site)"
    assert (rec["answer"], rec["letter"], rec["correction"]) == ("misprint", "K", "R")
    assert rec["square"] == {"pid": PID, "cell": "r2c2", "xd": "95c4defc7f68", "read": "K", "read_at": READ_AT, "shown": ["K", "E", "R"]}
    assert rec["account"] == "u-oops6498" and rec["site"] == {"source": "supabase:x", "table": "square_calls", "row": 2}
    sq = lst["squares"][0]
    st = settle.standing(settle.records(r), sq, rule_of(r))
    assert st["answer"] == "misprint" and st["correction"] == "R" and st["kind"] == "owner"
    kinds = {d["by"]: d["kind"] for d in settle.decisions_of(settle.records(r), sq, rule_of(r))}
    assert kinds == {"helper1 (review site)": "helper", "oops6498 (review site)": "owner"}


def test_a_helpers_answer_alone_settles_nothing(listed):
    r, lst = listed
    from blitz.ship import rule_of
    settle.take_in(r, lst, [row(who="helper1", answer="print")], "supabase:x", write=True)
    assert settle.standing(settle.records(r), lst["squares"][0], rule_of(r)) is None


def test_taking_in_twice_writes_nothing_the_second_time(listed):
    r, lst = listed
    rows = [row(i=1), row(i=2, answer="print", correction="", at="2026-12-15T11:00:00Z")]
    assert len(settle.take_in(r, lst, rows, "supabase:x", write=True)["taken"]) == 2
    before = (r / "fixes" / "decisions.jsonl").read_text(encoding="utf-8")
    again = settle.take_in(r, lst, rows, "supabase:x", write=True)
    assert again["taken"] == [] and again["already"] == 2
    assert (r / "fixes" / "decisions.jsonl").read_text(encoding="utf-8") == before


def test_a_dry_run_writes_nothing(listed):
    r, lst = listed
    assert len(settle.take_in(r, lst, [row()], "supabase:x")["taken"]) == 1
    assert not (r / "fixes" / "decisions.jsonl").exists()


def test_an_answer_is_reversible_the_latest_stands(listed):
    r, lst = listed
    from blitz.ship import rule_of
    sq, rule = lst["squares"][0], rule_of(r)
    settle.take_in(r, lst, [row(i=1)], "supabase:x", write=True)
    settle.take_in(r, lst, [row(i=2, answer="undecided", correction="", at="2026-12-15T11:00:00Z")], "supabase:x", write=True)
    assert settle.standing(settle.records(r), sq, rule) is None
    settle.take_in(r, lst, [row(i=3, answer="print", correction="", at="2026-12-15T12:00:00Z")], "supabase:x", write=True)
    assert settle.standing(settle.records(r), sq, rule)["answer"] == "print"
    assert len(settle.records(r)) == 3   # the ledger keeps every answer


def test_an_answer_on_an_earlier_read_no_longer_settles_the_square(listed):
    r, lst = listed
    from blitz.ship import rule_of
    settle.take_in(r, lst, [row()], "supabase:x", write=True)
    reread = {**lst["squares"][0], "read": {**lst["squares"][0]["read"], "at": "2026-12-16T00:00:00Z"}}
    assert settle.standing(settle.records(r), reread, rule_of(r)) is None
    assert settle.decisions_of(settle.records(r), reread, rule_of(r))[0]["current"] is False


@pytest.mark.parametrize("bad, why", [
    (row(read_at="2026-12-01T00:00:00Z"), "another read"),
    (row(read="E"), "another read"),
    (row(correction=""), "needs the letter"),
    (row(correction="K"), "needs the letter"),
    (row(correction="RR"), "needs the letter"),
    (row(answer="maybe"), "not one of"),
    (row(who=" "), "no name"),
    (row(cell="r9c9"), "not a square on this list"),
])
def test_rows_that_cannot_be_taken_in_are_refused_with_why(listed, bad, why):
    r, lst = listed
    res = settle.take_in(r, lst, [bad], "supabase:x", write=True)
    assert res["taken"] == [] and why in res["refused"][0][1]
    assert not (r / "fixes" / "decisions.jsonl").exists()


def test_local_rows_are_tests_and_count_for_nobody(listed, tmp_path):
    r, lst = listed
    from blitz.ship import kind_of, rule_of
    store = settle.LocalRows(tmp_path / "rows.jsonl")
    store.insert({**row(), "who": "oops6498"})
    rows = store.rows()
    assert rows[0]["id"] == 1 and rows[0]["user_id"] == "local:oops6498"
    rec = settle.take_in(r, lst, rows, "local:rows.jsonl", write=True)["taken"][0]
    assert rec["via"] == settle.LOCAL_TEST and kind_of(rec, rule_of(r)) == "none"
    assert settle.standing(settle.records(r), lst["squares"][0], rule_of(r)) is None
    with pytest.raises(ValueError):
        store.insert({**row(), "answer": "nope"})


def test_square_records_do_not_change_any_ship_standing(listed):
    """square: records sit beside proof: records in the ledger; ship reads them as nothing of its own (this slice)."""
    r, lst = listed
    from blitz import ship
    settle.take_in(r, lst, [row()], "supabase:x", write=True)
    recs = [json.loads(ln) for ln in (r / "fixes" / "decisions.jsonl").read_text(encoding="utf-8").splitlines()]
    assert all(not str(x["id"]).startswith(("proof:", "drop:", "setaside:", "publish-edition:")) for x in recs)
    assert ship.kind_of(recs[0], ship.rule_of(r)) == "owner"


def test_publish_lists_the_list_and_its_key_images(listed, tmp_path):
    keys = settle.publish(tmp_path / "list.json", tmp_path / "packets", dry_run=True)
    assert keys == ["pub/settle/b1.json", f"pub/{PID}/answers.png"]
    (tmp_path / "packets" / PID / "answers.png").unlink()
    with pytest.raises(Stop):
        settle.publish(tmp_path / "list.json", tmp_path / "packets", dry_run=True)


def test_the_site_build_writes_the_page_with_the_sites_config(tmp_path):
    import shutil
    from pathlib import Path

    from blitz import site
    shutil.copytree(Path(__file__).resolve().parents[1] / "site", tmp_path / "site")   # the build copies its config from here
    out = site.build(tmp_path)
    page = (out / "settle" / "index.html").read_text(encoding="utf-8")
    assert '<script src="../config.js"></script>' in page and "square_calls" in page and "<!--LOCAL-->" not in page


def test_the_proof_reviews_edit_and_gxds_near_answer_are_sources(tmp_path):
    # laid out as a harvest is: <harvest>/proof/<run>/<pid> and <harvest>/triage/<run>/gxdcheck.json
    d = packet(tmp_path / "proof", cells={"r2c2": cell_read(), "r1c1": cell_read(letters=("C", "C"), was="C", key_read="C")},
               findings=[])
    (d / "ai_review.json").write_text(json.dumps({"by": "Claude (AI proof reviewer)", "at": "2026-12-14T01:00:00Z",
                                                  "review": {"edits": {"cell:r2c2": "w"}}}), encoding="utf-8")
    tri = tmp_path / "triage" / "packets"
    tri.mkdir(parents=True)
    (tri / "gxdcheck.json").write_text(json.dumps({PID: {
        "key_near": [{"label": "A1", "clue": "Feline", "ours": "CAT", "gxd": "BAT", "dist": 1, "n": 9}],
        "text_key_near": [{"label": "A1", "clue": "Feline", "ours": "CAT", "gxd": "BAT", "dist": 1, "n": 9},
                          {"label": "A4", "clue": "Mineral", "ours": "OKE", "gxd": "OKAY", "dist": 2, "n": 1}]}}), encoding="utf-8")
    repo(tmp_path)
    res = settle.build(tmp_path / "proof" / "packets", "pub", tmp_path / "pub", batch="b1", out=tmp_path / "list.json")
    sq = {s["cell"]: s for s in res["squares"]}
    pr = {c["letter"]: c for c in sq["r2c2"]["candidates"]}["W"]["from"]
    assert [f["source"] for f in pr] == ["proof review"] and pr[0]["cites"] == "ai_review.json review.edits"
    gx = {c["letter"]: c for c in sq["r1c1"]["candidates"]}["B"]["from"]
    assert [f["source"] for f in gx] == ["gxd"] and "BAT" in gx[0]["short"]   # once, though both lists name it
    # a near answer of another length says nothing about the square (OKAY against OKE)
    assert all(f["source"] != "gxd" for c in sq["r2c2"]["candidates"] for f in c["from"])


def test_the_shipped_letter_is_the_ship_records_last_edit_on_the_square(tmp_path):
    packet(tmp_path, cells={"r2c2": cell_read()}, findings=[])
    r = repo(tmp_path, published=XD)   # the edition has K, as read; the ship record says the edit made it D
    tsv = (r / "shipped.tsv").read_text(encoding="utf-8").splitlines()
    head = tsv[0] + "\tbatch"
    (r / "shipped.tsv").write_text("\n".join([head, tsv[1] + "\tb1"]) + "\n", encoding="utf-8")
    a = r / "pipeline" / "ship" / "b1" / "as-shipped"
    a.mkdir(parents=True)
    (a / f"{PID}.json").write_text(json.dumps({"at": "2026-12-13", "edits": {
        "packet": [{"key": "cell:r2c2", "after": "R", "by": "text step"}],
        "records": [{"key": "cell:r2c2", "after": "D", "by": "Claude (AI proof reviewer)", "misprint": {"printed": "K", "meant": "D"}}]}}),
        encoding="utf-8")
    s = build(tmp_path)["squares"][0]
    pub = {c["letter"]: c for c in s["candidates"]}["D"]["from"][0]
    assert pub["source"] == "published" and pub["cites"].endswith(f"as-shipped/{PID}.json edits")
    assert "printed K, corrected to D" in pub["short"]
    assert "R" not in {c["letter"] for c in s["candidates"]}   # the last edit on the square is what shipped


C = "Claude (blind square reader C, claude-opus-5-5)"


def illegible(letter, fits, texts=("N", "?", "?"), how=("square", "square", "square")):
    """review.json illegible["cell:.."] as xword-ocr #117 records it."""
    return {"image": "answers.png", "box": [0, 0, 120, 120], "square": [40, 40, 80, 80], "letter": letter, "fits": fits,
            "readings": [{"text": t, "by": b, "how": h} for t, b, h in zip(texts, (A, B, C), how)],
            "words": {"A4": "ORE", "D2": "ARE"}, "note": "illegible in the print", "key_read": "E", "was": "E",
            "by": "Claude for the owner", "at": READ_AT}


def packet_with_illegible(tmp_path, cell):
    d = packet(tmp_path, cells={}, findings=[])
    rv = json.loads((d / "review.json").read_text(encoding="utf-8"))
    rv["illegible"] = {"cell:r2c2": cell}
    (d / "review.json").write_text(json.dumps(rv), encoding="utf-8")
    repo(tmp_path)
    return build(tmp_path)


def test_two_of_three_readers_settle_the_print_and_are_listed_like_two(tmp_path):
    r = cell_read(letters=("K", "K"))
    r["readings"].append({"text": "H", "by": C, "how": "square"})
    r.update(agree=False, decided="2 of 3", text="K")
    packet(tmp_path, cells={"r2c2": r})
    repo(tmp_path)
    s = build(tmp_path)["squares"][0]
    assert (s["kind"], s["read"]["letter"], s["read"]["decided"]) == ("two readers", "K", "2 of 3")
    assert s["choices"][0] == {"answer": "print", "letter": "K"}
    assert {"answer": "misprint", "letter": "K", "correction": "R"} in s["choices"]
    assert "2 of 3 read K" in s["candidates"][0]["from"][0]["short"]


def test_one_reader_in_the_square_against_the_words_is_a_square_to_settle(tmp_path):
    s = packet_with_illegible(tmp_path, illegible("R", ["R"]))["squares"][0]
    assert (s["kind"], s["read"]["letter"]) == ("one reader", "")
    c = {x["letter"]: [f["source"] for f in x["from"]] for x in s["candidates"]}
    assert c["N"] == ["blind readers"] and c["R"][0] == "crossing words"
    assert s["choices"] == [{"answer": "print", "letter": "N"}, {"answer": "misprint", "letter": "N", "correction": "R"},
                            {"answer": "print", "letter": "R"}]


def test_an_illegible_square_the_words_settle_with_no_reader_against_them_is_not_listed(tmp_path):
    res = packet_with_illegible(tmp_path, illegible("R", ["R"], texts=("?", "?", "R"), how=("square", "square", "word")))
    assert res["squares"] == [] and any("inferred from the words" in n for n in res["left_out"])


def test_an_illegible_square_no_one_letter_fits_is_listed_held(tmp_path):
    s = packet_with_illegible(tmp_path, illegible(None, ["R", "W"], texts=("?", "?", "?")))["squares"][0]
    assert s["kind"] == "illegible"
    assert [c["answer"] for c in s["choices"]] == ["print", "print"] and {c["letter"] for c in s["choices"]} == {"R", "W"}
    lst = json.loads((tmp_path / "list.json").read_text(encoding="utf-8"))
    row = {"id": 1, "answer": "cannot tell", "who": "oops6498", "at": "2026-12-15T00:00:00Z", "shown": {"read": "", "read_at": READ_AT}}
    rec, why = settle.to_record(row, lst["squares"][0], "supabase")
    assert not why and rec["answer"] == "cannot tell" and rec["kind"] == "illegible"
    # "the print reads W" on an illegible square: the letter is the person's
    rec, why = settle.to_record({**row, "id": 2, "answer": "print", "letter": "w"}, lst["squares"][0], "supabase")
    assert not why and rec["letter"] == "W"
    assert settle.to_record({**row, "answer": "print"}, lst["squares"][0], "supabase")[1] == "say which letter the print has"


def test_one_reader_as_117_records_it_now_the_words_letter_not_put_in(tmp_path):
    cell = illegible(None, ["R"])
    cell.update(word_letter="R", against=[{"text": "N", "by": A, "how": "square"}])
    s = packet_with_illegible(tmp_path, cell)["squares"][0]
    assert s["kind"] == "one reader" and {"answer": "misprint", "letter": "N", "correction": "R"} in s["choices"]
    r = {x["letter"]: x["from"] for x in s["candidates"]}["R"][0]
    assert r["source"] == "crossing words" and r["cites"].endswith("word_letter")


def test_the_owner_counts_by_his_signed_in_account_never_by_the_name_typed(listed):
    """#227 review, must-fix 1: a guest who types the owner's name is a helper; the owner's account under any name
    is the owner. The list carries the rule's owner_ids, which the page marks "(the owner)" by."""
    r, lst = listed
    from blitz.ship import rule_of
    assert lst["owner_ids"] == ["u-oops6498"] and "owners" not in lst
    guest = {**row(who="oops6498", i=1), "user_id": "u-dead"}
    settle.take_in(r, lst, [guest], "supabase:x", write=True)
    sq = lst["squares"][0]
    assert [d["kind"] for d in settle.decisions_of(settle.records(r), sq, rule_of(r))] == ["helper"]
    assert settle.standing(settle.records(r), sq, rule_of(r)) is None
    owner = {**row(who="Alex", answer="print", correction="", i=2), "user_id": "u-oops6498"}
    settle.take_in(r, lst, [owner], "supabase:x", write=True)
    st = settle.standing(settle.records(r), sq, rule_of(r))
    assert st["answer"] == "print" and st["by"] == "Alex (review site)" and st["kind"] == "owner"
    # a site record with no account is nobody's owner, whatever its name
    assert settle.whose({"via": "review site", "by": "oops6498 (review site)"}, rule_of(r)) == "helper"


def test_take_in_refuses_an_answer_that_is_not_one_of_the_squares_own(tmp_path):
    """#227 review, should-fix 4: only the square's buttons, or the page's one typed field (kept as `typed`)."""
    s = packet_with_illegible(tmp_path, illegible("R", ["R"]))["squares"][0]   # one reader: N against the words' R
    base = {"id": 1, "who": "oops6498", "at": "2026-12-15T00:00:00Z", "shown": {"read": "", "read_at": READ_AT}}
    rec, why = settle.to_record({**base, "answer": "misprint", "letter": "N", "correction": "R"}, s, "supabase")
    assert not why and "typed" not in rec
    rec, why = settle.to_record({**base, "answer": "print", "letter": "Z"}, s, "supabase")   # the print read from the crop
    assert not why and rec["typed"] is True
    for bad in ({"answer": "misprint", "letter": "N", "correction": "Q"}, {"answer": "misprint", "letter": "Z", "correction": "R"}):
        rec, why = settle.to_record({**base, **bad}, s, "supabase")
        assert rec is None and "is not one of this square's answers" in why


def test_a_two_reader_squares_typed_misprint_is_kept_as_typed(listed):
    r, lst = listed
    res = settle.take_in(r, lst, [row(correction="R", i=1), row(correction="X", i=2)], "supabase:x")
    assert [x.get("typed", False) for x in res["taken"]] == [False, True] and not res["refused"]


@pytest.mark.parametrize("bad", [{"correction": "#"}, {"answer": "print", "correction": "", "letter": "#"}])
def test_a_black_square_is_no_answer_here(listed, bad):
    """#227 review, should-fix 3: # would make a letter square black: refused in the letter and the correction."""
    r, lst = listed
    res = settle.take_in(r, lst, [row(**bad)], "supabase:x")
    assert res["taken"] == [] and res["refused"]


def test_an_illegible_squares_letters_never_offer_a_black_square(tmp_path):
    assert settle.choices_of("illegible", "", ["#"], ["R", "#"]) == [{"answer": "print", "letter": "R"}]
    assert settle.choices_of("two readers", "K", [], ["#", "E"]) == [{"answer": "print", "letter": "K"},
                                                                    {"answer": "misprint", "letter": "K", "correction": "E"}]
