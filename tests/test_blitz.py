"""Run with: uv run --with pytest pytest"""

import json

from PIL import Image

from blitz.crops import make_sheets
from blitz.packet import entries, route, structural_checks, text_view
from blitz.review import choose_targets, feedback, finish


def _ocr(**extra):
    o = {
        "xdid": "test1929-01-01",
        "grid": ["...#", "....", "....", "#..."],
        "answers": ["CAT#", "ARIA", "BOND", "#END"],
        "answers_low_confidence": ["r2c3"],
        "clues": {k: {"text": t, "box": [10, 20 * i, 200, 20 * i + 15]} for i, (k, t) in enumerate({
            "A1": "Feline.", "A4": "Opera song.", "A6": "Agent's tie.", "A7": "Finish.",
            "D1": "Taxi.", "D2": "Long tune.", "D3": "Trial run.", "D5": "Wager."}.items())},
        "meta_boxes": {"title": [10, 200, 200, 220]},
    }
    o.update(extra)
    return o


def _packet(tmp_path, ocr):
    d = tmp_path / ocr["xdid"]
    d.mkdir()
    (d / "ocr.json").write_text(json.dumps(ocr))
    Image.new("L", (400, 400), 255).save(d / "page.jpg")
    for f in ("grid.png", "answers.png"):
        Image.new("L", (160, 160), 255).save(d / f)
    return d


def test_entries_and_a_clean_puzzle():
    e = entries(_ocr())
    assert e["A1"][0] == "CAT" and e["A4"][0] == "ARiA" and e["D1"][0] == "CAB"
    assert structural_checks(_ocr()) == {} and route(_ocr()) == ("text", [])
    assert "A4    ARiA" in text_view(_ocr())


def test_a_key_of_another_size_goes_to_the_full_review():
    assert route(_ocr(answers=["CAT", "ARI", "BON"]))[0] == "full"


def test_finish_applies_only_what_was_seen():
    o = _ocr()
    o["clues"]["A1"]["box"] = None  # the OCR never found A1's text
    draft = {"ready": True, "corrections": {"clue:A1": "A cat.", "clue:A4": "An aria."}, "answers": {"D5": "ADS"}}
    review, _ = finish(o, draft, ["box:300,300,390,320", "cell:r3c4"])
    assert review["corrections"] == {"clue:A1": "A cat.", "cell:r4c4": "S"}
    assert "clue:A4" in review["unsure"]


def test_sheets_add_up_and_report_what_has_no_crop(tmp_path):
    o = _ocr()
    o["clues"]["A7"]["box"] = None
    d = _packet(tmp_path, o)
    first = make_sheets(d, choose_targets(o, ["clue:A1", "entry:D1"]))
    assert first["sheets"] and ("meta:byline" in dict(first["missed"]))
    second = make_sheets(d, ["clue:A1", "clue:A4", "clue:A7", "grid:all"])
    assert [c for s in second["sheets"] for c in s["crops"]] == ["clue:A4", "grid:all"]
    assert dict(second["missed"]).keys() == {"clue:A7"}
    shown = json.loads((d / "sheets" / "shown.json").read_text())["shown"]
    assert {"clue:A1", "entry:D1", "clue:A4", "grid:all"} <= set(shown)


def test_feedback_groups_notes(tmp_path):
    for x, kinds in (("p1", ["heading-in-clue"]), ("p2", ["heading-in-clue", "byline"])):
        (tmp_path / x).mkdir()
        (tmp_path / x / "review.json").write_text(json.dumps({"tool_notes": [{"kind": k, "note": "n"} for k in kinds]}))
    text = feedback(sorted(tmp_path.iterdir()))
    assert "## heading-in-clue: 2 notes, 2 puzzles" in text and text.index("heading-in-clue") < text.index("byline")


def test_finish_lists_odd_words_the_review_left_in():
    o = _ocr()
    o["clues"]["A4"]["text"] = "Opera sonq."  # an OCR slip
    o["clues"]["A6"]["text"] = "Agent's tie, thez."
    review, _ = finish(o, {"ready": True, "confirm": ["clue:A4"], "as_printed": {"A6": "dialect"},
                           "corrections": {"clue:A1": "Felinee."}}, ["clue:A1"])
    assert review["odd_left"] == {"A4": ["sonq"]}  # confirm doesn't settle it; the reviewer's own word isn't flagged


def test_a_clue_crop_spans_its_column(tmp_path):
    from blitz.crops import crop

    o = _ocr()
    o["clues"]["A4"]["box"] = [10, 20, 30, 35]  # a box around the number only
    d = _packet(tmp_path, o)
    assert crop(d, "clue:A4", o).width > crop(d, "box:10,20,30,35", o).width * 4


def test_odd_words_catch_ocr_slips_but_not_ordinary_forms():
    from blitz.packet import odd_words

    for slip in ("When Seotehmen are", "ean't", "Chieago", "intoxieating", "quarre!", "wal's", "highor der", "Sometbing"):
        assert odd_words(slip), slip
    for fine in ("Frau's (boy) freund.", "These men were corkers.", "The unkindest cut.", "This often follows a demi-tasse.",
                 "England'd", "these'll", "Lobbyist's headquarters."):
        assert not odd_words(fine), fine


def test_rejected_changes_are_left_out_and_recorded(tmp_path):
    from blitz.work import apply_decisions, export_decisions

    d = tmp_path / "p1"
    d.mkdir()
    (d / "decisions.json").write_text(json.dumps({"items": {"clue:A1": "reject", "sic:D2": "reject"},
                                                  "notes": {"clue:A1": "scan says Feline."}, "verdict": "needs-work"}))
    rv = apply_decisions({"corrections": {"clue:A1": "Felines.", "cell:r1c1": "C"}, "sic": {"D2": "tune"}}, d, "me")
    assert rv["corrections"] == {"cell:r1c1": "C"} and rv["sic"] == {}
    assert rv["checked"]["rejected"]["clue:A1"] == {"value": "Felines.", "note": "scan says Feline."}
    assert export_decisions(tmp_path)["puzzles"]["p1"]["verdict"] == "needs-work"


def test_site_import_combines_helpers(monkeypatch):
    import blitz.site as site

    uid = {"a": "u1", "b": "u2"}
    data = {
        "profiles?select=user_id,display_name": [{"user_id": "u1", "display_name": "Ann"}, {"user_id": "u2", "display_name": ""}],
        "decisions?select=*&order=at": [
            {"xdid": "p1", "item": "clue:A1", "user_id": uid["a"], "decision": "accept", "note": ""},
            {"xdid": "p1", "item": "clue:A1", "user_id": uid["b"], "decision": "reject", "note": "scan says Feline."}],
        "verdicts?select=*&order=at": [
            {"xdid": "p1", "user_id": uid["a"], "verdict": "looks-right", "note": ""},
            {"xdid": "p1", "user_id": uid["b"], "verdict": "needs-work", "note": "A1"}],
        "reports?select=*&order=at": [{"xdid": "p1", "target": "clue:D2", "user_id": uid["a"], "text": "Long tune."}],
        "proofs?select=*&order=at": [{"xdid": "p1", "user_id": uid["b"], "who": "Bo", "decision": "ready", "at": "t",
                                      "review": {"edits": {"clue:A1": "Feline.", "line:B2": "One.\nTwo."}, "status": {"A": {"v": "ok"}},
                                                 "typos": [{"key": "meta:title", "printed": "No. 5", "meant": "No. 7"}]}}],
        "restores?select=*&order=at": [],  # dropped puzzles a helper put back (schema-7)
        # the batch page's "Publish the edition" (schema-8): per batch, per account
        "edition_publish?select=*&order=batch,at": [{"batch": "games-1977-79", "user_id": uid["b"], "who": "Bo", "published": True, "note": "", "at": "t"}],
    }
    # the key-squares page: two guests who gave no name are told apart
    data["flags?select=xdid,sq,source,open,card&page=eq.key-squares&order=xdid,sq"] = [
        {"xdid": "p1", "sq": "r1c1", "source": "ocr", "open": True, "card": {"letter": "I", "suggest": ""}},
        {"xdid": "p1", "sq": "r2c2", "source": "words", "open": False, "card": {"letter": "D", "suggest": "O"}}]
    data["flag_checks?select=xdid,sq,user_id,who,was,value,at&page=eq.key-squares&order=at"] = [
        {"xdid": "p1", "sq": "r1c1", "user_id": "u1aaaaaa", "who": "", "was": "I", "value": "T", "at": "t1"},
        {"xdid": "p1", "sq": "r1c1", "user_id": "u2bbbbbb", "who": "", "was": "I", "value": "I", "at": "t2"},
        {"xdid": "p1", "sq": "r1c1", "user_id": "u3", "who": "Cy", "was": "I", "value": "T", "at": "t3"}]
    monkeypatch.setattr(site, "_rest", lambda method, path, *a, **k: data[path.split("&limit=")[0]]
                        if "offset=0" in path or "&limit=" not in path else [])
    got = site.fetch_decisions()
    assert got["edition_publish"] == {"games-1977-79": {uid["b"]: {"who": "Bo", "published": True, "note": "", "at": "t"}}}  # by account id
    p = got["puzzles"]["p1"]
    assert p["squares"]["open"] == ["r1c1"] and p["squares"]["cards"]["r2c2"]["suggest"] == "O"
    assert p["squares"]["checks"]["r1c1"] == {"a helper u1aaaa": {"was": "I", "value": "T", "at": "t1"},
                                              "a helper u2bbbb": {"was": "I", "value": "I", "at": "t2"},
                                              "Cy": {"was": "I", "value": "T", "at": "t3"}}
    assert p["items"] == {"clue:A1": "reject"} and p["notes"]["clue:A1"] == "a helper: scan says Feline."
    assert p["verdict"] == "needs-work" and p["reports"] == {"clue:D2": "Ann: Long tune."}
    assert p["by"]["Ann"] == {"clue:A1": "accept", "verdict": "looks-right"}
    assert p["proofs"]["Bo"]["edits"] == {"clue:A1": "Feline.", "line:B2": "One.\nTwo."} and p["proofs"]["Bo"]["decision"] == "ready"
    assert p["proofs"]["Bo"]["typos"] == [{"key": "meta:title", "printed": "No. 5", "meant": "No. 7"}]  # a person's misprint mark comes in too
    assert "key_corrections" not in p["proofs"]["Bo"]


# Moved from xword-ocr's test_triage.py when xword-ocr stopped doing review (2026-10-09).

def test_whole_puzzle_problems_go_to_the_full_review():
    o = _ocr()
    o["clues"]["D3"]["text"] = ""
    assert "clue text missing" in structural_checks(o)
    o = _ocr()
    o["clues"]["D3"]["text"] = o["clues"]["D2"]["text"]
    assert structural_checks(o)["same text on neighbouring clues"] == ["D2", "D3"]
    o = _ocr()
    o["clues"] = {("A5" if k == "A6" else k): v for k, v in o["clues"].items()}
    assert "clue numbers don't match the grid" in structural_checks(o)
    assert route(_ocr(answers=None)) == ("full", ["no answer key"])


def test_a_whole_grid_crop_covers_every_square():
    draft = {"corrections": {"cell:r4c4": "E"}, "tool_notes": [{"kind": "crop", "note": "x"}]}
    review, _ = finish(_ocr(), draft, ["cell:all"])
    assert review["corrections"] == {"cell:r4c4": "E"}
    assert review["tool_notes"] == [{"kind": "crop", "note": "x"}]


def test_a_few_missing_clues_are_not_a_continuation():
    from blitz.packet import number_grid

    grid = ["".join("#" if r % 2 and c % 2 else "." for c in range(25)) for r in range(25)]
    labels = [s[0] for s in number_grid(grid)]
    o = {"grid": grid, "answers": None, "clues": {k: {"text": f"clue {k}."} for k in labels}}
    for k in [k for k in labels if k[0] == "D"][:3]:
        o["clues"][k]["text"] = ""
    checks = structural_checks(o)
    assert "clue list continues on another page" not in checks and "clue text missing" in checks


def test_finish_keeps_rebus_cells():
    # a square printed with several letters is corrected with all of them; anything else long is refused
    ocr = {"grid": ["..", ".."], "answers": ["AB", "CD"], "clues": {}}
    draft = {"corrections": {"cell:r1c2": "tnldms", "cell:r2c1": "X1", "cell:r2c2": "e"}}
    review, ignored = finish(ocr, draft, ["cell:all"])
    assert review["corrections"]["cell:r1c2"] == "TNLDMS"
    assert "cell:r2c1" not in review["corrections"] and "cell:r2c1=X1" in ignored
    assert review["corrections"]["cell:r2c2"] == "E"


def test_finish_keeps_circled_squares_seen_on_a_grid_crop():
    # a circled (or shaded) square is a mark on the square: "circle", "shaded", or "" to take it off
    ocr = {"grid": ["..", ".."], "answers": ["AB", "CD"], "clues": {}}
    draft = {"corrections": {"special:r1c2": "circle", "special:r2c1": "shaded", "special:r2c2": "ring"}}
    review, ignored = finish(ocr, draft, ["grid:r1c1"])
    assert review["corrections"] == {"special:r1c2": "circle", "special:r2c1": "shaded"}
    assert "special:r2c2=ring" in ignored
    review, _ = finish(ocr, {"corrections": {"special:r1c2": "circle"}}, ["clue:A1"])
    assert "special:r1c2" not in review["corrections"] and "special:r1c2" in review["unsure"]


def test_the_proof_page_marks_circled_squares():
    # one edit surface: the answer key (or the blank grid when there's no key) marks squares; every mark shows its source
    from pathlib import Path

    page = (Path(__file__).parents[1] / "src" / "blitz" / "proof.html").read_text(encoding="utf-8")
    for needed in ("key.startsWith('special:')", "function markSquare", "function specialList", "data-mark=",
                   "k.startsWith('special:') && hasKey()", "k.startsWith('special:') && !hasKey()"):
        assert needed in page, needed
    assert "prompt(" not in page


def test_proof_page_shows_a_second_clue_sets_lines_as_rows_of_their_own():
    # xd clue metadata ("A1 ^Easy: ..."): ocr.clues["A1^Easy"], edited as clue:A1^Easy, sorted under A1,
    # sharing A1's slot; the sets' printed headings (ocr.clue_sets) shown as the record says
    from pathlib import Path

    page = (Path(__file__).parents[1] / "src" / "blitz" / "proof.html").read_text(encoding="utf-8")
    for needed in ("const slotOf = k => k.split('^')[0]", ".sort(clueOrder)", "function setsNote()", "metarow",
                   "setKeyOf(k) === setKeyOf(label)", "NUM[slotOf(k)]"):
        assert needed in page, needed


def test_proof_and_batch_pages_carry_the_feature():
    # the feature (a sub-series) is a header row like the others (ev:feature, meta:feature), and shows on the batch page
    from pathlib import Path
    src = Path(__file__).parents[1] / "src" / "blitz"
    page = (src / "proof.html").read_text(encoding="utf-8")
    assert "['feature', 'Feature']" in page and "  feature: t =>" in page
    assert "p.feature" in (src / "batch.html").read_text(encoding="utf-8")


def test_the_proof_page_opens_with_what_the_checks_found():
    # the packet's checks.json (xword-ocr proofreview.checks_record), drawn as the first section: one line per
    # finding with its source and links to its rows (clue:A12, line:B1, ev:title, grid, cell:r5c7); the ship check's
    # incomplete findings say a Ready can't ship it; an empty record says so; the page computes no check of its own
    from pathlib import Path

    from blitz import site

    assert "checks.json" in site.FILES
    page = (Path(__file__).parents[1] / "src" / "blitz" / "proof.html").read_text(encoding="utf-8")
    for needed in ("fetch(dir + 'checks.json')", "main.append(checksSection())", "What the checks found",
                   "A plain Ready can't ship this until it is whole", "No findings recorded.", "checks?.ship?.incomplete",
                   "/^cell:r(\\d+)c(\\d+)$/", "goTo(params.get('k'))", "flagged.has(key)", "no checks record in this packet"):
        assert needed in page, needed
    assert page.index("main.append(checksSection())") < page.index("main.append(pageSection())")


def test_proof_page_switches_between_the_clue_sets():
    # Hard only / Easy only / Both, named from the sets' keys, remembered per viewer (localStorage in try/catch)
    from pathlib import Path
    page = (Path(__file__).parents[1] / "src" / "blitz" / "proof.html").read_text(encoding="utf-8")
    for needed in ("const showClue = k =>", "keys.filter(showClue)", "localStorage.setItem('proof-clueset'", "`${b.key} only`",
                   "--setbg"):
        assert needed in page, needed


def test_the_proof_page_draws_the_ai_proof_reviewers_record_as_its_own_round():
    # the ledger's proof:<pid> record by the AI reviewer, copied into the packet as ai_review.json (xword-ocr
    # proofreview.attach) and published with it: a round after the text step's and before the site's helpers',
    # named for the model, with its edits, comments and flags; made on another version of the puzzle, it says so
    from pathlib import Path
    src = Path(__file__).parents[1] / "src" / "blitz"
    page = (src / "proof.html").read_text(encoding="utf-8")
    for needed in ("async function aiRound(fp)", "fetch(dir + 'ai_review.json')", "`AI proof reviewer (${ai.model_id || 'model not recorded'})`",
                   "rounds = [agent, ...reads, ...aiRounds, ...remote, ...store.past, store.cur]", "for (const r of [...aiRounds, ...remote])", "Made on another version of the puzzle",
                   "(rev.xd_fp_same || []).includes(ai.xd_fp)", "the ledger's ${ai.record} record"):
        assert needed in page, needed
    from blitz.site import FILES
    assert "ai_review.json" in FILES


def test_the_proof_page_shows_a_supplied_clues_source_crop_and_badge_from_the_packets_record():
    # a clue the text step supplied where the OCR read nothing (review.json's supplied, xword-ocr proofpacket.supplied):
    # the row draws the recorded source box and the record's own words as its badge; with no source recorded the
    # badge says so. The page matches no crop of its own for such a row (sourceFor is for the others).
    from pathlib import Path

    page = (Path(__file__).parents[1] / "src" / "blitz" / "proof.html").read_text(encoding="utf-8")
    for needed in ("const suppliedFor = k => (rev.supplied || {})['clue:' + k]", "function sourceStrip(box, im)",
                   "const src = !sup ? sourceFor(k)", "esc(sup.says)", "sup.sourced ? 'm-src' : 'm-flag m-nosrc'",
                   "Object.entries(rev.supplied || {}).filter(([k]) => !k.startsWith('cell:')).map(([, c]) => c.box && c.image)", "'clues supplied or replaced whole'",
                   "The crop the text step read this from:"):
        assert needed in page, needed


def test_the_proof_page_lists_squares_read_from_the_keys_crop_from_the_packets_record():
    # an answer square read twice blind from answers.png (review.json's supplied['cell:...'], cell_changes: xword-ocr
    # record-reads): listed beside the key with the recorded crop and "read by Claude", the square outlined, a change
    # in the square's history credited to its reader; the row's image is answers.png, never asked of _src/
    from pathlib import Path

    page = (Path(__file__).parents[1] / "src" / "blitz" / "proof.html").read_text(encoding="utf-8")
    for needed in ("function keyReadsNote()", "read by Claude as", "kdNote + keyReadsNote()", "drawImage(ansImg, x0, y0", "cx.strokeRect(sq[0] - x0", "square not recorded", "const inferredRead = v => v.kind === 'inferred' ||",
                   "...(rev.cell_changes || []).map(c => ['cell:' + c.cell, c])", "x.classList.add('kread')"):
        assert needed in page, needed


def test_a_typed_clues_row_shows_both_readings_as_recorded():
    # a typed clue read twice from its source crop (review.json's supplied: readings, agree): the row shows both
    # readings and whether they agree, beside the source crop and the badge; nothing is compared on the page
    from pathlib import Path

    page = (Path(__file__).parents[1] / "src" / "blitz" / "proof.html").read_text(encoding="utf-8")
    for needed in ("sup && sup.readings ?", "sup.agree ? 'read twice, the same' : 'read twice, differently'",
                   "sup.readings.map(r =>"):
        assert needed in page, needed
