"""blitz site-sync: a publication repo's committed results page and ship records to the review site's bucket, on a push
to main (sitesync.py). A stand-in bucket: nothing outside results/ and batch/<batch>/ is written, nothing deleted."""
import hashlib
import io
import json
from pathlib import Path

import pytest

from blitz import cli, r2, sitesync
from blitz.run import results as RS


class Bucket:
    """The calls sitesync makes, on a dict; any delete fails the test."""

    def __init__(self, objects: dict[str, bytes] | None = None):
        self.objects = dict(objects or {})
        self.writes: list[str] = []

    def get_paginator(self, name):
        bucket = self

        class P:
            def paginate(self, Bucket, Prefix):
                yield {"Contents": [{"Key": k, "ETag": f'"{hashlib.md5(v).hexdigest()}"', "Size": len(v)}
                                    for k, v in sorted(bucket.objects.items()) if k.startswith(Prefix)]}
        return P()

    def get_object(self, Bucket, Key):
        if Key not in self.objects:
            e = Exception("missing")
            e.response = {"Error": {"Code": "NoSuchKey"}}
            raise e
        return {"Body": io.BytesIO(self.objects[Key])}

    def upload_fileobj(self, f, bucket, key, **kw):
        self.objects[key] = f.read()
        self.writes.append(key)

    def delete_object(self, **kw):
        raise AssertionError("site-sync deletes nothing")


def repo(tmp_path) -> Path:
    r = tmp_path / "games"
    (r / "rules").mkdir(parents=True)
    (r / "rules" / "harvest.json").write_text(json.dumps({"publication": "games"}), encoding="utf-8")
    RS.write(r)                                                            # results/games.json, fresh
    ship = r / "pipeline" / "ship"
    (ship / "b1" / "as-shipped").mkdir(parents=True)
    (ship / "b1.json").write_text('{"batch": "b1", "puzzles": []}\n', encoding="utf-8")
    (ship / "b1" / "as-shipped" / "p1.json").write_text('{"pid": "p1"}\n', encoding="utf-8")
    (ship / "b2.json").write_text('{"batch": "b2"}\n', encoding="utf-8")   # a batch the site doesn't have
    return r


def site() -> Bucket:
    return Bucket({"batch/b1/batch.json": b'{"pubid": "games"}', "batch/b1/as-shipped/gone.json": b"{}",
                   "batch/c1/batch.json": b'{"pubid": "collegian"}', "batch/c1/ship.json": b"collegian's",
                   "results/collegian.json": b"{}", "results/nyw.json": b"{}",
                   "results/index.json": json.dumps({"run": ["collegian.json", "nyw.json"], "harvest": []}).encode(),
                   "puzzles/index.json": b"{}"})


def test_a_dry_run_says_what_it_would_send_and_sends_nothing(tmp_path):
    r, s3 = repo(tmp_path), site()
    before = dict(s3.objects)
    res = sitesync.run(r, s3, "b", dry_run=True)
    assert s3.objects == before and s3.writes == [] and res["sent"] is None
    assert [p.key for p in res["puts"]] == ["batch/b1/as-shipped/p1.json", "batch/b1/ship.json", "results/games.json",
                                            "results/index.json"]
    assert res["batches"] == {"b1": True, "b2": False}
    assert res["left"] == ["batch/b1/as-shipped/gone.json"]


def test_it_sends_the_committed_files_merges_the_index_deletes_nothing_and_a_second_run_sends_nothing(tmp_path):
    r, s3 = repo(tmp_path), site()
    res = sitesync.run(r, s3, "b")
    assert sorted(s3.writes) == ["batch/b1/as-shipped/p1.json", "batch/b1/ship.json", "results/games.json", "results/index.json"]
    assert all(k.startswith(("results/", "batch/b1/")) for k in s3.writes)
    # byte for byte as committed
    assert s3.objects["batch/b1/ship.json"] == (r / "pipeline" / "ship" / "b1.json").read_bytes()
    assert s3.objects["results/games.json"] == (r / "results" / "games.json").read_bytes()
    # the index keeps the other publication; the stale as-shipped file stays, named
    assert json.loads(s3.objects["results/index.json"]) == {"run": ["collegian.json", "games.json", "nyw.json"], "harvest": []}
    assert "batch/b1/as-shipped/gone.json" in s3.objects and any("left" in x for x in res["says"])
    assert not any(k.startswith("batch/b2/") for k in s3.objects)                   # no batch page: no record
    s3.writes.clear()
    again = sitesync.run(r, s3, "b")
    assert again["puts"] == [] and s3.writes == [] and len(again["same"]) == 4


def test_a_stale_results_record_holds_back_the_results_page_but_not_the_ship_records(tmp_path):
    r, s3 = repo(tmp_path), site()
    f = r / "results" / "games.json"
    d = json.loads(f.read_text(encoding="utf-8"))
    d["whole"]["puzzles"] = 99                                                      # not what the repo's folders say
    f.write_text(json.dumps(d, indent=1) + "\n", encoding="utf-8")
    assert sitesync.stale_results(r) == ["results/games.json"]
    res = sitesync.run(r, s3, "b")                                                  # the results page held back
    assert res["stale"] == ["results/games.json"] and any("out of date" in x for x in res["says"])
    assert sorted(s3.writes) == ["batch/b1/as-shipped/p1.json", "batch/b1/ship.json"]   # the ship records go all the same
    assert json.loads(s3.objects["results/index.json"])["run"] == ["collegian.json", "nyw.json"]
    s3.writes.clear()
    assert [p.key for p in sitesync.run(r, s3, "b", check=False)["puts"]] == ["results/games.json", "results/index.json"]
    RS.write(r)                                                                     # made again: `made` alone is not stale
    f.write_text(json.dumps({**json.loads(f.read_text(encoding="utf-8")), "made": "x"}, indent=1) + "\n", encoding="utf-8")
    assert sitesync.stale_results(r) == []


def test_only_the_publications_own_results_and_batches_are_allowed():
    ok = ["results/games.json", "results/index.json", "results/harvest-games.json", "batch/b1/ship.json",
          "batch/b1/as-shipped/p1.json"]
    no = ["puzzles/index.json", "batch/batches.json", "batch/b9/ship.json", "results/x/y.json", "batch/b1/../b9/x.json",
          "index.html", "results/nyw.json", "results/harvest-nyw.json", "batch/b1/batch.json", "batch/b1/x/y/z.json"]
    assert all(sitesync.allowed(k, "games", {"b1"}) for k in ok)
    assert not any(sitesync.allowed(k, "games", {"b1"}) for k in no)


def test_a_commit_in_one_repo_cannot_overwrite_another_publications_files(tmp_path):
    """blitz #223's review: the repo's own files named what it could write. A ship record named for another
    publication's batch, or a results record of another publication, was sent over that publication's files."""
    r, s3 = repo(tmp_path), site()
    ship = r / "pipeline" / "ship"
    (ship / "c1.json").write_text('{"batch": "c1", "puzzles": []}\n', encoding="utf-8")   # collegian's batch
    res = sitesync.run(r, s3, "b")
    assert res["batches"]["c1"] is False and s3.objects["batch/c1/ship.json"] == b"collegian's"
    assert any("its page on the site is publication 'collegian', not games" in x for x in res["says"])
    (ship / "c1.json").write_text('{"batch": "b1"}\n', encoding="utf-8")                 # a record naming another batch
    with pytest.raises(ValueError, match="must name its own file's batch"):
        sitesync.plan(r, s3, "b")
    (ship / "c1.json").unlink()
    other = json.loads((r / "results" / "games.json").read_text(encoding="utf-8"))
    (r / "results" / "other.json").write_text(json.dumps({**other, "publication": "nyw"}), encoding="utf-8")
    s3.writes.clear()
    with pytest.raises(ValueError, match="refused"):
        sitesync.run(r, s3, "b")
    assert s3.writes == [] and s3.objects["results/nyw.json"] == b"{}"


def test_a_publication_that_is_a_path_writes_nothing(tmp_path):
    from blitz.run.serve import write_results
    r = repo(tmp_path)
    other = json.loads((r / "results" / "games.json").read_text(encoding="utf-8"))
    (r / "results" / "x.json").write_text(json.dumps({**other, "publication": "../../escaped"}), encoding="utf-8")
    out = tmp_path / "a" / "b" / "out"
    with pytest.raises(ValueError, match="plain name"):
        write_results([r], out)
    assert not (tmp_path / "a" / "escaped.json").exists() and not out.exists()
    (r / "rules" / "harvest.json").write_text(json.dumps({"publication": "../x"}), encoding="utf-8")
    with pytest.raises(ValueError, match="plain name"):
        sitesync.publication(r)


def test_the_index_is_made_from_the_bucket_after_the_puts_so_a_run_in_between_is_kept(tmp_path):
    """Two repos syncing at once: each wrote an index merged from what it read, so one could drop the other's new
    name. The index is now made from a listing taken after the puts; a later run of either repo heals it too."""
    r, s3 = repo(tmp_path), site()
    real = s3.upload_fileobj

    def meanwhile(f, bucket, key, **kw):   # collegian's run lands its new harvest file between our plan and our index
        if key == "results/games.json":
            s3.objects["results/harvest-collegian.json"] = b"{}"
        real(f, bucket, key, **kw)
    s3.upload_fileobj = meanwhile
    sitesync.run(r, s3, "b")
    assert json.loads(s3.objects["results/index.json"])["harvest"] == ["harvest-collegian.json"]
    s3.objects["results/index.json"] = json.dumps({"run": ["games.json"], "harvest": []}).encode()   # dropped by a race
    s3.upload_fileobj = real
    sitesync.run(r, s3, "b")                                                         # the next run of any repo heals it
    assert json.loads(s3.objects["results/index.json"]) == {"run": ["collegian.json", "games.json", "nyw.json"],
                                                            "harvest": ["harvest-collegian.json"]}


def test_without_the_secrets_the_command_skips_cleanly_and_prints_no_value(tmp_path, monkeypatch, capsys):
    for k in sitesync.SECRETS:
        monkeypatch.delenv(k, raising=False)
    monkeypatch.setenv("R2_ACCOUNT_ID", "acct-secret-value")
    monkeypatch.setattr(r2, "client", lambda *a: pytest.fail("no client without the secrets"))
    cli.main(["site-sync", str(tmp_path), "--skip-without-secrets"])
    out = capsys.readouterr().out
    assert "skipped" in out and "R2_SECRET_ACCESS_KEY" in out and "acct-secret-value" not in out


def test_the_command_exits_1_on_a_stale_results_record(tmp_path, monkeypatch, capsys):
    r, s3 = repo(tmp_path), site()
    f = r / "results" / "games.json"
    f.write_text(json.dumps({**json.loads(f.read_text(encoding="utf-8")), "batches": ["x"]}, indent=1) + "\n", encoding="utf-8")
    for k in sitesync.SECRETS:
        monkeypatch.setenv(k, "v")
    monkeypatch.setattr(r2, "client", lambda *a: s3)
    with pytest.raises(SystemExit, match="out of date"):
        cli.main(["site-sync", str(r), "--dry-run"])
    assert s3.writes == [] and "would send: batch/b1/ship.json" in capsys.readouterr().out
