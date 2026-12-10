"""Upload a site-files bundle (`blitz puzzle site-files --out <dir>`) to the review site's bucket (R2), merging the
shared index files with what the bucket already lists.

A bundle is made from one batch's folders, so its `puzzles/index.json` lists only those puzzles, and its
`results/index.json` only the publications it was made from. Copied as they are, they would drop every other
puzzle and publication from the site (2026-12-10: the games-1983 upload left 53 of 75 puzzles listed). So:

- `puzzles/index.json`: every entry the bucket lists is kept, and the bundle's entries replace those of the same id.
  `drop` takes entries out (the only way one leaves the index). With `recover`, a folder on the bucket that no index
  lists (one an earlier overwrite dropped) gets its entry back, made from the bucket's own copy of its puzzle.json and
  transcription.xd (serve.row, the same fields the bundle's index has) and marked `recovered` with where it came from:
  it is as current as that copy, so re-upload the folder from its repo to bring it up to date.
- `results/index.json`: the union of the names, per kind (run, harvest).
- Every other file is the bundle's: each `results/<pub>.json` and `harvest-<pub>.json` is a whole publication's
  record, made from its repo, so it replaces the bucket's copy.

Files the bucket has byte for byte are skipped (r2.sync). The merge is read, merge, write: not atomic. Two uploads at
once can lose one's entries, so run one upload at a time (and a dry run on the live bucket first). JSON, .jsonl and .xd go up as no-cache; page images keep a
day's cache.
"""
from __future__ import annotations

import json
from pathlib import Path

from .. import r2
from . import folder as F

TEXT = {".xd": "text/plain; charset=utf-8", ".jsonl": "text/plain; charset=utf-8", ".tsv": "text/plain; charset=utf-8",
        ".json": "application/json"}


def _get(s3, bucket: str, key: str) -> bytes | None:
    """The object's bytes, or None when the key is missing. Only a missing key is None: any other error (a missing
    bucket, no access) is raised, never read as an empty index that the upload would then overwrite."""
    try:
        return s3.get_object(Bucket=bucket, Key=key)["Body"].read()
    except Exception as e:   # boto3 raises its own class per client: go by the error code it carries
        code = ((getattr(e, "response", None) or {}).get("Error") or {}).get("Code") or type(e).__name__
        if code == "NoSuchKey":
            return None
        raise


def merge_puzzles(ours: dict, theirs: dict | None, drop: set[str] = frozenset()) -> tuple[dict, int]:
    """The bucket's index with the bundle's entries in place of the same ids, less `drop`. (merged index, entries kept)."""
    mine = {p["id"] for p in ours.get("puzzles", [])}
    kept = [p for p in (theirs or {}).get("puzzles", []) if p.get("id") not in mine and p.get("id") not in drop]
    return {**ours, "puzzles": sorted(kept + list(ours.get("puzzles", [])), key=lambda p: p["id"])}, len(kept)


def merge_results(ours: dict, theirs: dict | None) -> dict:
    theirs = theirs or {}
    return {k: sorted(set(ours.get(k, [])) | set(theirs.get(k, []))) for k in sorted(set(ours) | set(theirs))}


def recovered(s3, bucket: str, listed: set[str], remote: dict) -> list[dict]:
    """Index entries for the bucket's puzzle folders that no index lists, made from the bucket's own files."""
    from .serve import row
    pids = sorted({k.split("/")[1] for k in remote if k.startswith("puzzles/") and k.endswith("/puzzle.json")
                   and k.count("/") == 2} - listed)
    out = []
    for pid in pids:
        p = json.loads(_get(s3, bucket, f"puzzles/{pid}/puzzle.json") or b"{}")
        t = _get(s3, bucket, f"puzzles/{pid}/transcription.xd")
        have = {k[len(f"puzzles/{pid}/"):] for k in remote if k.startswith(f"puzzles/{pid}/")}
        out.append({**row(pid, p, t.decode("utf-8") if t is not None else None, have),
                    "recovered": f"made {F.now()} by site-upload from the bucket's copy of puzzles/{pid}/ (no index listed it)"})
    return out


def upload(root: Path, s3, bucket: str, force: bool = False, dry_run: bool = False, recover: bool = False,
           drop: tuple[str, ...] = ()) -> dict:
    """Upload the bundle at root, the two index files merged with the bucket's (module doc). Writes nothing in root.
    recover: give back entries to folders on the bucket that no index lists; drop: ids to take out of the index."""
    root = Path(root)
    remote = {}
    for pre in ("puzzles/", "results/"):
        remote |= r2.listing(s3, bucket, pre)
    bodies, says = {}, []
    pi = root / "puzzles" / "index.json"
    if pi.exists():
        ours = json.loads(pi.read_text(encoding="utf-8"))
        theirs = json.loads(_get(s3, bucket, "puzzles/index.json") or b"null")
        gone = set(drop)
        mine = {p["id"] for p in ours.get("puzzles", [])}
        if gone & mine:
            raise ValueError(f"--drop names puzzles the bundle itself lists: {', '.join(sorted(gone & mine))}")
        merged, kept = merge_puzzles(ours, theirs, gone)
        back = recovered(s3, bucket, {p["id"] for p in merged["puzzles"]} | gone, remote) if recover else []
        merged["puzzles"] = sorted(merged["puzzles"] + back, key=lambda p: p["id"])
        merged["made"] = F.now()
        bodies["puzzles/index.json"] = json.dumps(merged, indent=1, ensure_ascii=False).encode("utf-8") + b"\n"
        was = {p.get("id") for p in (theirs or {}).get("puzzles", [])}
        says.append(f"puzzles/index.json: {len(mine)} from the bundle, {kept} kept from the bucket"
                    + (f", {len(gone & was)} dropped ({', '.join(sorted(gone & was))})" if gone & was else "")
                    + (f", {len(back)} recovered from folders on the bucket that no index listed" if back else "")
                    + f": {len(merged['puzzles'])} in all")
        says += [f"  recovered (as current as the bucket's copy): {p['id']} {p.get('state')}" for p in back]
    ri = root / "results" / "index.json"
    if ri.exists():
        merged = merge_results(json.loads(ri.read_text(encoding="utf-8")),
                               json.loads(_get(s3, bucket, "results/index.json") or b"null"))
        bodies["results/index.json"] = json.dumps(merged, indent=1).encode("utf-8") + b"\n"
        says.append(f"results/index.json: {merged}")
    puts = []
    for f in sorted(p for p in root.rglob("*") if p.is_file()):
        key = f.relative_to(root).as_posix()
        if key.split("/", 1)[0] not in ("puzzles", "results"):
            continue
        cache = "public, max-age=86400" if f.suffix in (".jpg", ".png") else "no-cache"
        puts.append(r2.Put(key, src=None if key in bodies else f, body=bodies.get(key), cache=cache, type=TEXT.get(f.suffix, "")))
    if dry_run:
        return {"says": says, "files": len(puts), "on_bucket": sum(p.key in remote for p in puts), "uploaded": None}
    res = r2.sync(s3, bucket, puts, remote, force=force)
    return {"says": says, "files": len(puts), "summary": r2.summary(res), "uploaded": res["uploaded"]}


def main(root: Path, force: bool = False, dry_run: bool = False, recover: bool = False, drop: tuple[str, ...] = ()) -> dict:
    from ..site import _env
    account, key_id, secret, bucket = _env("R2_ACCOUNT_ID", "R2_ACCESS_KEY_ID", "R2_SECRET_ACCESS_KEY", "R2_BUCKET")
    return upload(root, r2.client(account, key_id, secret), bucket, force=force, dry_run=dry_run, recover=recover, drop=drop)
