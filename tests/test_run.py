"""The run for one puzzle (blitz.run): compare, checks, decide, adjudicate's guards, and
the puzzle folder's format check, on a small made-up puzzle."""
import json
from pathlib import Path

from blitz import formats
import pytest

from blitz.run import adjudicate, checks, compare, decide, read, trace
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
                                        "made": F.now(), "tool": F.TOOL, "xd": F.text_sha(d / "readings" / f"{n}.xd"),
                                        "doubts": F.text_sha(d / "readings" / f"{n}.doubts.tsv")})
    return d


ALL = ["clue:A1", "clue:A3", "clue:D1", "clue:D2"]


def tight_trace(d: Path, ids, tightness="tight"):
    F.save(d, "trace.json", {"readings": [1, 2], "inputs": F.inputs(d, ["readings/1.xd", "readings/2.xd"]),
                             "values": {i: {"tightness": tightness, "boxes": [{"page": "s/1", "scan": "s", "leaf": 1, "box": [0, 0, 9, 9]}]}
                                        for i in ids}, "squares": {}})


def run_all(d: Path, ids=ALL):
    compare.run(d)
    tight_trace(d, ids)
    checks.run(d)
    return decide.run(d)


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


SPECIAL_HEAD = HEAD.replace("\n\n\n", "\nSpecial: circle\n\n\n")
SPECIAL_GRID = "CaT\nA#O\nbEE\n\n\n"


def test_circled_squares_ship_as_xd_v3(tmp_path):
    """xd v3: lower-case squares are circled or shaded, as the Special header says; answers stay upper case."""
    d = make(tmp_path, SPECIAL_HEAD + SPECIAL_GRID + CLUES, SPECIAL_HEAD + SPECIAL_GRID + CLUES)
    out = run_all(d)
    assert out["decision"] == "ship", out
    ch = {c["code"]: c for c in F.load(d, "checks.json")["checks"]}
    assert ch["special"]["ok"] is True and ch["squares-letters"]["ok"] is True and ch["answers-fit"]["ok"] is True
    tx = (d / "transcription.xd").read_text(encoding="utf-8")
    assert "Special: circle" in tx and "CaT\nA#O\nbEE" in tx and "A1. Feline ~ CAT" in tx and "D1. Taxi ~ CAB" in tx


@pytest.mark.parametrize("head, grid, says", [
    (HEAD, SPECIAL_GRID, "no Special header"),
    (SPECIAL_HEAD, GRID, "no square is lower case"),
    (HEAD.replace("\n\n\n", "\nSpecial: dotted\n\n\n"), SPECIAL_GRID, "not one of"),
])
def test_special_squares_need_their_header(tmp_path, head, grid, says):
    d = make(tmp_path, head + grid + CLUES, head + grid + CLUES)
    out = run_all(d)
    ch = {c["code"]: c for c in F.load(d, "checks.json")["checks"]}
    assert ch["special"]["ok"] is False and says in ch["special"]["says"] and out["decision"] == "wait"


def test_a_square_circled_by_one_reader_goes_to_a_person(tmp_path):
    d = make(tmp_path, SPECIAL_HEAD + SPECIAL_GRID + CLUES, SPECIAL_HEAD + SPECIAL_GRID.replace("CaT", "CAT") + CLUES)
    c = compare.run(d)
    assert [x["id"] for x in c["differ"]] == ["cell:r1c2"]
    tr = {"squares": {"solution": {"tightness": "tight"}}}
    assert adjudicate.route(c["differ"][0], tr)[0] == "person"
    d2 = make(tmp_path / "b", SPECIAL_HEAD + SPECIAL_GRID + CLUES, HEAD + SPECIAL_GRID.replace("a", "A").replace("b", "B") + CLUES)
    c2 = compare.run(d2)
    sp = next(x for x in c2["differ"] if x["id"] == "header:Special")
    assert adjudicate.route(sp, tr)[0] == "person"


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


def test_a_text_both_readers_repeat_passes(tmp_path):
    # early puzzles print the same short definition for two answers; two blind readers both read it so
    rep = CLUES.replace("Feline", "A word of four parts.").replace("Taxi", "A word of four parts.")
    d = make(tmp_path, HEAD + GRID + rep, HEAD + GRID + rep)
    compare.run(d)
    lines = {i: {"tightness": "tight", "boxes": [{"page": "s/1", "scan": "s", "leaf": 1, "box": [0, 10 * k, 9, 10 * k + 9]}]}
             for k, i in enumerate(ALL)}
    F.save(d, "trace.json", {"readings": [1, 2], "inputs": F.inputs(d, ["readings/1.xd", "readings/2.xd"]),
                             "values": lines, "squares": {}})
    ch = {c["code"]: c for c in checks.run(d)["checks"]}
    assert ch["no-text-twice"]["ok"] is True and "A1, D1" in ch["no-text-twice"]["says"]


def test_a_text_both_readers_put_in_two_slots_on_one_line_waits(tmp_path):
    # both readers read one printed line into two slots, and trace matched both to that line: one box, a slip
    rep = CLUES.replace("Feline", "A word of four parts.").replace("Taxi", "A word of four parts.")
    d = make(tmp_path, HEAD + GRID + rep, HEAD + GRID + rep)
    compare.run(d)
    tight_trace(d, ALL)   # every value traced to the same box
    ch = {c["code"]: c for c in checks.run(d)["checks"]}
    assert ch["no-text-twice"]["ok"] is False and "share one box" in ch["no-text-twice"]["says"]


def test_a_text_both_readers_repeat_with_one_slot_page_only_waits(tmp_path):
    rep = CLUES.replace("Feline", "A word of four parts.").replace("Taxi", "A word of four parts.")
    d = make(tmp_path, HEAD + GRID + rep, HEAD + GRID + rep)
    compare.run(d)
    tight_trace(d, ["clue:A1", "clue:A3", "clue:D2"])   # D1 has no box
    ch = {c["code"]: c for c in checks.run(d)["checks"]}
    assert ch["no-text-twice"]["ok"] is False and "D1 has no box" in ch["no-text-twice"]["says"]


def test_a_text_repeated_in_other_slots_by_one_reader_waits(tmp_path):
    # reader 1 has the text at A1 and D1, reader 2 at A1 and D2: the merge's repeat is not every reading's
    one = CLUES.replace("Feline", "A word of four parts.").replace("Taxi", "A word of four parts.")
    two = CLUES.replace("Feline", "A word of four parts.").replace("Digit on a foot", "A word of four parts.")
    d = make(tmp_path, HEAD + GRID + one, HEAD + GRID + two)
    compare.run(d)
    ch = {c["code"]: c for c in checks.run(d)["checks"]}
    assert ch["no-text-twice"]["ok"] is False and "A word of four parts." in ch["no-text-twice"]["says"]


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


def test_trace_step_builds_the_request_and_writes_the_tools_result(tmp_path):
    """The aligner itself is xword-ocr's (tests/test_trace.py there); here: the request and trace.json."""
    d = make(tmp_path, HEAD + GRID + CLUES, HEAD + GRID + CLUES)
    req, order, ns = trace.request(d)
    assert req["format"] == "trace-request/1" and order == ["A1", "A3", "D1", "D2"] and ns == [1, 2]
    assert req["pages"] == [{"scan": "s", "leaf": 1}] and req["squares"]["grid"] == ["CAT", "A#O", "BEE"]
    author = next(i for i in req["items"] if i["id"] == "header:Author")
    assert author["within"] == "header:Byline"
    seen = {}

    def fake(rq, records, store, legacy, xo):
        seen["records"] = records
        v = {i["id"]: {"tightness": "tight", "boxes": []} for i in rq["items"]}
        v["clue:D2"]["tightness"] = "loose"
        return {"format": "trace-result/1", "tool": "xword-ocr==1.0.0", "version": "trace/2", "pages": {},
                "values": v, "squares": {"grid": {"tightness": "tight"}}, "seconds": 0}
    out = trace.run(d, tmp_path / "pipeline" / "ia", tmp_path, tmp_path, tool=fake)
    assert seen["records"] == tmp_path / "pipeline"   # pipeline/ia is taken as pipeline/
    assert out["toolset"] == "xword-ocr==1.0.0" and out["counts"]["clues"] == {"tight": 3, "loose": 1, "page": 0}
    assert F.load(d, "trace.json")["counts"]["squares"] == {"grid": "tight"}
    # traced again with nothing changed: the file is not rewritten
    made = F.load(d, "trace.json")["made"]
    assert trace.run(d, tmp_path / "pipeline", tmp_path, tmp_path, tool=fake)["made"] == made
    assert F.load(d, "trace.json")["made"] == made


def test_trace_is_not_run_again_by_the_same_release_on_the_same_inputs(tmp_path, monkeypatch):
    d = make(tmp_path, HEAD + GRID + CLUES, HEAD + GRID + CLUES)
    calls = []

    def fake_tool(rq, records, store, legacy, xo, grid=None):
        calls.append(xo)
        return {"tool": "xword-ocr==1.0.0", "version": "trace/2", "pages": {}, "squares": {},
                "values": {i["id"]: {"tightness": "tight", "boxes": []} for i in rq["items"]}}
    monkeypatch.setattr(trace, "run_tool", fake_tool)
    monkeypatch.setattr(trace.toolset, "pinned", lambda p=None: tmp_path)
    stamp = {"stamp": "xword-ocr==1.0.0", "release": True}
    monkeypatch.setattr(trace.toolset, "stamp_of", lambda c: stamp)
    trace.run(d, tmp_path, tmp_path, tmp_path)
    trace.run(d, tmp_path, tmp_path, tmp_path)
    assert len(calls) == 1          # same readings, pages and release: reused
    stamp = {"stamp": "xword-ocr==1.0.1", "release": True}
    trace.run(d, tmp_path, tmp_path, tmp_path)
    assert len(calls) == 2          # another release traces again


def test_trace_is_run_again_when_the_publications_grid_settings_change(tmp_path, monkeypatch):
    """trace's tools read grids with the publication's grid settings (toolset.grid_env): trace.json records them, so
    turning the World's grid.shaded_blocks on traces again; another harvest rule, or none, leaves the trace standing."""
    d = make(tmp_path, HEAD + GRID + CLUES, HEAD + GRID + CLUES)
    calls = []

    def fake_tool(rq, records, store, legacy, xo, grid=None):
        calls.append(grid)
        return {"tool": "xword-ocr==1.1.0", "version": "trace/3", "pages": {}, "squares": {},
                "values": {i["id"]: {"tightness": "tight", "boxes": []} for i in rq["items"]}}
    monkeypatch.setattr(trace, "run_tool", fake_tool)
    monkeypatch.setattr(trace.toolset, "pinned", lambda p=None: tmp_path)
    monkeypatch.setattr(trace.toolset, "stamp_of", lambda c: {"stamp": "xword-ocr==1.1.0", "release": True})
    rules = tmp_path / "rules" / "harvest.json"   # the repo's: make() puts the puzzle at <repo>/puzzles/p1
    trace.run(d, tmp_path / "pipeline", tmp_path, tmp_path)
    assert len(calls) == 1 and "grid_settings" not in F.load(d, "trace.json")
    rules.parent.mkdir()
    rules.write_text('{"ocr": {"tiles": 2}}', encoding="utf-8")
    trace.run(d, tmp_path / "pipeline", tmp_path, tmp_path)
    assert len(calls) == 1          # another harvest rule: the trace stands
    rules.write_text('{"ocr": {"tiles": 2}, "grid": {"shaded_blocks": true}}', encoding="utf-8")
    trace.run(d, tmp_path / "pipeline", tmp_path, tmp_path)
    assert len(calls) == 2 and F.load(d, "trace.json")["grid_settings"] == {"shaded_blocks": True}
    trace.run(d, tmp_path / "pipeline", tmp_path, tmp_path)
    assert len(calls) == 2          # recorded: the same setting is not traced again
    rules.write_text('{"ocr": {"tiles": 2}}', encoding="utf-8")
    trace.run(d, tmp_path / "pipeline", tmp_path, tmp_path)
    assert len(calls) == 3 and "grid_settings" not in F.load(d, "trace.json")   # turned off: traced again
    assert calls == [{}, {"shaded_blocks": True}, {}]   # the tool ran with the value trace.json records


def test_trace_from_inside_puzzles_by_a_relative_name_records_what_the_tool_ran_with(tmp_path, monkeypatch):
    """`cd puzzles; blitz puzzle trace <pid>`: the grid setting is worked out once, from the resolved folder, and that
    one value is both the tools' environment and trace.json's grid_settings (the review of #211: the record looked in
    ./rules from a relative name while the environment came from the resolved records)."""
    d = make(tmp_path, HEAD + GRID + CLUES, HEAD + GRID + CLUES)
    _with_solution(d)   # a solution page with no area: the key fit runs too
    (tmp_path / "rules").mkdir()
    (tmp_path / "rules" / "harvest.json").write_text('{"grid": {"shaded_blocks": true}}', encoding="utf-8")
    monkeypatch.delenv("XWORD_SHADED_BLOCKS", raising=False)
    monkeypatch.setattr(trace.toolset, "pinned", lambda p=None: tmp_path)
    monkeypatch.setattr(trace.toolset, "stamp_of", lambda c: {"stamp": "xword-ocr==1.1.0", "release": True})
    monkeypatch.setattr("blitz.harvest.pair.gpu_extra", lambda xo: False)
    envs = {}

    def fake_run(args, check, capture_output, text, encoding, errors, env):   # the pinned xword-ocr, as a stand-in
        cmd = args[args.index("xword-ocr") + 3]
        envs[cmd] = env.get("XWORD_SHADED_BLOCKS")
        out = Path(args[args.index("--out") + 1])
        if cmd == "fit-keys":
            out.write_text(json.dumps({"fits": [{"id": "solution", "found": False}]}), encoding="utf-8")
        else:
            rq = json.loads(Path(args[args.index("trace") + 1]).read_text(encoding="utf-8"))
            out.write_text(json.dumps({"tool": "xword-ocr==1.1.0", "version": "trace/3", "pages": {}, "squares": {},
                                       "values": {i["id"]: {"tightness": "tight", "boxes": []} for i in rq["items"]}}),
                           encoding="utf-8")
        return type("P", (), {"returncode": 0, "stdout": "", "stderr": ""})()
    monkeypatch.setattr(trace.subprocess, "run", fake_run)
    monkeypatch.chdir(tmp_path / "puzzles")
    rel = Path("p1")
    trace.run(rel, rel.resolve().parents[1] / "pipeline" / "ia", tmp_path, tmp_path)   # as run/cli.py names records
    assert envs == {"fit-keys": "1", "trace": "1"}
    assert F.load(d, "trace.json")["grid_settings"] == {"shaded_blocks": True}
    envs.clear()
    trace.run(d, d.resolve().parents[1] / "pipeline" / "ia", tmp_path, tmp_path)   # by its absolute path: the same
    assert envs == {}   # not traced again


def _with_solution(d: Path, area=None) -> None:
    p = F.load(d, "puzzle.json")
    p["pages"].append({"source": "ia:k", "scan": "k", "leaf": 3, "role": "solution", "area": area, "how": "test"})
    F.save(d, "puzzle.json", p)


def _tool_with_squares(rq, records, store, legacy, xo):
    """The tool's squares as xword-ocr gives them: an area divided evenly (loose), else page only."""
    pg = next(x for x in rq["squares"]["pages"] if x["role"] == "solution")
    sol = ({"tightness": "loose", "page": {"scan": "k", "leaf": 3}, "from": "the key finder's outline (puzzle.json pages[].area), divided evenly",
            "cells": {"r1c1": [0, 0, 10, 10]}} if pg.get("area") else
           {"tightness": "page", "page": {"scan": "k", "leaf": 3}, "why": "no grid recorded on the page (layout/10)"})
    return {"tool": "xword-ocr==1.0.1", "version": "trace/2", "pages": {}, "squares": {"solution": sol},
            "values": {i["id"]: {"tightness": "tight", "boxes": []} for i in rq["items"]}, "asked": pg.get("area")}


def test_trace_fits_the_key_on_a_solution_page_with_no_area(tmp_path):
    """The World's keys are located by page: trace fits the readings' black squares onto it and records the key's box."""
    d = make(tmp_path, HEAD + GRID + CLUES, HEAD + GRID + CLUES)
    _with_solution(d)
    jobs = []

    def fit(js, records, cache, xo):
        jobs.extend(js)
        return {"solution": {"id": "solution", "found": True, "mismatches": 1, "near_limit": 8, "box": [100, 200, 160, 260],
                             "pitch": 20.0, "record": "abc", "version": "keyfit/2"}}
    out = trace.run(d, tmp_path / "pipeline", tmp_path, tmp_path, tool=_tool_with_squares, fit=fit)
    assert jobs[0]["item"] == "k" and jobs[0]["leaf"] == 3 and jobs[0]["cells"] == ["...", ".#.", "..."]
    sol = out["squares"]["solution"]
    assert sol["tightness"] == "loose" and sol["area"] == [100, 200, 160, 260] and sol["fit"]["used"]
    assert sol["from"].startswith("the key finder's pattern fit (keyfit/2)") and "1 of 9 squares wrong (limit 8)" in sol["from"]
    assert out["request"] == "trace/4"


def test_trace_records_why_a_key_fit_was_not_used(tmp_path):
    d = make(tmp_path, HEAD + GRID + CLUES, HEAD + GRID + CLUES)
    _with_solution(d)
    fit = lambda js, *a: {"solution": {"id": "solution", "found": True, "mismatches": 88, "near_limit": 45, "box": [1, 2, 3, 4]}}
    sol = trace.run(d, tmp_path / "pipeline", tmp_path, tmp_path, tool=_tool_with_squares, fit=fit)["squares"]["solution"]
    assert sol["tightness"] == "page" and "area" not in sol and not sol["fit"].get("used")
    assert "88 of 9 squares wrong, more than the finder's limit of 45: not the key" in sol["why"]


def test_trace_records_why_a_grid_with_no_black_squares_is_not_fitted(tmp_path):
    grid = "CAT\nA_O\nBEE\n\n\n"
    d = make(tmp_path, HEAD + grid + CLUES, HEAD + grid + CLUES)
    _with_solution(d)

    def fit(*a):
        raise AssertionError("nothing black to fit")
    sol = trace.run(d, tmp_path / "pipeline", tmp_path, tmp_path, tool=_tool_with_squares, fit=fit)["squares"]["solution"]
    assert sol["tightness"] == "page" and "no black squares" in sol["why"] and sol["fit"]["found"] is False


def test_trace_leaves_a_fit_unused_where_the_grid_finder_found_the_key(tmp_path):
    d = make(tmp_path, HEAD + GRID + CLUES, HEAD + GRID + CLUES)
    _with_solution(d)
    tool = lambda rq, *a: {**_tool_with_squares(rq, *a), "squares": {"solution": {
        "tightness": "tight", "page": {"scan": "k", "leaf": 3}, "from": "the grid finder", "cells": {"r1c1": [5, 6, 15, 16], "r3c3": [25, 26, 35, 36]}}}}
    fit = lambda js, *a: {"solution": {"id": "solution", "found": True, "mismatches": 0, "near_limit": 8, "box": [1, 2, 3, 4]}}
    sol = trace.run(d, tmp_path / "pipeline", tmp_path, tmp_path, tool=tool, fit=fit)["squares"]["solution"]
    assert sol["from"] == "the grid finder" and not sol["fit"]["used"] and "not needed" in sol["fit"]["why"]
    assert sol["area"] == [5, 6, 35, 36] and sol["area_from"] == "the bounds of its squares' boxes"


def test_trace_does_not_fit_a_solution_page_with_an_area(tmp_path):
    d = make(tmp_path, HEAD + GRID + CLUES, HEAD + GRID + CLUES)
    _with_solution(d, area=[5, 5, 50, 50])

    def fit(*a):
        raise AssertionError("no fit for a page with an area")
    sol = trace.run(d, tmp_path / "pipeline", tmp_path, tmp_path, tool=_tool_with_squares, fit=fit)["squares"]["solution"]
    assert sol["tightness"] == "loose" and "fit" not in sol


def test_trace_asks_for_difficulty_within_the_title_and_falls_back_to_its_box(tmp_path):
    """The marks are printed on the title line (GAMES: "Echo Chamber ★★★"); the OCR reads them as * or not at all."""
    head = "Title: Echo Chamber\nDifficulty: ★★★\nAuthor: Ann Bee\nByline: by Ann Bee\n\n\n"
    d = make(tmp_path, head + GRID + CLUES, head + GRID + CLUES)
    req, _, _ = trace.request(d)
    diff = next(i for i in req["items"] if i["id"] == "header:Difficulty")
    assert diff["within"] == "header:Title" and diff["texts"] == ["★★★"]
    box = [{"page": "s/1", "box": [0, 0, 90, 9], "scan": "s", "leaf": 1}]
    for ocr, tightness, says in (("Echo Chamber ***", "tight", "“***”"), ("Echo Chamber", "loose", "did not read them")):
        def fake(rq, records, store, legacy, xo, ocr=ocr):
            v = {i["id"]: {"tightness": "tight", "boxes": [], "ocr": ""} for i in rq["items"]}
            v["header:Title"] = {"tightness": "tight", "boxes": box, "ocr": ocr, "aligned_text": "Echo Chamber", "score": 0.97}
            v["header:Difficulty"] = {"tightness": "page", "boxes": [], "ocr": "", "pages": [{"scan": "s", "leaf": 1}]}
            return {"tool": "xword-ocr==1.0.1", "version": "trace/3", "pages": {}, "values": v, "squares": {}}
        out = trace.run(d, tmp_path, tmp_path, tmp_path, tool=fake)
        got = out["values"]["header:Difficulty"]
        assert got["tightness"] == tightness and got["boxes"] == box and got["within"] == "header:Title"
        assert says in got["from"] and "pages" not in got and out["request"] == trace.VERSION
    # a box of its own stands
    v = {"tightness": "loose", "boxes": [{"page": "s/1", "box": [1, 1, 2, 2]}]}
    vals = {"header:Difficulty": dict(v), "header:Title": {"tightness": "tight", "boxes": box, "ocr": "x"}}
    trace.difficulty(vals)
    assert vals["header:Difficulty"] == v


def test_format_check_finds_a_changed_reading(tmp_path):
    d = make(tmp_path, HEAD + GRID + CLUES, HEAD + GRID + CLUES)
    (d / "readings" / "1.xd").write_text(HEAD + GRID + CLUES + "\n", encoding="utf-8")
    assert any("changed since it was collected" in t for _, t in formats.check_puzzle_folder(d))


# ---- the ways a value could ship unseen (review of blitz #140) ----------------------------------------

def test_decide_refuses_without_trace(tmp_path):
    d = make(tmp_path, HEAD + GRID + CLUES, HEAD + GRID + CLUES)
    compare.run(d)
    checks.run(d)
    with pytest.raises(FileNotFoundError):
        decide.run(d)


def test_a_clue_missing_from_trace_has_no_box(tmp_path):
    d = make(tmp_path, HEAD + GRID + CLUES, HEAD + GRID + CLUES)
    out = run_all(d, ["clue:A1", "clue:A3", "clue:D1"])
    assert out["decision"] == "wait" and any("no box" in w and "D2" in w for w in out["waits"])


def test_page_only_clue_waits(tmp_path):
    d = make(tmp_path, HEAD + GRID + CLUES, HEAD + GRID + CLUES)
    compare.run(d)
    tight_trace(d, ALL, "page")
    checks.run(d)
    assert decide.run(d)["decision"] == "wait"


def test_adjudication_after_checks_is_refused_until_checks_rerun(tmp_path):
    # reading 2 lacks A1; the adjudicator "picks reading 2" (no A1) after checks ran
    d = make(tmp_path, HEAD + GRID + CLUES, HEAD + GRID + CLUES.replace("A1. Feline ~ CAT\n", ""))
    compare.run(d)
    tight_trace(d, ALL)
    checks.run(d)
    c = F.load(d, "compare.json")
    c["differ"] = [dict(x, settled={"by": "adjudicator", "value": None, "reading": 2}) for x in c["differ"]]
    F.save(d, "compare.json", c)
    with pytest.raises(decide.Stale):
        decide.run(d)
    checks.run(d)
    # a model's settle with no line in calls.jsonl does not count (review of #140, minor 2)
    out = decide.run(d)
    assert out["decision"] == "wait" and any("calls.jsonl has no such call" in w for w in out["waits"])
    (d / "calls.jsonl").write_text(json.dumps({"value": "clue:A1", "who": {"kind": "model", "model": "m3"},
                                               "chosen": None, "settles": True}) + "\n", encoding="utf-8")
    out = decide.run(d)  # only calls.jsonl changed since checks: decide re-runs checks first
    assert out["decision"] == "wait" and any("labels-match" in w for w in out["waits"])
    assert formats.check_puzzle_folder(d) == []


def test_a_changed_reading_makes_every_step_stale(tmp_path):
    d = make(tmp_path, HEAD + GRID + CLUES, HEAD + GRID + CLUES)
    run_all(d)
    (d / "readings" / "2.xd").write_text(HEAD + GRID + CLUES.replace("Taxi", "Cab"), encoding="utf-8")
    with pytest.raises(decide.Stale):
        decide.run(d)
    probs = [t for _, t in formats.check_puzzle_folder(d)]
    assert any("changed since it was collected" in t for t in probs)
    assert any(t.startswith("compare.json: its input readings/2.xd changed") for t in probs)


def test_a_deleted_guess_is_noticed(tmp_path):
    d = make(tmp_path, HEAD + GRID + CLUES, HEAD + GRID + CLUES, "D2\tDigit on a foot\tguess\tsight\t\tsmudge\n")
    assert run_all(d)["decision"] == "wait"
    (d / "readings" / "2.doubts.tsv").write_text("\t".join(F.DOUBT_COLUMNS) + "\n", encoding="utf-8")
    with pytest.raises(decide.Stale):
        decide.run(d)
    assert any("doubts.tsv: changed since it was collected" in t for _, t in formats.check_puzzle_folder(d))


def test_a_doubt_decide_cannot_map_waits(tmp_path):
    for bad in ("r3c4\tE\tlikely\tcontext\tA\ttook the crossing\n",
                "Across 3\tBuzzer\tlikely\tcontext\t\tfaint\n",
                "D2\tDigit on a foot\tunsure\tsight\t\tsmudge\n",
                "cell r9c9\tE\tlikely\tsight\t\toff the grid\n"):
        d = make(tmp_path / str(abs(hash(bad))), HEAD + GRID + CLUES, HEAD + GRID + CLUES, bad)
        out = run_all(d)
        assert out["decision"] == "wait" and any("doubts.tsv line 2" in w for w in out["waits"]), bad


def test_collect_refuses_doubts_it_cannot_map(tmp_path):
    d = make(tmp_path, HEAD + GRID + CLUES, HEAD + GRID + CLUES)
    task = tmp_path / "t"
    task.mkdir()
    (task / ".task.json").write_text(json.dumps({"rules": "read/2", "pages": {}}), encoding="utf-8")
    (task / "out.xd").write_text(HEAD + GRID + CLUES, encoding="utf-8")
    (task / "doubts.tsv").write_text("\t".join(F.DOUBT_COLUMNS) + "\nr3c4\tE\tlikely\tcontext\tA\tcrossing\n", encoding="utf-8")
    with pytest.raises(read.BadDoubts):
        read.collect(d, task, 3, "m", None, None)
    assert not (d / "readings" / "3.xd").exists()
    (task / "doubts.tsv").write_text("\t".join(F.DOUBT_COLUMNS) + "\ncell r3c3\tE\tlikely\tcontext\tA\tcrossing\n", encoding="utf-8")
    m = read.collect(d, task, 3, "m", None, None, supersedes=2)
    assert m["doubts"] == F.text_sha(d / "readings" / "3.doubts.tsv")
    assert F.voting(d) == [1, 3] and compare.run(d)["readings"] == [1, 3]


def test_a_reading_whose_answers_are_not_its_grid_waits(tmp_path):
    slip = CLUES.replace("~ CAB", "~ CAR")
    d = make(tmp_path, HEAD + GRID + CLUES, HEAD + GRID + slip)
    out = run_all(d)
    assert out["decision"] == "wait" and any("answers-fit" in w and "reading 2" in w for w in out["waits"])


def test_transcription_hash_holds_with_crlf(tmp_path):
    d = make(tmp_path, HEAD + GRID + CLUES, HEAD + GRID + CLUES)
    run_all(d)
    t = d / "transcription.xd"
    t.write_bytes(t.read_bytes().replace(b"\n", b"\r\n"))
    assert formats.check_puzzle_folder(d) == []


def test_locate_will_not_overwrite(tmp_path):
    from blitz import cli
    d = make(tmp_path, HEAD + GRID + CLUES, HEAD + GRID + CLUES)
    with pytest.raises(SystemExit, match="exists"):
        cli.main(["puzzle", "locate", str(d), "--packet", str(tmp_path / "none")])


def test_results_record_the_tight_box_share_and_difficulty(tmp_path):
    from blitz.run import results
    head = "Title: Tiny\nDifficulty: ★★\nAuthor: Ann Bee\nByline: by Ann Bee\n\n\n"
    d = make(tmp_path, head + GRID + CLUES, head + GRID + CLUES)
    compare.run(d)
    tight_trace(d, ALL)
    tr = F.load(d, "trace.json")
    tr["counts"] = {"clues": {"tight": 3, "loose": 1, "page": 0}, "headers": {"tight": 3, "loose": 1, "page": 0},
                    "squares": {"grid": "tight", "solution": "loose"}}
    tr["values"]["header:Difficulty"] = {"tightness": "loose", "boxes": [], "from": "the Title's box"}
    F.save(d, "trace.json", tr)
    checks.run(d)
    decide.run(d)
    b = results.boxes(tmp_path, ["p1", "nope"])
    assert b["puzzles"] == 1 and (b["tight"], b["of"], b["share"]) == (6, 8, 0.75)
    assert b["squares"] == {"grid": {"tight": 1}, "solution": {"loose": 1}}
    assert b["difficulty"] == {"tight": 0, "loose": 1, "page": 0, "not traced": 0}


def test_parse_xd_with_no_headers_reads_the_grid():
    # a puzzle printed with no heading: the reading starts with its grid, and a doubt can name its squares
    x = F.parse_xd("STEM\nTAXI\nALAS\nGEMS\n\n\nA1. Wineglass part ~ STEM\nA5. Hired vehicle ~ TAXI\n\nD1. Lacking a date ~ STAG\n")
    assert x["headers"] == {} and x["grid"] == ["STEM", "TAXI", "ALAS", "GEMS"]
    assert set(x["clues"]) == {"A1", "A5", "D1"}
    doubts = [{"where": "cell r2c4", "confidence": "likely", "how": "sight"}]
    assert F.doubt_problems(x, doubts) == []
    # headers still read as before
    y = F.parse_xd("Title: T\nAuthor: A\n\n\nAB\nCD\n\n\nA1. x ~ AB\n")
    assert y["headers"] == {"Title": "T", "Author": "A"} and y["grid"] == ["AB", "CD"]


def test_stop_rules_score_section_7():
    from blitz.run import results as RS
    row = lambda state, waits=(), held=(): {"pid": state + str(len(waits)), "state": state, "waits": list(waits), "held": list(held)}
    rows = ([row("shipped")] * 7 + [row("waiting", ["a"])] + [row("waiting", ["a", "b", "c", "d"])]
            + [row("held", held=["shape"])] * 2 + [row("held", held=["no solution"])] + [row("counted")])
    cost = {"per_shipped": {"dollars": 1.5}, "owner_messages": 2}
    out = {s["rule"].split()[0] + str(i): s for i, s in enumerate(RS.stop_rules(rows, cost, {"share": 0.95, "tight": 95, "of": 100}, None))}
    share = out["fewer2"]
    assert share["value"] == "8 of 11 = 73%" and share["met"] is True and "waiting on more than 3" in share["on"]
    assert out["tight3"]["met"] is False and out["the4"]["met"] is False
    assert out["more5"]["met"] is True  # 2 owner messages for 7 shipped is 1.43 per five
    assert out["any0"]["met"] is None and out["an1"]["met"] is None  # no audit drawn: not measured


def test_parse_xd_does_not_take_a_clue_for_a_header():
    x = F.parse_xd("A1. Ratio: abbr. ~ AB\nD1. x ~ AC\n")
    assert x["headers"] == {} and set(x["clues"]) == {"A1", "D1"}


def test_a_reading_made_from_another_image_of_the_same_page_name_is_stale(tmp_path):
    # a key linked anew keeps its name (s2-leaf0000); the reading's recorded image hash tells the pages apart
    d = make(tmp_path, HEAD + GRID + CLUES, HEAD + GRID + CLUES)
    cache = tmp_path / "cache"
    (cache / "s").mkdir(parents=True)
    (cache / "s" / "leaf0001.jpg").write_bytes(b"the page the readers saw")
    for n in (1, 2):
        r = F.load(d, f"readings/{n}.json")
        r["pages"] = {"leaf0001": F.sha(cache / "s" / "leaf0001.jpg")}
        F.save(d, f"readings/{n}.json", r)
    assert read.stale(d, cache) == [] and read.stale(d) == []
    (cache / "s" / "leaf0001.jpg").write_bytes(b"another page under the same name")
    assert read.stale(d, cache) == [1, 2] and read.stale(d) == []


def test_a_key_letter_read_from_sense_over_another_shape_ships_with_a_note(tmp_path):
    # the key's C reads like G; CAT and CAB fit C: the grid keeps C, and the edition says what the key prints
    doubts = "cell r1c1\tC\tlikely\tcontext\tG\tbowl reads like G; CAT and CAB fit C\n"
    d = make(tmp_path, HEAD + GRID + CLUES, HEAD + GRID + CLUES, doubts)
    out = run_all(d)
    assert out["decision"] == "ship"
    assert out["key_letters_from_sense"] == [{"value": "cell:r1c1", "printed": "G", "meant": "C", "by": "reading 2",
                                              "why": "bowl reads like G; CAT and CAB fit C"}]
    from blitz import edition
    from blitz.run import ship
    marks = ship.marks(d)
    assert [(m["key"], m["kind"]) for m in marks] == [("cell:r1c1", ship.KEY_FROM_SENSE)]
    text, notes, rows = edition.corrected("Title: Tiny\n\n\nCAT\nA#O\nBEE\n\n\nA1. Feline ~ CAT\n", marks)
    assert rows[0]["done"] == "applied" and "row 1, column 1 reads like 'G'; 'C' fits" in notes[0]
    assert "CAT\nA#O" in text   # the grid is not changed: it already has the letter that fits


def test_trace_drops_a_key_fit_rejected_by_eye(tmp_path):
    """A fit someone looked at and rejected (key_fit.json, naming its record) gives no area: its why says who and when."""
    d = make(tmp_path, HEAD + GRID + CLUES, HEAD + GRID + CLUES)
    _with_solution(d)
    F.save(d, trace.KEY_FIT, {"rejected": {"record": "abc", "by": "a session", "when": "2026-12-13", "why": "on a cartoon"}})
    fit = lambda js, *a: {"solution": {"id": "solution", "found": True, "mismatches": 0, "near_limit": 8, "box": [1, 2, 3, 4], "record": "abc"}}
    sol = trace.run(d, tmp_path / "pipeline", tmp_path, tmp_path, tool=_tool_with_squares, fit=fit)["squares"]["solution"]
    assert "area" not in sol and not sol["fit"].get("used") and sol["fit"]["rejected"]["by"] == "a session"
    assert "rejected by eye by a session, 2026-12-13: on a cartoon" in sol["why"]
    # a rejection of another fit's record does not apply
    F.save(d, trace.KEY_FIT, {"rejected": {"record": "other", "by": "a session"}})
    sol = trace.run(d, tmp_path / "pipeline", tmp_path, tmp_path, tool=_tool_with_squares, fit=fit)["squares"]["solution"]
    assert sol["fit"]["used"] and sol["area"] == [1, 2, 3, 4]


def test_trace_carries_an_earlier_trace_on_when_no_key_fit_is_needed(tmp_path):
    """A trace/3 with nothing changed is carried on as trace/4, unrun, when the solution page has an area (GAMES);
    one whose solution page needs a fit is traced again."""
    d = make(tmp_path, HEAD + GRID + CLUES, HEAD + GRID + CLUES)
    _with_solution(d, area=[0, 0, 30, 30])
    req, _, ns = trace.request(d)
    inputs = F.inputs(d, [f"readings/{n}.xd" for n in ns] + [F.PAGES, F.RUN_RULES])
    old = {k: v for k, v in inputs.items() if k != F.RUN_RULES}
    was = {"request": "trace/3", "toolset": "s", "readings": ns, "inputs": old,
           "squares": {"solution": {"tightness": "tight", "cells": {"r1c1": [1, 2, 11, 12], "r3c3": [21, 22, 31, 32]}}}}
    c = trace.carry(was, inputs, req, ns, "s")
    assert c["request"] == "trace/4" and c["carried_from"] == "trace/3" and c["squares"]["solution"]["area"] == [1, 2, 31, 32]
    assert trace.carry(was, inputs, req, ns, "other toolset") is None
    assert trace.carry(was, inputs, req, ns, "s", grid={"shaded_blocks": True}) is None   # a grid setting since: trace again
    _with_solution(d)   # a second solution page with no area: the first is used by request(); make the only one area-less
    p = F.load(d, "puzzle.json"); p["pages"] = [x for x in p["pages"] if not (x["role"] == "solution" and x["area"])]; F.save(d, "puzzle.json", p)
    req2, _, _ = trace.request(d)
    assert trace.carry(was, inputs, req2, ns, "s") is None


def test_a_puzzle_read_on_one_key_and_pinned_to_another_holds_until_read_again(tmp_path):
    """Read on key A, then pinned to key B (the Herald Tribune's 1925-12-05 and 12-12): pair sends it back to be read
    and holds it (`read on another key`, in located_by.held), so the readings made on A can never settle it, even by a
    compare-trace-checks-decide run by hand. The two re-reads on B, each in its place, lift the hold."""
    from blitz.harvest import pair as PR
    d = make(tmp_path, HEAD + GRID + CLUES, HEAD + GRID + CLUES)
    p = F.load(d, "puzzle.json")
    p["pages"].append({"source": "ia:a", "scan": "a", "leaf": 3, "role": "solution", "area": [0, 0, 9, 9], "how": "fit"})
    p["state"] = "waiting"
    F.save(d, "puzzle.json", p)
    for n in (1, 2):   # read on key A
        r = F.load(d, f"readings/{n}.json")
        F.save(d, f"readings/{n}.json", {**r, "pages": {k: "sha" for k in read.given(p)}})
    pin = {"pid": "p1", "decision": "pinned", "paired": {"issue": "2000-01-02", "scan": "b", "leaf": 5, "box": [1, 2, 3, 4],
                                                         "how": "said which key this is (a pin) by the owner", "pinned": True}}
    PR.apply(tmp_path, {"issue": "2000-01-01", "puzzles": [pin]})
    q = F.load(d, "puzzle.json")
    assert q["state"] == "located" and q["located_by"]["read_again"] == [1, 2]
    assert q["located_by"]["held"] == ["read on another key: reading(s) 1, 2 made before the pin to b leaf 5 "
                                       "(rules/pins.tsv): read again"]
    assert read.stale(d) == [1, 2]
    out = run_all(d)   # settled by hand on the old readings: held
    assert out["decision"] == "hold" and F.load(d, "puzzle.json")["state"] == "held"
    PR.apply(tmp_path, {"issue": "2000-01-01", "puzzles": [pin]})   # pair again: one hold, not two
    assert len(F.load(d, "puzzle.json")["located_by"]["held"]) == 1
    for n, old in ((3, 1), (4, 2)):   # read again on key B, each in its place
        task = tmp_path / f"t{n}"
        task.mkdir()
        (task / ".task.json").write_text(json.dumps({"rules": "read/2", "pages": {k: "sha" for k in read.given(F.load(d, "puzzle.json"))}}),
                                         encoding="utf-8")
        (task / "out.xd").write_text(HEAD + GRID + CLUES, encoding="utf-8")
        read.collect(d, task, n, "m", None, None, supersedes=old)
        q = F.load(d, "puzzle.json")
        assert ("held" in q["located_by"]) == (n == 3)   # lifted only once neither old reading votes
    assert "read_again" not in q["located_by"] and q["state"] == "read" and read.stale(d) == []
    assert "the hold 'read on another key' lifted" in q["log"][-2]["says"]
    compare.run(d)
    F.save(d, "trace.json", {"readings": [3, 4], "inputs": F.inputs(d, ["readings/3.xd", "readings/4.xd"]),
                             "values": {i: {"tightness": "tight", "boxes": [{"page": "s/1", "scan": "s", "leaf": 1, "box": [0, 0, 9, 9]}]}
                                        for i in ALL}, "squares": {}})
    checks.run(d)
    assert decide.run(d)["decision"] == "ship"


def test_blitz_puzzle_traces_with_the_store_beside_its_cache_unless_given_one(tmp_path, monkeypatch):
    # as blitz drive's (trace.store_for): a fixed ~/Projects/xword-ocr/.cache/artifacts found no page OCR for a run
    # over another cache (the Tribune first look, 2026-12-14)
    from blitz import cli
    d = make(tmp_path, HEAD + GRID + CLUES, HEAD + GRID + CLUES)
    seen = []
    monkeypatch.setattr(trace, "run", lambda d, records, store, cache, xo=None: seen.append((Path(store), Path(cache)))
                        or {"counts": {"clues": {}, "headers": {}, "squares": {}}})
    cache = tmp_path / "elsewhere" / "ia"
    cli.main(["puzzle", "trace", str(d), "--cache", str(cache)])
    cli.main(["puzzle", "trace", str(d), "--cache", str(cache), "--store", str(tmp_path / "given")])
    cli.main(["puzzle", "trace", str(d)])
    home = Path.home() / "Projects" / "xword-ocr" / ".cache"
    assert seen == [(cache.parent / "artifacts", cache), (tmp_path / "given", cache), (home / "artifacts", home / "ia")]
    assert trace.store_for(cache) == cache.parent / "artifacts" and trace.store_for(cache, "x") == Path("x")


def test_a_new_toolset_that_finds_the_same_boxes_keeps_trace_json_and_records_its_look(tmp_path, monkeypatch):
    """xword-ocr 1.1.1 (trace/4 there): a new stamp traces again, but when values, squares and pages are the same,
    trace.json stays byte for byte, so checks and decide stay standing (a settled puzzle too); trace_recheck.json and
    a log line say which toolset looked and when, and that toolset is not run on the puzzle again."""
    d = make(tmp_path, HEAD + GRID + CLUES, HEAD + GRID + CLUES)
    calls, box = [], {"v": [1, 2, 3, 4]}

    def fake_tool(rq, records, store, legacy, xo, grid=None):
        calls.append(stamp["stamp"])
        v = {i["id"]: {"tightness": "tight", "boxes": [{"page": 0, "box": box["v"]}]} for i in rq["items"]}
        return {"tool": stamp["stamp"], "version": "trace/3" if stamp["stamp"].endswith("1.0.0") else "trace/4",
                "pages": {}, "squares": {"grid": {"tightness": "tight"}}, "values": v}
    monkeypatch.setattr(trace, "run_tool", fake_tool)
    monkeypatch.setattr(trace.toolset, "pinned", lambda p=None: tmp_path)
    stamp = {"stamp": "xword-ocr==1.0.0", "release": True}
    monkeypatch.setattr(trace.toolset, "stamp_of", lambda c: stamp)
    compare.run(d)
    trace.run(d, tmp_path, tmp_path, tmp_path)
    checks.run(d)
    decide.run(d)
    before = (d / "trace.json").read_bytes()
    stamp = {"stamp": "xword-ocr==1.1.1", "release": True}
    trace.run(d, tmp_path, tmp_path, tmp_path)
    assert calls == ["xword-ocr==1.0.0", "xword-ocr==1.1.1"]           # the new toolset did trace again
    assert (d / "trace.json").read_bytes() == before                     # and the file is as it was
    rc = F.load(d, trace.RECHECK)
    assert rc["made_by"] == "xword-ocr==1.0.0" and [r["toolset"] for r in rc["rechecks"]] == ["xword-ocr==1.1.1"]
    assert rc["rechecks"][0]["version"] == "trace/4" and rc["rechecks"][0]["at"]
    assert "the same boxes" in F.load(d, "puzzle.json")["log"][-1]["says"]
    decide._fresh(d, 1, 2)                                               # nothing downstream is stale: decide runs
    assert not F.changed_inputs(d, F.load(d, "puzzle.json")["decision"]["inputs"])
    trace.run(d, tmp_path, tmp_path, tmp_path)
    assert len(calls) == 2                                               # that toolset's look stands: run once
    # a box that moves under the next toolset: trace.json is written as before, the re-check record goes with the old file
    stamp, box["v"] = {"stamp": "xword-ocr==1.1.2", "release": True}, [1, 2, 3, 5]
    trace.run(d, tmp_path, tmp_path, tmp_path)
    assert len(calls) == 3 and (d / "trace.json").read_bytes() != before
    assert F.load(d, "trace.json")["toolset"] == "xword-ocr==1.1.2" and not (d / trace.RECHECK).exists()
    assert any("trace.json" in x for x in F.changed_inputs(d, F.load(d, "puzzle.json")["decision"]["inputs"]))


def test_a_new_toolset_with_a_moved_box_writes_trace_json_again(tmp_path, monkeypatch):
    d = make(tmp_path, HEAD + GRID + CLUES, HEAD + GRID + CLUES)
    box = {"v": [1, 2, 3, 4]}

    def fake_tool(rq, records, store, legacy, xo, grid=None):
        v = {i["id"]: {"tightness": "tight", "boxes": [{"page": 0, "box": box["v"]}]} for i in rq["items"]}
        v["clue:A1"]["tightness"] = box.get("t", "tight")
        return {"tool": stamp["stamp"], "version": "trace/4", "pages": {}, "squares": {}, "values": v}
    monkeypatch.setattr(trace, "run_tool", fake_tool)
    monkeypatch.setattr(trace.toolset, "pinned", lambda p=None: tmp_path)
    stamp = {"stamp": "xword-ocr==1.1.0", "release": True}
    monkeypatch.setattr(trace.toolset, "stamp_of", lambda c: stamp)
    trace.run(d, tmp_path, tmp_path, tmp_path)
    stamp, box["t"] = {"stamp": "xword-ocr==1.1.1", "release": True}, "loose"   # A23's kind of change: tight to loose
    out = trace.run(d, tmp_path, tmp_path, tmp_path)
    assert out["toolset"] == "xword-ocr==1.1.1" and F.load(d, "trace.json")["values"]["clue:A1"]["tightness"] == "loose"
    assert not (d / trace.RECHECK).exists()
    assert "loose 1" in F.load(d, "puzzle.json")["log"][-1]["says"]
