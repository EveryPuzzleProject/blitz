# The ship record's grades, version 1

Every puzzle of a batch leaves the run with a grade, which says how far to trust it
(`design/v3-agent-forward.md`, "Every puzzle exits with a grade"). `blitz ship` works the grade
out and writes it in three places: the batch's ship record, the puzzle's provenance row, and
its as-shipped file. It is never written into the xd: by `design/xd-fields.md` a grade is
provenance, and whether a short form of it belongs in the xd is still open with the owner.

This document covers the grade fields, the batch digest's fields and the stubs of deferred
puzzles. The ship record's older fields (`status`, `reason`, `queue`, `asks`, `broken`, the
edition) are in `design/ship.md`, "What it writes" and "The queues", and are not checked here.

Version 1 is the record as `blitz ship` first wrote it with grades (branch
`claude/silly-williamson-05f530`, 2026-11-25). The writer is `ship.grade_of`, `ship.digest` and
`ship.record`.

```
uv run blitz check-format <snapshot>/ship.json <pub>/pipeline/ship/<batch>.json <pub>/provenance.jsonl [--notes] [--lines]
```

## Where it is

| File | Holds |
|---|---|
| `<pub>/pipeline/ship/<batch>.json` | the batch's ship record (`blitz ship --record` or `--write`) |
| `<snapshot>/ship.json`; on the site `batch/<batch>/ship.json` | the copy the batch page draws (`--snapshot`, `--publish`): review-site account names left out |
| `<pub>/provenance.jsonl` | one row per shipped puzzle; `grade` on each row written since the grades |
| `as-shipped/<pid>.json` beside either record | the xd as it ships, with the same `grade` object as the provenance row |

A record with a `format` field says `"format": "ship-record/1"`. A record with no puzzle
graded is from before the grades: valid, and the check says so as a note.

## The grades

| Grade | Means | From |
|---|---|---|
| `clean` | the ship check passed and nothing was flagged | triage's `ship.ok`, and no flag (below) |
| `reviewed` | flags were raised, and a review settled them | an AI proof reviewer's Ready on this version of the puzzle, or the Ready of the person whose word ships it |
| `doubts` | flags stay open | flags no review has looked at; a candidate clue list nobody decided; a header the text step typed with no printed line (`header-typed`) |
| `incomplete` | a part was never found or never read; the gaps are named, and `lacks` says which kind | the ship check's `incomplete`; triage's blocking parts of kind `missing-part` or `ocr-broken` (not `header-typed`); triage's reasons of class `gap` |
| `held` | the structure does not hold, or a protection of the ship rule holds it | a blocking part of any other kind (`mixed`, `other`, or none recorded); or the rule would hold the puzzle with every grade on: any Not ready that stands (a person's, or an AI reviewer's), the owner's hold, an edit with no record, a packet that doesn't show its xd |
| `deferred` | known, not transcribed | a person's set-aside (`setaside:<pid>`), or the publication's scope rule |
| `not-a-crossword` | dropped | `drop:<pid>` |

- A **flag** is one of triage's reasons of class `defect` and severity `proof`, or a finding of
  the ship check that isn't incompleteness. The ship check's own Ready settles none.
- A person's Ready that ships a puzzle settles its flags and what triage asked of the pipeline
  (its blocking parts): the owner's decision overrides. What the ship check finds missing
  stays a gap unless their edits fill it.
- The order of precedence is `held`, `incomplete`, `doubts`, `reviewed`, `clean`. An incomplete
  puzzle can also list open doubts.
- **An AI reviewer's flags are graded by their kind** (`formats/proof-packet.md`,
  "ai_review.json", since 2026-11-25): a `structure` flag is `held` (diagnosis `ai-structure`,
  stage assembly, the reviewer's words as `what`, the reviewer as `detail`); a `missing` one is a
  gap (`ai-missing`, so `incomplete`); every other kind is a doubt (`ai-question`, with its
  `kind`). With a second opinion, the two are read together: the rules are there. A Ready from a
  second opinion that settles every flag of the first's makes the puzzle `reviewed`, `settled.by`
  naming both.
- **An AI's Not ready with a flag of no kind holds the puzzle** as before kinds, graded `held`
  with the diagnosis code `ai-not-ready` and the reviewer's words as `what`; its questions stay
  in `doubts`. Its record can't tell a structural problem from a reading doubt.
- **A typed header is a doubt, not a gap.** Triage's `header-typed` names the field and the
  value (`field`, `detail`): the value is in the xd, and no printed line gives it. It is a
  doubt at that header's row (`ev:title`, `ev:byline`). An AI's Ready does not settle it (no
  crop shows it); a person's Ready does.
- **Which kind of incomplete.** Each gap has a `sub`, and the row's `lacks` lists the kinds
  it has, in this order; the puzzle is counted under the first.

  | `sub` | Means | From the codes |
  |---|---|---|
  | `no-key` | no answer key: none printed, or none found | `key-missing`, `cryptic-no-key`, `not-printed` for the key |
  | `page-not-found` | a page the puzzle runs onto was asked for and never found | `request-page` |
  | `clues-missing` | clues or a clue list missing, empty or unread | `clue-empty`, `clue-missing`, `clue-extra`, `clues-unread`, `request-list`, `list-missing-A`, `list-missing-D`, `second-set-missing`, `second-clue-set` |
  | `unsolved-squares` | squares of the answer grid unread or unsolved | `grid-unsolved`, `key-unread` |
  | `part-missing` | another part the text step found missing | any other gap (`verdict-missing`) |
- `held` is exactly the puzzles the ship rule would hold with every grade on. So a grade in
  `clean`, `reviewed`, `doubts` or `incomplete` is one the rule ships when the batch opts in.
- Nothing is read from the scan. A grade is worked out from `triage.json`, the ledger and the
  packet's `ocr.json` (`candidates`).

## Shipping by grade

`fixes/ship-rule.json` takes `ship_grades`, a list of any of `clean`, `reviewed`, `doubts`,
`incomplete`, for the publication or for one batch (`"batches": {"<batch>": {...}}`). It is
empty by default, and then nothing ships by its grade. `design/ship.md`, "Shipping by grade",
has the rule. The record's `rule.ship_grades` and `grades.ships` say what the record was made
with.

## In the record

| Field | Holds |
|---|---|
| `format` | `"ship-record/1"` |
| `grades` | `{order: [the seven grades, as above], ships: [the grades this batch ships by], lacks: [{key, means}], the kinds of incomplete in order}` |
| `counts.grades` | `{grade: how many puzzles}`; they add up to `counts.puzzles` |
| `counts.grade_ships` | `{grade: how many of them ship}` (`status` shipped or shippable) |
| `counts.incomplete` | `{sub: {first, any}}` over the puzzles graded `incomplete`: `first` counts each puzzle once, under the first kind it has (they add up to the grade's count); `any` counts every puzzle that has the kind |
| `sample` | the owner's reading sample: `{per_grade, of: [grades], from, by, pool: {grade: how many ship}, picked: {grade: [pid]}}` |
| `walk` | the pids of the puzzles that ship, in the order the batch page steps through them |
| `failures` | the kinds of failure, ranked by puzzles: `[{code, kind, stage, means, puzzles, pids}]` |
| `scope` | only when the publication has a scope rule: `{rule: {kind: import or defer}, recorded_by: {kind: what records it}, stubs: how many}` |

**The sample.** Up to `per_grade` (10) puzzles that ship from each grade of `of` (clean,
reviewed, doubts): the ones with the smallest sha1 of `<batch>:<pid>`. That is random with
respect to the puzzles and the same each time the record is made, so the reading list does not
move. The page marks these rows and draws no sample of its own.

**The failures.** `kind` is `held` (a held puzzle's diagnosis), `gap` (a gap of any puzzle) or
`doubt` (an open doubt of any puzzle). `code` is the record's own: a triage reason code, a ship
check finding, a hold reason, `ai-not-ready`, `ai-structure`, `ai-missing`, `ai-question` or `candidate-undecided`. `means` is triage's own
words for its code (its record's `groups`), or blitz's for the others; `stage` is the stage a
gap or a hold points to, `""` when none is recorded. A puzzle counts once for each kind it has.

## In a puzzle's row

| Field | Holds |
|---|---|
| `grade` | one of the seven |
| `grade_why` | one line, in words |
| `flags` | how many flags the checks raised |
| `settled` | `{by, kind, at}` of the review that settled them, or `null` |
| `doubts` | the open ones: `[{row, rows?, text, code, from, kind?, second?}]`; `kind` an AI flag's kind, `second` (on a first review's flag that had a second opinion) `also` or `nothing` |
| `gaps` | `[{what, code, stage, detail, row, sub}]` |
| `lacks` | the kinds of its gaps, in order; `[]` when it has none |
| `diagnosis` | a held puzzle's: `{stage, what, code, detail}`; `null` otherwise |
| `grade_order` | the row's place in the digest: by grade, then id. 0 to n-1 |
| `to_read` | `true` when the row is in `sample.picked` |
| `stub` | a deferred puzzle's: `{pid, issue, scan, leaf, size, kind, kind_from, why}` |

- `row` is the proof page's key for the row, so the link is `?p=<pid>&k=<row>`: `clue:A12`,
  `line:B3`, `cell:r3c4`, `ev:title`, `meta:note`, `candidate:<id>`, `grid`, or `""` when the
  record names no row. `rows` lists every row a reason names, when more than one.
- A doubt's `from` is `triage`, `ship check`, `assembly`, or the AI reviewer as the ledger
  names it. Its `code` is the reason or finding code, `ai-question` for an AI reviewer's own
  question, `candidate-undecided` for a candidate list.
- A stub's `kind` is `cryptic`, `variety`, `crossword`, or `""` when no milestone recorded
  one, and `kind_from` names what recorded it (`triage: cryptic-no-key`). Its thumbnail is the
  batch snapshot's (`batch.json`), not a field here.
- In the public copy a helper is "a helper" and the owner's site account "the owner", as in
  the rest of the record.

## In the provenance row and the as-shipped file

`grade: {grade, why, flags, settled, doubts, gaps, lacks}`, the same values as the row's, with
`grade_why` as `why`. A puzzle that shipped is never `held`, `deferred` or `not-a-crossword`.

## What the check reads

`blitz check-format` on a ship record: each grade is one of the seven; doubts, gaps, the
diagnosis and the stub have their fields, each `row` is a proof-page key, each gap's `sub` is
one of the five kinds and `lacks` agrees with the gaps; `counts.incomplete` agrees with the rows; a `doubts` puzzle
lists a doubt, an `incomplete` one names a gap, a `held` one has a diagnosis, a `reviewed` one
says who settled it; nothing that ships is graded `held`, `deferred` or `not-a-crossword`; the
counts agree with the rows; `grade_order` is each row's own place; `walk` is exactly what
ships, in that order, each with an `as_shipped` fingerprint; the sample's puzzles ship at the
grade they are listed under and are the rows marked `to_read`; `failures` is ranked. On
`provenance.jsonl`: each row's `grade`, where it has one. It reads the files and nothing else.

## gxd's import (`gxd_import`, and `gxd` on a puzzle)

When the publication's repository has `pipeline/gxd-import.json` ([gxd-import-findings.md](gxd-import-findings.md): what
gxd's downloader said of its editions on a dry run), the record carries it:

- on the batch, `gxd_import`: `made`, `by`, `repo`, `commit`, `counts`, `lint` and `policy` as the file has them (they are
  of the whole publication, not this batch); `listed`, how many of this batch's puzzles carry a finding; `elsewhere`, how
  many of the file's puzzles are in the publication's other batches or in none; `stale`, how many of the listed are about
  an edition remade since the dry run. With a file that
  isn't in the format: `problem`, and nothing on any puzzle. With no file: the field is absent, and the batch page says
  the import is not recorded.
- on a puzzle the file names, `gxd`: `outcome` (`converted`, `held`, `error`), `level` (the gravest of its findings:
  `held`, `error`, `warning`), and `findings`, each `{code, level, says, where, row}`; `row` is the proof page row for
  `where`, added by `blitz ship`. Also, when they apply: `gxd_xdid` (the id gxd would file it under) and
  `gxd_xdid_other: true` (that id is another puzzle's in this publication); `stale` (`true` when the puzzle's edition is
  not the one the file's `edition_sha256` names: the finding may no longer hold; absent when the file gives no
  fingerprint). A row held because another import's file has its id (`xd-exists`) gets none: the id is that file's.

The batch page shows a **gxd import** chip beside the queues whenever `listed` is above 0. Its list (`?f=gxd`) shows those puzzles with their thumbnails, each finding in the
downloader's words as a link to its row on the proof page; a puzzle with a finding carries a `gxd:` pill on every list.

## The edition check (`edition_check`, and `edcheck` on a puzzle)

When the publication's repository has `pipeline/edition-check.json` ([edition-check.md](edition-check.md): what a
mechanical read of every published edition found), the record carries it the same way:

- on the batch, `edition_check`: `made`, `by`, `commit`, `counts`, `checks`, `answers` and `policy` as the file has them
  (of the whole publication); `listed`, `elsewhere` and `stale` as for gxd's import. With a file that isn't in the
  format: `problem`. With no file: the field is absent, and the batch page says the check is not recorded.
- on a puzzle the file names, `edcheck`: `level` (`error` or `warning`: the gravest of its findings), `findings`, each
  `{code, level, says, where, row}`, and `stale` when the edition has been remade since the check read it.

## The scan audit (`scan_audit`, and `audit` on a puzzle)

When the publication's repository has `pipeline/scan-audit.json` ([scan-audit.md](scan-audit.md): what a model said
after comparing the grids of a sample of the published editions with their scans), the record carries it:

- on the batch, `scan_audit`: `made`, `by`, `commit`, `rule` (`targets`, `one_in`), `counts`, `verdicts` and `waiting`
  as the file has them (of the whole publication); `listed` (this batch's audited puzzles), `differs` (those of them
  that differ from their scan), `elsewhere` and `stale` as for the edition check. With a file that isn't in the
  format: `problem`. With no file: the field is absent, and the batch page says the audit is not recorded.
- on a puzzle the file names, `audit`: `verdict` (`agrees`, `differs`, `cannot-tell`), `why` (why it was chosen),
  `says`, `by`, `at`, `looked_at`, `findings`, each `{code, level, says, where, row}`, and `stale` when the edition
  has been remade since the auditor read it.

The batch page shows a **Scan audit** chip beside the queues whenever `listed` is above 0. Its list (`?f=audit`)
shows every audited puzzle, the ones that agree too, each finding as a link to its square on the proof page; an
audited puzzle carries an `audit:` pill on every list.

## The header review (`header_review`, and `hreview` on a puzzle)

When the publication's repository has `pipeline/header-review.json` ([header-review.md](header-review.md): what a
model said after reading the headers of every published edition as one table), the record carries it:

- on the batch, `header_review`: `made`, `by`, `commit`, `state` (`reviewed`, `waiting`, `refused`, with `refused`
  saying why), `table` (`made`, `commit`, `headers`, `puzzles`, `skipped`), `reviewer` (`by`, `at`, `says`), `codes`
  and `counts` as the file has them (of the whole publication); `listed`, `elsewhere` and `stale` as for the edition
  check. With a file that isn't in the format: `problem`. With no file: the field is absent, and the batch page says
  the review is not recorded.
- on a puzzle a finding names, `hreview`: `level` (`error` or `warning`: the gravest of its findings), `findings`,
  each `{code, level, header, value, says, where, row, with}` (`value` is the edition's own, from the table; `with`
  the other puzzles the same finding names; `row` is the header's row on the proof page for Title, Number, Date,
  Byline, Author, Editor and Feature, and empty for a header the page has no row for, whose link opens the
  puzzle's page), and `stale` when the edition has been remade since the table was made.

The batch page shows a **Header review** chip beside the queues whenever `listed` is above 0. Its list (`?f=headers`)
shows those puzzles with their thumbnails, each finding as the header, its value and the reviewer's sentence, a link
to the header's row on the proof page; a puzzle with a finding carries a `headers:` pill on every list.

The batch page shows an **Edition check** chip beside the queues whenever `listed` is above 0. Its list (`?f=edcheck`)
shows those puzzles with their thumbnails, each finding in the check's words as a link to its row on the proof page;
a puzzle with a finding carries a `check:` pill on every list.

