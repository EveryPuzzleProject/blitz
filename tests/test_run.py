"""The run for one puzzle (blitz.run): compare, checks, decide, trace's aligner, adjudicate's guards, and
the puzzle folder's format check, on a small made-up puzzle."""
import json
from pathlib import Path

from blitz import formats
from blitz.run import adjudicate, checks, compare, decide, trace
from blitz.run import folder as F

HEAD = "Title: Tiny\nAuthor: Ann Bee\nByline: by Ann Bee\n\n\n"
GRID = "CAT\nA#O\nBEE\n\n\n"
CLUES = ("A1. Feline ~ CAT\nA3. Buzzer ~ BEE\n\nD1. Taxi ~ CAB\nD2. Digit on a foot ~ TOE\n")


def make(tmp: Path, xd1: str, xd2: str, doubts2: str = "") -> Path:
    d = tmp / "puzzles" / "p1"
    (d / "readings").mkdir(parents=True)
    F.save(d, "puzzle.json", {"format": F.FORMAT, "id": "p1", "publication": "test", "issue": "2000-01-01",
                              "kind": "crossword", "grid_size": {"cols": 3, "rows": 3},
                              "pages": [{"source": "ia:s", "scan": "s", "leaf": 1, "role": "grid", "area": None, "how": "test"}],
                              "state": "read", "log": []})
    for n, xd, dbt in ((1, xd1, ""), (2, xd2, doubts2)):
        (d / "readings" / f"{n}.xd").write_text(xd, encoding="utf-8")
        (d / "readings" / f"{n}.doubts.tsv").write_text("\t".join(F.DOUBT_COLUMNS) + "\n" + dbt, encoding="utf-8")
        F.save(d, f"readings/{n}.json", {"reading": n, "role": "reader", "model": "m", "rules": "read/1", "pages": {},
                                        "made": F.now(), "tool": F.TOOL, "xd": F.text_sha(d / "readings" / f"{n}.xd")})
    return d


def tight_trace(d: Path, ids):
    F.save(d, "trace.json", {"values": {i: {"tightness": "tight", "boxes": [{"page": "s/1", "scan": "s", "leaf": 1, "box": [0, 0, 9, 9]}]}
                                        for i in ids}, "squares": {}})


def test_agreeing_readings_ship(tmp_path):
    d = make(tmp_path, HEAD + GRID + CLUES, HEAD + GRID + CLUES)
    c = compare.run(d)
    assert c["counts"]["differ"] == 0 and c["counts"]["agreement"] == 1.0
    tight_trace(d, ["clue:A1", "clue:A3", "clue:D1", "clue:D2"])
    ch = checks.run(d)
    assert ch["failed"] == 0, ch["checks"]
    out = decide.run(d)
    assert out["decision"] == "ship" and out["grade"] == "clean"
    assert F.load(d, "puzzle.json")["state"] == "settled"
    assert "A1. Feline ~ CAT" in (d / "transcription.xd").read_text(encoding="utf-8")
    assert formats.check_puzzle_folder(d) == []


def test_difference_waits_until_settled_from_sight(tmp_path):
    d = make(tmp_path, HEAD + GRID + CLUES, HEAD + GRID + CLUES.replace("Buzzer", "Buzzar"))
    c = compare.run(d)
    assert [x["id"] for x in c["differ"]] == ["clue:A3"]
    tight_trace(d, ["clue:A1", "clue:A3", "clue:D1", "clue:D2"])
    checks.run(d)
    assert decide.run(d)["decision"] == "wait"
    # the adjudicator picks reading 1 from sight: the value settles and the puzzle passes
    c = F.load(d, "compare.json")
    c["differ"][0]["route"] = {"to": "adjudicate", "id": "v001"}
    F.save(d, "compare.json", c)
    task = tmp_path / "adj"
    task.mkdir()
    (task / ".task.json").write_text(json.dumps({"rules": "adjudicate/1", "readings": ["1", "2"]}), encoding="utf-8")
    (task / "answers.tsv").write_text("id\tchoice\thow\tseen\twhy\nv001\t1\tsight\t\tclear e\n", encoding="utf-8")
    assert adjudicate.collect(d, task, "m3", None, None)["settled"] == 1
    checks.run(d)
    out = decide.run(d)
    assert out["decision"] == "ship" and out["settled_by_model"] == ["clue:A3"]
    assert "Settled by a model, from sight: A3" in (d / "transcription.xd").read_text(encoding="utf-8")
    assert formats.check_puzzle_folder(d) == []


def test_context_pick_and_loose_box_wait(tmp_path):
    d = make(tmp_path, HEAD + GRID + CLUES, HEAD + GRID + CLUES.replace("Taxi", "Taxl"))
    compare.run(d)
    F.save(d, "trace.json", {"values": {"clue:D1": {"tightness": "loose", "boxes": [{"page": "s/1", "box": [0, 0, 9, 9]}]}}, "squares": {}})
    c = F.load(d, "compare.json")
    assert adjudicate.route(c["differ"][0], F.load(d, "trace.json")) == ("person", "the text's box is loose")
    c["differ"][0]["route"] = {"to": "adjudicate", "id": "v001"}
    F.save(d, "compare.json", c)
    task = tmp_path / "adj"
    task.mkdir()
    (task / ".task.json").write_text(json.dumps({"rules": "adjudicate/1", "readings": ["1", "2"]}), encoding="utf-8")
    (task / "answers.tsv").write_text("id\tchoice\thow\tseen\twhy\nv001\t1\tcontext\t\tmakes sense\n", encoding="utf-8")
    assert adjudicate.collect(d, task, "m3", None, None)["waits"] == 1
    call = json.loads((d / "calls.jsonl").read_text(encoding="utf-8"))
    assert call["settles"] is False and call["waits"] == "a pick by context"


def test_guess_waits_and_context_likely_is_marked(tmp_path):
    doubts = "cell r1c1\tC\tlikely\tcontext\tG\tblot\nD2\tDigit on a foot\tguess\tsight\t\tsmudge\n"
    d = make(tmp_path, HEAD + GRID + CLUES, HEAD + GRID + CLUES, doubts)
    compare.run(d)
    tight_trace(d, ["clue:A1", "clue:A3", "clue:D1", "clue:D2"])
    checks.run(d)
    out = decide.run(d)
    assert out["decision"] == "wait" and any("guessed" in w for w in out["waits"])
    assert out["solved_not_read"] == ["cell:r1c1"]
    assert "Solved, not read: r1c1" in (d / "transcription.xd").read_text(encoding="utf-8")


def test_checks_find_numbering_and_answer_faults(tmp_path):
    bad = CLUES.replace("D2. Digit on a foot ~ TOE\n", "D3. Digit on a foot ~ TOE\n")
    d = make(tmp_path, HEAD + GRID + bad, HEAD + GRID + bad)
    compare.run(d)
    ch = checks.run(d)
    failed = {c["code"] for c in ch["checks"] if c["ok"] is False}
    assert "labels-match" in failed


def test_shape_doubt_holds(tmp_path):
    d = make(tmp_path, HEAD + GRID + CLUES, HEAD + GRID + CLUES, "shape\t\tlikely\tsight\t\tcircled squares spell a word\n")
    compare.run(d)
    tight_trace(d, ["clue:A1", "clue:A3", "clue:D1", "clue:D2"])
    checks.run(d)
    assert decide.run(d)["decision"] == "hold"
    assert F.load(d, "puzzle.json")["state"] == "held"


def test_extra_reading_is_compared_without_a_vote(tmp_path):
    d = make(tmp_path, HEAD + GRID + CLUES, HEAD + GRID + CLUES)
    (d / "readings" / "3.xd").write_text(HEAD + GRID + CLUES.replace("Feline", "Felines"), encoding="utf-8")
    F.save(d, "readings/3.json", {"reading": 3, "role": "extra", "model": "cheap"})
    c = compare.run(d)
    assert c["readings"] == [1, 2] and c["counts"]["differ"] == 0
    assert c["extra"]["3"]["on the pair's agreed values"]["differs"] == 1


def test_aligner_boxes_a_clue_from_ocr_lines():
    lines = [{"text": "1 Feline", "x0": 10, "y0": 10, "x1": 90, "y1": 30},
             {"text": "4 Buzzer of", "x0": 10, "y0": 40, "x1": 110, "y1": 60},
             {"text": "the hive", "x0": 10, "y0": 62, "x1": 80, "y1": 82}]
    res = trace.align([{"id": "clue:A1", "group": "A^", "texts": ["1 Feline"]},
                       {"id": "clue:A3", "group": "A^", "texts": ["4 Buzzer of the hive"]}], [trace.Page("p", lines)])
    assert res["clue:A1"]["status"] == "high"
    assert res["clue:A3"]["status"] == "high" and res["clue:A3"]["boxes"][0]["box"] == [10, 40, 110, 82]


def test_format_check_finds_a_changed_reading(tmp_path):
    d = make(tmp_path, HEAD + GRID + CLUES, HEAD + GRID + CLUES)
    (d / "readings" / "1.xd").write_text(HEAD + GRID + CLUES + "\n", encoding="utf-8")
    assert any("changed since it was collected" in t for _, t in formats.check_puzzle_folder(d))
