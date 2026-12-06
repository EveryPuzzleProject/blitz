import json

import pytest

from blitz import edition, headers, ship

XD = """Title: {title}
Author: {author}
Date: 1982-11-01
{more}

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
"""


def _repo(tmp_path):
    """Four published editions: three by a person, one whose Author is a job title; one withdrawn."""
    repo = tmp_path / "games"
    (repo / "edition").mkdir(parents=True)
    cols = ["xdid", "date", "number", "status", "why", "transcription", "transcription_sha256", "edition", "edition_sha256"]
    ids = [f"games1982-11-01{c}" for c in "abcde"]
    texts = {x: XD.format(title=f"Puzzle {i}", author="Crossword Editor" if i == 2 else "Ann Bee", more="Byline: by Ann Bee\n" if i == 0 else "")
             for i, x in enumerate(ids)}
    rows = [[x, "1982-11-01", "", "withdrawn" if x == ids[4] else "published", "", "", "", f"edition/{x}.xd", edition.sha256(texts[x])] for x in ids]
    for x in ids:
        (repo / "edition" / f"{x}.xd").write_text(texts[x], encoding="utf-8")
    (repo / "shipped.tsv").write_text("\n".join("\t".join(r) for r in [cols, *rows]) + "\n", encoding="utf-8")
    (repo / "pipeline" / "ship").mkdir(parents=True)
    (repo / "pipeline" / "ship" / "b1.json").write_text(json.dumps({"batch": "b1", "puzzles": [{"pid": "L3", "xdid": ids[2]}]}), encoding="utf-8")
    return repo, ids


def _findings(t, *findings, **over):
    return {"format": "header-review-findings/1", "table_sha256": t["sha256"], "by": "a model", "at": "t", "says": "Read 4 rows.", "findings": list(findings), **over}


def test_the_table_is_every_published_editions_headers(tmp_path):
    repo, ids = _repo(tmp_path)
    t = headers.table(repo, "games")
    assert [p["xdid"] for p in t["puzzles"]] == ids[:4] and t["headers"] == ["Title", "Author", "Byline", "Date"]
    third = t["puzzles"][2]
    assert third["headers"] == {"Title": "Puzzle 2", "Author": "Crossword Editor", "Date": "1982-11-01"} and third["size"] == "4x3"
    assert third["pid"] == "L3" and third["batch"] == "b1" and third["edition_sha256"] == edition.sha256((repo / "edition" / f"{ids[2]}.xd").read_text(encoding="utf-8"))
    assert headers.table(repo, "games")["sha256"] == t["sha256"]   # the same table, the same fingerprint, whenever it is made
    headers.write_table(repo, t)
    assert headers.read_table(repo)["sha256"] == t["sha256"]
    kept = json.loads((repo / "pipeline" / "header-review" / "table.json").read_text(encoding="utf-8"))
    kept["puzzles"][0]["headers"]["Author"] = "Someone Else"   # a table edited by hand is not the table
    (repo / "pipeline" / "header-review" / "table.json").write_text(json.dumps(kept), encoding="utf-8")
    assert headers.read_table(repo) is None
    kept = {**t, "skipped": 3}   # every part of a kept table is checked, the list of what it did not read too
    (repo / "pipeline" / "header-review" / "table.json").write_text(json.dumps(kept), encoding="utf-8")
    assert headers.read_table(repo) is None
    long = "A" * 400   # a value too long to keep whole says it was cut
    assert headers._value(long) == "A" * 299 + "\u2026" and headers._value(" Ann Bee ") == "Ann Bee"
    with pytest.raises(ValueError, match="is not there"):
        headers.table(tmp_path / "nowhere", "games")


def test_findings_are_taken_only_when_they_hold_up(tmp_path):
    repo, ids = _repo(tmp_path)
    t = headers.table(repo, "games")
    finding = {"code": "not-a-name", "header": "Author", "xdids": [ids[2]], "says": "a job title"}
    got, why = headers.read_findings(_findings(t, finding), t)
    assert why == "" and got["findings"] == [{**finding, "level": "error"}]
    assert headers.read_findings(_findings(t), t)[0]["findings"] == []   # nothing found is a review too
    assert headers.read_findings(_findings(t, {"code": "missing", "header": "Byline", "xdids": [ids[1]], "says": "no Byline"}), t)[0]
    for bad, said in ((_findings(t, finding, format="other/1"), "not header-review-findings/1"), (_findings(t, finding, table_sha256="0" * 64), "made again since"),
                      (_findings(t, finding, says=""), "does not say"), (_findings(t, findings="none"), "no list"),
                      (_findings(t, {**finding, "code": "made-up"}), "no known code"), (_findings(t, {**finding, "says": " "}), "no known code"),
                      (_findings(t, {**finding, "header": "Editor"}), "a header the table does not have"), (_findings(t, {**finding, "header": ["Author"]}), "a header"),
                      (_findings(t, {**finding, "xdids": []}), "names no puzzle"), (_findings(t, {**finding, "xdids": [ids[2], ids[2]]}), "twice"),
                      (_findings(t, {**finding, "xdids": [ids[4]]}), "a puzzle the table does not have"), (_findings(t, {**finding, "xdids": [{"x": 1}]}), "a puzzle the table does not have"),
                      (_findings(t, {**finding, "header": "Byline", "xdids": [ids[1]]}), "a value no puzzle it names has"),
                      (_findings(t, {"code": "missing", "header": "Author", "xdids": [ids[1]], "says": "no Author"}), "and it has one"),
                      (_findings(t, *[finding] * 201), "more than 200"), ("not a dict", "not header-review-findings/1")):
        got, why = headers.read_findings(bad, t)
        assert got is None and said in why, (bad, why)


def test_collecting_and_what_ship_makes_of_it(tmp_path):
    repo, ids = _repo(tmp_path)
    with pytest.raises(ValueError, match="make the table first"):
        headers.collect(repo, "games")
    t = headers.table(repo, "games")
    headers.write_table(repo, t)
    assert headers.collect(repo, "games")["state"] == "waiting"
    f = repo / "pipeline" / "header-review" / "findings.json"
    f.write_text(json.dumps(_findings(t, {"code": "made-up", "header": "Author", "xdids": [ids[2]], "says": "x"})), encoding="utf-8")
    d = headers.collect(repo, "games")
    assert d["state"] == "refused" and "no known code" in d["refused"] and d["puzzles"] == []
    # the value a finding is about is the table's, whatever the reviewer's file carries
    f.write_text(json.dumps(_findings(t, {"code": "not-a-name", "header": "Author", "xdids": [ids[2]], "says": "a job title", "value": "Ann Bee"},
                                      {"code": "name-variant", "header": "Title", "xdids": [ids[0], ids[2]], "says": "numbered alike"})), encoding="utf-8")
    d = headers.collect(repo, "games")
    assert d["state"] == "reviewed" and d["counts"] == {"read": 4, "findings": 2, "named": 2, "clean": 2, "error": 1, "warning": 1, "remade": 0, "gone": 0, "new": 0}
    z = next(p for p in d["puzzles"] if p["xdid"] == ids[2])
    assert z["level"] == "error" and z["findings"][0] == {"code": "not-a-name", "level": "error", "header": "Author", "where": "header:Author",
                                                         "value": "Crossword Editor", "says": "a job title", "with": []}
    assert z["findings"][1]["with"] == [ids[0]] and z["findings"][1]["value"] == "Puzzle 2"
    assert next(c for c in d["codes"] if c["code"] == "not-a-name")["found"] == 1
    # every finding of a puzzle is carried: sixty about one puzzle are sixty in the record; a header the proof page
    # has no row for has no row
    many = headers.collect(repo, "games")
    many["puzzles"][0]["findings"] = [{**z["findings"][0], "header": "Difficulty", "where": "header:Difficulty"}] * 60
    headers.write(repo, many)
    kept = ship.header_review(repo)["puzzles"][many["puzzles"][0]["xdid"]]["findings"]
    assert len(kept) == 60 and kept[0]["row"] == ""
    headers.write(repo, d)
    got = ship.header_review(repo)
    assert got["state"] == "reviewed" and got["table"]["headers"] == t["headers"] and got["reviewer"]["by"] == "a model" and got["counts"]["named"] == 2
    h = got["puzzles"][ids[2]]["findings"][0]
    assert h["row"] == "ev:author" and h["value"] == "Crossword Editor" and h["header"] == "Author"
    p = {"hreview": got, "editions": {"L3": {"sha256": z["edition_sha256"]}, "L9": {"sha256": "0" * 64}}}
    assert ship.headers_of(p, {"pid": "L3", "xdid": ids[2]})["stale"] is False and ship.headers_of(p, {"pid": "L9", "xdid": ids[2]})["stale"] is True
    assert ship.headers_of(p, {"pid": "L3", "xdid": ids[2], "reason": "xd-exists"}) is None and ship.headers_of(p, {"pid": "L3", "xdid": ids[1]}) is None
    # since the table: one edition remade, one withdrawn, one published
    rows = (repo / "shipped.tsv").read_text(encoding="utf-8").splitlines()
    rows[1] = rows[1].rsplit("\t", 1)[0] + "\t" + "1" * 64
    rows[2] = rows[2].replace("\tpublished\t", "\twithdrawn\t")
    rows[5] = rows[5].replace("\twithdrawn\t", "\tpublished\t")
    (repo / "shipped.tsv").write_text("\n".join(rows) + "\n", encoding="utf-8")
    d = headers.collect(repo, "games")
    assert d["remade"] == [ids[0]] and d["gone"] == [ids[1]] and d["new"] == [ids[4]] and d["state"] == "reviewed"
    # the table made again: the findings are about the old one
    headers.write_table(repo, headers.table(repo, "games"))
    assert headers.collect(repo, "games")["state"] == "refused"
    (repo / "pipeline" / "header-review.json").write_text('{"format": "other/1", "puzzles": []}', encoding="utf-8")
    assert "is not header-review/1" in ship.header_review(repo)["problem"] and ship.header_review(tmp_path) is None
