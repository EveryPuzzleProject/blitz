"""The edition step and the manifest (blitz design/ship.md, "The edition"; design/publishing-editions.md slice 1): the edition is
derived from the transcription in xd/ by rule (misprint corrections that count and weren't declined, each with a note;
the Notes rule's printed lines), held with a code when a mark can't be placed, made again only when its inputs change,
and listed in shipped.tsv with a status; the owner's "Publish the edition" decides which rows are published.

Run with: uv run --with pytest pytest tests/test_edition.py"""

import json

import pytest

from blitz import edition
from blitz.edition import FIXED_HEAD, NOTES_HEAD, make, older_path, read_manifest, run
from blitz.ship import AGENT, SITE, Rule, as_shipped, export, from_site, ledger, plan, record, write, write_record
from test_ship import CHECK, XD
from test_ship_edits import AI_BY, BOTH, P, said, shipped, xd_of
from test_ship_linked import LEDGER, NO11, PERSON, RULE, SMALL, batch

X = "games1978-03-01"
TOW = XD.replace("A3. Two ~", "A3. Tow ~")
TYPO = [{"key": "clue:A3", "printed": "Tow", "meant": "Two"}]
OWNER = "oops6498"
ACCT = "0000-owner-account"  # the owner's review-site account id (Supabase user_id): what counts, not the name
RULE_JSON = {"ai_ready": "both", "owner": [OWNER], "owner_ids": [ACCT]}


def bare(text):
    """The transcription less its working notes: what the edition is when it changes nothing else."""
    return edition.editorial_notes(text)[0]


def ship_one(tmp_path, typos=TYPO, xd=TOW, owner=True):
    repo, proofs, p = shipped(tmp_path, said(AI_BY, AGENT, {}, typos=typos), CHECK, xd=xd)
    if owner:
        (repo / "fixes").mkdir(exist_ok=True)
        (repo / "fixes" / "ship-rule.json").write_text(json.dumps(RULE_JSON), encoding="utf-8")
    write(repo, p, "2026-11-16")
    return repo, proofs


def ledger_add(repo, *recs):
    with (repo / "fixes" / "decisions.jsonl").open("a", encoding="utf-8") as fh:
        fh.writelines(json.dumps(r) + "\n" for r in recs)


def publish(answer="publish", by=f"{OWNER} ({SITE})", at="2026-11-16T10:00:00Z", batch="b", account=ACCT):
    return {"id": f"publish-edition:{batch}", "answer": answer, "by": by, "at": at, "via": SITE if SITE in by else "watch", "note": "",
            **({"account": account} if SITE in by else {})}


def decline(key="clue:A3", printed="Tow", meant="Two", at="2026-11-16T11:00:00Z"):
    return {"id": f"proof:{P}", "answer": "ready", "by": f"{OWNER} ({SITE})", "at": at, "via": SITE, "note": "",
            "proof": {"review": {"xd": "", "edits": {}, "declines": [{"key": key, "printed": printed, "meant": meant}]}}}


# ---- one puzzle's edition ----

def test_a_correction_is_applied_with_a_note_and_the_notes_rule_takes_its_lines():
    printed = [{"label": "instructions", "text": "Fill in the grid."}, {"label": "credit", "text": "Puzzle by A."}]
    ed = make(TOW, TYPO, set(), ("intro", "instructions"), printed)
    assert ed["held"] == [] and "A3. Two ~ CDE" in ed["text"] and "A3. Tow" not in ed["text"]
    assert ed["text"].endswith(f"^Easy: Uno\n\n\n{NOTES_HEAD}\nFill in the grid.\n\n{FIXED_HEAD}\nA3 is printed 'Tow'; corrected to 'Two'.\n")
    assert "Puzzle by A." not in ed["text"] and ed["notes"] == ["Fill in the grid."]
    assert make(TOW, TYPO, set(), ("intro", "instructions"), printed) == ed                 # deterministic
    assert edition.kinds(TOW, ed) == ["misprint", "notes", "working-notes"]
    plain = make(XD)
    assert plain["text"] == bare(XD) and edition.kinds(XD, plain) == ["working-notes"]      # nothing else to do: the same text, less its working notes
    assert make(bare(XD))["text"] == bare(XD) and edition.kinds(bare(XD), make(bare(XD))) == []


def test_a_declined_mark_is_not_applied_and_is_listed_as_declined():
    ed = make(TOW, [{**TYPO[0], "by": AI_BY}], {("clue:A3", "Tow", "Two")})
    assert ed["text"] == bare(TOW) and ed["corrections"] == [] and ed["declined"] == [{"key": "clue:A3", "printed": "Tow", "meant": "Two", "by": AI_BY}]


def test_a_mark_it_cant_place_holds_the_edition_and_it_never_guesses():
    ed = make(XD.replace("A3. Two ~", "A3. Tow Tow ~"), TYPO)                                # the printed word twice
    assert ed["text"] is None and [h["code"] for h in ed["held"]] == ["mark-unplaced"]
    ed = make(XD, [{"key": "clue:A3", "printed": "Tow", "meant": "Trois"}])                  # neither word is there
    assert ed["text"] is None and ed["held"][0]["code"] == "mark-unplaced"
    ed = make(TOW, [{"key": "clue:A3", "printed": "", "meant": "Two"}])                      # malformed
    assert ed["text"] is None and ed["held"][0]["code"] == "mark-invalid"
    ed = make(TOW, [{"key": "cell:r1c1", "printed": "A", "meant": "B"}])                     # a key letter is ship's, not the edition's
    assert ed["held"][0]["code"] == "mark-invalid"
    # the row already reads the words meant: the note alone only when a record shows the printed words were swapped
    # (the reviewer's probe: printed "ZZQX", meant a word the row happens to have, wrote a false note)
    ed = make(XD, [{"key": "clue:A3", "printed": "Tow", "meant": "Two"}])
    assert ed["text"] is None and ed["held"][0]["code"] == "mark-unplaced" and "nothing records" in ed["held"][0]["why"]
    assert (ed["corrections"][0]["done"], ed["corrections"][0]["note"]) == ("holds", "")      # its own state, no note
    review = [{"key": "clue:A3", "before": "Tow", "after": "Two"}]                           # the text review's change
    ed = make(XD, [{"key": "clue:A3", "printed": "Tow", "meant": "Two"}], evidence=review)
    assert ed["held"] == [] and ed["corrections"][0]["done"] == "noted" and "A3 is printed 'Tow'; corrected to 'Two'." in ed["text"]
    assert make(XD, [{"key": "clue:A3", "printed": "ZZQX", "meant": "Two"}], evidence=review)["held"][0]["code"] == "mark-unplaced"
    hdr = make(XD.replace("Title: T", "Title: The"), [{"key": "ev:title", "printed": "Teh", "meant": "The"}],
               evidence=[{"key": "meta:title", "before": "Teh", "after": "The"}])           # a header under either name
    assert hdr["held"] == []


def test_a_key_correction_the_owner_declined_since_holds_the_edition():
    rec = {"key": "cell:r2c2", "class": "key correction", "misprint": {"printed": "D", "meant": "X"}}
    ed = make(XD, [], {("cell:r2c2", "D", "X")}, records=[rec])
    assert ed["text"] is None and ed["held"][0]["code"] == "key-declined" and "r2c2 D->X" in ed["held"][0]["why"]


def test_a_linked_ends_edition_corrects_the_clue_and_names_the_pair():
    ed = make(SMALL, [{"key": "clue:A2", "printed": "insect", "meant": "inspect"}], set(), ("instructions",),
              [{"label": "instructions", "text": "Solve it."}])
    assert ed["held"] == [] and "1-2. An inspect ~ BEE\n" in ed["text"]
    assert ed["text"].endswith(f"{NOTES_HEAD}\nSolve it.\n\n{FIXED_HEAD}\nThe clue for 1-2 is printed 'insect'; corrected to 'inspect'.\n")
    assert ed["text"].split("\n\n\n")[:3] != SMALL.split("\n\n\n")[:3] and "Numbering:" in ed["text"]  # its sections kept


# ---- a publication's editions and its manifest ----

def test_ship_writes_the_edition_its_record_and_the_manifest_and_leaves_xd_alone(tmp_path):
    repo, _ = ship_one(tmp_path)
    text = xd_of(repo)
    assert "A3. Tow ~ CDE" in text                                                         # the transcription, as printed
    ed = (repo / "edition" / f"{X}.xd").read_text(encoding="utf-8")
    assert "A3. Two ~ CDE" in ed and ed.endswith("A3 is printed 'Tow'; corrected to 'Two'.\n")
    rec = json.loads((repo / "pipeline" / "edition.json").read_text(encoding="utf-8"))["puzzles"][X]
    assert rec["status"] == "made" and rec["inputs"]["transcription_sha256"] == edition.sha256(text.encode())
    assert rec["inputs"]["marks"] == [["clue:A3", "Tow", "Two"]] and rec["marks_from"] == "the ship plan"  # who isn't hashed
    (row,) = read_manifest(repo).values()
    assert list(row) == list(edition.COLS)
    assert (row["status"], row["why"], row["published"], row["record_url"]) == ("held", "not-published: the edition of the batch b has not been published", "", "")
    assert (row["transcription"], row["edition"], row["batch"], row["shipped_at"]) == (f"xd/{X}.xd", f"edition/{X}.xd", "b", "2026-11-16")
    assert row["edition_sha256"] == edition.sha256(ed.encode()) and len(row["transcription_sha256"]) == 64
    assert row["proof_url"].endswith(f"?p={P}")


def test_a_second_run_changes_nothing(tmp_path):
    repo, _ = ship_one(tmp_path)
    files = {f: f.read_bytes() for f in [repo / "shipped.tsv", repo / "edition" / f"{X}.xd", repo / "pipeline" / "edition.json", repo / "xd" / f"{X}.xd"]}
    r = run(repo, "games", today="2026-11-17")
    assert (r["made"], r["remade"], r["unchanged"]) == (0, 0, 1)
    assert all(f.read_bytes() == b for f, b in files.items())                              # byte-identical, made_at kept


def test_a_decline_remakes_exactly_that_edition_and_its_row_and_taking_it_back_restores_them(tmp_path):
    repo, _ = ship_one(tmp_path)
    before = (repo / "edition" / f"{X}.xd").read_bytes(), (repo / "shipped.tsv").read_bytes()
    ledger_add(repo, decline())
    r = run(repo, "games")
    assert (r["remade"], r["unchanged"]) == (1, 0)
    assert (repo / "edition" / f"{X}.xd").read_text(encoding="utf-8") == bare(xd_of(repo))    # no correction, no notes: the transcription's text, less its working notes
    assert read_manifest(repo)[X]["edition_sha256"] != edition.sha256(before[0])
    ledger_add(repo, {**decline(), "at": "2026-11-16T12:00:00Z", "proof": {"review": {"xd": "", "edits": {}}}})  # the decline taken back
    assert run(repo, "games")["remade"] == 1
    assert ((repo / "edition" / f"{X}.xd").read_bytes(), (repo / "shipped.tsv").read_bytes()) == before


def test_only_the_owners_publish_mark_publishes_rows_and_taking_it_back_holds_them_again(tmp_path):
    repo, _ = ship_one(tmp_path)
    ledger_add(repo, publish(by=f"pat ({SITE})", account="helper-1"))                                          # a helper's: nothing
    assert run(repo, "games")["published"] == {} and read_manifest(repo)[X]["status"] == "held"
    ledger_add(repo, publish())
    run(repo, "games")
    row = read_manifest(repo)[X]
    assert (row["status"], row["why"], row["published"]) == ("published", "", "2026-11-16")
    ledger_add(repo, publish("unpublish", at="2026-11-16T12:00:00Z"))
    run(repo, "games")
    assert read_manifest(repo)[X]["status"] == "held" and read_manifest(repo)[X]["published"] == ""
    ledger_add(repo, publish(at="2026-11-16T13:00:00Z"))                                    # published again, then the edition held:
    (repo / "xd" / f"{X}.xd").write_text(xd_of(repo) + chr(10), encoding="utf-8")              # no record describes the file now
    run(repo, "games")
    row = read_manifest(repo)[X]
    assert (row["status"], row["published"]) == ("held", "")                                # a held row carries no published date


def test_a_held_edition_has_no_file_and_its_row_says_why(tmp_path):
    repo, _ = ship_one(tmp_path)
    ledger_add(repo, publish())
    run(repo, "games")
    assert (repo / "edition" / f"{X}.xd").exists()
    # the transcription changes under it by hand: no record of its marks describes it any more, so nothing is guessed
    (repo / "xd" / f"{X}.xd").write_text(xd_of(repo).replace("A3. Tow ~", "A3. Tow or Tow ~"), encoding="utf-8")
    r = run(repo, "games")
    assert r["holds"] == {"marks-stale": 1} and not (repo / "edition" / f"{X}.xd").exists()
    assert r["sources"] == [{"xdid": X, "was": "the ship plan", "now": "nothing"}]           # said, not silent
    row = read_manifest(repo)[X]
    assert row["status"] == "held" and row["why"].startswith("marks-stale") and row["edition"] == ""
    # with its record's fingerprint, a mark it can't place holds as mark-unplaced (make(), above)


def test_rows_are_never_dropped_a_puzzle_gone_from_xd_is_withdrawn(tmp_path):
    repo, _ = ship_one(tmp_path)
    (repo / "xd" / f"{X}.xd").unlink()
    run(repo, "games")
    row = read_manifest(repo)[X]
    assert row["status"] == "withdrawn" and row["why"].startswith("not in xd/")
    (repo / "provenance.jsonl").write_text("", encoding="utf-8")                           # even with no provenance row left
    run(repo, "games")
    assert read_manifest(repo)[X]["status"] == "withdrawn"


def test_a_record_page_url_is_written_only_when_the_page_is_recorded_as_published(tmp_path):
    repo, _ = ship_one(tmp_path)
    assert read_manifest(repo)[X]["record_url"] == ""                                      # never made up from the pattern
    (repo / "pipeline" / "record-pages.tsv").write_text(f"xdid\turl\n{X}\thttps://everypuzzleproject.org/games/1978-03-01/\n", encoding="utf-8")
    run(repo, "games")
    assert read_manifest(repo)[X]["record_url"] == "https://everypuzzleproject.org/games/1978-03-01/"


def test_refusals(tmp_path):
    with pytest.raises(ValueError, match="no provenance.jsonl"):
        run(tmp_path, "judge")
    with pytest.raises(ValueError, match="no gxd-exports.tsv rows"):
        older_path(tmp_path)
    repo, _ = ship_one(tmp_path / "s")
    with pytest.raises(ValueError, match="has provenance.jsonl"):
        older_path(repo)


def test_judges_one_off_manifest_lists_its_xd_as_transcriptions_with_no_edition(tmp_path):
    (tmp_path / "xd").mkdir()
    for x in ("judge1924-11-01", "judge1924-11-08"):
        (tmp_path / "xd" / f"{x}.xd").write_text(XD.replace("Title: T\n", f"Title: T\nDate: {x[5:]}\nNumber: 1\n"), encoding="utf-8")
    cols = "gxd_id\txdid\tdate\tnumber\tgxd_mr\texported\tproof_url\trecord_url\n"
    (tmp_path / "gxd-exports.tsv").write_text(cols + "judge-001\tjudge1924-11-01\t1924-11-01\t1\trabidrat/gxd!198\t2026-10-12\tP\tR\n"
                                              "judge-002\tjudge1924-11-08\t1924-11-08\t2\t\t\tP2\t\n", encoding="utf-8")
    assert older_path(tmp_path) == {"published": 0, "held": 2, "withdrawn": 0}
    a, b = read_manifest(tmp_path).values()
    assert (a["status"], a["published"], a["edition"], a["edition_sha256"], a["transcription"], a["record_url"], a["proof_url"]) == (
        "held", "", "", "", "xd/judge1924-11-01.xd", "R", "P")
    assert a["transcription_sha256"] == edition.sha256((tmp_path / "xd" / "judge1924-11-01.xd").read_bytes())
    assert a["why"].startswith("older-path: shipped before the edition step") and b["why"] == a["why"]  # nothing to take
    assert not any("gxd" in v for r in (a, b) for v in r.values())                         # the manifest knows no downstream reader
    assert not (tmp_path / "edition").exists()


# ---- the ship record, the as-shipped file, the site ----

def test_the_record_and_the_as_shipped_file_carry_the_edition_and_whether_it_is_published(tmp_path):
    repo, proofs = ship_one(tmp_path)
    ledger_add(repo, publish())
    p = plan(repo, proofs, Rule(ai_ready="both", owner=(OWNER,), owner_ids=(ACCT,)), "b")
    rec = record(p)
    covers = rec["edition_published"].pop("covers")   # a publish record from before the list: by the as-shipped file
    assert (covers["count"], covers["since"]) == (0, [X])   # its file was written after the publish record of 2026-11-16
    assert rec["edition_published"] == {"published": True, "at": "2026-11-16T10:00:00Z", "by": "the owner"} and rec["editions_published"] == 1
    assert record(p, public=False)["edition_published"]["by"] == f"{OWNER} ({SITE})"
    assert rec["puzzles"][0]["edition"] == {"status": "made", "xd_fp": p["editions"][P]["xd_fp"], "held": [], "corrections": 1}
    doc = as_shipped(p, rec)[P]
    assert "A3. Tow ~" in doc["xd"] and "A3. Two ~" in doc["edition"]["xd"] and doc["edition"]["path"] == f"edition/{X}.xd"
    assert doc["edition"]["corrections"][0]["note"] == "A3 is printed 'Tow'; corrected to 'Two'."


def test_the_publish_mark_comes_in_from_the_site_by_account_and_only_for_this_publications_batch():
    site = {"puzzles": {}, "edition_publish": {
        "b": {ACCT: {"who": OWNER, "published": True, "note": "", "at": "t1"}, "guest-1": {"who": "pat", "published": False, "note": "", "at": "t2"}},
        "made-up-batch": {"guest-2": {"who": OWNER, "published": True, "note": "", "at": "t3"}}}}
    rows = from_site(site, [], set(), {"b"})
    assert [(r["id"], r["answer"], r["by"], r["account"], r["via"]) for r in rows] == [
        ("publish-edition:b", "publish", f"{OWNER} ({SITE})", ACCT, SITE), ("publish-edition:b", "unpublish", f"pat ({SITE})", "guest-1", SITE)]
    assert from_site(site, rows, set(), {"b"}) == []                                        # already in the ledger: not made again
    assert from_site(site, [], set()) == []                                                 # no batch named: none taken


def test_another_account_under_the_owners_name_publishes_nothing(tmp_path):
    repo, _ = ship_one(tmp_path)
    ledger_add(repo, publish(account="guest-impersonating"))                                # typed "oops6498" on the proof page
    assert run(repo, "games")["published"] == {} and read_manifest(repo)[X]["status"] == "held"
    ledger_add(repo, publish(account=""))                                                   # no account at all
    assert run(repo, "games")["published"] == {}
    ledger_add(repo, publish(by="Alex", at="2026-11-16T11:00:00Z"))                         # via "watch": not on the allow list
    assert run(repo, "games")["published"] == {}
    ledger_add(repo, {**publish(by=f"{OWNER} ({edition.CLI})", at="2026-11-16T12:00:00Z"), "via": edition.CLI})  # the owner's blitz cli
    assert run(repo, "games")["published"] == {"b": {"at": "2026-11-16T12:00:00Z", "by": f"{OWNER} ({edition.CLI})"}}


def test_a_site_publish_mark_reaches_the_ledger_and_the_repo_alone_gives_the_same_manifest(tmp_path):
    repo, proofs = ship_one(tmp_path)
    site = {"puzzles": {}, "edition_publish": {"b": {ACCT: {"who": OWNER, "published": True, "note": "", "at": "2026-11-16T10:00:00Z"}}}}
    p = plan(repo, proofs, Rule(ai_ready="both", owner=(OWNER,), owner_ids=(ACCT,)), "b", site)
    write_record(repo, p)                                                                   # blitz ship --record
    assert [r["id"] for r in ledger(repo)][-1] == "publish-edition:b"                       # taken into the ledger
    files = {f: f.read_bytes() for f in (repo / "shipped.tsv", repo / "edition" / f"{X}.xd")}
    assert read_manifest(repo)[X]["status"] == "published"
    rec = json.loads((repo / "pipeline" / "ship" / "b.json").read_text(encoding="utf-8"))
    assert rec["edition_published"]["published"] and rec["editions_published"] == 1         # the record agrees with the manifest
    run(repo, "games")                                                                      # blitz edition: the repo alone
    assert all(f.read_bytes() == b for f, b in files.items())
    write_record(repo, plan(repo, proofs, Rule(ai_ready="both", owner=(OWNER,), owner_ids=(ACCT,)), "b", site))
    assert sum(r["id"] == "publish-edition:b" for r in ledger(repo)) == 1                   # not taken in twice


def test_the_public_as_shipped_copy_names_no_reviewer_and_record_and_edition_dont_churn(tmp_path):
    repo, proofs, p = shipped(tmp_path, said(f"{OWNER} ({SITE})", SITE, {}, typos=TYPO), xd=TOW,
                              rule=Rule(ai_ready="both", owner=(OWNER,), owner_ids=(ACCT,)))
    (repo / "fixes" / "ship-rule.json").write_text(json.dumps(RULE_JSON), encoding="utf-8")
    write(repo, p, "2026-11-16")
    doc = as_shipped(p, record(p))[P]
    assert [c["by"] for c in doc["edition"]["corrections"]] == ["the owner"] and OWNER not in json.dumps(doc["edition"])
    write_record(repo, p)                                                                   # --record writes the public as-shipped copy
    r = run(repo, "games")                                                                  # blitz edition reads that copy
    assert (r["unchanged"], r["remade"]) == (1, 0)


def test_a_withdrawn_puzzle_keeps_its_rows_values_and_loses_its_edition_file(tmp_path):
    repo, _ = ship_one(tmp_path)
    ledger_add(repo, publish())
    run(repo, "games")
    last = read_manifest(repo)[X]
    (repo / "xd" / f"{X}.xd").unlink()
    r = run(repo, "games")
    row = read_manifest(repo)[X]
    assert r["removed"] == [X] and not (repo / "edition" / f"{X}.xd").exists()
    assert row["status"] == "withdrawn" and row["why"].startswith("not in xd/")
    assert {k: row[k] for k in ("date", "number", "transcription", "transcription_sha256", "edition", "edition_sha256", "published")} == \
           {k: last[k] for k in ("date", "number", "transcription", "transcription_sha256", "edition", "edition_sha256", "published")}


def test_marks_apply_in_a_fixed_order_and_fingerprints_ignore_line_ends():
    chain = [{"key": "clue:A3", "printed": "Foo", "meant": "Bar"}, {"key": "clue:A3", "printed": "Tow", "meant": "Foo"}]
    assert make(TOW, chain)["text"] == make(TOW, chain[::-1])["text"]
    assert edition.sha256(b"a\r\nb\n") == edition.sha256("a\nb\n")
    assert len(edition.code_version()) == 16


def test_a_printed_line_that_reads_as_a_block_head_holds_the_edition():
    ed = make(XD, [], set(), ("instructions",), [{"label": "instructions", "text": NOTES_HEAD}])
    assert ed["text"] is None and ed["held"][0]["code"] == "notes-head"


def test_ship_export_is_unchanged_by_the_edition_step(tmp_path):
    repo, _ = ship_one(tmp_path)
    export(repo, tmp_path / "a", "games")
    out = (tmp_path / "a" / "games" / "1978" / f"{X}.xd").read_text(encoding="utf-8")
    assert "A3. Two ~ CDE" in out and out.endswith("A3 is printed 'Tow'; corrected to 'Two'.\n")
    ledger_add(repo, publish())
    run(repo, "games")
    export(repo, tmp_path / "b", "games")
    for f in ("games/1978/games1978-03-01.xd", "receipts.tsv", "corrections.tsv", "held-back.tsv"):
        assert (tmp_path / "a" / f).read_bytes() == (tmp_path / "b" / f).read_bytes()
    assert not (tmp_path / "a" / "edition").exists()


def test_a_linked_ends_puzzle_gets_its_edition_through_ship(tmp_path):
    repo, proofs = batch(tmp_path, {NO11: [LEDGER[NO11], said(PERSON, SITE, {})]})
    write(repo, plan(repo, proofs, RULE, "nyw-1914-c1"), "2026-11-12")
    (row,) = read_manifest(repo).values()
    assert row["xdid"] == "nyw1914-03-01" and row["edition"] == "edition/nyw1914-03-01.xd"
    ed = (repo / "edition" / "nyw1914-03-01.xd").read_text(encoding="utf-8")
    assert "Clues: linked ends" in ed and "Numbering:" in ed


def test_the_exports_holds_are_not_the_editions_a_cryptic_with_no_key_is_published(tmp_path):
    """cryptic-no-key held a puzzle back from the gxd export (ship.NOT_EXPORTED): a downstream reader's rule, not the
    publication's. Its edition is made and published like any other."""
    repo, _ = ship_one(tmp_path)
    rows = [json.loads(ln) for ln in (repo / "provenance.jsonl").read_text(encoding="utf-8").splitlines()]
    rows[-1]["codes"] = ["cryptic-no-key"]
    (repo / "provenance.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
    ledger_add(repo, publish())
    run(repo, "games")
    row = read_manifest(repo)[X]
    assert row["status"] == "published" and row["why"].startswith("cryptic-no-key: a cryptic with no key grid")


# ---- the feature heading as the edition's Title (the owner, 2026-12-02) ---------------------------------------------

FEAT = "Illustrated Crossword * by A. Maker"
NOTITLE = "\n".join(h for h in XD.split("\n") if not h.startswith("Title: "))
assert NOTITLE != XD


def featured(feature=FEAT, author="A. Maker"):
    head, _, rest = NOTITLE.partition("\n\n\n")
    lines = [h for h in head.split("\n") if not h.startswith(("Author: ", "Feature: "))]
    return "\n".join(lines + ([f"Author: {author}"] if author else []) + [f"Feature: {feature}"]) + "\n\n\n" + rest


def test_an_edition_with_no_title_takes_the_feature_heading_cut_before_its_byline():
    ed = make(featured())
    assert ed["title"]["text"] == "Illustrated Crossword" and ed["title"]["feature"] == FEAT
    assert ed["difficulty"] == {"marks": "\u2605", "from": "feature", "printed": FEAT} and ed["text"].startswith("Title: Illustrated Crossword\n") and "Feature: Illustrated Crossword\n" in ed["text"]   # the Feature stays, cut before its byline too
    assert ed["headers"] == [{"header": "Feature", "text": "Illustrated Crossword", "printed": FEAT, "why": "cut before its byline"}]
    assert edition.kinds(featured(), ed) == ["title", "difficulty", "headers", "working-notes"]
    assert make(featured("Cryptic Warm-Up Puzzle ★★", author=""))["title"]["text"] == "Cryptic Warm-Up Puzzle"   # stars dropped
    assert make(featured("Crossword by Someone Else"))["title"]["text"] == "Crossword by Someone Else"            # not the xd's Author: kept whole
    assert make(featured("Stand by Me", author="Me"))["title"]["text"] == "Stand by Me"                           # not plainly a byline: whole
    assert make(featured("Big One - by Me", author="Me"))["title"]["text"] == "Big One"                           # a separator before "by"
    assert make(featured("** Double Trouble **", author=""))["title"]["text"] == "** Double Trouble"               # the end only
    # text read on after the byline (the Collegian's answers line) is cut with it, as tidy_headers cuts the Feature
    runon = make(featured("Crossword by Mike Shenk Answers in Wednesday's Collegian classifieds", author="Mike Shenk"))
    assert runon["title"]["text"] == "Crossword" and "Feature: Crossword\n" in runon["text"]
    assert make(featured("Stand by Me Tonight", author="Me"))["title"]["text"] == "Stand by Me Tonight"          # still not plainly one
    crlf = make(featured().replace("\n", "\r\n"))
    assert crlf["text"].startswith("Title: Illustrated Crossword\n") and "\r" not in crlf["text"].split("\n\n\n")[0]


def test_a_title_of_its_own_or_no_feature_leaves_the_edition_as_it_was():
    own = "Title: Moving Day\n" + featured("Illustrated Crossword")
    assert make(own)["title"] is None and make(own)["text"] == bare(own)
    ran = make("Title: Moving Day\n" + featured("Illustrated Crossword by A. Maker"))   # a Title of its own, and a Feature that runs on into the byline: the Feature alone is cut
    assert ran["title"] is None and ran["text"].startswith("Title: Moving Day\n") and [h["header"] for h in ran["headers"]] == ["Feature"]
    kept = "Title: Moving Day\n" + featured()   # its star would be lost (a Title of its own, no Difficulty header): left whole
    assert make(kept)["headers"] == [] and make(kept)["text"] == bare(kept)
    assert make(NOTITLE)["title"] is None and make(NOTITLE)["text"] == bare(NOTITLE)
    assert make(featured(" * ★ ", author=""))["title"] is None                              # nothing left of the heading
    assert make(XD)["title"] is None and make(XD)["text"] == bare(XD)


def test_the_feature_title_is_recorded_with_the_edition_and_the_transcription_keeps_none(tmp_path):
    repo, _ = ship_one(tmp_path, typos=[], xd=featured())
    assert not xd_of(repo).startswith("Title: ")                                             # the transcription: as printed
    assert (repo / "edition" / f"{X}.xd").read_text(encoding="utf-8").startswith("Title: Illustrated Crossword\n")
    rec = json.loads((repo / "pipeline" / "edition.json").read_text(encoding="utf-8"))["puzzles"][X]
    assert rec["title"]["from"] == "feature" and rec["kinds"] == ["title", "difficulty", "headers", "working-notes"] and rec["difficulty"]["from"] == "feature"


# ---- a shipped puzzle a person then sets aside is taken out (ship.take_out) -------------------------------------------

def test_a_shipped_puzzle_set_aside_since_is_taken_out_of_xd_and_listed_as_withdrawn(tmp_path):
    repo, proofs = ship_one(tmp_path)
    assert (repo / "xd" / f"{X}.xd").exists() and read_manifest(repo)[X]["status"] == "held"
    ledger_add(repo, {"id": f"setaside:{P}", "answer": "set-aside", "note": "outside the collection criteria: an advertisement",
                      "by": OWNER, "at": "2026-12-02T00:00:00Z", "via": "watch", "setaside": {"pid": P}})
    p = plan(repo, proofs, BOTH, "b")
    assert [r["status"] for r in p["rows"]] == ["out"]
    res = write(repo, p, "2026-12-02")
    assert res["withdrawn"] == [X] and not (repo / "xd" / f"{X}.xd").exists() and not (repo / "edition" / f"{X}.xd").exists()
    row = read_manifest(repo)[X]
    assert row["status"] == "withdrawn" and "outside the collection criteria: an advertisement" in row["why"] and "\t" not in row["why"]
    assert row["transcription"] == f"xd/{X}.xd" and len(row["transcription_sha256"]) == 64   # what was there, still named
    assert [r["xdid"] for r in __import__("blitz.ship", fromlist=["provenance"]).provenance(repo)] == [X]   # its row stays
    assert write(repo, plan(repo, proofs, BOTH, "b"), "2026-12-03")["withdrawn"] == []       # a second run: nothing to take out
    assert read_manifest(repo)[X]["why"] == row["why"]


def test_a_record_alone_takes_nothing_out(tmp_path):
    repo, proofs = ship_one(tmp_path)
    ledger_add(repo, {"id": f"drop:{P}", "answer": "not-a-crossword", "note": "an acrostic", "by": OWNER,
                      "at": "2026-12-02T00:00:00Z", "via": "watch", "drop": {"pid": P}})
    write_record(repo, plan(repo, proofs, BOTH, "b"))
    assert (repo / "xd" / f"{X}.xd").exists() and read_manifest(repo)[X]["status"] != "withdrawn"


def setaside(by=OWNER, via="watch", rid="setaside", answer="set-aside", note="outside the collection criteria: an advertisement"):
    return {"id": f"{rid}:{P}", "answer": answer, "note": note, "by": by, "at": "2026-12-02T00:00:00Z", "via": via, rid: {"pid": P}}


def test_the_pipelines_own_drop_never_takes_a_shipped_puzzle_out(tmp_path, capsys):
    repo, proofs = ship_one(tmp_path)
    ledger_add(repo, setaside(by="triage", rid="drop", answer="not-a-crossword", note="triage: the text step's verdict"))
    p = plan(repo, proofs, BOTH, "b")
    (r,) = p["rows"]
    assert r["status"] == "out" and r["withdraw"] == {"xdids": [X], "by_person": False, "state": "awaits-person"}
    assert write(repo, p, "2026-12-02")["withdrawn"] == [] and (repo / "xd" / f"{X}.xd").exists()
    assert read_manifest(repo)[X]["status"] != "withdrawn" and (repo / "edition" / f"{X}.xd").exists()
    assert record(p)["puzzles"][0]["withdraw"]["state"] == "awaits-person"                   # the page is told
    ledger_add(repo, setaside(by="Claude (AI proof reviewer)", via=AGENT))                    # an AI's set-aside: no more than triage's
    assert write(repo, plan(repo, proofs, BOTH, "b"), "2026-12-02")["withdrawn"] == [] and (repo / "xd" / f"{X}.xd").exists()
    ledger_add(repo, {**setaside(by="person"), "at": "2026-12-03T00:00:00Z"})                # then a person says so
    p = plan(repo, proofs, BOTH, "b")
    assert p["rows"][0]["withdraw"]["state"] == "to-take-out" and __import__("blitz.ship", fromlist=["x"]).withdrawals(p) == {"to-take-out": [X]}
    assert (repo / "xd" / f"{X}.xd").exists()                                                # the plan alone (a dry run) removes nothing
    assert write(repo, p, "2026-12-03")["withdrawn"] == [X] and p["rows"][0]["withdraw"]["state"] == "taken-out"
    assert plan(repo, proofs, BOTH, "b")["rows"][0]["withdraw"]["state"] == "taken-out"      # and the record keeps saying so


def test_a_withdrawn_rows_reason_comes_from_the_ledger_so_the_repo_alone_gives_it_again(tmp_path):
    repo, proofs = ship_one(tmp_path)
    ledger_add(repo, setaside())
    write(repo, plan(repo, proofs, BOTH, "b"), "2026-12-02")
    why = read_manifest(repo)[X]["why"]
    assert why == "not in xd/: shipped, then taken out (set aside: outside the collection criteria: an advertisement (the owner))"
    assert OWNER not in why                                                                  # by role: the manifest is public
    (repo / "shipped.tsv").unlink()
    run(repo, "games")                                                                       # blitz edition, with no plan and no old manifest
    assert read_manifest(repo)[X]["why"] == why


def test_a_puzzle_of_another_batch_or_one_the_scope_rule_defers_is_left_in_xd(tmp_path):
    repo, proofs = ship_one(tmp_path)
    ledger_add(repo, setaside())
    p = plan(repo, proofs, BOTH, "another-batch")                                            # the same packets, read as another batch
    assert not p["rows"][0].get("withdraw") and write(repo, p, "2026-12-02")["withdrawn"] == [] and (repo / "xd" / f"{X}.xd").exists()


def test_a_puzzle_gxd_already_took_keeps_its_export_row_when_it_is_taken_out(tmp_path):
    repo, proofs = ship_one(tmp_path)
    f = repo / "gxd-exports.tsv"
    head, row = f.read_text(encoding="utf-8").rstrip("\n").split("\n")
    cols, cells = head.split("\t"), row.split("\t")
    cells[cols.index("gxd_mr")] = "!512"
    f.write_text(head + "\n" + "\t".join(cells) + "\n", encoding="utf-8", newline="\n")
    ledger_add(repo, setaside())
    write(repo, plan(repo, proofs, BOTH, "b"), "2026-12-02")
    assert not (repo / "xd" / f"{X}.xd").exists()
    assert f.read_text(encoding="utf-8") == head + "\n" + "\t".join(cells) + "\n"            # its credit and its link stay


def _heads(**h):
    return "\n".join(f"{k}: {v}" for k, v in h.items()) + "\n\n\n" + XD.partition("\n\n\n")[2]


def test_a_header_that_runs_on_is_cut_by_what_the_other_headers_show():
    orn = "The World's Most Ornery Crossword"
    tidy = lambda **h: {x["header"]: x["text"] for x in edition.tidy_headers(_heads(**h))}
    # before the puzzle's own Title; before its byline when the Title is the feature's name itself
    hard = "Hard: \u2605\u2605\u2605"
    assert tidy(Title="Bits & Pieces", Difficulty=hard, Author="Henry Hook", Feature=f"{orn} Bits & Pieces By Henry Hook Hard Clues ***") == {"Feature": orn}
    assert tidy(Title=orn, Difficulty=hard, Author="Henry Hook", Feature=f"{orn} by Henry Hook Hard Clues **\u2605") == {"Feature": orn}
    assert tidy(Title="Across and Down", Author="Henry Hook", Byline="by Henry Hook", Feature=f"{orn} Across and Down by Henry Hook") == {"Feature": orn}
    # a Byline that carries the feature's name begins at "by"
    assert tidy(Difficulty="\u2605", Author="Jack Luzzatto", Byline="Illustrated Crossword * by Jack Luzzatto", Feature="Illustrated Crossword * by Jack Luzzatto") == {
        "Feature": "Illustrated Crossword", "Byline": "by Jack Luzzatto"}
    # an Author with a job title after the comma is the name alone; the Byline keeps it
    assert tidy(Author="Eugene T. Maleska, Crossword Puzzle Editor, The New York Times", Byline="by Eugene T. Maleska, Crossword Puzzle Editor, The New York Times") == {
        "Author": "Eugene T. Maleska"}
    # left alone: nothing in the xd says where to cut
    for h in (dict(Title="Bloomers", Author="Mel Rosen", Feature=f"FOLD THIS PAGE {orn} Puzzle"), dict(Title="Optical Allusions", Author="Mike Shenk", Feature=orn),
              dict(Author="Ann Bee, Jr."), dict(Author="Ann Bee, Cy Dee"), dict(Title="Stand", Author="Me", Feature="Stand by Me"),
              dict(Title="Play", Author="Ann Bee", Feature="Playtime Puzzle"), dict(Title="Play", Author="Ann Bee", Feature="Big Playtime Puzzle"),
              dict(Title="Crossword", Author="Ann Bee", Feature="The Big Ornery Crossword"), dict(Title="Bloomers", Author="Mel Rosen", Feature="FOLD THIS PAGE Bloomers"),
              dict(Title="The", Author="Ann Bee", Feature="Inside The Box"),
              # the stars would be lost: no Difficulty header to hold them
              dict(Title="Moving Day", Author="A. Maker", Feature="Illustrated Crossword * by A. Maker \u2605"), dict(Author="Ann Bee", Byline="Words by Ann Bee", Feature="Big Puzzle")):
        assert edition.tidy_headers(_heads(**h)) == [], h
    assert tidy(Title="Moving Day", Difficulty="\u2605", Author="A. Maker", Feature="Illustrated Crossword * by A. Maker \u2605") == {"Feature": "Illustrated Crossword"}
    assert tidy(Author="Ann Bee, Cy Dee, Editors") == {"Author": "Ann Bee, Cy Dee"} and tidy(Author="Sam Smith, Jr., Crossword Editor") == {"Author": "Sam Smith, Jr."}
    twice = edition._with_header("Feature: a\nFeature: b\n\n\nAB\n", "Feature", "c")
    assert twice.startswith("Feature: c\nFeature: b\n")
    ed = make(_heads(Title="Bits & Pieces", Difficulty=hard, Author="Henry Hook", Byline="By Henry Hook", Feature=f"{orn} Bits & Pieces By Henry Hook Hard Clues ***"))
    assert f"Feature: {orn}\n" in ed["text"] and "Byline: By Henry Hook\n" in ed["text"] and ed["headers"][0]["why"] == "cut before the puzzle's own Title"


def test_difficulty_marks_leave_the_title_for_their_own_header():
    assert edition.difficulty("Boo! \u2605\u2605") == ("Boo!", "\u2605\u2605")
    assert edition.difficulty("Booze and Hisses ** *") == ("Booze and Hisses", "\u2605\u2605\u2605")
    assert edition.difficulty("Cross Sets \u2605\u2606") == ("Cross Sets", "\u2605\u2606")
    assert edition.difficulty("S.O.S.**") == ("S.O.S.", "\u2605\u2605")
    for whole in ("Twinkle*", "Score: 3-0*", "M*A*S*H", "***", "Moving Day"):
        assert edition.difficulty(whole) == (whole, "")
    xd = "Title: On the Rise *\nAuthor: A B\nDate: 1982-11-01\n\n\nAB\nCD\n\n\nA1. x ~ AB\n"
    ed = edition.make(xd)
    assert ed["text"].startswith("Title: On the Rise\nDifficulty: \u2605\nAuthor: A B\n")
    assert ed["difficulty"] == {"marks": "\u2605", "from": "title", "printed": "On the Rise *"}
    assert edition.kinds(xd, ed) == ["difficulty"]
    # the transcription's own Difficulty header is not written twice; a Title with no marks is untouched
    own = xd.replace("Author: A B", "Difficulty: Hard\nAuthor: A B")
    kept = edition.make(own)
    assert kept["text"] == own and kept["difficulty"] is None and edition.kinds(own, kept) == []   # nothing moved, nothing unrecorded
    # odd ends: a star itself needs no space, a lone asterisk does; a hanging separator goes; nothing but marks is left alone
    assert edition.difficulty("Boo!\u2605") == ("Boo!", "\u2605") and edition.difficulty("Hard: \u2605\u2605") == ("Hard", "\u2605\u2605")
    assert edition.difficulty("* *") == ("* *", "")
    # a corrected Title: the record's "printed" is the transcription's, the edition's Title the corrected name
    fixed = edition.make(xd, marks=[{"key": "meta:title", "printed": "Rise", "meant": "Rose", "by": "p"}])
    assert fixed["text"].startswith("Title: On the Rose\nDifficulty: \u2605\n") and fixed["difficulty"]["printed"] == "On the Rise *"
    crlf = edition.make(xd.replace("\n", "\r\n"))
    assert crlf["text"].startswith("Title: On the Rise\nDifficulty: \u2605\nAuthor: A B\n")
    field = "## Metadata\n\nTitle: On the Rise *\nDate: 1982-11-01\n\n\n## Grid\n\nAB\n\n\n## Clues\n\nA1. x ~ AB\n"
    assert edition.make(field)["text"] == field and edition.make(field)["difficulty"] is None
    plain = xd.replace(" *", "")
    assert edition.make(plain)["text"] == plain and edition.make(plain)["difficulty"] is None


def test_a_feature_headings_marks_go_to_difficulty_when_it_is_the_title():
    xd = "Author: Will Shortz\nDate: 1982-09-01\nFeature: Cryptic Crossword \u2605\u2605\u2605\n\n\nAB\nCD\n\n\nA1. x ~ AB\n"
    ed = edition.make(xd)
    assert ed["text"].startswith("Title: Cryptic Crossword\nDifficulty: \u2605\u2605\u2605\nAuthor: Will Shortz\n")
    assert ed["title"]["text"] == "Cryptic Crossword" and ed["difficulty"]["from"] == "feature"
    assert "Feature: Cryptic Crossword \u2605\u2605\u2605" in ed["text"]
    after = edition.make("Author: Will Shortz\nDate: 1982-09-01\nFeature: Cryptic by Will Shortz **\n\n\nAB\nCD\n\n\nA1. x ~ AB\n")
    assert after["title"]["text"] == "Cryptic" and after["difficulty"]["marks"] == "\u2605\u2605"   # marks after the byline


def test_two_clue_sets_marks_make_the_difficulty_when_the_name_has_none():
    note = ('Clue sets: two printed for this grid. The Hard set (printed with the grid; printed heading "Bits by Henry Hook Hard Clues **\u2605") '
            'is the clues; the Easier set (printed heading "The Ornery Crossword (Continued) Easier Clues \u2605") is the ^Easier line under each clue.')
    xd = "Title: Bits\nAuthor: Henry Hook\nDate: 1980-07-01\n\n\nAB\nCD\n\n\nA1. x ~ AB\nA1 ^Easier: y\n\n\n" + note + "\n"
    ed = edition.make(xd)
    assert ed["text"].startswith("Title: Bits\nDifficulty: Hard: \u2605\u2605\u2605; Easier: \u2605\nAuthor: Henry Hook\n")
    assert ed["difficulty"]["from"] == "clue sets" and "Easier Clues" in ed["difficulty"]["printed"]
    one = edition.make(xd.replace(" \u2605\")", "\")"))                      # only the Hard heading has marks
    assert "Difficulty: Hard: \u2605\u2605\u2605\n" in one["text"]
    named = edition.make(xd.replace("Title: Bits", "Title: Bits \u2605\u2605"))   # marks after the name come first
    assert "Difficulty: \u2605\u2605\n" in named["text"] and named["difficulty"]["from"] == "title"
    assert edition.make(xd.replace("Clue sets:", "Sets:"))["difficulty"] is None


def test_shipping_twice_with_nothing_changed_writes_nothing(tmp_path):
    """Run once: a second write whose inputs are the same leaves the record and every as-shipped file as they were,
    their `at` included (collegian #18: one write rewrote all 117 as-shipped files for their `at` alone). A change in
    what ships is written, with its new `at`."""
    repo, proofs = ship_one(tmp_path)
    rule = Rule(ai_ready="both", owner=(OWNER,), owner_ids=(ACCT,))
    f = write_record(repo, plan(repo, proofs, rule, "b"))
    files = [f, *sorted((f.parent / "b" / "as-shipped").glob("*.json"))]
    assert len(files) == 2
    for x in files:  # stamped long ago: a rewrite would show as a new `at`
        d = json.loads(x.read_text(encoding="utf-8"))
        x.write_text(json.dumps({**d, "at": "2000-01-01T00:00:00+00:00"}, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    before = {x: x.read_bytes() for x in files}
    write_record(repo, plan(repo, proofs, rule, "b"))
    assert all(x.read_bytes() == b for x, b in before.items())
    ledger_add(repo, publish())                                                             # the edition is published: the record changes
    write_record(repo, plan(repo, proofs, rule, "b"))
    rec = json.loads(f.read_text(encoding="utf-8"))
    assert rec["at"] != "2000-01-01T00:00:00+00:00" and rec["edition_published"]["published"]


# ---- publishing the edition from the command line (blitz edition-publish) ----

SAID = {"quote": "Well I can't even find the publish button so i guess we're stuck unless we do something", "on": "2026-12-14"}


def agent_rec(answer="publish", at="2026-12-14T10:00:00Z", said=SAID, via=edition.FOR_OWNER):
    return edition.publish_record("b", answer == "unpublish", edition.FOR_OWNER_BY, via, at, said)


def owner_shell(monkeypatch):
    for k in ("CLAUDECODE", "CLAUDE_CODE_ENTRYPOINT"):
        monkeypatch.delenv(k, raising=False)


def edpub(repo, *args):
    from blitz import cli
    cli.main(["edition-publish", "games", "--repo", str(repo), "--batch", "b", *args])


def test_the_owners_own_cli_record_counts_and_is_the_owner_in_the_public_copy(tmp_path, monkeypatch, capsys):
    repo, proofs = ship_one(tmp_path)
    owner_shell(monkeypatch)
    before = (repo / "fixes" / "decisions.jsonl").read_bytes() if (repo / "fixes" / "decisions.jsonl").exists() else b""
    edpub(repo)                                                                             # dry run: says, writes nothing
    out = capsys.readouterr().out
    assert "b: 1 shipped puzzle(s)' edition(s) would be published" in out and "dry run" in out
    assert ((repo / "fixes" / "decisions.jsonl").read_bytes() if before else b"") == before
    edpub(repo, "--write")
    r = ledger(repo)[-1]
    assert (r["id"], r["answer"], r["by"], r["via"]) == ("publish-edition:b", "publish", f"{OWNER} ({edition.CLI})", edition.CLI)
    run(repo, "games")
    assert read_manifest(repo)[X]["status"] == "published"
    rec = record(plan(repo, proofs, Rule(ai_ready="both", owner=(OWNER,), owner_ids=(ACCT,)), "b"))
    assert rec["edition_published"]["by"] == "the owner" and "said" not in rec["edition_published"]
    n = len(ledger(repo))
    edpub(repo, "--write")                                                                  # a second run records nothing
    assert len(ledger(repo)) == n and "already published" in capsys.readouterr().out
    with pytest.raises(SystemExit, match="for an agent's run"):                             # the owner's shell can't claim an agent's
        edpub(repo, "--owner-said", "x", "--said-on", "2026-12-14")


def test_an_agent_for_the_owner_counts_only_with_his_words_quoted(tmp_path, monkeypatch):
    repo, proofs = ship_one(tmp_path)
    monkeypatch.setenv("CLAUDECODE", "1")
    with pytest.raises(SystemExit, match="only on the owner's word"):
        edpub(repo, "--write")
    with pytest.raises(SystemExit, match="no later than today"):
        edpub(repo, "--write", "--owner-said", SAID["quote"], "--said-on", "2026-14-12")
    assert not any(r["id"].startswith("publish-edition:") for r in ledger(repo))
    edpub(repo, "--write", "--owner-said", SAID["quote"], "--said-on", SAID["on"])
    r = ledger(repo)[-1]
    assert (r["by"], r["via"], r["owner_said"]) == (edition.FOR_OWNER_BY, edition.FOR_OWNER, SAID)
    assert run(repo, "games")["published"]["b"]["said"] == SAID and read_manifest(repo)[X]["status"] == "published"
    rec = record(plan(repo, proofs, Rule(ai_ready="both", owner=(OWNER,), owner_ids=(ACCT,)), "b"))
    assert rec["edition_published"]["by"] == edition.FOR_OWNER_BY and rec["edition_published"]["said"] == SAID  # drawn as recorded


def test_an_agent_record_without_the_owners_words_counts_for_nothing(tmp_path):
    repo, _ = ship_one(tmp_path)
    ledger_add(repo, agent_rec(said=None))                                                  # no quote
    ledger_add(repo, agent_rec(said={"quote": "  ", "on": "2026-12-14"}, at="2026-12-14T10:01:00Z"))  # a blank one
    ledger_add(repo, agent_rec(said={"quote": "yes", "on": ""}, at="2026-12-14T10:02:00Z"))           # no day
    ledger_add(repo, agent_rec(said=None, via=edition.OWNERS_WORD, at="2026-12-14T10:03:00Z"))       # the older label, bare
    ledger_add(repo, {**publish(by="an AI reviewer", at="2026-12-14T10:04:00Z"), "via": AGENT})      # an AI reviewer's
    assert run(repo, "games")["published"] == {} and read_manifest(repo)[X]["status"] == "held"
    ledger_add(repo, agent_rec(via=edition.OWNERS_WORD, at="2026-12-14T10:05:00Z"))                  # the older label, quoted
    assert "b" in run(repo, "games")["published"]


def test_taking_back_from_the_cli_is_the_latest_record_and_the_quote_goes_with_it(tmp_path, monkeypatch, capsys):
    repo, _ = ship_one(tmp_path)
    ledger_add(repo, publish())                                                             # the owner's site record
    run(repo, "games")
    monkeypatch.setenv("CLAUDECODE", "1")
    edpub(repo, "--take-back", "--owner-said", "take GAMES back", "--said-on", "2026-12-14")  # dry run
    assert "would be taken back" in capsys.readouterr().out
    edpub(repo, "--take-back", "--write", "--owner-said", "take GAMES back", "--said-on", "2026-12-14")
    assert ledger(repo)[-1]["answer"] == "unpublish"
    assert run(repo, "games")["published"] == {} and read_manifest(repo)[X]["why"].startswith("not-published")
    edpub(repo, "--take-back", "--write", "--owner-said", "take GAMES back", "--said-on", "2026-12-14")
    assert "already taken back" in capsys.readouterr().out and ledger(repo)[-1]["answer"] == "unpublish"


def test_an_older_site_record_and_a_newer_cli_one_the_latest_wins(tmp_path):
    repo, _ = ship_one(tmp_path)
    ledger_add(repo, publish(at="2026-12-01T23:50:06.503+00:00"))                           # the site's, as the site stamps it
    ledger_add(repo, edition.publish_record("b", True, f"{OWNER} ({edition.CLI})", edition.CLI, "2026-12-14T10:00:00+00:00"))
    assert run(repo, "games")["published"] == {}
    ledger_add(repo, publish(at="2026-12-15T00:00:00.000+00:00"))                           # the site's again, newer
    assert run(repo, "games")["published"]["b"]["by"] == f"{OWNER} ({SITE})"


def test_other_publications_and_unknown_batches_are_untouched(tmp_path, monkeypatch):
    a, _ = ship_one(tmp_path / "a")
    other, _ = ship_one(tmp_path / "other")
    for repo in (a, other):
        run(repo, "games")
    files = [other / "shipped.tsv", *(other / "fixes").glob("*")]
    before = {f: f.read_bytes() for f in files}
    owner_shell(monkeypatch)
    edpub(a, "--write")
    run(other, "games")
    assert all(f.read_bytes() == b for f, b in before.items()) and read_manifest(other)[X]["status"] == "held"
    with pytest.raises(SystemExit, match="was shipped in games-1999"):                       # a batch the publication never shipped
        from blitz import cli
        cli.main(["edition-publish", "games", "--repo", str(a), "--batch", "games-1999", "--write"])


@pytest.mark.parametrize("via", [None, "", "agent", "call", "watch", "conversion", "Agent for the owner", "agent for the owner ",
                                 " blitz cli", "Blitz CLI", "Review site", "agent review"])
def test_only_the_allowed_records_count_any_other_via_publishes_nothing(tmp_path, via):
    """An allow list (counts_as_owners): a bare or mislabelled record counts for nothing, quoted or not."""
    repo, _ = ship_one(tmp_path)
    rec = {**agent_rec(), "account": ACCT}                                                  # quoted, and with the owner's account
    rec.pop("via") if via is None else rec.update(via=via)
    ledger_add(repo, rec)
    assert run(repo, "games")["published"] == {} and read_manifest(repo)[X]["status"] == "held"


def test_a_day_that_does_not_exist_is_refused_and_does_not_count(tmp_path, monkeypatch):
    repo, _ = ship_one(tmp_path)
    ledger_add(repo, agent_rec(said={"quote": "yes", "on": "2026-02-31"}))
    assert run(repo, "games")["published"] == {}
    monkeypatch.setenv("CLAUDECODE", "1")
    with pytest.raises(SystemExit, match="no later than today"):
        edpub(repo, "--write", "--owner-said", "yes", "--said-on", "2026-02-31")


def test_the_dry_run_names_a_row_the_batchs_ship_record_does_not_count_as_shipped(tmp_path, monkeypatch, capsys):
    repo, proofs = ship_one(tmp_path)
    run(repo, "games")
    f = repo / "pipeline" / "ship" / "b.json"
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps({"batch": "b", "at": "2026-12-14T12:00:00+00:00", "counts": {"shipped": 0},
                             "puzzles": [{"pid": P, "xdid": X, "status": "held", "reason": "proof-stale", "why": "Ready on an earlier version"}]}),
                 encoding="utf-8")
    owner_shell(monkeypatch)
    edpub(repo)
    out = capsys.readouterr().out
    assert "1 of them the batch's ship record of 2026-12-14 does not count as shipped (0 shipped there)" in out
    assert f"{X}  held: proof-stale (Ready on an earlier version)" in out
    assert edition.publish_plan(repo, ["b"])[0]["unshipped"] == [(X, "held: proof-stale (Ready on an earlier version)")]
    assert edition.publish_plan(repo, ["b"], take_back=True)[0]["unshipped"] == []


def test_an_agent_for_the_owner_keeps_the_question_he_answered(tmp_path, monkeypatch, capsys):
    repo, proofs = ship_one(tmp_path)
    monkeypatch.setenv("CLAUDECODE", "1")
    asked = "Publish batch b's edition now?"
    edpub(repo, "--write", "--owner-said", "Yes, publish", "--said-on", SAID["on"], "--asked", asked)
    assert f'answering "{asked}"' in capsys.readouterr().out
    r = ledger(repo)[-1]
    said = {"quote": "Yes, publish", "on": SAID["on"], "asked": asked}
    assert r["owner_said"] == said
    assert run(repo, "games")["published"]["b"]["said"] == said and read_manifest(repo)[X]["status"] == "published"
    rec = record(plan(repo, proofs, Rule(ai_ready="both", owner=(OWNER,), owner_ids=(ACCT,)), "b"))
    assert rec["edition_published"]["said"] == said


# ---- the edition's notes: the puzzle's own and the editorial ones, not the pipeline's (the owner, 2026-12-14) ----------

WORKING = XD.replace("OCR review flags:\nA1: missing",
                     "Clue sets: two printed for this grid. The Hard set is the clues; the Easy set is the ^Easy line under each clue.\n\n"
                     "Printed with puzzle:\nCOMPLIMENTS OF THE BOOKSTORE.\nFill in the grid.\n\n"
                     "Answer key corrected:\nr1c1: the key prints X; corrected to A\n\n"
                     "Assembly flags:\nkey paired by the folder's answers column\n\n"
                     "OCR review flags:\nA1: missing\n\n"
                     "Text step, unsure:\nD2: not on the sheet\n\n"
                     "Text step, a reading not this clue's (written missing):\nA3: the end of A1's clue")


def test_the_edition_keeps_the_puzzles_notes_and_the_corrections_and_drops_the_pipelines():
    printed = [{"label": "instructions", "text": "Fill in the grid."}, {"label": "ad", "text": "COMPLIMENTS OF THE BOOKSTORE."}]
    ed = make(WORKING, [], set(), ("intro", "instructions"), printed)
    head3 = WORKING.split("\n\n\n")[:3]
    assert ed["text"].split("\n\n\n")[:3] == head3                                        # headers, grid and clues: the same bytes
    notes = ed["text"].split("\n\n\n", 3)[3]
    assert notes == ("Clue sets: two printed for this grid. The Hard set is the clues; the Easy set is the ^Easy line under each clue.\n\n"
                     "Answer key corrected:\nr1c1: the key prints X; corrected to A\n\n"
                     f"{NOTES_HEAD}\nFill in the grid.\n")
    assert "COMPLIMENTS" not in ed["text"]                                                # the ad: printed, but not the Notes rule's
    assert ed["notes_dropped"] == ["Printed with puzzle:", "Assembly flags:", "OCR review flags:", "Text step, unsure:",
                                   "Text step, a reading not this clue's (written missing):"]
    assert ed["notes_other"] == [] and edition.kinds(WORKING, ed) == ["notes", "working-notes"]


def test_a_block_the_edition_does_not_know_is_kept_and_listed_and_nothing_dropped_means_the_same_bytes():
    other = XD.replace("OCR review flags:\nA1: missing", "Typed by hand:\nA1: typed by a reviewer\n\nOCR review flags:\nA1: missing")
    ed = make(other)
    assert "Typed by hand:\nA1: typed by a reviewer\n" in ed["text"] and "OCR review flags" not in ed["text"]
    assert ed["notes_other"] == ["Typed by hand:"]                                        # seen and decided, not lost
    clean = bare(XD)
    assert edition.editorial_notes(clean) == (clean, [], []) and make(clean)["text"] == clean
    assert edition.editorial_notes(clean.replace("\n", "\r\n"))[0] == clean.replace("\n", "\r\n")   # untouched when nothing goes


def test_remaking_drops_the_working_notes_from_the_edition_and_leaves_the_transcription_alone(tmp_path):
    repo, _ = ship_one(tmp_path)
    xd_before = (repo / "xd" / f"{X}.xd").read_bytes()
    assert b"OCR review flags" in xd_before
    ed = (repo / "edition" / f"{X}.xd").read_text(encoding="utf-8")
    assert "OCR review flags" not in ed and (repo / "xd" / f"{X}.xd").read_bytes() == xd_before
    rec = json.loads((repo / "pipeline" / "edition.json").read_text(encoding="utf-8"))["puzzles"][X]
    assert rec["notes_dropped"] == ["OCR review flags:"] and "working-notes" in rec["kinds"]


def test_the_record_page_and_the_edition_share_one_list_of_working_notes():
    assert all(edition.is_pipeline_note(h + "\nx") for h in ("Assembly flags:", "OCR review flags:", "Text step, unsure:", "Warnings:"))
    assert not any(edition.is_pipeline_note(h + "\nx") for h in (*edition.EDITION_NOTES, edition.PRINTED_RAW))
    from blitz import ship
    assert edition.PRINTED_RAW == ship.PRINTED_HEAD and "Answer key corrected:" == ship.NOTES_HEAD


# ---- what a publish covered: the owner's words over the puzzles they published, not those shipped in later -----------

def test_the_publish_record_lists_what_it_published_and_the_ship_record_says_what_it_covered(tmp_path, monkeypatch):
    repo, proofs = ship_one(tmp_path)
    monkeypatch.setenv("CLAUDECODE", "1")
    edpub(repo, "--write", "--owner-said", "Yes, publish", "--said-on", SAID["on"])
    assert ledger(repo)[-1]["editions"] == [X]
    rec = record(plan(repo, proofs, Rule(ai_ready="both", owner=(OWNER,), owner_ids=(ACCT,)), "b"))
    c = rec["edition_published"]["covers"]
    assert c["count"] == 1 and c["since"] == [] and "list" in c["how"]


def test_a_puzzle_shipped_into_a_published_edition_later_is_named_apart_from_the_word():
    rows = [{"pid": f"p{i}", "xdid": f"x{i}", "status": "shipped"} for i in range(3)]
    eds = {f"p{i}": {"status": "made"} for i in range(3)}
    listed = {"published": True, "at": "2026-12-14T19:43:37+00:00", "editions": ["x0", "x1"]}
    assert edition.covers(listed, rows, eds, {}) == {"count": 2, "since": ["x2"],
                                                     "how": "the publish record's list of the puzzles it published"}
    # a record from before the list: the as-shipped files' times (collegian: 117 before "Yes, publish", 11 after)
    old = {k: v for k, v in listed.items() if k != "editions"}
    ats = {"p0": "2026-12-13T20:29:43+00:00", "p1": "2026-12-14T19:00:00+00:00", "p2": "2026-12-14T22:55:48+00:00"}
    c = edition.covers(old, rows, eds, ats)
    assert c["count"] == 2 and c["since"] == ["x2"] and "as-shipped" in c["how"]
    c = edition.covers(old, rows, eds, {"p0": ats["p0"]})   # no as-shipped file: its time is not known, counted in neither
    assert (c["count"], c["since"], c["unknown"]) == (1, [], ["x1", "x2"])
    assert edition.covers({"published": False}, rows, eds, ats) is None
    assert edition.publish_record("b", True, "o", "v", "t", editions=["x0"]).get("editions") is None   # a take-back lists none


def test_the_notes_rule_is_dated_by_the_owners_day_not_the_records_utc_time(tmp_path):
    rec = {"id": "notes-rule:games", "answer": "intro", "notes_rule": {"labels": ["intro"]}, "by": "Claude for the owner",
           "at": "2026-12-15T00:58:45+00:00", "owner_said": {"quote": "yes", "on": "2026-12-14"}}
    assert edition.notes_labels(tmp_path, "games", [rec])[1] == "the Notes rule of 2026-12-14 by Claude for the owner"
    rec.pop("owner_said")
    assert edition.notes_labels(tmp_path, "games", [rec])[1] == "the Notes rule of 2026-12-15 by Claude for the owner"
