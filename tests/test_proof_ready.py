"""blitz proof-ready: the owner's Ready (or Not ready) on a puzzle's proof from the command line, and who counts as
the owner in the ship rule (ship.kind_of's allow list; design/ship.md "Who can give a Ready")."""
import json

import pytest

from blitz import cli, edition, ship
from blitz.ship import AGENT, SITE, Rule, kind_of, plan, standing
from test_ship import AI, CHECK, OK, _batch

PID = "games1978-03-01-L030"
WORDS = "I looked, A28 is right, mark it ready from the CLI"
ON = "2026-12-14"


def stale_ai():
    """The AI's Ready and the ship check on an earlier version ("old"): the puzzle is held proof-stale."""
    out = []
    for r in (AI, CHECK):
        r = json.loads(json.dumps(r))
        r["proof"]["review"]["xd"] = "old"
        out.append(r)
    return out


def setup(tmp_path, said=None):
    repo, proofs = _batch(tmp_path, {}, {PID: OK})
    (repo / "fixes" / "ship-rule.json").write_text(json.dumps({"owner": ["oops6498"], "ai_ready": "both"}), encoding="utf-8")
    edition.append_ledger(repo, [{**r, "id": f"proof:{PID}"} for r in (stale_ai() if said is None else said)])
    return repo, proofs


def agent_shell(monkeypatch):
    monkeypatch.setenv("CLAUDECODE", "1")


def owner_shell(monkeypatch):
    for k in ("CLAUDECODE", "CLAUDE_CODE_ENTRYPOINT"):
        monkeypatch.delenv(k, raising=False)


def run(repo, proofs, *args):
    cli.main(["proof-ready", "games", "--repo", str(repo), "--packets", str(proofs), "--pid", PID, *args])


def row(repo, proofs):
    p = plan(repo, proofs, ship.rule_of(repo, "run1"), "run1")
    return next(r for r in p["rows"] if r["pid"] == PID), p


def ledger_bytes(repo):
    return (repo / "fixes" / "decisions.jsonl").read_bytes()


def test_an_agents_ready_with_the_owners_words_counts_and_shows_them(tmp_path, monkeypatch, capsys):
    repo, proofs = setup(tmp_path)
    assert row(repo, proofs)[0]["reason"] == "proof-stale"
    agent_shell(monkeypatch)
    before = ledger_bytes(repo)
    run(repo, proofs, "--owner-said", WORDS, "--said-on", ON)                       # the dry run writes nothing
    out = capsys.readouterr().out
    assert ledger_bytes(repo) == before
    assert "Ready on version fp" in out and "now:   hold (proof-stale)" in out and "after: ship (rule owner)" in out
    run(repo, proofs, "--owner-said", WORDS, "--said-on", ON, "--write")
    rec = ship.ledger(repo)[-1]
    assert rec["by"] == edition.FOR_OWNER_BY and rec["via"] == edition.FOR_OWNER and rec["owner_said"] == {"quote": WORDS, "on": ON}
    assert rec["proof"]["review"] == {"edits": {}, "comments": [], "status": {}, "note": rec["note"], "xd": "fp"}  # no edit rides on it
    r, p = row(repo, proofs)
    assert (r["status"], r["rule"]) == ("shippable", "owner") and ON in r["why"]
    pub = next(x for x in ship.record(p)["puzzles"] if x["pid"] == PID)
    assert {"kind": "owner", "who": edition.FOR_OWNER_BY, "said": {"quote": WORDS, "on": ON}}.items() <= pub["said"][-1].items()


def test_an_agents_run_without_the_owners_words_is_refused_and_a_bare_record_counts_for_nothing(tmp_path, monkeypatch):
    repo, proofs = setup(tmp_path)
    agent_shell(monkeypatch)
    before = ledger_bytes(repo)
    for args in ((), ("--owner-said", WORDS), ("--said-on", ON), ("--owner-said", " ", "--said-on", ON),
                 ("--owner-said", WORDS, "--said-on", "2026-02-31"), ("--owner-said", WORDS, "--said-on", "2999-01-01")):
        with pytest.raises(SystemExit):
            run(repo, proofs, *args, "--write")
    assert ledger_bytes(repo) == before
    # written by hand: an agent's record with no quote, a blank one, or no real day counts as nobody's
    for said in (None, {"quote": "", "on": ON}, {"quote": WORDS, "on": "2026-02-31"}, {"quote": WORDS}):
        rec = ship.proof_ready_record(PID, "ready", edition.FOR_OWNER_BY, edition.FOR_OWNER, "2026-12-14T12:00:00Z", "fp", said)
        if said is not None:
            rec["owner_said"] = said
        assert kind_of(rec, Rule()) == "none"
        assert standing({}, [rec], current=("fp",))["reason"] == "no-ready"


def test_the_owners_own_shell_records_him_and_the_public_copy_says_the_owner(tmp_path, monkeypatch):
    repo, proofs = setup(tmp_path)
    owner_shell(monkeypatch)
    with pytest.raises(SystemExit):                                                  # his own run quotes nobody
        run(repo, proofs, "--owner-said", WORDS, "--said-on", ON, "--write")
    run(repo, proofs, "--write")
    rec = ship.ledger(repo)[-1]
    assert (rec["by"], rec["via"]) == ("oops6498 (blitz cli)", edition.CLI) and "owner_said" not in rec
    r, p = row(repo, proofs)
    assert (r["status"], r["rule"]) == ("shippable", "owner")
    pub = next(x for x in ship.record(p)["puzzles"] if x["pid"] == PID)
    assert pub["said"][-1]["who"] == "the owner" and "oops6498" not in json.dumps(pub)
    assert "oops6498" in json.dumps(next(x for x in ship.record(p, public=False)["puzzles"] if x["pid"] == PID))


def test_it_goes_stale_when_the_puzzle_changes(tmp_path, monkeypatch):
    repo, proofs = setup(tmp_path)
    agent_shell(monkeypatch)
    run(repo, proofs, "--owner-said", WORDS, "--said-on", ON, "--write")
    assert row(repo, proofs)[0]["status"] == "shippable"
    (proofs / PID / "review.json").write_text(json.dumps({"xd_fp": "new", "matches_xd": True}), encoding="utf-8")
    r = row(repo, proofs)[0]
    assert (r["status"], r["reason"]) == ("held", "proof-stale")
    run(repo, proofs, "--owner-said", WORDS, "--said-on", ON, "--write")             # said again on the new version: counts
    assert ship.ledger(repo)[-1]["proof"]["review"]["xd"] == "new"


def test_a_second_run_writes_nothing(tmp_path, monkeypatch, capsys):
    repo, proofs = setup(tmp_path)
    agent_shell(monkeypatch)
    run(repo, proofs, "--owner-said", WORDS, "--said-on", ON, "--write")
    before = ledger_bytes(repo)
    capsys.readouterr()
    run(repo, proofs, "--owner-said", WORDS, "--said-on", ON, "--write")
    assert ledger_bytes(repo) == before
    assert "nothing to record" in capsys.readouterr().out


def test_not_ready_holds_for_the_owner(tmp_path, monkeypatch):
    repo, proofs = setup(tmp_path, said=[{**AI, "proof": {"review": {"xd": "fp", "edits": {}}}},
                                         {**CHECK, "proof": {"review": {"xd": "fp", "edits": {}}}}])
    assert row(repo, proofs)[0]["status"] == "shippable"                             # the AI's Ready and the check
    agent_shell(monkeypatch)
    run(repo, proofs, "--not-ready", "--note", "D4 is wrong", "--owner-said", "hold that one, D4 is wrong", "--said-on", ON, "--write")
    rec = ship.ledger(repo)[-1]
    assert rec["answer"] == "notready" and rec["note"] == "D4 is wrong"
    r = row(repo, proofs)[0]
    assert (r["status"], r["reason"]) == ("held", "owner-hold") and "D4 is wrong" in r["why"]
    (proofs / PID / "review.json").write_text(json.dumps({"xd_fp": "new", "matches_xd": True}), encoding="utf-8")
    assert row(repo, proofs)[0]["reason"] == "owner-hold"                           # a person's Not ready stands across versions


def test_an_unknown_puzzle_is_refused(tmp_path, monkeypatch):
    repo, proofs = setup(tmp_path)
    agent_shell(monkeypatch)
    with pytest.raises(SystemExit, match="no packet"):
        cli.main(["proof-ready", "games", "--repo", str(repo), "--packets", str(proofs), "--pid", "games1999-01-01-L001",
                  "--owner-said", WORDS, "--said-on", ON])


# ---- kind_of: an allow list ----

def rec(via, by="Alex", **more):
    return {"id": f"proof:{PID}", "answer": "ready", "by": by, "at": "2026-12-13T00:00:00Z", "note": "",
            "proof": {"review": {"xd": "fp", "edits": {}}}, **({} if via is None else {"via": via}), **more}


@pytest.mark.parametrize("via", [None, "", "agent", "call", "Watch", "watch ", " blitz cli", "Blitz CLI", "Review site", "Agent review",
                                 edition.FOR_OWNER, edition.OWNERS_WORD, "conversion"])
def test_anything_not_on_the_allow_list_counts_for_nothing(via):
    r = rec(via)
    assert kind_of(r, Rule(owner=("Alex",))) == "none"
    assert standing({}, [r], current=("fp",))["reason"] == "no-ready"
    assert not ship.counts_for(r, Rule(), "marks")


@pytest.mark.parametrize("r, kind", [
    (rec(SITE, by="Alex (review site)"), "owner"), (rec(SITE, by="pat (review site)"), "helper"),
    (rec(AGENT, by="Claude (AI proof reviewer, m)"), "ai"), (rec(AGENT, by="the ship check (xword-ocr shipcheck)"), "check"),
    (rec("watch"), "owner"), (rec(edition.CLI, by="Alex (blitz cli)"), "owner"),
    (rec(edition.FOR_OWNER, by=edition.FOR_OWNER_BY, owner_said={"quote": WORDS, "on": ON}), "owner"),
    (rec(edition.OWNERS_WORD, by="oops6498", setaside={"source": "the owner's word to the PM, 2026-12-04"}), "owner"),  # the older form
    (rec("conversion", converted={"by": "Claude (AI proof reviewer, m)"}), "owner"),  # kept as it was until the owner decides
])
def test_the_allow_list(r, kind):
    assert kind_of(r, Rule(owner=("Alex",))) == kind


@pytest.mark.parametrize("r", [
    rec("watch"),
    rec("watch", by="agent (remedy)"),
    rec(edition.OWNERS_WORD, by="oops6498", setaside={"source": "the owner's word to the PM, 2026-12-04"}),
    rec("conversion", converted={"by": "Claude (AI proof reviewer, m)"}),
    rec("conversion", converted={}),
])
def test_the_older_forms_count_only_before_the_day_they_were_closed(r):
    """`watch`, "owner's word" and `conversion` are the owner's on the ledgers' own records (before LEGACY_BEFORE);
    the same record dated 2026-12-15, or with no date, counts for nobody and ships nothing."""
    rule = Rule(owner=("Alex",))
    assert kind_of({**r, "at": "2026-12-13T23:59:59Z"}, rule) == "owner"
    for at in ("2026-12-15T00:00:00Z", ship.LEGACY_BEFORE, "", None):
        late = {**r, "at": at}
        assert kind_of(late, rule) == "none"
        assert standing({}, [late], current=("fp",), rule=rule)["reason"] == "no-ready"


def test_the_question_the_owner_answered_is_kept_beside_his_words_and_never_counted(tmp_path, monkeypatch, capsys):
    repo, proofs = setup(tmp_path)
    agent_shell(monkeypatch)
    ASKED = "Ship collegian1979-12-04 on your Ready?"
    run(repo, proofs, "--owner-said", WORDS, "--said-on", ON, "--asked", f"  {ASKED} ", "--write")
    assert f'answering "{ASKED}"' in capsys.readouterr().out
    rec = ship.ledger(repo)[-1]
    assert rec["owner_said"] == {"quote": WORDS, "on": ON, "asked": ASKED}
    r, p = row(repo, proofs)
    assert (r["status"], r["rule"]) == ("shippable", "owner")
    pub = next(x for x in ship.record(p)["puzzles"] if x["pid"] == PID)
    assert pub["said"][-1]["said"] == {"quote": WORDS, "on": ON, "asked": ASKED}
    # never counted: the same record with no question, or a blank one, stands the same; an old record is read unchanged
    for said in ({"quote": WORDS, "on": ON}, {"quote": WORDS, "on": ON, "asked": "  "}):
        old = {**rec, "owner_said": said}
        assert kind_of(old, Rule()) == "owner" and edition.owner_said(old) == {"quote": WORDS, "on": ON}
    # an asked with no quote is still nobody's
    assert kind_of({**rec, "owner_said": {"on": ON, "asked": ASKED}}, Rule()) == "none"
    owner_shell(monkeypatch)                                                        # the owner's own run quotes nobody
    with pytest.raises(SystemExit, match="--asked"):
        run(repo, proofs, "--asked", ASKED, "--write")


def _ready(by, via, at, xd="fp", answer="ready", **kw):
    return {"id": f"proof:{PID}", "answer": answer, "by": by, "via": via, "at": at, "note": "",
            "proof": {"review": {"xd": xd}}, **kw}


def test_the_owners_own_ready_is_credited_over_an_agents_on_his_word_on_the_same_version():
    # collegian1979-12-04 (2026-12-14): his own site Ready, then Claude for the owner's 35 minutes later, both on one version
    rule = Rule(owner=("oops6498",), ai_ready="both")
    site = _ready("oops6498 (review site)", SITE, "2026-12-14T18:21:01Z")
    agent = _ready(edition.FOR_OWNER_BY, edition.FOR_OWNER, "2026-12-14T18:56:16Z", owner_said={"quote": WORDS, "on": ON})
    s = standing({}, [site, agent], current=("fp",), rule=rule)
    assert (s["status"], s["rule"], s["by"]) == ("ship", "owner", "oops6498 (review site)")
    assert s["why"].startswith("Ready by oops6498 (review site); Claude for the owner's Ready on the same version too")
    assert [x["who"] for x in s["said"]] == ["oops6498 (review site)", edition.FOR_OWNER_BY]   # both still listed
    # his own run of blitz proof-ready counts as his own hand too
    cli_rec = _ready("oops6498 (blitz cli)", edition.CLI, "2026-12-14T18:21:01Z")
    assert standing({}, [cli_rec, agent], current=("fp",), rule=rule)["by"] == "oops6498 (blitz cli)"
    # the credit only: each case ships as the agent's record alone does
    alone = standing({}, [agent], current=("fp",), rule=rule)
    assert (alone["status"], alone["rule"], alone["by"]) == ("ship", "owner", edition.FOR_OWNER_BY)


def test_the_agents_ready_keeps_the_credit_when_his_own_is_not_on_the_same_version_or_was_taken_back():
    rule = Rule(owner=("oops6498",), ai_ready="both")
    agent = _ready(edition.FOR_OWNER_BY, edition.FOR_OWNER, "2026-12-14T18:56:16Z", owner_said={"quote": WORDS, "on": ON})
    cases = {
        "another version, both current": ([_ready("oops6498 (review site)", SITE, "2026-12-14T18:21:01Z", xd="same")], ("fp", "same")),
        "a stale one": ([_ready("oops6498 (review site)", SITE, "2026-12-14T18:21:01Z", xd="old")], ("fp",)),
        "his Not ready between": ([_ready("oops6498 (review site)", SITE, "2026-12-14T18:21:01Z"),
                                   _ready("oops6498 (review site)", SITE, "2026-12-14T18:30:00Z", answer="notready")], ("fp",)),
        "an AI's Ready": ([AI], ("fp",)),
    }
    for name, (before, current) in cases.items():
        s = standing({}, [*before, agent], current=current, rule=rule)
        assert (s["status"], s["by"]) == ("ship", edition.FOR_OWNER_BY), name
    # his own Ready given after the agent's is his latest decision, credited as before
    later = _ready("oops6498 (review site)", SITE, "2026-12-14T19:00:00Z")
    assert standing({}, [agent, later], current=("fp",), rule=rule)["by"] == "oops6498 (review site)"
