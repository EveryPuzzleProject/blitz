import json

from blitz import check, ship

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
    p = {"check": got, "editions": {"L1": {"sha256": "f" * 64}, "L2": {"sha256": "0" * 64}}}
    assert "stale" in ship.check_of(p, {"pid": "L1", "xdid": "games1982-11-01c"}) and not ship.check_of(p, {"pid": "L1", "xdid": "games1982-11-01c"})["stale"]
    assert ship.check_of(p, {"pid": "L2", "xdid": "games1982-11-01c"})["stale"]   # the edition was remade since
    assert ship.check_of(p, {"pid": "L1", "xdid": "games1999-01-01"}) is None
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
