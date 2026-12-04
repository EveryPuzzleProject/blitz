import json

import pytest

from blitz import audit, edition, ship

XD = """Title: On the Rise
Author: Ann Bee
Date: 1982-11-01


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
    """Sixteen published editions, the first doubted by the edition check; a packet for the first."""
    repo = tmp_path / "games"
    (repo / "edition").mkdir(parents=True)
    cols = ["xdid", "date", "number", "status", "why", "transcription", "transcription_sha256", "edition", "edition_sha256"]
    ids = [f"games1982-11-01{c}" for c in "abcdefghijklmnop"]
    rows = [[x, "1982-11-01", "", "published", "", "", "", f"edition/{x}.xd", edition.sha256(XD)] for x in ids]
    for x in ids:
        (repo / "edition" / f"{x}.xd").write_text(XD, encoding="utf-8")
    (repo / "shipped.tsv").write_text("\n".join("\t".join(r) for r in [cols, *rows]) + "\n", encoding="utf-8")
    (repo / "pipeline" / "ship").mkdir(parents=True)
    (repo / "pipeline" / "edition-check.json").write_text(json.dumps({"format": "edition-check/1", "made": "t", "commit": "c", "puzzles": [
        {"xdid": ids[0], "findings": [{"code": "unseen-answers", "says": "2 answers no puzzle has"}, {"code": "no-title", "says": "no Title"}]}]}), encoding="utf-8")
    (repo / "pipeline" / "ship" / "b1.json").write_text(json.dumps({"batch": "b1", "puzzles": [{"pid": "L1", "xdid": ids[0]}]}), encoding="utf-8")
    proof = tmp_path / "proof"
    (proof / "L1").mkdir(parents=True)
    (proof / "L1" / "answers.png").write_bytes(b"png")
    return repo, proof, ids


def _verdict(item, **over):
    return {"format": "scan-audit-verdict/1", "xdid": item["xdid"], "edition_sha256": item["edition_sha256"], "by": "a model", "at": "t",
            "looked_at": ["answers.png"], "verdict": "agrees", "says": "All rows match.", "findings": [], **over}


def test_the_plan_takes_the_doubted_and_a_fixed_sample_of_the_rest(tmp_path):
    repo, proof, ids = _repo(tmp_path)
    d = audit.plan(repo, "games", [proof])
    first = d["puzzles"][0]
    assert first["xdid"] == ids[0] and first["why"] == ["edition check: unseen-answers"] and first["doubts"] == ["2 answers no puzzle has"]
    assert first["pid"] == "L1" and first["batch"] == "b1" and first["images"] == ["answers.png"] and first["edition_sha256"] == edition.sha256(XD)
    rest = [i for i in d["puzzles"][1:]]
    assert all(i["why"] == ["sample"] and audit.sampled(i["xdid"]) for i in rest) and len(rest) == sum(audit.sampled(x) for x in ids[1:])
    assert ("sample" in first["why"]) == audit.sampled(ids[0])   # a doubted puzzle the sample also picks says so
    assert [i["xdid"] for i in audit.plan(repo, "games", [proof])["puzzles"]] == [i["xdid"] for i in d["puzzles"]]   # the same puzzles every run
    kept = json.loads(audit.write_plan(repo, d).read_text(encoding="utf-8"))
    assert "_packet" not in kept["puzzles"][0] and kept["rule"]["targets"] == list(audit.TARGETS)   # no machine's paths in the repo
    with pytest.raises(ValueError, match="is not there"):
        audit.plan(tmp_path / "nowhere", "games", [])


def test_a_verdict_is_taken_only_when_it_holds_up():
    item, grid = {"xdid": "x", "edition_sha256": "s", "why": ["sample"]}, ["CAT#", "OREO", "#TEN"]
    ok = lambda **over: audit.read_verdict(_verdict(item, **over), item, grid)
    assert ok()[0]["verdict"] == "agrees" and ok()[1] == ""
    finding = {"code": "square-not-a-letter", "where": "cell:r1c1", "says": "the key prints a dollar sign"}
    got, _ = ok(verdict="differs", findings=[finding])
    assert got["findings"] == [{**finding, "level": "error"}]
    assert ok(verdict="agrees", findings=[{"code": "square-marked", "where": "grid", "says": "row 2 is shaded"}])[0]   # a warning goes with agrees
    for over, why in (({"format": "other/1"}, "not scan-audit-verdict/1"), ({"xdid": "y"}, "another puzzle"), ({"edition_sha256": "old"}, "remade since"),
                      ({"verdict": "fine"}, "not one of"), ({"looked_at": ["cover.jpg"]}, "which of the packet's images"),
                      ({"verdict": "differs"}, "names no square"), ({"findings": [finding]}, "names a square that does not"),
                      ({"verdict": "differs", "findings": [{**finding, "where": "cell:r4c1"}]}, "outside the grid"),
                      ({"verdict": "differs", "findings": [{**finding, "code": "made-up"}]}, "no known code")):
        got, said = ok(**over)
        assert got is None and why in said, (over, said)
    assert audit.read_verdict("not a dict", item, grid)[0] is None
    # a file a model wrote is refused, never a crash: wrong types, a number too long to read, a place that is no square
    for over in ({"verdict": ["agrees"]}, {"verdict": {}}, {"findings": [{**finding, "code": ["x"]}]},
                 {"verdict": "differs", "findings": [{**finding, "where": "cell:r" + "1" * 5000 + "c1"}]},
                 {"verdict": "differs", "findings": [{**finding, "where": ""}]}, {"verdict": "differs", "findings": [{**finding, "where": "clue:A999"}]}):
        assert ok(**over)[0] is None, over
    # none is cut: an error past the fortieth finding is not lost
    marked = [{"code": "square-marked", "where": "grid", "says": "shaded"}] * 40
    assert ok(findings=marked)[0] and "more than 40" in ok(findings=marked + [finding])[1]
    # a square is of its own row
    assert audit.read_verdict(_verdict(item, verdict="differs", findings=[{**finding, "where": "cell:r2c4"}]), item, ["CAT#", "OR", "#TEN"])[0] is None


def test_collecting_and_what_ship_makes_of_it(tmp_path):
    repo, proof, ids = _repo(tmp_path)
    audit.write_plan(repo, audit.plan(repo, "games", [proof]))
    with pytest.raises(ValueError, match="make the plan first"):
        audit.collect(tmp_path, "games")
    planned = json.loads((repo / "pipeline" / "scan-audit" / "plan.json").read_text(encoding="utf-8"))["puzzles"]
    a, b = planned[0], planned[1]
    put = lambda item, **over: (repo / "pipeline" / "scan-audit" / f"{item['xdid']}.json").write_text(json.dumps(_verdict(item, **over)), encoding="utf-8")
    put(a, verdict="differs", findings=[{"code": "square-differs", "where": "cell:r2c3", "says": "the key prints an A"}])
    put(b, edition_sha256="0" * 64)
    d = audit.collect(repo, "games")
    assert d["counts"]["audited"] == 1 and d["counts"]["differs"] == 1 and d["counts"]["refused"] == 1 and d["counts"]["waiting"] == len(planned) - 2
    assert d["refused"] == [{"xdid": b["xdid"], "why": "is about an edition that has been remade since"}] and d["puzzles"][0]["why"] == a["why"]
    audit.write(repo, d)
    got = ship.scan_audit(repo)
    z = got["puzzles"][a["xdid"]]
    assert z["verdict"] == "differs" and z["findings"][0]["row"] == "cell:r2c3" and z["looked_at"] == ["answers.png"] and got["rule"]["one_in"] == 8
    p = {"audit": got, "editions": {"L1": {"sha256": a["edition_sha256"]}, "L2": {"sha256": "0" * 64}}}
    assert ship.audit_of(p, {"pid": "L1", "xdid": a["xdid"]})["stale"] is False and ship.audit_of(p, {"pid": "L2", "xdid": a["xdid"]})["stale"] is True
    assert ship.audit_of(p, {"pid": "L1", "xdid": a["xdid"], "reason": "xd-exists"}) is None and ship.audit_of(p, {"pid": "L1", "xdid": "other"}) is None
    # the edition is remade: the verdict that was taken is refused, and the puzzle waits again
    (repo / "edition" / f"{a['xdid']}.xd").write_text(XD.replace("OREO", "ORAO"), encoding="utf-8")
    assert audit.collect(repo, "games")["counts"]["audited"] == 0
    # withdrawn since the plan: a puzzle with no verdict is dropped, not waiting; a newly doubted one is not in the plan
    rows = (repo / "shipped.tsv").read_text(encoding="utf-8").replace(f"{planned[2]['xdid']}\t1982-11-01\t\tpublished", f"{planned[2]['xdid']}\t1982-11-01\t\twithdrawn")
    (repo / "shipped.tsv").write_text(rows, encoding="utf-8")
    late = next(x for x in ids if x not in {i["xdid"] for i in planned})
    ck = json.loads((repo / "pipeline" / "edition-check.json").read_text(encoding="utf-8"))
    ck["puzzles"].append({"xdid": late, "findings": [{"code": "asymmetric", "says": "not symmetric"}]})
    (repo / "pipeline" / "edition-check.json").write_text(json.dumps(ck), encoding="utf-8")
    d = audit.collect(repo, "games")
    assert d["dropped"] == [planned[2]["xdid"]] and planned[2]["xdid"] not in d["waiting"] and d["unplanned"] == [late] and d["counts"]["unplanned"] == 1
    assert ship.scan_audit(repo)["counts"]["planned"] == len(planned)
    with pytest.raises(ValueError, match="whole number"):
        audit.plan(repo, "games", [proof], 0)
    (repo / "pipeline" / "scan-audit.json").write_text('{"format": "other/1", "puzzles": []}', encoding="utf-8")
    assert "is not scan-audit/1" in ship.scan_audit(repo)["problem"] and ship.scan_audit(tmp_path) is None
