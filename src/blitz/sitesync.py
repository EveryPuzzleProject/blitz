"""blitz site-sync: put what a publication repo's main says on the review site, as it is committed.

The publication repos' status pages rebuild on every push to main (their .github/workflows/pages.yml). The review
site's results page and a batch's ship record reached the site only when someone ran the upload by hand. This is the
upload a workflow runs on a push to main (MAINTAINING.md, "The review site on merge"):

- **The results page**: the repo's committed `results/<pub>.json` (`blitz puzzle results`) and its harvest results
  (`harvest/results.json` with its confirmations: `harvest-<pub>.json`), copied as `blitz puzzle site-files` copies
  them (serve.write_results), and `results/index.json`, rebuilt after the puts from a listing of the bucket's
  `results/` (index_from), so two repos syncing at once can't drop each other's names for long: any later run of
  any repo writes the whole index again. Nothing is computed that the repo doesn't record: a committed
  `results/<pub>.json` that `blitz puzzle results` would now write differently (its `made` aside) is out of date:
  site-sync sends none of the results page's files then (stale_results), rather than make data that isn't in the
  repo, sends the ship records all the same, and the command exits 1 so the run shows it.
- **Each batch's ship record**: the committed `pipeline/ship/<batch>.json` and its `pipeline/ship/<batch>/as-shipped/`
  files, byte for byte, to `batch/<batch>/ship.json` and `batch/<batch>/as-shipped/<pid>.json`. They are the
  documents `blitz ship --publish` sends (ship.write_record writes ship.record(p) and its public as-shipped files),
  so no proof packet is needed and nothing is planned again. Only a batch the site already has (its
  `batch/<batch>/batch.json`) gets one: a record with no batch page beside it would be read by nobody.

Safety: every key is tied to the repo's own publication, its rules/harvest.json `publication` (`<pub>`), never to
what its other files say: only `results/<pub>.json`, `results/harvest-<pub>.json` and `results/index.json`, and
`batch/<batch>/...` for a batch whose page on the site is the publication's (`batch.json` `pubid` is `<pub>`) and
whose committed record names itself (`batch` is its file's name). A committed results record of another
publication is refused (blitz #223's review: a wrong commit in one repo must not overwrite another's files).
`allowed` checks every key before anything is sent; nothing is ever deleted. An as-shipped file on the bucket of a puzzle the committed record
no longer counts is left and named (`blitz ship --publish` removes those). Files the bucket has byte for byte are
skipped (r2.unchanged), so a second run sends nothing. `--dry-run` reads the bucket and says what would be sent.
"""
from __future__ import annotations

import json
import re
import tempfile
from pathlib import Path

from . import r2

SECRETS = ("R2_ACCOUNT_ID", "R2_ACCESS_KEY_ID", "R2_SECRET_ACCESS_KEY", "R2_BUCKET")
AS_SHIPPED = "as-shipped"
TYPE = "application/json"
NAME = re.compile(r"^[a-z0-9][a-z0-9_-]*$")   # a publication id: a plain name, never a path


def publication(repo: Path) -> str:
    """The repo's own publication id, from its rules/harvest.json: the one name site-sync may write under."""
    f = Path(repo) / "rules" / "harvest.json"
    pub = json.loads(f.read_text(encoding="utf-8")).get("publication", "") if f.exists() else ""
    if not NAME.match(pub or ""):
        raise ValueError(f"{f}: no publication id site-sync can use (a plain name): {pub!r}")
    return pub


def index_from(keys) -> dict:
    """results/index.json from the names on the bucket under results/: harvest-*.json the harvest results, the rest
    the run results (index.json itself aside)."""
    names = sorted({k[len("results/"):] for k in keys if k.startswith("results/") and k.endswith(".json")} - {"index.json"})
    return {"run": [n for n in names if not n.startswith("harvest-")], "harvest": [n for n in names if n.startswith("harvest-")]}


def index_body(idx: dict) -> bytes:
    return json.dumps(idx, indent=1).encode("utf-8") + b"\n"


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


def results_files(repo: Path, pub: str) -> dict[str, bytes]:
    """{key: bytes} of the results page's files but the index, as site-files makes them: only the publication's own
    (results/<pub>.json, results/harvest-<pub>.json); a record of another publication in the repo is refused."""
    from .run.serve import write_results
    with tempfile.TemporaryDirectory() as td:
        write_results([Path(repo)], Path(td))
        files = {f"results/{f.name}": f.read_bytes() for f in sorted(Path(td).glob("*.json")) if f.name != "index.json"}
    other = sorted(k for k in files if k not in (f"results/{pub}.json", f"results/harvest-{pub}.json"))
    if other:
        raise ValueError(f"the repo's publication is {pub}, but its results make {', '.join(other)}: refused")
    return files


def ship_files(repo: Path) -> dict[str, dict[str, bytes]]:
    """{batch: {key: bytes}}: each committed ship record and its as-shipped files, as committed. A record whose own
    `batch` is not its file's name is refused."""
    out = {}
    for f in sorted((Path(repo) / "pipeline" / "ship").glob("*.json")):
        b = f.stem
        named = json.loads(f.read_text(encoding="utf-8")).get("batch")
        if named != b or not NAME.match(b):
            raise ValueError(f"pipeline/ship/{f.name} names batch {named!r}: a record must name its own file's batch")
        files = {f"batch/{b}/ship.json": f.read_bytes()}
        for d in sorted((f.parent / b / AS_SHIPPED).glob("*.json")):
            files[f"batch/{b}/{AS_SHIPPED}/{d.name}"] = d.read_bytes()
        out[b] = files
    return out


def allowed(key: str, pub: str, batches) -> bool:
    """Whether site-sync may write this key: the publication's own results files and the index, or a file under
    batch/<batch>/ for one of its batches (those the site says are the publication's: plan)."""
    if key in (f"results/{pub}.json", f"results/harvest-{pub}.json", "results/index.json"):
        return True
    parts = key.split("/")
    return (len(parts) in (3, 4) and parts[0] == "batch" and parts[1] in batches and ".." not in parts
            and (parts[2:] == ["ship.json"] or (parts[2] == AS_SHIPPED and len(parts) == 4)))


def plan(repo: Path, s3, bucket: str, check: bool = True) -> dict:
    """What a sync would do, reading the bucket and writing nothing: {puts: [r2.Put] to send, same: [keys] the bucket
    has byte for byte, batches: {batch: on site?}, left: [as-shipped keys on the bucket no committed record names],
    stale: [results records out of date], says: [lines]}. check: hold the results page's files back when a committed
    results record is out of date (stale_results)."""
    from .run.upload import _get
    repo = Path(repo)
    pub = publication(repo)
    says = []
    stale = stale_results(repo) if check else []
    if stale:
        says.append(f"{', '.join(stale)} is out of date with the repo: the results page is not sent. Run `blitz puzzle "
                    f"results {repo.name}` and commit it (site-sync sends only what the repo records)")
        files = {}
    else:
        files = results_files(repo, pub)
    remote = r2.listing(s3, bucket, "results/")
    if files:   # the index as it will stand once these are on the bucket (run writes it again after the puts)
        idx = index_from(set(remote) | set(files))
        files["results/index.json"] = index_body(idx)
        says.append(f"results/index.json: {idx}")
    ships = ship_files(repo)
    on_site, left = {}, []
    for b, fs in ships.items():
        have = r2.listing(s3, bucket, f"batch/{b}/")
        page = json.loads(_get(s3, bucket, f"batch/{b}/batch.json") or b"null") if f"batch/{b}/batch.json" in have else None
        on_site[b] = isinstance(page, dict) and page.get("pubid") == pub
        if page is None:
            says.append(f"batch {b}: not on the site (no batch/{b}/batch.json): its ship record is not sent")
            continue
        if not on_site[b]:
            says.append(f"batch {b}: its page on the site is publication {page.get('pubid') if isinstance(page, dict) else '?'!r}, "
                        f"not {pub}: its ship record is not sent")
            continue
        remote |= have
        files |= fs
        left += sorted(k for k in have if k.startswith(f"batch/{b}/{AS_SHIPPED}/") and k not in fs)
    bad = [k for k in files if not allowed(k, pub, [b for b, ok in on_site.items() if ok])]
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
    """plan(), then send its puts unless dry_run. Adds sent: [keys] (None on a dry run). The index goes last, made
    again from a listing taken after the other puts, so a run of another repo in between is in it."""
    p = plan(repo, s3, bucket, check)
    if dry_run:
        return {**p, "sent": None}
    rest = [x for x in p["puts"] if x.key != "results/index.json"]
    sent = r2.sync(s3, bucket, rest, {}, force=True)["uploaded"] if rest else []   # plan compared them already
    if any(x.key.startswith("results/") for x in p["puts"]) or "results/index.json" in p["same"]:
        now = r2.listing(s3, bucket, "results/")
        body = index_body(index_from(now))
        if not r2.unchanged(body, now.get("results/index.json")):
            sent += r2.sync(s3, bucket, [r2.Put("results/index.json", body=body, cache="no-cache", type=TYPE)], {},
                            force=True)["uploaded"]
    return {**p, "sent": sent}
