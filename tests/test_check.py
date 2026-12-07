import json

import pytest

from blitz import check, edition, ship

XD = """Title: On the Rise
Author: Ann Bee
Date: 1982-11-01
Byline: by Ann Bee
Solution: matched


CAT#
OREO
#TEN


A1. Pet ~ CAT
A4. Cookie ~ OREO
A6. Number ~ TEN

D1. Company: Abbr. ~ CO
D2. Skill ~ ART
D3. Golf pegs ~ TEE
D5. Not off ~ ON


Printed with puzzle:
A long line of the printed introduction that says how the puzzle works.
"""
ANSWERS = {"CAT": 9, "OREO": 9, "TEN": 9, "ART": 9, "TEE": 9}


def codes(text, answers=ANSWERS):
    return [f["code"] for f in check.check_one(text, answers)]


def test_a_sound_edition_has_only_what_is_true_of_it():
    assert codes(XD) == ["short-answers"]   # the little grid has two-letter answers
    assert check.check_one("## Metadata\n\nTitle: x\n", ANSWERS) is None   # a sectioned xd is not checked here


def test_the_grid_checks():
    got = {f["code"]: f for f in check.check_one(XD.replace("OREO", "OR.O"), ANSWERS)}
    assert got["unknown-squares"]["where"] == "cell:r2c3" and got["unknown-squares"]["level"] == "error"
    assert "unknown-squares" not in codes(XD.replace("OREO", "OR.O").replace("Solution: matched", "Solution: none"))   # no key: unknown is what it is
    digit = XD.replace("CAT#", "C6T#")
    assert "not-letters" in codes(digit) and "not-letters" not in codes(digit.replace("Solution:", "Rebus: 6=SIX\nSolution:"))
    assert "answer-differs" in codes(XD.replace("~ TEN", "~ TAN"))


def test_the_clue_checks():
    got = {f["code"]: f for f in check.check_one(XD.replace("A6. Number ~ TEN\n", "").replace("D5. Not off ~ ON", "D5. Not off ~ ON\nD9. Extra ~ X"), ANSWERS)}
    assert "no clue for A6" in got["numbering"]["says"] and "no place in the grid for D9" in got["numbering"]["says"]
    assert got["numbering"]["where"] == "clue:D9"
    blank = {f["code"]: f for f in check.check_one(XD.replace("A4. Cookie", "A4. [missing]") + "\n", ANSWERS)}
    assert blank["no-clue-text"]["where"] == "clue:A4"
    sets = XD.replace("A4. Cookie ~ OREO", "A4. Cookie ~ OREO\nA4 ^Easier: ")
    assert "A4^Easier" in {f["code"]: f for f in check.check_one(sets, ANSWERS)}["no-clue-text"]["says"]
    assert "odd-clue" in codes(XD.replace("A1. Pet", "A1. X")) and "odd-clue" not in codes(XD.replace("A1. Pet", 'A1. "Roses ___ . . ."'))


def test_answers_gxd_has_never_seen():
    bad = XD.replace("CAT#", "CXT#").replace("~ CAT", "~ CXT").replace("OREO", "OQEO").replace("~ ART", "~ XQT").replace("~ CO", "~ CO")
    got = {f["code"]: f for f in check.check_one(bad, ANSWERS)}
    assert "CXT (A1)" in got["unseen-answers"]["says"] and got["unseen-answers"]["where"] == "clue:A1"
    assert "unseen-answers" not in codes(XD.replace("CAT#", "CXT#").replace("~ CAT", "~ CXT"), {**ANSWERS, "ART": 0} | {"XRT": 1})   # one alone is no finding
    assert "unseen-answers" not in codes(bad, None)   # no answers file: the check is left out


def test_the_notes_and_header_checks():
    garbled = XD + "The crossword on this and the next two pages has two inde- pent t   ,   ,  , ft  this page back\n"
    assert "garbled-notes" in codes(garbled) and "garbled-notes" not in codes(XD)
    line = "A long line of the printed introduction that says how the puzzle works.\n"
    assert "notes-twice" in codes(XD + line)
    assert "notes-twice" not in codes(XD + "\nPuzzle notes:\n" + line)   # the edition's own pick of a printed line
    assert "no-title" in codes(XD.replace("Title: On the Rise\n", ""))
    assert "title-form" in codes(XD.replace("Title: On the Rise", "Title: On the Rise **"))
    assert "title-form" in codes(XD.replace("Title: On the Rise", "Title: Bloomers by Mel Rosen"))
    for author in ("Eugene T. Maleska, Crossword Puzzle Editor, The New York Times", "Mike Shenk Hard Clues", "J.L."):
        assert "author-form" in codes(XD.replace("Author: Ann Bee", "Author: " + author)), author
    assert "author-form" not in codes(XD.replace("Author: Ann Bee", "Author: Doug and Janis Heller"))
    assert "byline-form" in codes(XD.replace("Byline: by Ann Bee", "Byline: Illustrated Crossword * by Ann Bee"))


def test_one_constructor_spelled_several_ways():
    found, policy = check.author_variants({"a": "William Lutwiniak", "b": "William Lutwiniak", "c": "WILLIAM LUTWINIAK", "d": "Merl Reagle",
                                           "e": "Merl H. Reagle", "f": "Merl Reagle", "g": "Mel Rosen", "h": "J.L."})
    assert sorted(found) == ["c", "e"] and "“William Lutwiniak” on 2 other" in found["c"]["says"]
    assert [p["xdids"] for p in policy] == [["e"], ["c"]]
    tie, _ = check.author_variants({"a": "JACK LUZZATTO", "b": "Jack Luzzatto"})
    assert list(tie) == ["a"]   # a tie goes to the mixed-case spelling


def _repo(tmp_path):
    repo = tmp_path / "games"
    (repo / "edition").mkdir(parents=True)
    cols = ["xdid", "date", "number", "status", "why", "transcription", "transcription_sha256", "edition", "edition_sha256"]
    rows = []
    for x, text, status in (("games1982-11-01", XD, "published"), ("games1982-11-01b", XD.replace("Author: Ann Bee", "Author: ANN BEE"), "published"),
                            ("games1982-11-01c", XD.replace("Title: On the Rise\n", ""), "published"), ("games1982-11-01d", XD, "withdrawn")):
        (repo / "edition" / f"{x}.xd").write_text(text, encoding="utf-8")
        rows.append([x, "1982-11-01", "", status, "", f"xd/{x}.xd", "", f"edition/{x}.xd", "f" * 64])
    (repo / "shipped.tsv").write_text("\n".join("\t".join(r) for r in [cols, *rows]) + "\n", encoding="utf-8")
    return repo


def test_the_run_writes_the_file_and_ship_reads_it(tmp_path):
    repo = _repo(tmp_path)
    words = tmp_path / "answers.json"
    words.write_text(json.dumps({"format": "gxd-answers/1", "gxd_commit": "abc", "made": "t", "puzzles": 5, "exclude": "games", "answers": ANSWERS}), encoding="utf-8")
    d = check.run(repo, "games", words)
    assert d["format"] == "edition-check/1" and d["counts"] == {"published": 3, "checked": 3, "clean": 0, "error": 1, "warning": 2, "skipped": 0}
    assert d["answers"]["gxd_commit"] == "abc" and all(k["ran"] for k in d["checks"])
    assert [p["xdid"] for p in d["puzzles"] if p["outcome"] == "error"] == ["games1982-11-01c"]
    assert [k["ran"] for k in check.run(repo, "games")["checks"] if k["code"] == "unseen-answers"] == [False]
    check.write(repo, d)
    got = ship.edition_check(repo)
    assert got["counts"]["error"] == 1 and got["puzzles"]["games1982-11-01c"]["level"] == "error"
    assert [f["row"] for f in got["puzzles"]["games1982-11-01c"]["findings"] if f["code"] == "no-title"] == ["ev:title"]
    read = edition.sha256(XD.replace("Title: On the Rise\n", ""))   # the fingerprint is of the text read, not the manifest's word for it
    assert got["puzzles"]["games1982-11-01c"]["edition_sha256"] == read and got["answers"]["exclude"] == "games"
    p = {"check": got, "editions": {"L1": {"sha256": read}, "L2": {"sha256": "0" * 64}}}
    assert "stale" in ship.check_of(p, {"pid": "L1", "xdid": "games1982-11-01c"}) and not ship.check_of(p, {"pid": "L1", "xdid": "games1982-11-01c"})["stale"]
    assert ship.check_of(p, {"pid": "L2", "xdid": "games1982-11-01c"})["stale"]   # the edition was remade since
    assert ship.check_of(p, {"pid": "L1", "xdid": "games1999-01-01"}) is None
    assert ship.check_of(p, {"pid": "L1", "xdid": "games1982-11-01c", "reason": "xd-exists"}) is None   # another import's file has the id
    (repo / "pipeline" / "edition-check.json").write_text('{"format": "other/1", "puzzles": []}', encoding="utf-8")
    assert "is not edition-check/1" in ship.edition_check(repo)["problem"]


def test_the_answers_file_is_made_from_a_gxd_checkout_without_the_publications_own_shelf(tmp_path):
    gxd = tmp_path / "gxd"
    for shelf, grid in (("nyt", "CAT#\nOREO\n#TEN"), ("games", "ZZZ#\nOREO\n#TEN")):
        (gxd / shelf / "1980").mkdir(parents=True)
        (gxd / shelf / "1980" / f"{shelf}1980-01-01.xd").write_text(f"Title: x\n\n\n{grid}\n\n\nA1. x ~ CAT\n", encoding="utf-8")
    w = check.make_words(gxd, "games", tmp_path / "out" / "answers.json")
    assert w["puzzles"] == 1 and w["answers"] == {"CAT": 1, "OREO": 1, "TEN": 1, "ART": 1, "TEE": 1}
    assert check.read_words(tmp_path / "out" / "answers.json")["exclude"] == "games"


def test_the_grid_as_xd_writes_it():
    # a rebus square is spelled out before its answer is compared; one the header does not name is still a doubt
    rebus = XD.replace("CAT#", "C1T#").replace("Solution:", "Rebus: 1=AR\nSolution:").replace("~ CAT", "~ CART").replace("~ ART", "~ ARRT")
    assert "answer-differs" not in codes(rebus) and "not-letters" not in codes(rebus)
    assert "not-letters" in codes(rebus.replace("OREO", "OR2O").replace("~ OREO", "~ OR2O"))
    assert "answer-differs" in codes(XD.replace("CAT#", "C6T#"))   # a digit no header explains is not the clue's letter
    # a marked (lowercase) square is its letter
    assert codes(XD.replace("CAT#", "CaT#")) == ["short-answers"]
    # a square outside the puzzle's shape is no part of an answer, and numbering goes round it
    shaped = "Title: T\nAuthor: Ann Bee\n\n\n_CAT\n_A#O\n_TOP\n\n\nA1. x ~ CAT\nA3. x ~ TOP\nD1. x ~ CAT\nD2. x ~ TOP\n"
    assert not {"answer-differs", "numbering", "not-letters"} & set(codes(shaped, None)), codes(shaped, None)
    # a clue with " ~ " of its own
    assert "answer-differs" not in codes(XD.replace("A1. Pet ~ CAT", "A1. Pet ~ approx ~ CAT"))
    # a matched key and not one letter in the grid
    blank = XD.replace("CAT#", "...#").replace("OREO", "....").replace("#TEN", "#...")
    assert "unknown-squares" in codes(blank, None)


def test_each_clue_set_is_numbered_on_its_own():
    by = lambda t: {f["code"]: f for f in check.check_one(t, ANSWERS)}
    whole = "".join(f"\n{k} ^Easier: x" for k in ("A1", "A4", "A6", "D1", "D2", "D3", "D5"))
    assert "numbering" not in by(XD.replace("D5. Not off ~ ON", "D5. Not off ~ ON" + whole))
    got = by(XD.replace("D5. Not off ~ ON", "D5. Not off ~ ON\nA1 ^Easier: x\nA9 ^Easier: x\nA1 ^Easier: y"))["numbering"]
    assert "no ^Easier clue for A4" in got["says"] and "no place in the grid for A9^Easier" in got["says"] and "given twice: A1^Easier" in got["says"]
    assert got["where"] == "clue:A9^Easier"


def test_notes_that_are_printed_as_they_are_and_notes_that_are_not():
    assert "garbled-notes" not in codes(XD + "The answer to this puzzle . . . will be found in the next issue of GAMES.\n")
    assert "garbled-notes" not in codes(XD + "It is said that if it is up to us to do so we will go on as we are.\n")
    assert "garbled-notes" in codes(XD + "The crossword on this page and the next has a tw o pa rt of th e ke y in it somewhere\n")
    assert "clues-in-notes" in codes(XD + "majesté 47 Aggregate Answer Drawer, page 88 48 Boot part 49 German pronouns\n")
    assert "clues-in-notes" not in codes(XD + "Note: The printed grid gives 28 To a square, 29 Is next and 30 Follows it.\n")


def test_header_outliers_by_the_publications_own_way():
    assert "author-form" in codes(XD.replace("Author: Ann Bee", "Author: JOSEPH LAFAUCI"))
    sub = XD.replace("Byline: by Ann Bee", "Byline: Submitted by Ann Bee, Boston")
    assert "byline-form" in codes(sub) and "byline-form" not in [f["code"] for f in check.check_one(sub, ANSWERS, {"submitted by"})]
    assert "byline-form" in [f["code"] for f in check.check_one(sub.replace("Boston", "Boston *"), ANSWERS, {"submitted by"})]   # marks are marks anywhere


def test_a_run_reads_what_it_can_and_refuses_a_folder_that_is_no_publication(tmp_path):
    with pytest.raises(ValueError, match="is not there"):
        check.run(tmp_path / "nowhere", "games")
    repo = _repo(tmp_path)
    (repo / "edition" / "games1982-11-01b.xd").write_bytes(b"\xff\xfe not text")
    (repo / "edition" / "games1982-11-01c.xd").unlink()
    d = check.run(repo, "games")
    assert d["skipped"] == ["games1982-11-01b", "games1982-11-01c"] and d["counts"]["checked"] == 1
    # five Bylines that open one way make it the publication's way
    for i, x in enumerate("bcefgh"):
        (repo / "edition" / f"games1982-11-01{x}.xd").write_text(XD.replace("Byline: by Ann Bee", f"Byline: Submitted by Ann Bee {i}"), encoding="utf-8")
    rows = (repo / "shipped.tsv").read_text(encoding="utf-8").rstrip("\n").split("\n")
    rows += ["\t".join([f"games1982-11-01{x}", "1982-11-01", "", "published", "", "", "", f"edition/games1982-11-01{x}.xd", ""]) for x in "efgh"]
    (repo / "shipped.tsv").write_text("\n".join(rows) + "\n", encoding="utf-8")
    assert [k["found"] for k in check.run(repo, "games")["checks"] if k["code"] == "byline-form"] == [0]


def test_sets_named_matches_alternate_sets_by_name():
    from blitz.run.checks import sets_named
    pg = lambda s: {"role": "clues", "set": s}
    # the main set is plain clue lines, whatever its name; the other is ^<name>
    assert sets_named([pg("Hard Clues"), pg("Easier Clues")], ["", "Easier"])["ok"] is True
    assert sets_named([pg("Regular Clues"), pg("Puns and Anagrams")], ["", "Puns"])["ok"] is True
    # a named set with no clues beyond the main set fails
    r = sets_named([pg("Hard Clues"), pg("Easier Clues")], [""])
    assert r["ok"] is False and "Easier Clues" in r["says"]
    assert sets_named([pg("Hard Clues")], [""])["ok"] is None
