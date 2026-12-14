"""A published puzzle that a later ship run holds (its Ready gone stale, or a Not ready on its current version) keeps
its as-shipped record, and the ship record says both things (PM, 2026-12-14). Run with:
uv run --with pytest pytest tests/test_ship_published_held.py"""

import json

from blitz.ship import AGENT, AS_SHIPPED, Rule, kept_as_shipped, plan, record, stale_as_shipped, write_record
from test_edition import ACCT, OWNER, X, ledger_add, ship_one
from test_ship_edits import P

RULE = Rule(ai_ready="both", owner=(OWNER,), owner_ids=(ACCT,))


def _held_on(proofs, fp):  # the packet rewritten since it shipped (a key-square read, say): its version is fp now
    f = proofs / P / "review.json"
    f.write_text(json.dumps({**json.loads(f.read_text(encoding="utf-8")), "xd_fp": fp}), encoding="utf-8")


def _files(repo):
    return {f: f.read_bytes() for f in [repo / "shipped.tsv", repo / "xd" / f"{X}.xd", repo / "edition" / f"{X}.xd", repo / "provenance.jsonl"]
            if f.exists()}


def test_a_published_puzzle_held_by_a_later_run_keeps_its_as_shipped_record(tmp_path):
    repo, proofs = ship_one(tmp_path)
    kept = repo / "pipeline" / "ship" / "b" / AS_SHIPPED / f"{P}.json"
    was, files = kept.read_bytes(), _files(repo)
    shipped_fp = json.loads(was)["packet_xd"]

    _held_on(proofs, "fp2")                                                                 # its Ready is stale now
    p = plan(repo, proofs, RULE, "b")
    row = next(r for r in p["rows"] if r["pid"] == P)
    assert (row["status"], row["reason"]) == ("held", "proof-stale")
    assert row["published"]["xdid"] == X and row["published"]["packet_xd"] == shipped_fp and row["published"]["held_on"] == "fp2"
    assert kept_as_shipped(p) == {P}
    write_record(repo, p)
    assert kept.read_bytes() == was                                                         # kept, as it was published
    assert _files(repo) == files                                                            # xd/, edition/, shipped.tsv: untouched
    rec = json.loads((repo / "pipeline" / "ship" / "b.json").read_text(encoding="utf-8"))
    assert next(r for r in rec["puzzles"] if r["pid"] == P)["published"] == row["published"]  # both things, in the record

    ledger_add(repo, {"id": f"proof:{P}", "answer": "notready", "by": "Claude (AI proof reviewer, m)", "at": "2026-12-14T00:00:00Z",
                      "via": AGENT, "note": "A37 has no crop", "proof": {"review": {"xd": "fp2", "edits": {}}}})
    p = plan(repo, proofs, RULE, "b")                                                       # a Not ready on its current version
    row = next(r for r in p["rows"] if r["pid"] == P)
    assert (row["status"], row["reason"]) == ("held", "not-ready") and row["published"]["held_on"] == "fp2"
    write_record(repo, p)
    assert kept.read_bytes() == was and _files(repo) == files


def test_publishing_the_record_removes_only_the_files_of_puzzles_neither_passing_nor_published():
    keys = [f"batch/b/{AS_SHIPPED}/{pid}.json" for pid in ("a", "b", "c")]
    assert stale_as_shipped(keys, "b", {"a": {}}) == keys[1:]
    assert stale_as_shipped(keys, "b", {"a": {}}, keep={"b"}) == keys[2:]                    # b: published, held now


def test_a_puzzle_never_shipped_is_not_kept():
    assert kept_as_shipped({"rows": [{"pid": "x", "status": "held"}, {"pid": "y", "status": "held", "published": {"xdid": "y"}}]}) == {"y"}
