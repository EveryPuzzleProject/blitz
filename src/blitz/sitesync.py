"""blitz site-sync: put what a publication repo's main says on the review site, as it is committed.

The publication repos' status pages rebuild on every push to main (their .github/workflows/pages.yml). The review
site's results page and a batch's ship record reached the site only when someone ran the upload by hand. This is the
upload a workflow runs on a push to main (MAINTAINING.md, "The review site on merge"):

- **The results page**: the repo's committed `results/<pub>.json` (`blitz puzzle results`) and its harvest results
  (`harvest/results.json` with its confirmations: `harvest-<pub>.json`), copied as `blitz puzzle site-files` copies
  them (serve.write_results), and `results/index.json` merged with the bucket's (upload.merge_results: a union of
  names, so no other publication is dropped). Nothing is computed that the repo doesn't record: a committed
  `results/<pub>.json` that `blitz puzzle results` would now write differently (its `made` aside) is out of date:
  site-sync sends none of the results page's files then (stale_results), rather than make data that isn't in the
  repo, sends the ship records all the same, and the command exits 1 so the run shows it.
- **Each batch's ship record**: the committed `pipeline/ship/<batch>.json` and its `pipeline/ship/<batch>/as-shipped/`
  files, byte for byte, to `batch/<batch>/ship.json` and `batch/<batch>/as-shipped/<pid>.json`. They are the
  documents `blitz ship --publish` sends (ship.write_record writes ship.record(p) and its public as-shipped files),
  so no proof packet is needed and nothing is planned again. Only a batch the site already has (its
  `batch/<batch>/batch.json`) gets one: a record with no batch page beside it would be read by nobody.

Safety: only keys under `results/` and `batch/<batch>/` (a batch the repo records) are written (`allowed`, checked
before anything is sent); nothing is ever deleted. An as-shipped file on the bucket of a puzzle the committed record
no longer counts is left and named (`blitz ship --publish` removes those). Files the bucket has byte for byte are
skipped (r2.unchanged), so a second run sends nothing. `--dry-run` reads the bucket and says what would be sent.
"""
from __future__ import annotations

import json
import tempfile
from pathlib import Path

from . import r2

SECRETS = ("R2_ACCOUNT_ID", "R2_ACCESS_KEY_ID", "R2_SECRET_ACCESS_KEY", "R2_BUCKET")
AS_SHIPPED = "as-shipped"
TYPE = "application/json"


def stale_results(repo: Path) -> list[str]:
    """The committed results/<pub>.json files that `blitz puzzle results` would write differently now (`made` aside):
    the repo's record is out of date with its own folders. [] when it has none."""
    from .run import results as RS
    repo = Path(repo)
    if not (repo / "results").is_dir() or not any((repo / "results").glob("*.json")):
        return []
    now = RS.make(repo)
    f = repo / "results" / f"{now['publication']}.json"
    if not f.exists():
        return [f"results/{f.name} (not committed)"]
    was = json.loads(f.read_text(encoding="utf-8"))
    drop = lambda d: {k: v for k, v in d.items() if k != "made"}
    return [] if drop(was) == drop(now) else [f"results/{f.name}"]


def results_files(repo: Path) -> tuple[dict[str, bytes], dict]:
    """({key: bytes} of the results page's files but the index, the repo's index entries), as site-files makes them."""
    from .run.serve import write_results
    with tempfile.TemporaryDirectory() as td:
        idx = write_results([Path(repo)], Path(td))
        files = {f"results/{f.name}": f.read_bytes() for f in sorted(Path(td).glob("*.json")) if f.name != "index.json"}
    return files, idx


def ship_files(repo: Path) -> dict[str, dict[str, bytes]]:
    """{batch: {key: bytes}}: each committed ship record and its as-shipped files, as committed."""
    out = {}
    for f in sorted((Path(repo) / "pipeline" / "ship").glob("*.json")):
        b = f.stem
        files = {f"batch/{b}/ship.json": f.read_bytes()}
        for d in sorted((f.parent / b / AS_SHIPPED).glob("*.json")):
            files[f"batch/{b}/{AS_SHIPPED}/{d.name}"] = d.read_bytes()
        out[b] = files
    return out


def allowed(key: str, batches) -> bool:
    """Whether site-sync may write this key: under results/, or under batch/<batch>/ for a batch the repo records."""
    if key.startswith("results/") and "/" not in key[len("results/"):] and key.endswith(".json"):
        return True
    parts = key.split("/")
    return len(parts) >= 3 and parts[0] == "batch" and parts[1] in batches and ".." not in parts


def plan(repo: Path, s3, bucket: str, check: bool = True) -> dict:
    """What a sync would do, reading the bucket and writing nothing: {puts: [r2.Put] to send, same: [keys] the bucket
    has byte for byte, batches: {batch: on site?}, left: [as-shipped keys on the bucket no committed record names],
    stale: [results records out of date], says: [lines]}. check: hold the results page's files back when a committed
    results record is out of date (stale_results)."""
    from .run.upload import _get, merge_results
    repo = Path(repo)
    says = []
    stale = stale_results(repo) if check else []
    if stale:
        says.append(f"{', '.join(stale)} is out of date with the repo: the results page is not sent. Run `blitz puzzle "
                    f"results {repo.name}` and commit it (site-sync sends only what the repo records)")
        files, idx = {}, {}
    else:
        files, idx = results_files(repo)
    remote = r2.listing(s3, bucket, "results/") if (files or any(idx.values())) else {}
    if any(idx.values()):
        theirs = json.loads(_get(s3, bucket, "results/index.json") or b"null")
        merged = merge_results(idx, theirs)
        files["results/index.json"] = json.dumps(merged, indent=1).encode("utf-8") + b"\n"
        says.append(f"results/index.json: {merged}")
    ships = ship_files(repo)
    on_site, left = {}, []
    for b, fs in ships.items():
        have = r2.listing(s3, bucket, f"batch/{b}/")
        on_site[b] = f"batch/{b}/batch.json" in have
        if not on_site[b]:
            says.append(f"batch {b}: not on the site (no batch/{b}/batch.json): its ship record is not sent")
            continue
        remote |= have
        files |= fs
        left += sorted(k for k in have if k.startswith(f"batch/{b}/{AS_SHIPPED}/") and k not in fs)
    bad = [k for k in files if not allowed(k, ships)]
    if bad:
        raise ValueError(f"site-sync writes only results/ and batch/<batch>/: refused {', '.join(bad)}")
    puts, same = [], []
    for key, body in sorted(files.items()):
        if r2.unchanged(body, remote.get(key)):
            same.append(key)
        else:
            puts.append(r2.Put(key, body=body, cache="no-cache", type=TYPE))
    if left:
        says.append(f"{len(left)} as-shipped file(s) on the site of puzzles the committed record no longer counts: left "
                    "(site-sync deletes nothing; `blitz ship --publish` removes them)")
        says += [f"  left: {k}" for k in left]
    return {"puts": puts, "same": same, "batches": on_site, "left": left, "stale": stale, "says": says}


def run(repo: Path, s3, bucket: str, dry_run: bool = False, check: bool = True) -> dict:
    """plan(), then send its puts unless dry_run. Adds sent: [keys] (None on a dry run)."""
    p = plan(repo, s3, bucket, check)
    if dry_run or not p["puts"]:
        return {**p, "sent": None if dry_run else []}
    res = r2.sync(s3, bucket, p["puts"], {}, force=True)   # plan compared them with the bucket already
    return {**p, "sent": res["uploaded"]}
