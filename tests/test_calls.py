"""Slice 2 of design/rethink.md: a person's call from the site into calls.jsonl, and decide remaking the puzzle from
it; the local server's stand-in for the calls table; and the three minor items the review of #140 left."""
import json
import threading
import urllib.request
from pathlib import Path

import pytest

from blitz import formats
from blitz.run import calls as C, checks, compare, decide, serve, trace
from blitz.run import folder as F
from test_run import ALL, CLUES, GRID, HEAD, make, run_all, tight_trace


def row(i, value, choice, **kw):
    return {"id": i, "pid": "p1", "value": value, "choice": choice, "who": "Pat", "user_id": "u1",
            "at": f"2026-12-07T00:00:0{i}Z", **kw}


def take(d: Path, *rows):
    return C.take_in(d.parent, list(rows))


def test_a_reading_call_settles_a_difference_and_is_taken_once(tmp_path):
    d = make(tmp_path, HEAD + GRID + CLUES, HEAD + GRID + CLUES.replace("Buzzer", "Buzzar"))
    assert run_all(d)["decision"] == "wait"
    r = row(1, "clue:A3", "reading", reading=1, shown={"chosen": "Buzzer", "tightness": "tight"})
    assert take(d, r)["taken"] == {"p1": 1}
    line = C.read(d)[0]
    assert line["who"] == {"kind": "person", "name": "Pat", "account": "u1"} and line["at"] == r["at"] and line["taken_in"]
    assert line["chosen"] == "Buzzer" and line["settles"] and line["site"]["id"] == 1 and line["crop"]["tightness"] == "tight"
    again = take(d, r)
    assert again["taken"] == {} and again["already"] == 1
    out = decide.run(d)   # only calls.jsonl changed since checks: decide re-runs checks, then decides
    assert out["decision"] == "ship" and out["called_by_person"] == ["clue:A3"] and out["unsettled"] == []
    tx = (d / "transcription.xd").read_text(encoding="utf-8")
    assert "A3. Buzzer ~ BEE" in tx and "Called by a person: A3 (Pat, reading 1)" in tx
    assert "checks re-run first" in F.load(d, "puzzle.json")["log"][-1]["says"]
    assert formats.check_puzzle_folder(d) == []


def test_typed_cannot_tell_and_misprint(tmp_path):
    d = make(tmp_path, HEAD + GRID + CLUES, HEAD + GRID + CLUES.replace("Taxi", "Taxl"))
    run_all(d)
    take(d, row(1, "clue:A1", "typed", typed="Feline pet"),
         row(2, "clue:D1", "cannot tell"),
         row(3, "clue:D2", "misprint", reading=1, correction="Digit of a foot", shown={"chosen": "Digit on a foot"}))
    out = decide.run(d)
    assert out["decision"] == "ship" and out["grade"] == "incomplete"
    assert out["typed"] == ["clue:A1"] and out["misprints"] == ["clue:D2"]
    tx = (d / "transcription.xd").read_text(encoding="utf-8")
    assert "A1. Feline pet ~ CAT" in tx and "D1. [unreadable] ~ CAB" in tx and "D2. Digit on a foot ~ TOE" in tx
    assert "Typed by hand: A1" in tx and "Left unreadable by a person: D1" in tx
    assert "Misprint, as printed: D2 (proposed correction: Digit of a foot)" in tx


def test_wrong_waits_until_a_later_call(tmp_path):
    d = make(tmp_path, HEAD + GRID + CLUES, HEAD + GRID + CLUES)
    assert run_all(d)["decision"] == "ship"
    take(d, row(1, "cell:r1c2", "wrong", note="the key has an E"))
    out = decide.run(d)
    assert out["decision"] == "wait" and out["marked_wrong"] == ["cell:r1c2"]
    assert any("marked wrong by Pat: the key has an E" in w for w in out["waits"])
    take(d, row(2, "cell:r1c2", "reading", reading=2, shown={"chosen": "A"}))
    assert decide.run(d)["decision"] == "ship"


def test_a_typed_square_fails_the_answers_until_the_crossings_agree(tmp_path):
    d = make(tmp_path, HEAD + GRID + CLUES, HEAD + GRID + CLUES)
    run_all(d)
    take(d, row(1, "cell:r1c1", "typed", typed="x"))
    out = decide.run(d)
    assert out["decision"] == "ship"   # answers come from the grid: the merge's answers follow the square
    assert "A1. Feline ~ XAT" in (d / "transcription.xd").read_text(encoding="utf-8")
    assert out["typed"] == ["cell:r1c1"]


def test_a_person_call_settles_a_clue_with_no_box(tmp_path):
    d = make(tmp_path, HEAD + GRID + CLUES, HEAD + GRID + CLUES)
    compare.run(d)
    tight_trace(d, ["clue:A1", "clue:A3", "clue:D1"])   # D2 has no box (as L044 D15)
    checks.run(d)
    assert decide.run(d)["waits"] == ["no box on the page for 1 clue(s): D2"]
    take(d, row(1, "clue:D2", "reading", reading=1, shown={"chosen": "Digit on a foot", "tightness": "page"}))
    out = decide.run(d)
    assert out["decision"] == "ship" and C.read(d)[0]["crop"]["tightness"] == "page"


def test_refused_rows(tmp_path):
    d = make(tmp_path, HEAD + GRID + CLUES, HEAD + GRID + CLUES)
    run_all(d)
    res = take(d, row(1, "clue:A99", "reading", reading=1),
               row(2, "clue:A1", "reading", reading=3),
               row(3, "clue:A1", "reading", reading=1, shown={"chosen": "Feline friend"}),
               row(4, "clue:A1", "misprint", reading=1),
               row(5, "clue:A1", "maybe"),
               row(6, "grid", "typed", typed="3x3"),
               row(7, "cell:r1c1", "typed", typed="AB"))
    whys = [w for _, _, w in res["refused"]]
    assert len(whys) == 7 and not (d / "calls.jsonl").exists()
    assert any("neither reading" in w for w in whys) and any("voting pair" in w for w in whys)
    assert any("the page showed" in w for w in whys) and any("no correction" in w for w in whys)
    assert C.take_in(tmp_path / "puzzles", [dict(row(8, "clue:A1", "wrong"), pid="nope")])["no_folder"] == ["nope"]


def test_a_person_call_stands_over_a_model_settle(tmp_path):
    d = make(tmp_path, HEAD + GRID + CLUES, HEAD + GRID + CLUES.replace("Buzzer", "Buzzar"))
    run_all(d)
    c = F.load(d, "compare.json")
    c["differ"][0]["settled"] = {"by": "adjudicator", "value": "Buzzar", "reading": 2}
    F.save(d, "compare.json", c)
    (d / "calls.jsonl").write_text(json.dumps({"value": "clue:A3", "who": {"kind": "model"}, "chosen": "Buzzar",
                                               "settles": True}) + "\n", encoding="utf-8")
    checks.run(d)
    assert decide.run(d)["settled_by_model"] == ["clue:A3"]
    take(d, row(1, "clue:A3", "reading", reading=1, shown={"chosen": "Buzzer"}))
    out = decide.run(d)
    assert out["settled_by_model"] == [] and out["called_by_person"] == ["clue:A3"]
    assert "A3. Buzzer ~ BEE" in (d / "transcription.xd").read_text(encoding="utf-8")


# ---- the three minor items from the review of #140 --------------------------------------------------------------

def test_trace_records_the_pages_it_was_made_from(tmp_path):
    d = make(tmp_path, HEAD + GRID + CLUES, HEAD + GRID + CLUES)
    compare.run(d)
    F.save(d, "trace.json", {"readings": [1, 2], "inputs": F.inputs(d, ["readings/1.xd", "readings/2.xd", F.PAGES]),
                             "values": {i: {"tightness": "tight", "boxes": [{"box": [0, 0, 9, 9]}]} for i in ALL}, "squares": {}})
    checks.run(d)
    assert decide.run(d)["decision"] == "ship"
    p = F.load(d, "puzzle.json")
    p["pages"][0]["leaf"] = 2   # locate --force with another page
    F.save(d, "puzzle.json", p)
    with pytest.raises(decide.Stale, match="puzzle.json#pages changed"):
        decide.run(d)
    assert any("puzzle.json#pages" in m for _, m in formats.check_puzzle_folder(d))
    assert "F.PAGES" in Path(trace.__file__).read_text(encoding="utf-8")   # trace itself records it


def test_a_changed_reading_says_restore_or_reread(tmp_path):
    d = make(tmp_path, HEAD + GRID + CLUES, HEAD + GRID + CLUES)
    run_all(d)
    (d / "readings" / "2.xd").write_text(HEAD + GRID + CLUES.replace("Taxi", "Cab"), encoding="utf-8")
    with pytest.raises(decide.Stale, match="Restore it, or re-read as a new number"):
        decide.run(d)


def test_calls_appearing_after_checks_are_noticed(tmp_path):
    d = make(tmp_path, HEAD + GRID + CLUES, HEAD + GRID + CLUES)
    run_all(d)
    assert F.load(d, "checks.json")["inputs"]["calls.jsonl"] is None
    take(d, row(1, "clue:A1", "wrong"))
    assert any("calls.jsonl appeared since" in m for _, m in formats.check_puzzle_folder(d))


# ---- the local server ---------------------------------------------------------------------------------------

def test_local_server_serves_the_folder_and_stands_in_for_the_calls_table(tmp_path):
    d = make(tmp_path, HEAD + GRID + CLUES, HEAD + GRID + CLUES)
    run_all(d)
    dirs = serve.puzzle_dirs([tmp_path / "puzzles"])
    assert list(dirs) == ["p1"]
    idx = serve.index(dirs)["puzzles"][0]
    assert idx["title"] == "Tiny" and idx["state"] == "settled" and "readings/1.xd" in idx["files"]
    store = tmp_path / "site-calls.jsonl"
    srv_thread = threading.Thread(target=serve.serve, args=(dirs, tmp_path / "cache", store, 8799), daemon=True)
    srv_thread.start()
    import time
    for _ in range(50):
        try:
            urllib.request.urlopen("http://127.0.0.1:8799/api/version", timeout=1)
            break
        except OSError:
            time.sleep(0.05)
    get = lambda p: urllib.request.urlopen("http://127.0.0.1:8799" + p, timeout=5).read()
    assert b"const SITE" in get("/review/puzzle/")
    assert json.loads(get("/files/index.json"))["puzzles"][0]["id"] == "p1"
    assert get("/files/p1/transcription.xd").startswith(b"Title: Tiny")
    with pytest.raises(urllib.error.HTTPError):
        get("/files/p1/../../secret.txt")
    req = urllib.request.Request("http://127.0.0.1:8799/api/calls", method="POST", headers={"Content-Type": "application/json"},
                                 data=json.dumps({"pid": "p1", "value": "clue:A3", "choice": "reading", "reading": 1,
                                                  "who": "Pat", "shown": {"chosen": "Buzzer"}}).encode())
    r = json.loads(urllib.request.urlopen(req, timeout=5).read())
    assert r["id"] == 1 and r["user_id"] == "local" and r["at"]
    assert json.loads(get("/api/calls?pid=p1"))[0]["value"] == "clue:A3"
    assert not (d / "calls.jsonl").exists()   # the server never writes a puzzle folder
    assert C.take_in(tmp_path / "puzzles", C.local_rows(store))["taken"] == {"p1": 1}
