"""Slice 5 of design/rethink.md: ship and the edition from the puzzle folder (src/blitz/run/ship.py), a call on a
shipped puzzle and the re-ship, and the results record (src/blitz/run/results.py)."""
import json
import shutil
from pathlib import Path

from blitz import edition, formats
from blitz.run import calls as C, decide, results, ship as SH
from blitz.run import folder as F
from test_calls import shown_now
from test_run import CLUES, GRID, HEAD, make, run_all

PID = "tst2000-01-01-L001"


def repo_with_puzzle(tmp: Path) -> tuple[Path, Path]:
    """A publication repo holding one settled puzzle folder, puzzles/<PID>/ (the test_run puzzle under a real id)."""
    d0 = make(tmp, HEAD + GRID + CLUES, HEAD + GRID + CLUES)
    d = d0.parent / PID
    shutil.move(str(d0), str(d))
    p = F.load(d, "puzzle.json")
    p["id"] = PID
    F.save(d, "puzzle.json", p)
    assert run_all(d)["decision"] == "ship"
    repo = tmp
    (repo / "xd").mkdir()
    (repo / "provenance.jsonl").write_text("", encoding="utf-8")
    return repo, d


def row(i, value, choice, **kw):
    return {"id": i, "pid": PID, "value": value, "choice": choice, "who": "Pat", "user_id": "u1", "at": f"2026-12-07T00:00:0{i}Z", **kw}


def test_ship_copies_the_transcription_records_it_and_makes_the_edition(tmp_path):
    repo, d = repo_with_puzzle(tmp_path)
    r = SH.ship(d, repo, batch="b1", pub="tst")
    assert r["status"] == "shipped" and r["xdid"] == "tst2000-01-01"
    xd = (repo / "xd" / "tst2000-01-01.xd").read_text(encoding="utf-8")
    t = (d / "transcription.xd").read_text(encoding="utf-8")
    assert xd.startswith(t.split("\n\n\n")[0] + "\nDate: 2000-01-01\nSource: https://archive.org/details/s/page/n1/mode/2up\n\n\n")
    assert xd.split("\n\n\n", 1)[1] == t.split("\n\n\n", 1)[1]   # the grid, clues and notes are the transcription's
    prov = [json.loads(ln) for ln in (repo / "provenance.jsonl").read_text(encoding="utf-8").splitlines() if ln]
    assert prov[-1]["pid"] == PID and prov[-1]["folder"] == f"puzzles/{PID}" and prov[-1]["batch"] == "b1"
    man = edition.read_manifest(repo)["tst2000-01-01"]
    assert man["status"] == "held" and man["why"].startswith("not-published") and man["edition"] == "edition/tst2000-01-01.xd"
    p = F.load(d, "puzzle.json")
    assert p["state"] == "shipped" and p["shipped"]["xdid"] == "tst2000-01-01" and p["shipped"]["edition"]["status"] == "made"
    assert [h["header"] for h in p["shipped"]["headers"]] == ["Date", "Source"] and all(h["from"] for h in p["shipped"]["headers"])
    assert set(p["shipped"]["tools"]) == {"blitz", "ship", "decide", "trace", "edition"}
    assert (repo / "fixes" / "xdids.tsv").read_text(encoding="utf-8").splitlines()[-1].startswith("tst2000-01-01\ts\t1\t3x3")
    assert formats.check_puzzle_folder(d) == []
    again = SH.ship(d, repo, batch="b1", pub="tst")   # run once
    assert again["status"] == "unchanged" and len((repo / "provenance.jsonl").read_text(encoding="utf-8").splitlines()) == 1


def test_only_a_settled_puzzle_ships_and_a_ship_touches_only_that_puzzle(tmp_path):
    repo, d = repo_with_puzzle(tmp_path)
    (repo / "xd" / "tst1999-01-01.xd").write_text(HEAD + GRID + CLUES, encoding="utf-8")
    (repo / "shipped.tsv").write_text("\t".join(edition.COLS) + "\n" + "\t".join(
        {"xdid": "tst1999-01-01", "status": "held", "why": "kept as it was"}.get(c, "") for c in edition.COLS) + "\n", encoding="utf-8")
    p = F.load(d, "puzzle.json")
    p["state"] = "waiting"
    F.save(d, "puzzle.json", p)
    assert SH.ship(d, repo, batch="b1")["status"] == "refused"
    p["state"] = "settled"
    F.save(d, "puzzle.json", p)
    (d / "calls.jsonl").write_text("", encoding="utf-8")   # an input changed since decide
    assert "decide's inputs changed" in SH.ship(d, repo, batch="b1")["why"]
    (d / "calls.jsonl").unlink()
    assert SH.ship(d, repo, batch="b1", pub="tst")["status"] == "shipped"
    assert edition.read_manifest(repo)["tst1999-01-01"]["why"] == "kept as it was"   # the other puzzle's row is as it was
    assert not (repo / "edition" / "tst1999-01-01.xd").exists()


def test_a_call_on_a_shipped_puzzle_waits_then_reships_with_the_same_xdid(tmp_path):
    repo, d = repo_with_puzzle(tmp_path)
    SH.ship(d, repo, batch="b1", pub="tst")
    ed0 = edition.read_manifest(repo)["tst2000-01-01"]["edition_sha256"]
    C.take_in(d.parent, [shown_now(d, row(1, "clue:A1", "wrong", note="the clue reads Feline pet"))], "supabase:test")
    SH.reopen(d, ["clue:A1"])
    assert F.load(d, "puzzle.json")["state"] == "waiting"
    assert decide.run(d)["decision"] == "wait"
    assert SH.ship(d, repo)["status"] == "refused"   # waits: its edition stands
    assert edition.read_manifest(repo)["tst2000-01-01"]["edition_sha256"] == ed0
    C.take_in(d.parent, [shown_now(d, row(2, "clue:A1", "misprint", typed="Felin", correction="Feline"))], "supabase:test")
    assert decide.run(d)["decision"] == "ship"
    r = SH.ship(d, repo)
    assert r["status"] == "reshipped" and r["xdid"] == "tst2000-01-01" and r["batch"] == "b1"
    assert "A1. Felin ~ CAT" in (repo / "xd" / "tst2000-01-01.xd").read_text(encoding="utf-8")
    ed = (repo / "edition" / "tst2000-01-01.xd").read_text(encoding="utf-8")
    assert "A1. Feline ~ CAT" in ed and "A1 is printed 'Felin'; corrected to 'Feline'." in ed   # the misprint call's correction
    assert edition.read_manifest(repo)["tst2000-01-01"]["edition_sha256"] != ed0
    p = F.load(d, "puzzle.json")
    assert p["state"] == "shipped" and len(p["ships"]) == 1 and p["ships"][0]["xdid"] == "tst2000-01-01"


def test_the_xdid_comes_from_the_pins_or_the_other_scans_twin(tmp_path):
    repo, d = repo_with_puzzle(tmp_path)
    (repo / "pipeline").mkdir()
    (repo / "pipeline" / "ids.tsv").write_text("id\tidentifier\tleaf\tsize\tnth\taliases\n"
                                               "x-1\tother\t7\t3x3\t0\ttst2000-01-01c tst2000-01-01-L007\n", encoding="utf-8")
    p = F.load(d, "puzzle.json")
    assert SH.assign_xdid(repo, p)[0] == "tst2000-01-01"   # nothing pins it: the date's first free id
    idir = repo / "issues" / "2000-01-01"
    idir.mkdir(parents=True)
    F.save(idir, "count.json", {"puzzles": [{"pid": PID, "twins": ["s1-L007-g0"]}]})
    F.save(idir, "pages.json", {"pages": [{"scan": "other", "leaf": 7, "grids": [{"id": "s1-L007-g0", "rows": 3, "cols": 3}]}]})
    x, how, pin = SH.assign_xdid(repo, p)
    assert x == "tst2000-01-01c" and "other scan" in how and pin is None


def test_results_record_counts_cost_and_waits(tmp_path):
    repo, d = repo_with_puzzle(tmp_path)
    m = F.load(d, "readings/1.json")
    F.save(d, "readings/1.json", {**m, "tokens": 1000, "seconds": 60})
    (repo / "batches").mkdir()
    (repo / "batches" / "b1.tsv").write_text(f"pid\tadded\tby\tnote\n{PID}\t2026-12-07\tt\t\n", encoding="utf-8")
    (repo / "batches" / "b1.cost.tsv").write_text("at\tkind\twhat\ttokens\thours\towner_messages\tdollars\tby\tnote\n"
                                                  "2026-12-07\toperating\tship\t500\t0.5\t1\t\tt\t\n"
                                                  "2026-12-07\tdevelopment\tbuild ship\t9000\t3\t0\t20.00\tt\t\n", encoding="utf-8")
    SH.ship(d, repo, batch="b1", pub="tst")
    out = results.write(repo)
    r = json.loads((repo / out["path"]).read_text(encoding="utf-8"))
    b = r["batches"][0]
    assert b["states"]["shipped"] == 1 and b["shipped_by_grade"] == {"clean": 1}
    assert b["cost"]["model"]["tokens"] == 1000 and b["cost"]["tokens"] == 1500 and b["cost"]["owner_messages"] == 1
    assert b["cost"]["per_shipped"]["tokens"] == 1500 and b["accuracy"]["says"] == "no audit yet"
    assert b["cost"]["development"]["dollars"] == 20.0 and b["cost"]["development"]["tokens"] == 9000   # apart, not per puzzle
    assert results.write(repo)["changed"] is False   # run once
    C.take_in(d.parent, [shown_now(d, row(1, "clue:A3", "wrong", note="Buzzer is Buzzar"))], "supabase:test")
    decide.run(d)
    b = results.make(repo)["batches"][0]
    assert b["states"]["waiting"] == 1 and b["reopened"] == [PID]
    assert b["waits"][0]["link"] == f"/review/puzzle/?p={PID}&v=clue:A3"


def test_an_audit_mark_counts_for_accuracy_and_reopens_nothing(tmp_path):
    repo, d = repo_with_puzzle(tmp_path)
    (repo / "batches").mkdir()
    (repo / "batches" / "b1.tsv").write_text(f"pid\tadded\tby\tnote\n{PID}\t2026-12-07\tt\t\n", encoding="utf-8")
    SH.ship(d, repo, batch="b1", pub="tst")
    r = C.take_in(d.parent, [shown_now(d, row(1, "clue:A1", "right")), shown_now(d, row(2, "clue:A3", "right", via="check")),
                             shown_now(d, row(3, "clue:D1", "wrong", via="check", note="not as printed"))], "supabase:test")
    assert len(r["refused"]) == 1 and "check mode" in r["refused"][0][2]   # a right mark comes only from check mode
    assert "clue:A3" not in C.standing(d)   # an audit mark is never a standing call
    b = results.make(repo)["batches"][0]
    assert b["accuracy"]["audited_values"] == 2 and b["accuracy"]["wrong"] == 1


def test_misprints_become_proposals_and_provenance_stays_out_of_the_xd(tmp_path):
    """Review of slice 5: a reader's suspected misprint and a missing space become proposed corrections the edition
    applies with a note; decide's provenance notes stay out of the shipped xd; the manifest links the puzzle page."""
    clues = CLUES.replace("A1. Feline", "A1. Felin").replace("D2. Digit on a foot", "D2. Digiton a foot")
    dbt = ("A1\tFelin\tlikely\tsight\tFeline\tmisprint? an e dropped\n"
           "D2\tDigiton a foot\tlikely\tsight\tDigit on a foot\tno space printed\n"
           "A3\tBuzzer\tlikely\tcontext\t\tsolved from the crossings\n")
    d0 = make(tmp_path, HEAD + GRID + clues, HEAD + GRID + clues, dbt)
    d = d0.parent / PID
    shutil.move(str(d0), str(d))
    p = F.load(d, "puzzle.json")
    p["id"] = PID
    F.save(d, "puzzle.json", p)
    dec = run_all(d)
    assert dec["decision"] == "ship"
    assert [(x["value"], x["printed"], x["meant"]) for x in dec["misprints_proposed"]] == [
        ("clue:A1", "Felin", "Feline"), ("clue:D2", "Digiton", "Digit on")]
    assert "Solved, not read: A3" in (d / "transcription.xd").read_text(encoding="utf-8")
    repo = tmp_path
    (repo / "xd").mkdir()
    (repo / "provenance.jsonl").write_text("", encoding="utf-8")
    SH.ship(d, repo, batch="b1", pub="tst")
    xd = (repo / "xd" / "tst2000-01-01.xd").read_text(encoding="utf-8")
    assert "A1. Felin ~ CAT" in xd and "Solved, not read" not in xd and not xd.rstrip().endswith("\n\n")
    ed = (repo / "edition" / "tst2000-01-01.xd").read_text(encoding="utf-8")
    assert "A1. Feline ~ CAT" in ed and "D2. Digit on a foot ~ TOE" in ed and "corrected to 'Feline'" in ed
    prov = json.loads((repo / "provenance.jsonl").read_text(encoding="utf-8").splitlines()[-1])
    assert {c["key"]: c["kind"] for c in prov["corrections"]} == {"clue:A1": SH.UNCONFIRMED, "clue:D2": "proposed by a reader"}
    assert "corrected to 'Feline' (proposed by a reader; no person has confirmed it)" in ed
    b = results.make(repo)["batches"]
    assert not b or [x["value"] for x in b[0]["unconfirmed"]] == ["clue:A1"]
    assert edition.read_manifest(repo)["tst2000-01-01"]["proof_url"] == SH.PROOF + PID


def test_a_proposal_that_is_not_letters_accents_quotes_or_spaces_waits(tmp_path):
    """Follow-up 1 (owner, 2026-12-08): a hyphen, apostrophe, period, comma, blank or case change waits for a person."""
    clues = CLUES.replace("A1. Feline", "A1. feline")
    dbt = "A1\tfeline\tlikely\tsight\tFeline\tmisprint? lower case\n"
    d = make(tmp_path, HEAD + GRID + clues, HEAD + GRID + clues, dbt)
    dec = run_all(d)
    assert dec["decision"] == "wait" and not dec["misprints_proposed"]
    assert [(x["value"], x["class"]) for x in dec["misprints_waiting"]] == [("clue:A1", "a case change")]
    assert any(w["value"] == "clue:A1" and "a person confirms it" in w["why"] for w in dec["waits_on"])


def test_the_auto_apply_rule_cases():
    """design/rethink-slice5.md follow-up 1, its three lists of cases."""
    from blitz.run.decide import classify
    applies = [("Ètre", "Être"), ("Chèvalier", "Chevalier"), ('"timid' + "'", '"timid"'), ("New,in", "New, in"), ("___nunc", "___ nunc")]
    waits = [("Summit", "___ Summit"), ("its", "it's"), ("recover", "re-cover"), ("etc", "etc."), ("New in", "New, in"),
             ("may", "May"), ("New, in", "New,in")]
    for a, b in applies:
        cls, ok = classify(a, b)
        assert ok and "letters" not in cls, (a, b, cls)
    for a, b in waits:
        assert classify(a, b)[1] is False, (a, b)
    assert classify("Felin", "Feline") == ("letters", True)


def test_a_whole_word_taken_out_or_put_in_waits():
    # GAMES 1984-03 D66: a reader proposed "The Silent Spring" be "Silent Spring"; as a letter fix the edition
    # refused it (no meant text) and the edition was held
    from blitz.run.decide import classify
    assert classify("The", "") == ("a word removed", False)
    assert classify("Silent", "The Silent") == ("a word added", False)
    assert classify("Felin", "Feline") == ("letters", True)


def test_a_letter_fix_waits_for_another_word_or_a_real_spelling():
    # GAMES 1984, the owner's decision of 2026-12-10: both corrections had applied unconfirmed
    from blitz.run.decide import classify
    assert classify("Berkhampshire", "Berkhamsted") == ("more than two letters of a word", False)
    assert classify("Tranquillity,", "Tranquility,") == ("the printed word is a real spelling", False)
    assert classify("Motorcyle", "Motorcycle") == ("letters", True)   # a misspelling, rare: still a letter fix
    assert classify("Weiles,", "Welles,") == ("letters", True)
    # a misspelling wordfreq knows from web text is still far rarer than the word meant: it applies
    assert classify("thier", "their") == ("letters", True)
    assert classify("recieve", "receive") == ("letters", True)
    assert classify("form", "from") == ("the printed word is a real spelling", False)


def test_publishing_the_edition_brings_the_folder_s_shipped_line_up_to_date(tmp_path):
    """The puzzle page draws puzzle.json's `shipped` (edition, manifest row), not shipped.tsv: a publish after the ship
    must reach the folder, or the page keeps saying not-published (Afro-American, 2026-12-18)."""
    repo, d = repo_with_puzzle(tmp_path)
    SH.ship(d, repo, batch="b1", pub="tst")
    assert F.load(d, "puzzle.json")["shipped"]["manifest"]["status"] == "held"
    edition.append_ledger(repo, [edition.publish_record("b1", False, f"o ({edition.CLI})", edition.CLI, "2026-12-18T10:00:00+00:00")])
    r = edition.run(repo, "tst")
    assert r["folders_refreshed"] == ["tst2000-01-01"]
    p = F.load(d, "puzzle.json")
    man = edition.read_manifest(repo)["tst2000-01-01"]
    assert p["shipped"]["manifest"] == {"status": "published", "why": man["why"], "updated_at": man["updated_at"]}
    assert p["shipped"]["edition"]["status"] == "made" and p["shipped"]["edition"]["sha256"] == man["edition_sha256"]
    assert p["log"][-1]["step"] == "edition" and "held → published" in p["log"][-1]["says"]
    assert p["state"] == "shipped" and formats.check_puzzle_folder(d) == []
    assert edition.run(repo, "tst")["folders_refreshed"] == []   # run once
    assert SH.ship(d, repo, batch="b1", pub="tst")["status"] == "unchanged"
    edition.append_ledger(repo, [edition.publish_record("b1", True, f"o ({edition.CLI})", edition.CLI, "2026-12-18T11:00:00+00:00")])
    assert edition.run(repo, "tst")["folders_refreshed"] == ["tst2000-01-01"]
    assert F.load(d, "puzzle.json")["shipped"]["manifest"]["status"] == "held"
