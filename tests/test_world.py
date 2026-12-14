"""The New York World into the run (src/blitz/world.py) and the shared steps' handling of what it needs: a clue's
printed label (^Printed) traced with its clue, a header the paper did not print, and the World's shipped form."""
import json

import pytest
from pathlib import Path

from blitz import world as W
from blitz.run import checks, compare, decide, ship, trace
from blitz.run import folder as F

HEAD = "Title: FUN'S CROSS-WORD PUZZLES No 35\n\n\n"
GRID = "_C_\nCAT\n_B_\n\n\n"
CLUES = ("A2. Feline ~ CAT\nA2 ^Printed: 3-4\n\nD1. Taxi ~ CAB\nD1 ^Printed: 1-2\n")


def make(tmp: Path, xd: str, rules: dict | None = None) -> Path:
    d = tmp / "puzzles" / "nyw1914-08-30"
    (d / "readings").mkdir(parents=True)
    if rules is not None:
        (tmp / "rules").mkdir(parents=True)
        (tmp / "rules" / "run.json").write_text(json.dumps(rules), encoding="utf-8")
    F.save(d, "puzzle.json", {"format": F.FORMAT, "id": "nyw1914-08-30", "publication": "nyw", "issue": "1914-08-30",
                              "kind": "crossword", "grid_size": None, "batches": ["b"], "state": "read", "log": [],
                              "pages": [{"source": "folder:ms-1914-08-30", "scan": "ms-1914-08-30", "leaf": 1, "role": "grid",
                                         "area": None, "paper": "milwaukee-sentinel", "date": "1914-08-30", "page": "85",
                                         "file": "pages/MS_85.png", "how": "test"},
                                        {"source": "folder:mj-1914-09-06", "scan": "mj-1914-09-06", "leaf": 0, "role": "solution",
                                         "area": None, "paper": "minneapolis-journal", "date": "1914-09-06", "page": "61",
                                         "file": "pages/MJ_61.jpg", "how": "test"}],
                              "world": {"number": 35, "date_inferred": "1914-08-30", "shape": "a small cross"}})
    for n in (1, 2):
        (d / "readings" / f"{n}.xd").write_text(xd, encoding="utf-8")
        (d / "readings" / f"{n}.doubts.tsv").write_text("\t".join(F.DOUBT_COLUMNS) + "\n", encoding="utf-8")
        F.save(d, f"readings/{n}.json", {"reading": n, "role": "reader", "model": "m", "rules": "read/3", "pages": {},
                                        "xd": F.text_sha(d / "readings" / f"{n}.xd"),
                                        "doubts": F.text_sha(d / "readings" / f"{n}.doubts.tsv")})
    return d


def fake_tool(rq, records, store, legacy, xo):
    v = {i["id"]: {"tightness": "tight", "boxes": [{"scan": "ms-1914-08-30", "leaf": 1, "box": [0, 0, 9, 9]}], "ocr": i["texts"][0]}
         for i in rq["items"]}
    return {"format": "trace-result/1", "tool": "xword-ocr==1.0.1", "version": "trace/2", "pages": {}, "values": v,
            "squares": {}, "seconds": 0}


def test_a_printed_label_is_traced_as_the_start_of_its_clue_line(tmp_path):
    d = make(tmp_path, HEAD + GRID + CLUES)
    req, order, _ = trace.request(d)
    clue_items = [i for i in req["items"] if i["id"].startswith("clue:")]
    assert [i["id"] for i in clue_items] == ["clue:A2", "clue:D1"]   # the labels are not lines of their own
    assert clue_items[0]["texts"] == ["3-4 Feline"] and clue_items[1]["texts"] == ["1-2 Taxi"]
    compare.run(d)
    out = trace.run(d, tmp_path / "pipeline", tmp_path, tmp_path, tool=fake_tool)
    lab = out["values"]["clue:A2^Printed"]
    assert lab["tightness"] == "tight" and lab["within"] == "clue:A2" and lab["boxes"] == out["values"]["clue:A2"]["boxes"]
    assert out["counts"]["clues"] == {"tight": 2, "loose": 0, "page": 0}   # counted once, as clues


def test_a_puzzle_without_printed_labels_is_asked_as_before(tmp_path):
    d = make(tmp_path, "Title: T\nAuthor: A\n\n\nCAT\nA#O\nBEE\n\n\nA1. Feline ~ CAT\nA3. Buzzer ~ BEE\n\nD1. Taxi ~ CAB\nD2. Toe ~ TOE\n")
    req, order, _ = trace.request(d)
    assert [i["texts"] for i in req["items"] if i["id"].startswith("clue:")] == [["1 Feline"], ["3 Buzzer"], ["1 Taxi"], ["2 Toe"]]


def settle(d: Path, tmp: Path) -> dict:
    compare.run(d)
    trace.run(d, tmp / "pipeline", tmp, tmp, tool=fake_tool)
    checks.run(d)
    return decide.run(d)


def test_no_author_waits_unless_the_publication_does_not_print_one(tmp_path):
    assert settle(make(tmp_path / "a", HEAD + GRID + CLUES), tmp_path / "a")["waits"] == ["check headers-present: no Author"]
    rule = {"headers_not_printed": [{"header": "Author", "why": "not printed", "source": "test"}]}
    d = make(tmp_path / "b", HEAD + GRID + CLUES, rule)
    out = settle(d, tmp_path / "b")
    assert out["decision"] == "ship" and out["rule_applied"][0]["header"] == "Author"
    assert "Publication rule: no Author: not printed" in (d / "transcription.xd").read_text(encoding="utf-8")
    # a missing Title is not answered by an Author rule
    out = settle(make(tmp_path / "c", GRID.replace("\n\n\n", "\n\n\n") + CLUES, rule), tmp_path / "c")
    assert out["decision"] == "wait" and any("headers-present" in w for w in out["waits"])


def test_the_world_ships_in_the_field_form(tmp_path):
    rule = {"xd_form": "world", "headers_not_printed": [{"header": "Author", "why": "x", "source": "y"}]}
    d = make(tmp_path, HEAD.replace("\n\n\n", "\nByline: sent in by A. Reader\n\n\n") + GRID + CLUES, rule)
    (tmp_path / "papers.tsv").write_text("id\tname\nmilwaukee-sentinel\tThe Milwaukee Sentinel\n"
                                         "minneapolis-journal\tThe Minneapolis Journal\n", encoding="utf-8")
    assert settle(d, tmp_path)["decision"] == "ship"
    text, headers = W.field_form(ship.without_provenance((d / "transcription.xd").read_text(encoding="utf-8")),
                                 F.load(d, "puzzle.json"), tmp_path)
    assert text.startswith("## Metadata\nTitle: FUN's Cross-Word Puzzle\nCopyright: New York World\nDate: 1914-08-30\nNumber: 35\n")
    assert "Source: Milwaukee Sentinel, 1914-08-30, p. 85\nSolution-Source: Minneapolis Journal, 1914-09-06, p. 61\n" in text
    assert "## Printed\nheading: FUN'S CROSS-WORD PUZZLES No 35\ncredit: sent in by A. Reader\n" in text
    assert "## Grid\n_C_\nCAT\n_B_\n" in text and "A2. Feline ~ CAT\nA2 ^Printed: 3-4\n" in text
    assert "Publication rule" not in text   # decide's provenance stays out of the shipped xd
    assert {h["header"] for h in headers} >= {"Title", "Date", "Number", "Source", "Solution-Source"}
    from blitz import formats
    assert formats.xd_form(text) == "field" and [m for k, m in formats.check_xd(text) if k == "problem"] == []


def test_the_field_form_cites_a_key_only_with_letters_and_names_unreadable_clues(tmp_path):
    (tmp_path / "papers.tsv").write_text("id\tname\nminneapolis-journal\tThe Minneapolis Journal\n", encoding="utf-8")
    sol = {"role": "solution", "paper": "minneapolis-journal", "date": "1914-09-06", "page": "61", "file": "pages/k.jpg"}
    grid = {"role": "grid", "paper": "minneapolis-journal", "date": "1914-08-30", "page": "60", "file": "pages/g.jpg"}
    p = {"issue": "1914-08-30", "pages": [grid, sol], "world": {"number": 35}}
    blank = "Title: T\n\n\n...\n.#.\n...\n\n\nA1. Feline\nA3. Buzz[unreadable]\n\nD1. Taxi\nD2. Toe\n"
    text, headers = W.field_form(blank, p, tmp_path)
    assert "Solution-Source" not in text
    inc = next(h for h in headers if h["header"] == "Incomplete")["value"]
    assert "no printed answer key found" in inc and "prints another puzzle's" in inc and "A3" in inc
    text, headers = W.field_form(blank.replace("...\n.#.\n...", "CAT\nA#O\nBEE"), p, tmp_path)
    assert "Solution-Source: Minneapolis Journal, 1914-09-06, p. 61" in text
    assert next(h for h in headers if h["header"] == "Incomplete")["value"].startswith("part of A3 can't be read")


def test_the_field_form_notes_a_key_letter_read_from_sense_on_each_clue_through_it(tmp_path):
    (tmp_path / "papers.tsv").write_text("id\tname\n", encoding="utf-8")
    p = {"issue": "1914-08-30", "pages": [], "world": {"number": 35},
         "decision": {"key_letters_from_sense": [{"value": "cell:r2c2", "printed": "F", "meant": "A", "by": "reading 1", "why": "blot"}]}}
    text, _ = W.field_form(HEAD + GRID + CLUES, p, tmp_path)
    notes = [ln for ln in text.splitlines() if "^Note:" in ln]
    assert [ln.split(" ")[0] for ln in notes] == ["A2", "D1"] and "reads like F; A fits" in notes[0]
    assert "\nCAT\n" in text   # the grid keeps the letter that fits
    from blitz import edition
    ed = edition.make(text, [{"key": "cell:r2c2", "printed": "F", "meant": "A", "by": "r", "kind": "a key letter read from sense"}],
                      [], (), [], [], {})
    assert ed["corrections"][0]["done"] == "noted"


def test_an_unknown_xd_form_is_refused(tmp_path, monkeypatch):
    d = make(tmp_path, HEAD + GRID + CLUES, {"xd_form": "nope", "headers_not_printed": [{"header": "Author"}]})
    settle(d, tmp_path)
    monkeypatch.setattr(ship, "assign_xdid", lambda repo, p: ("nyw1914-08-30", "test", None))
    out = ship.ship(d, tmp_path, batch="b")
    assert out["status"] == "refused" and "xd_form 'nope'" in out["why"]


def test_a_shipped_puzzle_ships_again_when_its_form_changes(tmp_path, monkeypatch):
    d = make(tmp_path, HEAD + GRID + CLUES, {"xd_form": "world", "headers_not_printed": [{"header": "Author", "why": "x", "source": "y"}]})
    (tmp_path / "papers.tsv").write_text("id\tname\n", encoding="utf-8")
    settle(d, tmp_path)
    monkeypatch.setattr(ship, "assign_xdid", lambda repo, p: ("nyw1914-08-30", "test", None))
    import blitz.edition as E
    monkeypatch.setattr(E, "run", lambda *a, **k: {"made": 0, "remade": 0, "unchanged": 0, "held": 0})
    assert ship.ship(d, tmp_path, batch="b")["status"] == "shipped"
    assert ship.ship(d, tmp_path, batch="b")["status"] == "unchanged"
    real = W.field_form
    monkeypatch.setitem(ship.FORMS, "world", lambda: lambda t, p, r: (real(t, p, r)[0] + "\n", real(t, p, r)[1]))
    assert ship.ship(d, tmp_path, batch="b")["status"] == "reshipped"   # the form changed: the xd it ships as is another


def test_form_drift_on_a_published_puzzle_ships_again_only_with_reform(tmp_path, monkeypatch):
    d = make(tmp_path, HEAD + GRID + CLUES, {"xd_form": "world", "headers_not_printed": [{"header": "Author", "why": "x", "source": "y"}]})
    (tmp_path / "papers.tsv").write_text("id\tname\n", encoding="utf-8")
    settle(d, tmp_path)
    monkeypatch.setattr(ship, "assign_xdid", lambda repo, p: ("nyw1914-08-30", "test", None))
    import blitz.edition as E
    monkeypatch.setattr(E, "run", lambda *a, **k: {"made": 0, "remade": 0, "unchanged": 0, "held": 0})
    assert ship.ship(d, tmp_path, batch="b")["status"] == "shipped"
    monkeypatch.setattr(E, "read_manifest", lambda repo: {"nyw1914-08-30": {"xdid": "nyw1914-08-30", "status": "published"}})
    real = W.field_form
    reworded = lambda t, p, r: (real(t, p, r)[0].replace("Copyright: New York World", "Copyright: The New York World"), real(t, p, r)[1])
    monkeypatch.setitem(ship.FORMS, "world", lambda: reworded)
    before = (tmp_path / "xd" / "nyw1914-08-30.xd").read_text(encoding="utf-8")
    out = ship.ship(d, tmp_path, batch="b")
    assert out["status"] == "refused" and "form drift on a published puzzle" in out["why"] and "--reform" in out["why"]
    assert (tmp_path / "xd" / "nyw1914-08-30.xd").read_text(encoding="utf-8") == before   # nothing written
    out = ship.ship(d, tmp_path, batch="b", reform=True)
    assert out["status"] == "reshipped" and "The New York World" in (tmp_path / "xd" / "nyw1914-08-30.xd").read_text(encoding="utf-8")
    last = F.load(d, "puzzle.json")["log"][-1]
    said = json.dumps(last)
    assert "(--reform: published)" in said and "-Copyright: New York World" in said and "+Copyright: The New York World" in said
    assert ship.ship(d, tmp_path, batch="b")["status"] == "unchanged"



def test_form_drift_on_an_unpublished_puzzle_ships_again_and_says_no_reform(tmp_path, monkeypatch):
    """A form-only re-ship of a puzzle not published needs no --reform, and its log does not claim one."""
    d = make(tmp_path, HEAD + GRID + CLUES, {"xd_form": "world", "headers_not_printed": [{"header": "Author", "why": "x", "source": "y"}]})
    (tmp_path / "papers.tsv").write_text("id\tname\n", encoding="utf-8")
    settle(d, tmp_path)
    monkeypatch.setattr(ship, "assign_xdid", lambda repo, p: ("nyw1914-08-30", "test", None))
    import blitz.edition as E
    monkeypatch.setattr(E, "run", lambda *a, **k: {"made": 0, "remade": 0, "unchanged": 0, "held": 0})
    assert ship.ship(d, tmp_path, batch="b")["status"] == "shipped"
    real = W.field_form
    reworded = lambda t, p, r: (real(t, p, r)[0].replace("Copyright: New York World", "Copyright: The New York World"), real(t, p, r)[1])
    monkeypatch.setitem(ship.FORMS, "world", lambda: reworded)
    assert ship.ship(d, tmp_path, batch="b")["status"] == "reshipped"
    said = F.load(d, "puzzle.json")["log"][-1]["says"]
    assert "the form alone changed, the diff" in said and "--reform" not in said

def test_a_withdrawal_writes_a_provenance_row_in_the_ship_rows_form(tmp_path, monkeypatch):
    d = make(tmp_path, HEAD + GRID + CLUES, {"xd_form": "world", "headers_not_printed": [{"header": "Author", "why": "x", "source": "y"}]})
    (tmp_path / "papers.tsv").write_text("id\tname\n", encoding="utf-8")
    settle(d, tmp_path)
    monkeypatch.setattr(ship, "assign_xdid", lambda repo, p: ("nyw1914-08-30", "test", None))
    import blitz.edition as E
    ran = []
    monkeypatch.setattr(E, "run", lambda repo, pub, only=None, today="": ran.append(only) or {"made": 0, "remade": 0, "unchanged": 0, "held": 0})
    assert ship.ship(d, tmp_path, batch="b")["status"] == "shipped"
    out = ship.withdraw(d, tmp_path, "relinked and read again; waits on a person", by="a test")
    assert out["status"] == "withdrawn" and not (tmp_path / "xd" / "nyw1914-08-30.xd").exists() and ran[-1] == {"nyw1914-08-30"}
    rows = [json.loads(ln) for ln in (tmp_path / "provenance.jsonl").read_text(encoding="utf-8").splitlines()]
    assert len(rows) == 2 and set(rows[1]) == set(rows[0]) | {"withdrawn"}
    assert rows[1]["withdrawn"]["why"] == "relinked and read again; waits on a person" and rows[1]["withdrawn"]["by"] == "a test"
    p = F.load(d, "puzzle.json")
    assert p["withdrawn"]["at"] and p["log"][-1]["says"].startswith("withdrawn: xd/nyw1914-08-30.xd taken out: relinked")
    assert ship.withdraw(d, tmp_path, "again")["status"] == "unchanged"
    assert ship.ship(d, tmp_path, batch="b")["status"] == "reshipped" and "withdrawn" not in F.load(d, "puzzle.json")


def test_withdrawing_a_published_puzzle_needs_saying_so(tmp_path, monkeypatch):
    d = make(tmp_path, HEAD + GRID + CLUES, {"xd_form": "world", "headers_not_printed": [{"header": "Author", "why": "x", "source": "y"}]})
    (tmp_path / "papers.tsv").write_text("id\tname\n", encoding="utf-8")
    settle(d, tmp_path)
    monkeypatch.setattr(ship, "assign_xdid", lambda repo, p: ("nyw1914-08-30", "test", None))
    import blitz.edition as E
    monkeypatch.setattr(E, "run", lambda *a, **k: {"made": 0, "remade": 0, "unchanged": 0, "held": 0})
    assert ship.ship(d, tmp_path, batch="b")["status"] == "shipped"
    monkeypatch.setattr(E, "read_manifest", lambda repo: {"nyw1914-08-30": {"xdid": "nyw1914-08-30", "status": "published"}})
    out = ship.withdraw(d, tmp_path, "a reason", by="Alex")
    assert out["status"] == "refused" and "--withdraw-published" in out["why"]
    assert (tmp_path / "xd" / "nyw1914-08-30.xd").exists()
    assert ship.withdraw(d, tmp_path, "a reason", by="Alex", published=True)["status"] == "withdrawn"
    assert F.load(d, "puzzle.json")["withdrawn"]["by"] == "Alex"


def tsv(path: Path, rows: list[dict]) -> None:
    cols = list(rows[0])
    path.write_text("\t".join(cols) + "\n" + "".join("\t".join(r.get(c, "") for c in cols) + "\n" for r in rows), encoding="utf-8")


PR_COLS = ("file", "paper", "date", "page", "world_no_printed", "heading", "credit", "copyright_line", "shape",
           "solution_label", "solution_of", "url", "world_no", "match")


def pr(**kw) -> dict:
    return {c: kw.get(c, "") for c in PR_COLS}


def tables(tmp: Path, printings: list[dict], links: list[dict]) -> W.Tables:
    repo, scans = tmp / "repo", tmp / "scans"
    repo.mkdir(parents=True)
    scans.mkdir(parents=True)
    tsv(repo / "printings.tsv", printings)
    tsv(repo / "links.tsv", links or [{"puzzle_page": "", "solution_page": "", "kind": "", "verdict": "", "checked_by": ""}])
    tsv(repo / "status.tsv", [{"world_no": "35", "sunday_inferred": "1914-08-30"}])
    tsv(repo / "papers.tsv", [{"id": "milwaukee-sentinel", "name": "The Milwaukee Sentinel"}])
    tsv(scans / "pages.tsv", [{"file": f"pages/{p['file']}", "issue": p["paper"] + "-" + p["date"], "date": p["date"]} for p in printings])
    return W.Tables(repo, scans)


def test_the_key_is_the_recorded_one_then_a_link_then_the_next_sundays_solution_box(tmp_path):
    grid_s = pr(file="MS_85.png", paper="milwaukee-sentinel", date="1914-08-30", world_no="35")
    grid_j = pr(file="MJ_42.jpg", paper="minneapolis-journal", date="1914-08-30", world_no="35")
    box_j = pr(file="MJ_61.jpg", paper="minneapolis-journal", date="1914-09-06", world_no="36", solution_label="Solution to last week's")
    t = tables(tmp_path / "a", [grid_j, grid_s, box_j], [])
    assert [c["file"] for c in t.copies(35)] == ["MS_85.png", "MJ_42.jpg"]   # the Sentinel first
    sol, how = t.solution(35, t.copies(35))
    assert sol["file"] == "MJ_61.jpg" and how.startswith("the printed pointer")
    rec = pr(file="MS_84.png", paper="milwaukee-sentinel", date="1914-09-06", solution_of="35")
    t = tables(tmp_path / "b", [grid_j, grid_s, box_j, rec], [])
    assert t.solution(35, t.copies(35))[0]["file"] == "MS_84.png"
    t = tables(tmp_path / "c", [grid_j, pr(file="MJ_x.jpg", paper="minneapolis-journal", date="1914-09-27")],
               [{"puzzle_page": "MJ_42.jpg", "solution_page": "MJ_x.jpg", "kind": "grid", "verdict": "yes", "checked_by": "t"}])
    sol, how = t.solution(35, t.copies(35))
    assert sol["file"] == "MJ_x.jpg" and how.startswith("links.tsv")
    t = tables(tmp_path / "d", [grid_j], [])
    assert t.solution(35, t.copies(35)) == (None, "no page with this puzzle's solution: no printing records it, no link, "
                                                  "no next-Sunday solution box saved")


def test_a_key_page_checked_no_is_passed_over_for_the_next_copy(tmp_path):
    grid_j = pr(file="MJ_42.jpg", paper="minneapolis-journal", date="1914-08-30", world_no="35")
    grid_p = pr(file="PP_65.jpg", paper="pittsburgh-press", date="1914-09-06", world_no="35")
    late_j = pr(file="MJ_61.jpg", paper="minneapolis-journal", date="1914-09-13", world_no="37", solution_label="Solution to last week's")
    box_p = pr(file="PP_67.jpg", paper="pittsburgh-press", date="1914-09-13", world_no="36", solution_label="Solution to last week's")
    t = tables(tmp_path / "a", [grid_j, grid_p, late_j, box_p], [])
    assert t.solution(35, t.copies(35))[0]["file"] == "MJ_61.jpg"   # the Journal's own next box, a week late
    no = {"puzzle_page": "MJ_42.jpg", "solution_page": "MJ_61.jpg", "kind": "grid", "verdict": "no", "checked_by": "readers"}
    t = tables(tmp_path / "b", [grid_j, grid_p, late_j, box_p], [no])
    sol, how = t.solution(35, t.copies(35))
    assert sol["file"] == "PP_67.jpg" and "passed over: MJ_61.jpg" in how


def test_a_key_both_readers_reject_is_recorded_and_the_puzzle_relinked(tmp_path, monkeypatch):
    grid_j = pr(file="MJ_42.jpg", paper="minneapolis-journal", date="1914-08-30", world_no="35")
    grid_p = pr(file="PP_65.jpg", paper="pittsburgh-press", date="1914-09-06", world_no="35")
    late_j = pr(file="MJ_61.jpg", paper="minneapolis-journal", date="1914-09-13", world_no="37", solution_label="Solution to last week's")
    box_p = pr(file="PP_67.jpg", paper="pittsburgh-press", date="1914-09-13", world_no="36", solution_label="Solution to last week's")
    t = tables(tmp_path, [grid_j, grid_p, late_j, box_p], [])
    tsv(t.repo / "links.tsv", [{"puzzle_page": "x", "solution_page": "y", "next_page": "", "kind": "grid", "verdict": "yes",
                                "checked_by": "t", "note": ""}])
    where = {f"pages/{p['file']}": (p["paper"] + "-" + p["date"], 0) for p in (grid_j, grid_p, late_j, box_p)}
    monkeypatch.setattr(W, "leaves", lambda scans, xo=None: where)
    p = W.puzzle_json(W.Tables(t.repo, t.scans), where, 35, "b")
    assert p["world"]["solution"] == "MJ_61.jpg"
    d = t.repo / "puzzles" / p["id"]
    (d / "readings").mkdir(parents=True)
    p["state"] = "waiting"
    F.save(d, "puzzle.json", p)
    (t.repo / "batches").mkdir()
    tsv(t.repo / "batches" / "b.tsv", [{"pid": p["id"], "added": "", "by": "", "note": ""}])
    for n, note in ((1, "GRID: 3x3\nKey used: none: s2-leaf0000 prints another puzzle's solution"), (2, "KEY USED: none: a diamond, not this square")):
        (d / "readings" / f"{n}.xd").write_text("Title: T\n", encoding="utf-8")
        F.save(d, f"readings/{n}.json", {"reading": n, "role": "reader", "notes": note, "pages": {}})
    added = W.record_rejections(t.repo, "b", today="2026-12-13")
    assert [(r["puzzle_page"], r["solution_page"], r["verdict"]) for r in added] == [("MJ_42.jpg", "MJ_61.jpg", "no")]
    assert W.record_rejections(t.repo, "b") == []   # recorded once
    out = W.relink(t.repo, t.scans, "b")
    assert out[0]["status"] == "relinked, to read again" and "MJ_61.jpg → PP_67.jpg" in out[0]["why"]
    q = F.load(d, "puzzle.json")
    assert q["state"] == "located" and q["world"]["solution"] == "PP_67.jpg"
    assert [g["file"] for g in q["pages"] if g["role"] == "solution"] == ["pages/PP_67.jpg"]
    assert W.relink(t.repo, t.scans, "b") == []   # nothing changed since


def test_numbers_arg():
    assert W.numbers_arg("35-37,40") == [35, 36, 37, 40]


def test_a_title_that_is_only_the_series_heading_becomes_its_number(tmp_path):
    # the Pittsburgh Courier, 1925: "CROSS WORD PUZZLE—NO. 1" is the paper's heading and number, not a title
    rule = {"title_numbers": [{"pattern": r"CROSS[- ]?WORD PUZZLE\s*[-\u2014]+\s*NO\.?\s*(\d+)", "why": "the series heading", "source": "t"}],
            "headers_not_printed": [{"header": "Title", "why": "no titles", "source": "t"},
                                    {"header": "Author", "why": "no makers", "source": "t"}]}
    d = make(tmp_path, "Title: CROSS WORD PUZZLE--NO. 1\n\n\n" + GRID + CLUES, rule)
    out = settle(d, tmp_path)
    xd = (d / "transcription.xd").read_text(encoding="utf-8")
    assert out["decision"] == "ship" and "Number: 1" in xd and "Title:" not in xd.split("\n\n\n")[0]
    assert any(r["rule"] == "title_numbers" for r in out["rule_applied"])
    assert "is the series heading and its number: Number: 1" in xd


def test_a_pairing_hold_stands_through_decide(tmp_path):
    rule = {"headers_not_printed": [{"header": "Author", "why": "x", "source": "y"}]}
    d = make(tmp_path, HEAD + GRID + CLUES, rule)
    p = F.load(d, "puzzle.json")
    p.setdefault("located_by", {})["held"] = ["pages (solution): the key is a drawn grid (x); 9 squares disagree"]
    F.save(d, "puzzle.json", p)
    out = settle(d, tmp_path)
    assert out["decision"] == "hold" and any(h.startswith("pages (solution)") for h in out["held"])


def test_a_title_numbers_rule_with_no_number_to_give_is_passed_over():
    from blitz.run.decide import title_number
    for bad in ("CROSS WORD PUZZLE.*", "(unclosed", ""):
        h = {"Title": "CROSS WORD PUZZLE--NO. 1"}
        assert title_number(h, {"title_numbers": [{"pattern": bad}]}) is None and h == {"Title": "CROSS WORD PUZZLE--NO. 1"}


def _two(d: Path, xd1: str, xd2: str):
    for n, xd in ((1, xd1), (2, xd2)):
        (d / "readings" / f"{n}.xd").write_text(xd, encoding="utf-8")
        r = F.load(d, f"readings/{n}.json")
        r["xd"] = F.text_sha(d / "readings" / f"{n}.xd")
        F.save(d, f"readings/{n}.json", r)


def test_a_standing_heading_is_a_feature_once_the_rule_is_decided(tmp_path):
    # the Richmond Planet, 1924-25: one reader wrote the weekly heading as Title, the other as Feature
    heading = {"name": "Try Your Luck With This Deep One", "as": "Feature", "why": "the same every week", "source": "t"}
    base = {"headers_not_printed": [{"header": "Title", "why": "no titles", "source": "t", "from": "1914-08-01"},
                                    {"header": "Author", "why": "x", "source": "t"}]}
    d = make(tmp_path / "a", "x", {**base, "standing_headings": [heading]})
    _two(d, "Title: TRY YOUR LUCK WITH THIS DEEP ONE\n\n\n" + GRID + CLUES, "Feature: Try Your Luck With This Deep One\n\n\n" + GRID + CLUES)
    out = settle(d, tmp_path / "a")
    assert out["decision"] == "wait" and [w["kind"] for w in out["waits_on"]] == ["rule"]   # one question, not two differences
    assert "waits for the owner's yes" in out["waits"][0] and out["rule_proposed"]["name"] == heading["name"]
    # decided: a Feature, no Title, and it ships
    d = make(tmp_path / "b", "x", {**base, "standing_headings": [{**heading, "decided": {"by": "the owner", "at": "2026-12-13"}}]})
    _two(d, "Title: TRY YOUR LUCK WITH THIS DEEP ONE\n\n\n" + GRID + CLUES, "Feature: Try Your Luck With This Deep One\n\n\n" + GRID + CLUES)
    out = settle(d, tmp_path / "b")
    head = (d / "transcription.xd").read_text(encoding="utf-8").split("\n\n\n")[0]
    assert out["decision"] == "ship" and "Title:" not in head and head.startswith("Feature: ")
    assert any(r["rule"] == "standing_headings" for r in out["rule_applied"])
    # a puzzle with a title of its own is not touched
    d = make(tmp_path / "c", "x", {**base, "standing_headings": [{**heading, "decided": {"by": "o", "at": "x"}}]})
    _two(d, "Title: OUR SECOND PUZZLE\n\n\n" + GRID + CLUES, "Title: OUR SECOND PUZZLE\n\n\n" + GRID + CLUES)
    assert "rule_proposed" not in settle(d, tmp_path / "c") and "Title: OUR SECOND PUZZLE" in (d / "transcription.xd").read_text(encoding="utf-8")


def test_a_standing_heading_decided_as_title_answers_the_missing_title(tmp_path):
    # the Richmond Planet after the owner's word (2026-12-13, "title on all 19"): both readers wrote the heading as a
    # Feature, so the checks (made from the readings) find no Title; the rule gives it, and nothing waits on that
    heading = {"name": "Try Your Luck With This Deep One", "as": "Title", "why": "the same every week", "source": "t",
               "decided": {"by": "owner", "at": "2026-12-13"}}
    d = make(tmp_path, "x", {"headers_not_printed": [{"header": "Author", "why": "x", "source": "t"}], "standing_headings": [heading]})
    _two(d, "Feature: Try Your Luck With This Deep One\n\n\n" + GRID + CLUES, "Feature: Try Your Luck With This Deep One\n\n\n" + GRID + CLUES)
    out = settle(d, tmp_path)
    xd = (d / "transcription.xd").read_text(encoding="utf-8")
    assert out["decision"] == "ship", out["waits"]
    assert xd.split("\n\n\n")[0].startswith("Title: Try Your Luck") and "Feature:" not in xd.split("\n\n\n")[0]
    assert "is the paper's standing heading, each puzzle's Title:" in xd and "not a title" not in xd
    # the failed check that waits on nothing says why: the Title the rule gave, and who decided the rule (#195)
    (ans,) = out["checks_answered"]
    assert (ans["check"], ans["header"], ans["value"], ans["by"]) == ("headers-present", "Title", "Try Your Luck With This Deep One", "owner")
    assert ans["says"].startswith("no Title") and "standing_headings" in ans["source"] and "2026-12-13" in ans["source"]
    # without the rule, the same puzzle waits on its missing Title
    d = make(tmp_path / "b", "x", {"headers_not_printed": [{"header": "Author", "why": "x", "source": "t"}]})
    _two(d, "Feature: Try Your Luck With This Deep One\n\n\n" + GRID + CLUES, "Feature: Try Your Luck With This Deep One\n\n\n" + GRID + CLUES)
    assert any(w.startswith("check headers-present: no Title") for w in settle(d, tmp_path / "b")["waits"])


def test_a_failed_header_check_answered_by_a_call_names_who_called():
    c = {"code": "headers-present", "ok": False, "says": "no Title and no Author"}
    call = {"who": {"kind": "person", "name": "pat"}, "at": "2026-12-13T10:00:00Z", "choice": "typed"}
    got = decide.headers_answered(c, {"Title": "Odds and Ends"}, {"header:Title": call}, None)
    assert got == [{"check": "headers-present", "says": "no Title and no Author", "header": "Title", "value": "Odds and Ends",
                    "by": "pat", "source": "a call on header:Title (2026-12-13T10:00:00Z)"}]   # Author: not given, not answered
    assert decide.headers_answered(c, {}, {}, None) == []

def test_a_run_rule_holds_only_between_its_dates(tmp_path):
    rule = {"headers_not_printed": [{"header": "Author", "why": "x", "source": "y", "from": "1914-09-01"}]}
    d = make(tmp_path, HEAD + GRID + CLUES, rule)   # the puzzle is 1914-08-30, before the rule's from
    assert settle(d, tmp_path)["waits"] == ["check headers-present: no Author"]
    assert decide.in_force({"until": "1914-08-30"}, "1914-08-30") and not decide.in_force({"until": "1914-08-29"}, "1914-08-30")


def test_only_the_owners_account_answers_a_proposed_heading_rule(tmp_path):
    from blitz.run import results as RS
    heading = {"name": "Try Your Luck With This Deep One", "as": "Feature", "why": "the same every week", "source": "t"}
    rules = {"headers_not_printed": [{"header": "Title", "why": "x", "source": "t"}, {"header": "Author", "why": "x", "source": "t"}],
             "standing_headings": [heading]}
    d = make(tmp_path, "x", rules)
    _two(d, "Title: Try Your Luck With This Deep One\n\n\n" + GRID + CLUES, "Feature: Try Your Luck With This Deep One\n\n\n" + GRID + CLUES)
    assert settle(d, tmp_path)["decision"] == "wait"
    rp = RS.rules_proposed([RS.puzzle_row(d)], tmp_path)
    assert rp == [{"pub": "nyw", "rule": "standing_headings", "name": heading["name"], "as": "Feature",
                   "why": "the same every week", "source": "t", "pids": ["nyw1914-08-30"]}]
    owner, other = "00000000-0000-0000-0000-00000000000a", "00000000-0000-0000-0000-00000000000b"
    row = lambda who, agree, at, **k: {"pub": "nyw", "rule": "standing_headings", "name": heading["name"], "as_header": "Feature",
                                      "agree": agree, "user_id": who, "at": at, "note": "", **k}
    take = lambda rows: decide.take_rule_decisions(tmp_path, rows, "supabase:t", [owner], "nyw")
    run_json = lambda: json.loads((tmp_path / "rules" / "run.json").read_text(encoding="utf-8"))["standing_headings"][0]
    # no local or typed path: an account that is not the owner's records nothing, whatever name it gives
    out = take([row(other, True, "2026-12-13T10:00:00Z", note="the owner said yes")])
    assert out["taken"] == [] and out["refused"] and "decided" not in run_json()
    assert take([row(owner, True, "2026-12-13T10:00:00Z", pub="other")])["taken"] == []   # another publication's row
    # a row that answered another question (the rule now proposes a different header) is refused
    assert take([row(owner, True, "2026-12-13T10:00:00Z", as_header="Title")])["refused"]
    out = take([row(owner, False, "2026-12-13T10:00:00Z")])
    assert out["taken"] == [(heading["name"], "declined")] and run_json()["declined"]["account"] == owner
    assert settle(d, tmp_path)["decision"] == "wait"   # a no: the readers' difference waits as before
    assert take([row(owner, False, "2026-12-13T10:00:00Z")]) == {"taken": [], "already": 1, "refused": []}
    out = take([row(owner, False, "2026-12-13T10:00:00Z"), row(owner, True, "2026-12-13T11:00:00Z")])   # the latest stands
    r = run_json()
    assert out["taken"] == [(heading["name"], "decided")] and r["decided"] == {
        "by": "owner", "account": owner, "at": "2026-12-13T11:00:00Z",
        "source": "supabase:t rule_decisions (the results page, signed in as the owner's account)"}
    assert "declined" not in r and r["was"][0]["declined"]["account"] == owner
    out = settle(d, tmp_path)
    assert out["decision"] == "ship" and "rule_proposed" not in out
    assert RS.rules_proposed([RS.puzzle_row(d)], tmp_path) == []


def test_take_rules_reads_only_a_404_as_no_table_and_says_when_no_owner_is_listed(tmp_path, monkeypatch):
    import io
    import urllib.error
    from blitz import site
    monkeypatch.setenv("SUPABASE_URL", "https://abc.supabase.co")

    def fail(code):
        def f(path, page=1000):
            raise urllib.error.HTTPError("u", code, "x", {}, io.BytesIO(b""))
        return f
    monkeypatch.setattr(site, "_rest_all", fail(404))
    assert decide.rule_decision_rows() == ([], "supabase:abc")
    monkeypatch.setattr(site, "_rest_all", fail(401))   # a bad key is an error, never "no answers"
    with pytest.raises(urllib.error.HTTPError):
        decide.rule_decision_rows()
    heading = {"name": "H", "as": "Title", "why": "w", "source": "s"}
    make(tmp_path, "x", {"standing_headings": [heading]})
    out = decide.take_rule_decisions(tmp_path, [{"pub": "nyw", "rule": "standing_headings", "name": "H", "agree": True,
                                                 "user_id": "u", "at": "t"}], "supabase:t", (), "nyw")
    assert out["taken"] == [] and "lists no owner_ids" in out["refused"][0][1]
