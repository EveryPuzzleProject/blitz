# Batches and the run's results (batch/1, run-results/1)

A batch groups puzzle folders for shipping and for the results page; the puzzle stays the unit
(design/rethink.md section 1). Checked by reading: the files are written by people and `blitz puzzle results`.

## batches/<name>.tsv (in the publication repo)

Tab-separated, a header line, one puzzle a row: `pid` (the folder's id), `added` (date), `by`, `note`. A puzzle
may be in more than one batch file; `blitz puzzle ship` takes a first ship's batch from `--batch`, else the one
batch file that lists it, else `puzzle.json` `batches[0]`. A re-ship keeps the batch it first shipped in (its
edition is published with that batch).

## batches/<name>.cost.tsv

What the sessions cost, kept as the work goes (a session adds its row when it ends): `at`, `kind` (`operating`:
running the batch, counted per shipped puzzle; `development`: building the tools it ran on, shown on its own line and
never in the totals or the per-puzzle figures; blank is operating), `what`,
`tokens`, `hours`, `owner_messages`, `dollars` (blank: the blended rate is applied), `by`, `note`. The readers',
adjudicators' and harvest map's costs are not here: the steps record them in the folders and issues.

## results/<pub>.json (run-results/1)

Written by `blitz puzzle results <repo>` (src/blitz/run/results.py), only when what it says changes. The results
page (`/review/results/`) draws it as recorded; on the review site it is read from R2 (`results/`, put there by
`blitz puzzle site-files --harvest <repo>`).

- `format`, `publication`, `made`, `rate` (the stated blend for dollars);
- `batches`: per batch, in the order they began: `batch`, `began`, `puzzles`, `states` (counted, located, read,
  settled, shipped, waiting, held, out), `shipped_by_grade`, `held_by_reason`, `reopened` (shipped before; a call
  since has them waiting), `printed` (from the batch's issues' count.json: `issues`, `in_scope`, `out`),
  `accuracy` (`audited_values`, `wrong`, `puzzles`, or `says: "no audit yet"`), `cost` (`model`, `harvest_map`,
  `operating`, each with tokens, seconds or hours, and `from`; totals `tokens`, `hours`, `owner_messages`,
  `dollars`; `per_shipped`), `waits` (`pid`, `value`, `why`, `link`: the call), `editions` (`published`: the
  batch's publish mark from the ledger, or null; `rows`: its puzzles' shipped.tsv statuses; `shipped_in`: the
  batches its puzzles' editions belong to, and whether each is published), `rows` (each puzzle: pid, title,
  state, grade, xdid, model tokens, `shipped_before`) and `line` (the one-line summary);
- `over_time`: one row per batch (began, puzzles, shipped, waiting, held, tokens, dollars, dollars per shipped,
  owner messages, accuracy);
- `whole`: the same count over every puzzle folder, with its `line`.

## R2: results/

`blitz puzzle site-files <folders> --out <dir> --harvest <repo>` lays `<dir>` out as the bucket is: `puzzles/`
(the folders' files and page images) and `results/` (`<pub>.json`, `harvest-<pub>.json` (harvest/results.json
with its confirmations) and `index.json` `{run: [...], harvest: [...]}` naming them).
