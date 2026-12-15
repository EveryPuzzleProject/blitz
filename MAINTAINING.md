# Maintaining a publication

How a maintainer (a collaborator on the publication's repo) runs the whole loop:
open puzzles for review, review them, check and merge, import. It is the
volunteer flow ([VOLUNTEER.md](VOLUNTEER.md)) plus the maintainer's steps, with
your own branch in the publication's repo instead of a fork. GAMES is the
example; Judge is the same with `judge` for `games`.

Tested end to end on 2026-10-09 with games1977-09-01
([games#1](https://github.com/EveryPuzzleProject/games/pull/1)).

## Once: the checkouts

Everything works from sibling folders:

```
Projects/
  blitz/          the tools (this repo)
  xword-ocr/      the harvests and caches (harvests/, .cache/), and a checkout of the 1.0 toolset
  xword-ocr-0.x/  a checkout of xword-ocr's branch 0.x: the old pipeline's commands (packets, relink, import)
  games/          the publication's repo: fixes/ (ledger), puzzles.tsv, xd/, reviews/, review-notes.md
  games-scans/    private: page images and harvest state (restored with epp)
  tools/          epp (scans backup/restore)
  blitz-work/     scratch: one folder per puzzle you're reviewing (made by blitz start)
```

Clone `games` from `EveryPuzzleProject/games` (not a fork): then `blitz start`
pushes branches to the repo itself. xword-ocr's harvest for GAMES lives in
`xword-ocr/harvests/games` (`epp scans restore games` rebuilds it on a new machine).

The `xword-ocr` commands on this page (task-packets, volunteer-sync, pr-check, pr-import, relink,
signoff, import-reviews) are the old pipeline's: since xword-ocr 1.0 (design/rethink-slice4.md) they
live only on its branch `0.x`. Make the 0.x checkout once (`git -C xword-ocr worktree add
../xword-ocr-0.x 0.x`) and run them from `xword-ocr/` with its code: `uv run --project
../xword-ocr-0.x xword-ocr ...`, as below. `blitz sync` finds it the same way (`--xword-ocr-0x`, else
`XWORD_OCR_0X`, else `../xword-ocr-0.x`). xword-ocr 1.0 answers an old command with this advice.

## 1. Open puzzles for review

A puzzle can be claimed once its packet is a release asset of the publication's
repo and its row in `puzzles.tsv` names that release.

```
cd xword-ocr
uv run --project ../xword-ocr-0.x xword-ocr task-packets --out harvests/games --dest harvests/games/tasks-<name> <xdid...>   # or --next 40
```

Then `.tar.gz` each puzzle folder (`tar czf <xdid>.tar.gz <xdid>` in the
`--dest` folder), and attach them to a new release of the publication's repo:

```
gh release create games-<name> -R EveryPuzzleProject/games --title "GAMES <name> packets" --notes "..." harvests/games/tasks-<name>/*.tar.gz
```

Set the `packet` column of those rows in `games/puzzles.tsv` to the release tag
and run `uv run --project ../xword-ocr-0.x xword-ocr volunteer-sync --out harvests/games`: their state
becomes `open`. Commit and push `games`.

## 2. Review (as a volunteer would)

```
cd blitz
uv run blitz start 3 games --model claude-fable-5-1
```

This claims the next 3 open puzzles with a draft PR to `EveryPuzzleProject/games`
(a branch in the repo), downloads their packets into `../blitz-work/<xdid>/`, and
writes each `text.md`. It leaves `../games` on that branch.

Review each one, either:

- **With Claude**: in a Claude Code session in `xword-ocr` (which has the
  `xword-reviewer` agent), ask for the review, e.g.:

  > Review games1977-09-01 with the xword-reviewer agent on Fable. Repository root to run
  > commands from: C:/Users/adeja/Projects/blitz. Instructions: `uv run blitz instructions games`.
  > Puzzle folder: C:/Users/adeja/Projects/blitz-work/games1977-09-01. Don't run blitz submit.

  The agent reads `text.md`, makes contact sheets (`blitz sheets`), writes
  `draft.json` and runs `blitz finish`, which writes `review.json`. One puzzle took
  about 75 seconds and 28k tokens.
- **By hand**: `blitz start ... --hand` instead, and use the editor it opens ([HAND.md](HAND.md)).

Optionally watch with `uv run blitz watch`. Then send each review:

```
uv run blitz submit games1977-09-01
```

That commits `reviews/<xdid>/review.json` to the branch, ticks the puzzle in the
PR, and marks the PR ready after the last one. CI on the PR runs blitz's
`tools/check_reviews.py`. When you're done: `git -C ../games checkout main`.

## 3. Check and merge

```
cd xword-ocr
uv run --project ../xword-ocr-0.x xword-ocr pr-check <N> --out harvests/games
```

It fetches the PR's reviews and their scans into `harvests/games/prcheck/pr-<N>/`
and writes `index.html` there. Open it through the `pr-check` preview server
(`http://localhost:8769/games/prcheck/pr-<N>/index.html`). Reject any bad change,
give each puzzle Looks right / Needs work, and download the decisions into that
folder. Then merge the PR on GitHub (or `gh pr merge <N> -R EveryPuzzleProject/games --merge --delete-branch`).

## 4. Import

```
git -C ../games pull
uv run --project ../xword-ocr-0.x xword-ocr pr-import <N> --out harvests/games --decisions harvests/games/prcheck/pr-<N>/decisions.json
uv run --project ../xword-ocr-0.x xword-ocr relink --out harvests/games              # about 10 minutes for GAMES
uv run --project ../xword-ocr-0.x xword-ocr volunteer-sync --out harvests/games      # puzzles.tsv and xd/ in ../games
git -C ../games add -A && git -C ../games commit -m "Import PR <N>" && git -C ../games push
epp scans backup games --publish                          # from ../tools
```

`pr-import` appends the review's changes to `games/fixes/corrections.jsonl` (the
ledger: append-only, the newest change to an item wins), less what you rejected
(to `corrections.rejected.jsonl`), and the reviewer's tool notes to
`tool-notes.jsonl`. Import each PR once. `relink` rebuilds every puzzle from the
OCR plus the ledger; `volunteer-sync` writes each puzzle's state into
`puzzles.tsv` (restored, or needs-person with a reason) and the reviewed
puzzles' `.xd` into `xd/`.

## 5. The review site (optional)

To let helpers proof the reviewed puzzles at blitz.xwordapp.com/review/:

```
cd blitz
uv run --extra site blitz site-publish <folder of reviewed packets> --batch <name>
```

Publishing again is cheap: `site-publish` and `site-publish-batch` list the bucket once, skip every
file it already has byte for byte (local MD5 against R2's ETag), upload the rest 16 at a time, and
print how many went up and how many were skipped. `--force` uploads everything (e.g. after a change
to the files' Content-Type or Cache-Control, which the check doesn't compare).

To bring their proofs back, one command does the whole loop and stops on surprises:

```
uv run --extra site blitz sync games ../xword-ocr/harvests/games/<folder of the packets on the site>
```

Without `--go` it fetches what helpers decided, dry-runs the import and reports what it would
add to the ledger, by who it credits. It stops if one name would get more than 150 lines, if the
folder's own review.json files would be credited (a current-review folder adds none), or if a
review is rejected. With `--go` it imports, relinks, signs off each ready proof of the current
version (xword-ocr 0.x `signoff`: `fixes/signoffs.jsonl` records the xd it produced), runs
volunteer-sync, and checks that only this batch's puzzles' xd files changed. `--commit` commits
the publication's repo. Pushing, rebuilding packets for the changed puzzles and site-publish are
printed as next steps. A sign-off lapses when the puzzle's xd changes later, so readiness always
means "a person said this exact version is ready".

**Puzzles read by hand** (an xd and a boxes file each, no OCR draft): `blitz hand-packets <dir> --pages
<page images> --dest <folder>` makes their proof packets, then `site-publish` as above
(design/hand-read.md). It also writes the batch's ship check (`triage.json` in that folder), so
`blitz ship <pub> --proof <folder> --batch <name>` ships them as below. **Taking a batch off the site** (one replaced by a new reading):
`blitz site-retire-batch <name>` closes its puzzles and drops it from the batch page's list
(`--dry-run` first); helpers' work on it stays in the database, and its files stay in the bucket.

### Shipping a batch

When a batch has been reviewed, `blitz ship` puts the puzzles that pass the ship rule into the
publication's `xd/` and says why each of the others is held (design/ship.md has the rule, its
options and the file formats):

```
uv run --extra site blitz ship games --proof ../xword-ocr/harvests/games-7779/proof/run15-restart --batch games-1977-79
```

Without `--write` it's a dry run. With it: helpers' decisions from the site go into the ledger, the
xd files, `provenance.jsonl`, `gxd-exports.tsv` and `pipeline/ship/<batch>.json` are written.
`--publish` puts the batch's ship record on the site, where the batch page shows Shipped, Ready to
ship and Held with the reason on every card. `blitz ship-export games --dest <folder>` writes the
gxd export as files, with the commands for a merge request; it sends nothing.

**The owner's Ready without the review site** (since 2026-12-14): when he has looked at a puzzle
somewhere he isn't signed in as his review-site account, `blitz proof-ready` records his Ready (or
`--not-ready`) on the packet's current version, and the batch's next `blitz ship` ships by it:

```
uv run blitz proof-ready collegian --packets <run's proof packets> --pid collegian1979-12-04-L001
```

From his own terminal it is his (`<owner> (blitz cli)`). From an agent's shell it is refused
unless it quotes him: add `--owner-said "<his words, verbatim>" --said-on YYYY-MM-DD`, recorded as
`Claude for the owner` with the quote. When his words answer a question ("Yes, publish"), add
`--asked "<the question>"` too, so the record and the pages keep it beside the quote. Without `--write` it's a dry run (design/ship.md, "Who
can give a Ready", for who counts and why).

Every edit ships with its record (design/ship.md, "The record of every edit"). A reviewer's reading
fix is applied and recorded in `provenance.jsonl`. A misprint in a clue or a header stays as
printed in `xd/`; the correction is a proposal in the puzzle's provenance row, and `ship-export`
makes it, writes the note, and lists it in the export's `corrections.tsv`. A misprinted key letter
is corrected in `xd/` with a line under `Answer key corrected:`. The dry run lists every edit
nothing classes ("unclassed <pid> <key> by <reviewer>": no comment on the row, no misprint entry).

- **Held as `edit-unrecorded`** (Broken in the pipeline, stage import): an edit has no whole record
  of what it changed. The card's reason names the key. Usual causes: an edit to a clue or a square
  the packet's xd doesn't have (the packet was rebuilt after the review: review it again on the
  current packet), or a key correction that doesn't say what the key printed (the reviewer's
  record is incomplete: a new review of that puzzle replaces it). Nothing is fixed by hand in `xd/`.
- **Puzzles shipped before the records were kept** have provenance rows without them. To see the
  rows that would add them, then to append them (no xd is touched):

  ```
  uv run --extra site blitz ship games --proof <run's proof packets> --batch <batch> --no-site --backfill-records
  uv run --extra site blitz ship games --proof <run's proof packets> --batch <batch> --no-site --backfill-records --write
  ```

  It can only rebuild a puzzle whose xd in `xd/` is still exactly what the ledger and the packet
  make, and says which it can't.

### Squares to settle

The key squares where two blind readers agree on the printed letter and something else (the AI review, the letter
our xd had, the published edition) says another: the owner settles each on /review/settle/, the print is right, a
misprint corrected to another letter, or can't tell (design/settle-squares.md; formats/settle-squares.md). For a
run's packets:

```
uv run blitz settle-squares build collegian --packets <run's proof packets> --batch collegian-1976-81
uv run blitz settle-squares serve --list <packets>/settle-squares.json --packets <run's proof packets>
```

`serve` is the page on http://localhost:8766/ over the packets as they are, with a local file for the answers: to
look, or to change the page (an edit to src/blitz/settle.html shows on reload). On the site (once
site/schema-12-square-calls.sql has been run): `uv run --extra site blitz settle-squares publish --list <list>
--packets <packets> --write`, `blitz site-build`, and the page is `/review/settle/?pub=<pub>&batch=<batch>`. The
answers come into the ledger, dry run first:

```
uv run --extra site blitz settle-squares take-in collegian --list <list>
uv run --extra site blitz settle-squares take-in collegian --list <list> --write
```

The owner's answer is the one that settles a square (as for a Ready); a helper's shows beside it. Applying the
answers to the packets and re-shipping is the next slice: until then they are recorded, and nothing ships by them.

### Working on the site's pages

To change the proof page or the batch page (`src/blitz/proof.html`, `batch.html`) and see each edit
in seconds, run the site locally over a copy of real data:

```
uv run python tools/review_dev.py --data <folder> [--port 8795]
```

Each packet's `checks.json` (what the checks found: the ship check's findings, triage's doubts, the
text step's notes, gxd's key near misses, keyed by the page's rows) is written by xword-ocr's
`triage --proof`, or `proof-checks --out <harvest> --run <run> [--dest <copy>]` for packets copied
here; the proof page opens with it, and `site-publish` uploads it with the packet.

It serves the pages as the site does (the volunteer's view, no `site-build`), reloads the open tab
whenever either file is saved, and stands in for Supabase: Ready, Not ready, edits and comments are
kept in `<folder>/db/`, never on the real site. `<folder>` holds `packets/` (proof packets, copied
once from a harvest's `proof/<run>/`, with its `dropped.json`) and `files/batch/` (a batch snapshot:
`batches.json` and `<name>/`, from `site-publish-batch --dry-run` or the published copy). Open
`http://localhost:8795/review/batch/`. When the pages are right, `blitz site-build` and commit
`docs/review/` as usual.

### Key squares

The quickest way for people to help: one doubtful answer-key letter at a time, at
blitz.xwordapp.com/review/squares/ (see site/README.md). For a folder of current-review packets:

```
uv run blitz key-squares <folder> --pub games            # the flag list: OCR-unsure letters and the word check
uv run --extra site blitz site-publish <folder> --squares-only
```

Bring the answers back with the rest of the site's work, and read the dry run before the real one:

```
uv run --extra site blitz site-import -o ../blitz-work/site-decisions.json
cd ../xword-ocr
uv run --project ../xword-ocr-0.x xword-ocr import-reviews <folder> --pubid games --by "..." --decisions ../blitz-work/site-decisions.json --dry-run
```

The dry run ends with what it would append, by who it credits: key-square answers show as
`<names> (key-squares page): confirm cell` / `correct cell` / `confirm check`. Then run it without
`--dry-run`, relink and sync as in step 4, rebuild the packets, and run `blitz key-squares` and
`site-publish --squares-only` again: settled cards drop off the page.

## Large batches without PRs

For tens or hundreds of puzzles at once, the maintainer can skip claims and PRs:
`task-packets` into a batch folder, run several `xword-reviewer` agents on it,
then `import-reviews`. See "Importing a large reviewed set" in xword-ocr 0.x's
`docs/review-runbook.md` (branch `0.x`) (that's how Judge's 298 went in on 2026-10-09). The
PR flow above is the one volunteers use, and the one to keep exercised.

## Running issues through the run: `blitz drive` (design/run-driver.md)

One command runs a year or an issue range: harvest, the map agents, count and pairing, two blind readers per
puzzle, compare/trace/checks/decide, adjudication, and (when named) ship and results. It launches no model:
at each model stage it lists the ready tasks in `runs/drive/<batch>-ready.json` and stops. Start them as Agent
subagents, at most 4 at a time, each with its prompt, then run the same command again; it collects their outputs and
measures each task's usage from its subagent's transcript. (Not `claude -p`: that bills pay-as-you-go credits.) It
resumes from disk, so after any stop run the same command again. Add the issues' scans to sources.tsv first.

```bash
blitz drive ../games --issues 1986-01-01 1986-02-01 --batch games-1986 --xword-ocr ../xword-ocr-v1.1.1 --device cuda \
  --stages harvest map pair batch read settle adjudicate ship results
```

Read the summary it prints (also `runs/drive/<batch>-<time>.json`) and act on its exceptions. Nothing waits on a chat.

## The puzzle-folder run: ship, results, the site (rethink slice 5)

Puzzles read by the new run (`puzzles/<pid>/` in the publication repo; design/rethink.md) ship from their folder,
one puzzle at a time:

```
blitz puzzle ship ../games/puzzles/<pid> ... [--batch <name>] [--dry-run]
blitz puzzle results ../games
```

`ship` first takes the site's calls in (`--no-calls` skips it; `--calls-file` reads the local stand-in), then ships
each settled folder: `xd/<xdid>.xd`, a `provenance.jsonl` row, and that puzzle's edition and `shipped.tsv` row
(formats/puzzle-folder.md, "Shipping"). A puzzle whose batch's edition is not published yet ships `held:
not-published`; the owner publishes the batch's edition with the button on the results page (or the batch page),
and the next `ship` takes the mark in. `results` writes `results/<pub>.json` for the results page
(formats/batch.md). Add a row to `batches/<name>.cost.tsv` when an operating session ends.

Locally: `blitz puzzle serve ../games/puzzles --harvest ../games` serves the puzzle page, the call and the results
page (calls go to a local file that settles nothing). For the site: `blitz puzzle site-files ../games/puzzles --out
<dir> --harvest ../games`, then `uv run --extra site blitz puzzle site-upload <dir>` (it merges `puzzles/index.json`
and `results/index.json` with what the bucket lists: never copy a bundle up by hand, its index has only its own
puzzles); `blitz site-build`
makes docs/review/puzzle/ and docs/review/results/. The site's calls need site/schema-9-calls.sql and
site/schema-10-audit-marks.sql, run once in Supabase.

### The review site on merge: `blitz site-sync`

A push to a publication repo's main puts what main says on the review site, as the status pages rebuild: the
repo's `.github/workflows/site-sync.yml` runs `blitz site-sync .` (src/blitz/sitesync.py), pinned to a blitz
commit. It sends, as committed and byte for byte:

- the results page: `results/<pub>.json` and the harvest results (`harvest-<pub>.json`), then `results/index.json`
  made again from what the bucket's `results/` holds after the puts (a run of another repo at the same moment is
  in it, or in the next run of either);
- each batch's ship record: `pipeline/ship/<batch>.json` and its `as-shipped/` files, to `batch/<batch>/`. These
  are what `blitz ship --publish` sends, so no proof packet is needed. Only a batch whose page is on the site and
  is the publication's (`batch/<batch>/batch.json`, `pubid` the repo's publication) gets one, and only a record
  whose own `batch` is its file's name. A published puzzle a later run held keeps its as-shipped file (blitz
  #229), so it is sent like the rest.

`<pub>` is the repo's own publication, from rules/harvest.json: a commit in one publication repo can't write another
publication's results or batches (a results record of another publication is refused, and so is a publication id
that is not a plain name). It writes only those keys, deletes nothing (an as-shipped file of a puzzle the record no
longer counts is left and named; `blitz ship --publish` removes it), and skips what the bucket has byte for byte,
so a second run sends nothing. It computes nothing the repo doesn't record: when `blitz puzzle results` would now
write `results/<pub>.json` differently (its `made` aside), the results page is not sent and the run fails. Run
`blitz puzzle results <repo>` and commit it before merging a ship, and the next push sends it. The ship records go
all the same.

By hand, from a checkout of the publication repo (the secrets from ~/.blitz-site.env):

```
uv run --extra site blitz site-sync ../games --dry-run     # what would be sent; nothing is
uv run --extra site blitz site-sync ../games
```

The workflow needs four repository secrets (Settings, Secrets and variables, Actions), the ones ~/.blitz-site.env
holds: `R2_ACCOUNT_ID`, `R2_ACCESS_KEY_ID`, `R2_SECRET_ACCESS_KEY`, `R2_BUCKET`. Without them it says "skipped" and
passes. Its manual run (Actions, Run workflow) is a dry run unless told otherwise. When blitz's site-sync changes,
move the pin (`BLITZ_REF` in the workflow) to the new commit.
