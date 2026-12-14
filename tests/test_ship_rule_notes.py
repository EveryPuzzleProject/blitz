"""A printed note a publication rule places (xword-ocr pubrules note_line, applied to packets by apply-rules) reaches
the shipped xd's "Printed with puzzle:" block, not only the edition. On a puzzle already shipped that is a change to a
shipped xd: made only with --reform (plan's reform), the reason kept in its provenance row. Shipping twice with nothing
changed writes nothing (blitz #185)."""

import hashlib
import json

from blitz.ship import AGENT, PRINTED_HEAD, plan, provenance, rule_notes, in_header_order, same_but_header_order, without_rule_notes, write

from test_ship import CHECK, PLAIN, PLAIN_OCR
from test_ship_edits import AI_BY, BOTH, P, said, shipped, xd_of

RULE = "a publication rule (fixes.toml [publication] note_line, 1976-03-11 to 1981-05-15): the answers note"
NOTE = {"n": 4, "text": "(Answers in tomorrow's Collegian Classifieds)", "label": "instructions", "keep": True,
        "by": "publication rule", "rule": RULE}


def test_a_rule_placed_note_joins_the_block_and_comes_out_again():
    ocr = {**PLAIN_OCR, "lines": [*PLAIN_OCR["lines"], NOTE]}
    out, placed, why = rule_notes(PLAIN, ocr, {})
    assert why == "" and [(x["n"], x["text"], x["rule"]) for x in placed] == [(4, NOTE["text"], RULE)]
    assert f"{PRINTED_HEAD}\nScattershots The crosswrod on tihs page\n{NOTE['text']}\n\n\nOCR review flags:" in out
    assert out.replace(NOTE["text"] + "\n", "") == PLAIN  # nothing else in the xd changes
    assert without_rule_notes(out, placed) == PLAIN


def test_with_no_block_yet_the_note_starts_one_and_comes_out_again():
    bare = PLAIN.replace(f"{PRINTED_HEAD}\nScattershots The crosswrod on tihs page\n\n\n", "")
    ocr = {**PLAIN_OCR, "lines": [dict(PLAIN_OCR["lines"][0], keep=False), *PLAIN_OCR["lines"][1:], NOTE]}
    out, placed, _ = rule_notes(bare, ocr, {})
    assert f"A1 ^Easy: Uno\n\n\n{PRINTED_HEAD}\n{NOTE['text']}\n\nOCR review flags:" in out and len(placed) == 1
    assert without_rule_notes(out, placed) == bare


def test_no_rule_no_change():
    """A publication with no note_line rule (GAMES, the New York World, ...): its lines aren't `by` a publication rule,
    and nothing is placed, whatever the lines say."""
    llm = {**PLAIN_OCR, "lines": [*PLAIN_OCR["lines"], {**NOTE, "by": "llm"}]}
    assert rule_notes(PLAIN, llm, {}) == (PLAIN, [], "")
    assert rule_notes(PLAIN, PLAIN_OCR, {}) == (PLAIN, [], "")


def test_a_note_already_in_the_block_is_not_placed_again():
    ocr = {**PLAIN_OCR, "lines": [{**PLAIN_OCR["lines"][0], "by": "publication rule", "rule": RULE}, *PLAIN_OCR["lines"][1:]]}
    assert rule_notes(PLAIN, ocr, {}) == (PLAIN, [], "")


def test_a_block_that_isnt_the_packets_kept_lines_gets_no_note_and_says_why():
    odd = PLAIN.replace("Scattershots The crosswrod on tihs page", "Something else")
    out, placed, why = rule_notes(odd, {**PLAIN_OCR, "lines": [*PLAIN_OCR["lines"], NOTE]}, {})
    assert out == odd and placed == [] and "no place in it" in why


def _tree(repo):
    return {f.relative_to(repo).as_posix(): hashlib.sha1(f.read_bytes()).hexdigest() for f in sorted(repo.rglob("*")) if f.is_file()}


def _ruled(proofs, keep_by="publication rule"):
    f = proofs / P / "ocr.json"
    ocr = json.loads(f.read_text(encoding="utf-8"))
    ocr["lines"] = [{**NOTE, "n": 1, "by": keep_by}]
    f.write_text(json.dumps(ocr), encoding="utf-8")


def test_a_shipped_puzzle_takes_the_rules_note_only_with_reform_and_says_why(tmp_path):
    repo, proofs, p = shipped(tmp_path, said(AI_BY, AGENT, {}), CHECK)
    write(repo, p, "2026-11-16")
    first = xd_of(repo)
    assert PRINTED_HEAD not in first
    _ruled(proofs)
    before = _tree(repo)
    p = plan(repo, proofs, BOTH, "b")
    (row,) = [r for r in p["rows"] if r["pid"] == P]
    assert row["status"] == "shipped" and row["reform"]["pending"] and "ship with --reform" in row["why"]
    assert NOTE["text"] in row["why"] and RULE in row["why"]
    write(repo, p, "2026-12-13")
    assert xd_of(repo) == first and len(provenance(repo)) == 1  # nothing re-shipped without --reform
    # the shipped xd and its provenance as they were; the edition takes the kept line as its notes, as before
    assert not {k for k, v in _tree(repo).items() if before.get(k) != v} & {"xd/games1978-03-01.xd", "provenance.jsonl"}
    assert NOTE["text"] in (repo / "edition" / "games1978-03-01.xd").read_text(encoding="utf-8")

    p = plan(repo, proofs, BOTH, "b", reform=True)
    (row,) = [r for r in p["rows"] if r["pid"] == P]
    assert row["status"] == "shippable" and "shipped again (--reform)" in row["why"]
    write(repo, p, "2026-12-13")
    xd = xd_of(repo)
    assert f"{PRINTED_HEAD}\n{NOTE['text']}\n" in xd and without_rule_notes(xd, [NOTE]) == first
    last = provenance(repo)[-1]
    assert last["reform"]["notes"][0]["text"] == NOTE["text"] and RULE in last["reform"]["why"]
    assert last["reform"]["was"] and last["shipped"]["at"] == "2026-12-13"

    # shipped twice with nothing changed: nothing written, --reform or not
    done = _tree(repo)
    for reform in (True, False):
        p = plan(repo, proofs, BOTH, "b", reform=reform)
        assert [r["status"] for r in p["rows"] if r["pid"] == P] == ["shipped"]
        write(repo, p, "2026-12-14")
        assert _tree(repo) == done


def test_a_line_kept_by_anything_but_a_rule_changes_nothing_shipped(tmp_path):
    """Without a note_line rule (here the line is the text step's) a shipped puzzle stays as it is, as before."""
    repo, proofs, p = shipped(tmp_path, said(AI_BY, AGENT, {}), CHECK)
    write(repo, p, "2026-11-16")
    _ruled(proofs, keep_by="llm")
    before = _tree(repo)
    for reform in (False, True):
        p = plan(repo, proofs, BOTH, "b", reform=reform)
        (row,) = [r for r in p["rows"] if r["pid"] == P]
        assert row["status"] == "shipped" and "reform" not in row
        write(repo, p, "2026-12-13")
    # the xd and its provenance as they were (the edition takes the kept line as its notes, as it always has)
    assert not {k for k, v in _tree(repo).items() if before.get(k) != v} & {"xd/games1978-03-01.xd", "provenance.jsonl"}


def test_a_first_ship_carries_the_rules_note_with_no_reform(tmp_path):
    repo, proofs, _ = shipped(tmp_path, said(AI_BY, AGENT, {}), CHECK)
    _ruled(proofs)
    write(repo, plan(repo, proofs, BOTH, "b"), "2026-12-13")
    assert f"{PRINTED_HEAD}\n{NOTE['text']}\n" in xd_of(repo) and "reform" not in provenance(repo)[-1]


def _reorder(repo):
    """The shipped xd with its header lines in another order (as apply-rules' set_header once left a header it re-added:
    at the end, where the xd had it 2nd)."""
    f = repo / "xd" / "games1978-03-01.xd"
    head, sep, rest = f.read_text(encoding="utf-8").partition("\n\n")
    lines = head.split("\n")
    assert len(lines) > 2
    f.write_bytes(("\n".join(lines[1:] + lines[:1]) + sep + rest).encode())
    return f.read_bytes()


def test_header_order_alone_is_no_change():
    a = "Title: T\nFeature: Crossword\nAuthor: A\n\n\nAB\n"
    assert same_but_header_order(a, "Feature: Crossword\nTitle: T\nAuthor: A\n\n\nAB\n")
    assert not same_but_header_order(a, "Title: T\nAuthor: A\n\n\nAB\n")
    assert not same_but_header_order(a, "Title: T\nFeature: Puzzler\nAuthor: A\n\n\nAB\n")
    assert not same_but_header_order(a, a.replace("AB", "AC"))


def test_a_shipped_xd_whose_headers_are_only_in_another_order_stays_as_shipped(tmp_path):
    repo, proofs, p = shipped(tmp_path, said(AI_BY, AGENT, {}), CHECK)
    write(repo, p, "2026-11-16")
    was = _reorder(repo)
    before = _tree(repo)
    for reform in (False, True):
        p = plan(repo, proofs, BOTH, "b", reform=reform)
        (row,) = [r for r in p["rows"] if r["pid"] == P]
        assert row["status"] == "shipped" and "reform" not in row
        write(repo, p, "2026-12-13")
    assert (repo / "xd" / "games1978-03-01.xd").read_bytes() == was
    assert not {k for k, v in _tree(repo).items() if before.get(k) != v} & {"xd/games1978-03-01.xd", "provenance.jsonl"}


def test_a_rule_note_on_a_shipped_xd_with_its_headers_reordered_still_needs_reform(tmp_path):
    """The 24 Collegian puzzles of 2026-12-13: header order plus the rule's note is a note-only change, held for
    --reform and recorded as one, not re-shipped as an ordinary change."""
    repo, proofs, p = shipped(tmp_path, said(AI_BY, AGENT, {}), CHECK)
    write(repo, p, "2026-11-16")
    _reorder(repo)
    _ruled(proofs)
    p = plan(repo, proofs, BOTH, "b")
    (row,) = [r for r in p["rows"] if r["pid"] == P]
    assert row["status"] == "shipped" and row["reform"]["pending"]
    p = plan(repo, proofs, BOTH, "b", reform=True)
    (row,) = [r for r in p["rows"] if r["pid"] == P]
    assert row["status"] == "shippable" and "shipped again (--reform)" in row["why"]
    write(repo, p, "2026-12-13")
    assert provenance(repo)[-1]["reform"]["notes"][0]["text"] == NOTE["text"]


FEATURE_RULE = "a publication rule, not read from this page (fixes.toml [publication] feature, 1977-12-01 to 1981-05-15)"


def _feature(proofs, rule=True, note=False):
    """The packet as xword-ocr's feature rule (apply-rules) leaves it: the Feature header in its xd and, when the rule
    gave it, a metadata item marked rule; with note, the answers note placed by its rule too."""
    d = proofs / P
    xd = (d / "puzzle.xd").read_text(encoding="utf-8")
    head, sep, rest = xd.partition("\n\n")
    (d / "puzzle.xd").write_text(head + "\nFeature: Crossword" + sep + rest, encoding="utf-8")
    ocr = json.loads((d / "ocr.json").read_text(encoding="utf-8"))
    ocr["metadata"] = [{"id": "M4", "name": "Publication rule: feature", "value": "Crossword", "field": "feature",
                        "rule": True, "says": FEATURE_RULE, "source": FEATURE_RULE}] if rule else []
    if note:
        ocr["lines"] = [{**NOTE, "n": 1}]
    (d / "ocr.json").write_text(json.dumps(ocr), encoding="utf-8")


def test_a_rule_given_header_on_a_shipped_puzzle_needs_reform_too(tmp_path):
    repo, proofs, p = shipped(tmp_path, said(AI_BY, AGENT, {}), CHECK)
    write(repo, p, "2026-11-16")
    first = xd_of(repo)
    _feature(proofs)
    p = plan(repo, proofs, BOTH, "b")
    (row,) = [r for r in p["rows"] if r["pid"] == P]
    assert row["status"] == "shipped" and row["reform"]["pending"] and "give it Feature: Crossword" in row["why"]
    assert FEATURE_RULE in row["why"] and "ship with --reform" in row["why"]
    write(repo, p, "2026-12-13")
    assert xd_of(repo) == first and len(provenance(repo)) == 1

    write(repo, plan(repo, proofs, BOTH, "b", reform=True), "2026-12-13")
    assert "Feature: Crossword\n" in xd_of(repo)
    r = provenance(repo)[-1]["reform"]
    assert r["headers"] == [{"header": "Feature", "value": "Crossword", "rule": FEATURE_RULE, "added": True}] and "notes" not in r and r["was"]
    done = _tree(repo)  # twice with nothing changed: nothing written
    write(repo, plan(repo, proofs, BOTH, "b", reform=True), "2026-12-14")
    assert _tree(repo) == done


def test_a_rule_given_header_and_note_together_need_one_reform(tmp_path):
    repo, proofs, p = shipped(tmp_path, said(AI_BY, AGENT, {}), CHECK)
    write(repo, p, "2026-11-16")
    _feature(proofs, note=True)
    (row,) = [r for r in plan(repo, proofs, BOTH, "b")["rows"] if r["pid"] == P]
    assert row["status"] == "shipped" and "give it Feature: Crossword and place 1 printed note(s)" in row["why"]
    write(repo, plan(repo, proofs, BOTH, "b", reform=True), "2026-12-13")
    r = provenance(repo)[-1]["reform"]
    assert [h["header"] for h in r["headers"]] == ["Feature"] and r["notes"][0]["text"] == NOTE["text"]


def test_a_reform_for_a_note_names_the_rule_given_header_the_xd_already_had(tmp_path):
    """The #19 review's 16: the shipped xd had Feature: Crossword already (a batch manager's edit); the packet now has it
    from the rule; --reform re-ships for the note. The row names the Feature's rule too (added false), so the standing
    row says where that line came from."""
    repo, proofs, p = shipped(tmp_path, said(AI_BY, AGENT, {}), CHECK)
    write(repo, p, "2026-11-16")
    f = repo / "xd" / "games1978-03-01.xd"
    _feature(proofs, note=True)
    head = (proofs / P / "puzzle.xd").read_text(encoding="utf-8").partition("\n\n")[0]
    f.write_text(head + "\n\n" + f.read_text(encoding="utf-8").partition("\n\n")[2], encoding="utf-8", newline="\n")
    (row,) = [r for r in plan(repo, proofs, BOTH, "b")["rows"] if r["pid"] == P]
    assert row["reform"]["pending"] and "give it" not in row["why"]  # only the note is new
    write(repo, plan(repo, proofs, BOTH, "b", reform=True), "2026-12-13")
    r = provenance(repo)[-1]["reform"]
    assert r["headers"] == [{"header": "Feature", "value": "Crossword", "rule": FEATURE_RULE, "added": False}]
    assert r["notes"][0]["text"] == NOTE["text"]


def test_a_header_no_rule_gave_re_ships_as_before(tmp_path):
    """A Feature the packet has with no rule behind it (no metadata item marked rule) is a change like any other: it
    re-ships with no --reform, as it always has."""
    repo, proofs, p = shipped(tmp_path, said(AI_BY, AGENT, {}), CHECK)
    write(repo, p, "2026-11-16")
    _feature(proofs, rule=False)
    (row,) = [r for r in plan(repo, proofs, BOTH, "b")["rows"] if r["pid"] == P]
    assert row["status"] == "shippable" and "reform" not in row

def test_a_rule_given_header_the_shipped_xd_has_elsewhere_is_no_change(tmp_path):
    """The Collegian's 24: the shipped xd has Feature: Crossword 2nd; the rule's packet has it at the end. Only the place
    differs: it stays as shipped, --reform or not, nothing written."""
    repo, proofs, p = shipped(tmp_path, said(AI_BY, AGENT, {}), CHECK)
    write(repo, p, "2026-11-16")
    f = repo / "xd" / "games1978-03-01.xd"
    f.write_text(f.read_text(encoding="utf-8").replace("Title: T\n", "Title: T\nFeature: Crossword\n"), encoding="utf-8", newline="\n")
    _feature(proofs)
    before = _tree(repo)
    for reform in (False, True):
        p = plan(repo, proofs, BOTH, "b", reform=reform)
        (row,) = [r for r in p["rows"] if r["pid"] == P]
        assert row["status"] == "shipped" and "reform" not in row
        write(repo, p, "2026-12-13")
    assert not {k for k, v in _tree(repo).items() if before.get(k) != v} & {"xd/games1978-03-01.xd", "provenance.jsonl"}


def test_a_rule_header_over_another_shipped_value_is_a_change_like_any_other(tmp_path):
    repo, proofs, p = shipped(tmp_path, said(AI_BY, AGENT, {}), CHECK)
    write(repo, p, "2026-11-16")
    f = repo / "xd" / "games1978-03-01.xd"
    f.write_text(f.read_text(encoding="utf-8").replace("Title: T\n", "Title: T\nFeature: Puzzler\n"), encoding="utf-8", newline="\n")
    _feature(proofs)
    (row,) = [r for r in plan(repo, proofs, BOTH, "b")["rows"] if r["pid"] == P]
    assert row["status"] == "shippable" and "reform" not in row


def test_in_header_order_keeps_the_shipped_order_and_appends_the_new():
    shipped_ = "Author: A\nTitle: T\nFeature: Crossword\n\n\nAB\n"
    assert in_header_order("Title: T\nAuthor: B\nEditor: E\nFeature: Crossword\n\n\nAB\n", shipped_) == \
        "Author: B\nTitle: T\nFeature: Crossword\nEditor: E\n\n\nAB\n"


def test_a_reformed_xd_keeps_the_shipped_files_header_order(tmp_path):
    """Under --reform the re-shipped xd has its headers where the shipped file had them, the rule's Feature after them:
    its diff is the rule's lines alone."""
    repo, proofs, p = shipped(tmp_path, said(AI_BY, AGENT, {}), CHECK)
    write(repo, p, "2026-11-16")
    _reorder(repo)
    first = xd_of(repo)
    _feature(proofs, note=True)
    write(repo, plan(repo, proofs, BOTH, "b", reform=True), "2026-12-13")
    head, new = first.partition("\n\n")[0], xd_of(repo).partition("\n\n")[0]
    assert new == head + "\nFeature: Crossword"
    r = provenance(repo)[-1]["reform"]
    assert r["headers"][0]["header"] == "Feature" and r["notes"][0]["text"] == NOTE["text"]
