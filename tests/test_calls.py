"""Slice 2 of design/rethink.md: a person's call from the site into calls.jsonl, and decide remaking the puzzle from
it; the local server's stand-in for the calls table; and the three minor items the review of #140 left."""
import json
import queue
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


def shown_now(d: Path, r: dict) -> dict:
    """The row as the page sends it: shown.value is the transcription's value it showed."""
    t = compare.values(F.parse_xd((d / "transcription.xd").read_text(encoding="utf-8")))
    return {**r, "shown": {"value": t.get(r["value"]), **(r.get("shown") or {})}}


def take(d: Path, *rows, source="supabase:test", **kw):
    return C.take_in(d.parent, [shown_now(d, r) for r in rows], source, **kw)


def test_a_reading_call_settles_a_difference_and_is_taken_once(tmp_path):
    d = make(tmp_path, HEAD + GRID + CLUES, HEAD + GRID + CLUES.replace("Buzzer", "Buzzar"))
    assert run_all(d)["decision"] == "wait"
    r = row(1, "clue:A3", "reading", reading=1, shown={"chosen": "Buzzer", "tightness": "tight"})
    assert take(d, r)["taken"] == {"p1": 1}
    line = C.read(d)[0]
    assert line["who"] == {"kind": "person", "name": "Pat", "account": "u1"} and line["at"] == r["at"] and line["taken_in"]
    assert line["chosen"] == "Buzzer" and line["settles"] and line["site"] == {"source": "supabase:test", "id": 1} and line["crop"]["tightness"] == "tight"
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
    assert C.take_in(tmp_path / "puzzles", [dict(row(8, "clue:A1", "wrong"), pid="nope")], "supabase:test")["no_folder"] == ["nope"]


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
    # port 0: the system's free port. A fixed one (8799) is shared with any other test run on the machine, and on
    # Windows two servers can bind it at once (SO_REUSEADDR), so a request could reach another run's folder
    got = queue.Queue()
    srv_thread = threading.Thread(target=serve.serve, args=(dirs, tmp_path / "cache", store, 0), kwargs={"ready": got.put}, daemon=True)
    srv_thread.start()
    base = f"http://127.0.0.1:{got.get(timeout=10)}"
    get = lambda p: urllib.request.urlopen(base + p, timeout=5).read()
    assert b"const SITE" in get("/review/puzzle/")
    assert json.loads(get("/files/index.json"))["puzzles"][0]["id"] == "p1"
    assert get("/files/p1/transcription.xd").startswith(b"Title: Tiny")
    with pytest.raises(urllib.error.HTTPError):
        get("/files/p1/../../secret.txt")
    req = urllib.request.Request(base + "/api/calls", method="POST", headers={"Content-Type": "application/json"},
                                 data=json.dumps({"pid": "p1", "value": "clue:A3", "choice": "reading", "reading": 1,
                                                  "who": "Pat", "shown": {"chosen": "Buzzer"}}).encode())
    r = json.loads(urllib.request.urlopen(req, timeout=5).read())
    assert r["id"] == 1 and r["user_id"] == "local" and r["at"]
    assert json.loads(get("/api/calls?pid=p1"))[0]["value"] == "clue:A3"
    assert not (d / "calls.jsonl").exists()   # the server never writes a puzzle folder
    rows = [shown_now(d, r) for r in C.local_rows(store)]
    res = C.take_in(tmp_path / "puzzles", rows, C.local_source(store))
    assert res["taken"] == {} and "local stand-in" in res["refused"][0][2]


# ---- the review of #141 ------------------------------------------------------------------------------------------

def test_a_local_row_and_a_live_row_with_one_id_are_both_taken(tmp_path):
    """B1: rows are known by (source, id); the local stand-in and the live table both count from 1."""
    d = make(tmp_path, HEAD + GRID + CLUES, HEAD + GRID + CLUES)
    run_all(d)
    local = dict(row(1, "clue:A1", "wrong", note="a test"), user_id="local")
    assert take(d, local, source="local:site-calls.jsonl", local_ok=True)["taken"] == {"p1": 1}
    live = row(1, "clue:A3", "wrong", note="a person")
    res = take(d, live)
    assert res["taken"] == {"p1": 1} and res["already"] == 0
    assert take(d, live)["already"] == 1 and take(d, local, source="local:site-calls.jsonl", local_ok=True)["already"] == 1
    assert decide.run(d)["marked_wrong"] == ["clue:A3"]   # the live one stands; the local test settles and marks nothing


def test_local_and_agent_calls_settle_nothing(tmp_path):
    """B2: a call from the local stand-in is a test, or an agent's; neither is a person's, so a clue with no box waits."""
    d = make(tmp_path, HEAD + GRID + CLUES, HEAD + GRID + CLUES)
    compare.run(d)
    tight_trace(d, ["clue:A1", "clue:A3", "clue:D1"])
    checks.run(d)
    assert decide.run(d)["decision"] == "wait"
    r = dict(row(1, "clue:D2", "reading", reading=1, shown={"chosen": "Digit on a foot", "tightness": "page"}), user_id="local")
    assert take(d, r, source="local:x")["refused"][0][2].startswith("a row from the local stand-in")
    assert take(d, r, source="local:x", local_ok=True)["taken"] == {"p1": 1}
    assert C.read(d)[-1]["who"]["kind"] == "local test" and C.read(d)[-1]["settles"] is False
    assert take(d, dict(r, id=2), source="local:x", local_ok=True, agent="claude-opus-5-5 (builder)")["taken"] == {"p1": 1}
    line = C.read(d)[-1]
    assert line["who"] == {"kind": "agent", "name": "claude-opus-5-5 (builder)"} and line["settles"] is False
    out = decide.run(d)
    assert out["decision"] == "wait" and out["called_by_person"] == [] and "D2" in out["waits"][-1]


def test_every_row_of_a_local_file_is_a_test(tmp_path):
    """Re-review of #141: a row from a local file is a test whatever its user_id says; it never settles."""
    d = make(tmp_path, HEAD + GRID + CLUES, HEAD + GRID + CLUES)
    compare.run(d)
    tight_trace(d, ["clue:A1", "clue:A3", "clue:D1"])
    checks.run(d)
    decide.run(d)
    r = row(3, "clue:D2", "reading", reading=1, user_id="someone", shown={"chosen": "Digit on a foot"})
    assert take(d, r, source="local:calls.jsonl")["refused"][0][2].startswith("a row from the local stand-in")
    take(d, r, source="local:calls.jsonl", local_ok=True)
    assert C.read(d)[-1]["who"]["kind"] == "local test" and C.read(d)[-1]["settles"] is False
    assert decide.run(d)["decision"] == "wait"
    a, b = tmp_path / "a" / "calls.jsonl", tmp_path / "b" / "calls.jsonl"
    assert C.local_source(a) != C.local_source(b) and C.local_source(a).startswith("local:calls.jsonl@")


def test_every_call_is_checked_against_the_value_shown(tmp_path):
    """Should-fix 1: a typed, cannot tell, misprint or wrong call made on another version of the value is refused."""
    d = make(tmp_path, HEAD + GRID + CLUES, HEAD + GRID + CLUES)
    run_all(d)
    old = {"value": "Old text", "transcription": "sha256:old"}
    res = C.take_in(d.parent, [row(1, "clue:A1", "typed", typed="X", shown=old), row(2, "clue:A1", "cannot tell", shown=old),
                               row(3, "clue:A1", "wrong", shown=old), row(4, "clue:A1", "wrong")], "supabase:test")
    assert len(res["refused"]) == 4 and all("make the call again" in w for _, _, w in res["refused"])
    # the same value under another transcription hash passes
    assert take(d, row(5, "clue:A1", "wrong", shown={"transcription": "sha256:old"}))["taken"] == {"p1": 1}


def test_rows_are_taken_in_id_order(tmp_path):
    """Should-fix 2: the client's `at` does not order the calls; the table's id does."""
    d = make(tmp_path, HEAD + GRID + CLUES, HEAD + GRID + CLUES)
    run_all(d)
    take(d, dict(row(2, "clue:A1", "typed", typed="Second"), at="2000-01-01T00:00:00Z"),
         dict(row(1, "clue:A1", "typed", typed="First"), at="2099-01-01T00:00:00Z"))
    assert [c["chosen"] for c in C.read(d)] == ["First", "Second"]
    assert "A1. Second ~ CAT" in ((decide.run(d), (d / "transcription.xd").read_text(encoding="utf-8"))[1])


def test_a_clue_neither_reader_wrote_can_be_typed(tmp_path):
    """Should-fix 4: both readers missed D2; its slot is in the grid, so a typed call adds it and the puzzle passes."""
    xd = HEAD + GRID + CLUES.replace("D2. Digit on a foot ~ TOE\n", "")
    d = make(tmp_path, xd, xd)
    out = run_all(d, ["clue:A1", "clue:A3", "clue:D1"])
    assert out["decision"] == "wait" and any("labels-match" in w for w in out["waits"])
    res = take(d, row(1, "clue:D2", "reading", reading=1), row(2, "clue:D2", "typed", typed="Digit on a foot"))
    assert "neither reader wrote can be typed" in res["refused"][0][2] and res["taken"] == {"p1": 1}
    out = decide.run(d)
    assert out["decision"] == "ship" and out["typed"] == ["clue:D2"]
    assert "D2. Digit on a foot ~ TOE" in (d / "transcription.xd").read_text(encoding="utf-8")


def test_decide_records_what_the_page_draws(tmp_path):
    """Minor: the page links waits from waits_on and draws decide's numbers; it computes neither."""
    d = make(tmp_path, HEAD + GRID + CLUES, HEAD + GRID + CLUES.replace("Buzzer", "Buzzar"))
    out = run_all(d)
    assert out["numbers"] == {"r1c1": 1, "r1c3": 2, "r3c1": 3}
    assert out["waits_on"] == [{"value": "clue:A3", "why": "the readings differ (not adjudicated)", "kind": "differ"}]
    page = (Path(decide.__file__).parents[1] / "puzzle.html").read_text(encoding="utf-8")
    assert "linkFor" not in page and "P.dec.numbers" in page and "waits_on" in page
