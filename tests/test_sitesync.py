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
    return Bucket({"batch/b1/batch.json": b"{}", "batch/b1/as-shipped/gone.json": b"{}",
                   "results/index.json": json.dumps({"run": ["collegian.json"], "harvest": []}).encode(),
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
    assert json.loads(s3.objects["results/index.json"])["run"] == ["collegian.json", "games.json"]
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
    assert json.loads(s3.objects["results/index.json"])["run"] == ["collegian.json"]
    s3.writes.clear()
    assert [p.key for p in sitesync.run(r, s3, "b", check=False)["puts"]] == ["results/games.json", "results/index.json"]
    RS.write(r)                                                                     # made again: `made` alone is not stale
    f.write_text(json.dumps({**json.loads(f.read_text(encoding="utf-8")), "made": "x"}, indent=1) + "\n", encoding="utf-8")
    assert sitesync.stale_results(r) == []


def test_only_results_and_the_repos_batches_are_allowed():
    ok = ["results/games.json", "results/index.json", "results/harvest-games.json", "batch/b1/ship.json",
          "batch/b1/as-shipped/p1.json"]
    no = ["puzzles/index.json", "batch/batches.json", "batch/b9/ship.json", "results/x/y.json", "batch/b1/../b9/x.json",
          "index.html"]
    assert all(sitesync.allowed(k, {"b1"}) for k in ok)
    assert not any(sitesync.allowed(k, {"b1"}) for k in no)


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
