"""Uploading to the site's bucket: what's skipped, what's sent, and the watch's address."""

import hashlib
import threading

from blitz import r2
from blitz.sitebatch import watch_url


class FakeBucket:
    """An S3 client over a dict: list_objects_v2 pages and single-part ETags (the MD5), as R2 does."""

    def __init__(self, page_size=2):
        self.objects: dict[str, bytes] = {}
        self.sent: list[str] = []
        self.page_size = page_size
        self.lock = threading.Lock()
        self.etag_override: dict[str, str] = {}

    def upload_fileobj(self, f, bucket, key, Config=None, ExtraArgs=None):
        with self.lock:
            self.objects[key] = f.read()
            self.sent.append(key)

    def get_paginator(self, name):
        assert name == "list_objects_v2"
        bucket = self

        class P:
            def paginate(self, Bucket, Prefix):
                keys = sorted(k for k in bucket.objects if k.startswith(Prefix))
                for i in range(0, max(len(keys), 1), bucket.page_size):
                    chunk = keys[i:i + bucket.page_size]
                    yield {"Contents": [{"Key": k, "Size": len(bucket.objects[k]),
                                         "ETag": '"%s"' % bucket.etag_override.get(k, hashlib.md5(bucket.objects[k]).hexdigest())}
                                        for k in chunk]} if chunk else {}
        return P()


def test_unchanged_needs_same_size_and_md5():
    data = b"hello"
    md5 = hashlib.md5(data).hexdigest()
    assert r2.unchanged(data, (md5, 5))
    assert r2.unchanged(data, (md5.upper(), 5))
    assert not r2.unchanged(data, None)  # not on the bucket
    assert not r2.unchanged(data, (md5, 6))  # size differs
    assert not r2.unchanged(b"hellO", (md5, 5))  # same size, other bytes
    assert not r2.unchanged(data, (md5 + "-2", 5))  # a multipart ETag isn't an MD5: upload again


def test_listing_reads_every_page():
    b = FakeBucket(page_size=2)
    for i in range(5):
        b.objects[f"x/{i}"] = bytes([i])
    b.objects["y/0"] = b"other prefix"
    got = r2.listing(b, "bucket", "x/")
    assert sorted(got) == [f"x/{i}" for i in range(5)]
    assert got["x/3"] == (hashlib.md5(bytes([3])).hexdigest(), 1)


def test_sync_skips_what_the_bucket_has_and_says_so(tmp_path):
    b = FakeBucket()
    (tmp_path / "a.json").write_bytes(b'{"a": 1}')
    (tmp_path / "b.png").write_bytes(b"png")
    puts = [r2.Put("p/a.json", src=tmp_path / "a.json", cache="no-cache"), r2.Put("p/b.png", src=tmp_path / "b.png"),
            r2.Put("p/thumb.png", body=b"thumb", type="image/png")]
    first = r2.sync(b, "bucket", puts, r2.listing(b, "bucket", "p/"))
    assert sorted(first["uploaded"]) == ["p/a.json", "p/b.png", "p/thumb.png"] and first["skipped"] == []
    assert first["bytes"] == 8 + 3 + 5
    # nothing changed: nothing sent
    b.sent.clear()
    again = r2.sync(b, "bucket", puts, r2.listing(b, "bucket", "p/"))
    assert again["uploaded"] == [] and sorted(again["skipped"]) == ["p/a.json", "p/b.png", "p/thumb.png"]
    assert b.sent == [] and again["bytes"] == 0
    assert "uploaded 0 files" in r2.summary(again) and "skipped 3" in r2.summary(again)
    # one file changed, one object on the bucket has a multipart ETag: just those two go up
    (tmp_path / "a.json").write_bytes(b'{"a": 2}')
    b.etag_override["p/b.png"] = "abc-3"
    third = r2.sync(b, "bucket", puts, r2.listing(b, "bucket", "p/"))
    assert sorted(third["uploaded"]) == ["p/a.json", "p/b.png"] and third["skipped"] == ["p/thumb.png"]
    assert b.objects["p/a.json"] == b'{"a": 2}'
    # force: all of them
    forced = r2.sync(b, "bucket", puts, r2.listing(b, "bucket", "p/"), force=True)
    assert len(forced["uploaded"]) == 3 and forced["skipped"] == []


def test_sync_runs_in_parallel(tmp_path):
    """Uploads overlap: with 8 workers, 8 uploads that each wait for the others all get in at once."""
    gate = threading.Barrier(8, timeout=5)

    class Slow(FakeBucket):
        def upload_fileobj(self, f, bucket, key, Config=None, ExtraArgs=None):
            gate.wait()  # times out (BrokenBarrierError) if the uploads ran one at a time
            super().upload_fileobj(f, bucket, key, Config, ExtraArgs)

    b = Slow()
    res = r2.sync(b, "bucket", [r2.Put(f"k/{i}", body=bytes([i])) for i in range(8)], {}, workers=8)
    assert len(res["uploaded"]) == 8


def test_watch_url_never_says_localhost():
    assert watch_url("http://localhost:8772") == "http://127.0.0.1:8772"
    assert watch_url("http://LOCALHOST:8766/") == "http://127.0.0.1:8766"
    assert watch_url("http://localhost") == "http://127.0.0.1"
    assert watch_url("http://127.0.0.1:8772") == "http://127.0.0.1:8772"
    assert watch_url("http://[::1]:8772") == "http://[::1]:8772"  # asked for IPv6 by name: left alone
    assert watch_url("https://watch.example:8443/x") == "https://watch.example:8443/x"


class _Body:
    def __init__(self, b):
        self.b = b

    def read(self):
        return self.b


class NoSuchKey(Exception):
    """As boto3's client error for a missing key: its response carries the code."""
    response = {"Error": {"Code": "NoSuchKey"}}


class NoSuchBucket(Exception):
    response = {"Error": {"Code": "NoSuchBucket", "Message": "404"}}


class IndexBucket(FakeBucket):
    gone = False

    def get_object(self, Bucket, Key):
        if self.gone:
            raise NoSuchBucket("404 Not Found")
        if Key not in self.objects:
            raise NoSuchKey(Key)
        return {"Body": _Body(self.objects[Key])}


def test_site_upload_merges_the_index_files_with_the_bucket(tmp_path):
    """A bundle's index lists only its own puzzles: the upload keeps every other entry the bucket lists, recovers a
    folder an earlier overwrite dropped, and unions results/index.json (2026-12-10: 53 of 75 listed after an upload)."""
    import json
    from blitz.run import upload as U
    s3 = IndexBucket(page_size=3)
    j = lambda x: json.dumps(x).encode()
    s3.objects["puzzles/index.json"] = j({"format": "puzzle-index/1", "puzzles": [
        {"id": "games1980-01-01-L1", "title": "Old"}, {"id": "games1983-01-01-L1", "title": "stale"}]})
    # a folder on the bucket that no index lists any more
    s3.objects["puzzles/games1981-01-01-L9/puzzle.json"] = j({"publication": "games", "issue": "1981-01-01", "state": "shipped",
                                                             "decision": {"decision": "ship", "grade": "clean"}, "pages": []})
    s3.objects["puzzles/games1981-01-01-L9/transcription.xd"] = b"Title: Lost\n\n\nAB\n\n\nA1. x ~ AB\n"
    s3.objects["puzzles/games1981-01-01-L9/readings/1.xd"] = b"x"
    s3.objects["results/index.json"] = j({"run": ["collegian.json"], "harvest": ["harvest-games.json"]})
    root = tmp_path / "b"
    (root / "puzzles" / "games1983-01-01-L1").mkdir(parents=True)
    (root / "results").mkdir()
    (root / "puzzles" / "index.json").write_text(json.dumps({"format": "puzzle-index/1", "puzzles": [
        {"id": "games1983-01-01-L1", "title": "new"}, {"id": "games1983-01-01-L2", "title": "two"}]}), encoding="utf-8")
    (root / "puzzles" / "games1983-01-01-L1" / "puzzle.json").write_text("{}", encoding="utf-8")
    (root / "results" / "index.json").write_text(json.dumps({"run": ["games.json"], "harvest": ["harvest-games.json"]}), encoding="utf-8")
    (root / "results" / "games.json").write_text("{}", encoding="utf-8")
    dry = U.upload(root, s3, "b", dry_run=True)
    assert dry["uploaded"] is None and "games1983-01-01-L2" not in s3.objects["puzzles/index.json"].decode()
    # without --recover, a folder no index lists stays out
    U.upload(root, s3, "b")
    assert [p["id"] for p in json.loads(s3.objects["puzzles/index.json"])["puzzles"]] == [
        "games1980-01-01-L1", "games1983-01-01-L1", "games1983-01-01-L2"]
    res = U.upload(root, s3, "b", recover=True)
    idx = json.loads(s3.objects["puzzles/index.json"])
    assert [p["id"] for p in idx["puzzles"]] == ["games1980-01-01-L1", "games1981-01-01-L9", "games1983-01-01-L1", "games1983-01-01-L2"]
    assert idx["puzzles"][2]["title"] == "new"
    lost = idx["puzzles"][1]
    assert lost["title"] == "Lost" and lost["state"] == "shipped" and lost["files"] == ["puzzle.json", "transcription.xd", "readings/1.xd"]
    assert "bucket's copy" in lost["recovered"] and any("recovered" in x and "games1981-01-01-L9" in x for x in res["says"])
    assert json.loads(s3.objects["results/index.json"]) == {"harvest": ["harvest-games.json"], "run": ["collegian.json", "games.json"]}
    assert "1 recovered" in res["says"][0] and "4 in all" in res["says"][0]
    assert json.loads((root / "puzzles" / "index.json").read_text(encoding="utf-8"))["puzzles"][0]["id"] == "games1983-01-01-L1"  # the bundle is left as it was
    # uploaded again: the merged index stands (nothing listed is lost), the recovered entry stays
    U.upload(root, s3, "b")
    assert len(json.loads(s3.objects["puzzles/index.json"])["puzzles"]) == 4
    # --drop is how an entry leaves; it is not recovered again in the same upload; the bundle's own can't be dropped
    U.upload(root, s3, "b", recover=True, drop=("games1981-01-01-L9",))
    assert "games1981-01-01-L9" not in [p["id"] for p in json.loads(s3.objects["puzzles/index.json"])["puzzles"]]
    import pytest
    with pytest.raises(ValueError):
        U.upload(root, s3, "b", drop=("games1983-01-01-L2",))
    # a missing bucket (not a missing key) is an error, never an empty index to overwrite
    s3.gone = True
    with pytest.raises(NoSuchBucket):
        U.upload(root, s3, "b")
