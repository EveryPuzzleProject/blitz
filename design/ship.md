# Shipping a batch: from reviewed puzzles to xd files to a gxd export

Built 2026-11-10 for GAMES 1977-79, the first v2 batch to ship. It is the last milestone of a
batch and lives in blitz (`src/blitz/ship.py`), since everything after the packet is blitz's.
It reads what the earlier milestones recorded and works nothing out about a puzzle itself.

```
uv run blitz ship games --proof ../xword-ocr/harvests/games-7779/proof/run15-restart --batch games-1977-79            # dry run
uv run blitz ship games --proof ... --batch games-1977-79 --write                                                     # write it
uv run blitz ship games --proof ... --batch games-1977-79 --publish                                                   # ship.json to the site
uv run blitz ship-export games --dest ../blitz-work/gxd-export-games-1977-79 --pages                                   # the gxd export, as files
uv run blitz ship collegian --proof <run's proof packets> --batch collegian-1976-81 --record                          # status only: the record, nothing shipped
```

## What it reads

| what | where | made by |
|---|---|---|
| the puzzle as reviewed | `<harvest>/proof/<run>/<pid>/puzzle.xd`, `review.json` (xd_fp, matches_xd), `ocr.json` (page, printed lines and their labels) | xword-ocr proof packets |
| reason codes and the ship check | `<harvest>/triage/<run>/triage.json` (`reasons[].code`, `ship.ok`, `ship.incomplete`) | xword-ocr triage |
| decisions | `<pub>/fixes/decisions.jsonl`: `proof:<pid>` (one per reviewer), `batch:<pid>`, `drop:<pid>`, `setaside:<pid>` | the batch and proof pages, agents |
| helpers' decisions | the review site (`blitz site-import`, or `--decisions FILE`) | the hosted proof page |

Helpers' Ready / Not ready are taken into the ledger first (`proof:<pid>` by `<helper> (review
site)`, the shape xword-ocr's `take_decisions` writes), so the ledger is the whole record.

## The ship rule

One function, `ship.standing()`. Its options are `ship.Rule`, read from the publication's
`fixes/ship-rule.json` and overridden on the command line.

1. The owner's own latest decision wins: the later of the batch page's Ship / Hold and their
   own proof page's Ready / Not ready. Which proof records are the owner's is an allow list
   (below, "Who can give a Ready"). It overrides a Not ready by anyone else,
   earlier or later; the reason then says so ("over a Not ready by ..., given after it").
   Who is credited: when that latest decision is a Ready an agent gave on the owner's word (`agent
   for the owner`) and his own Ready (the review site, or his own `blitz cli` run) stands on the
   same recorded version with no Not ready of his between them, the ship record credits his own
   (`ship.owners_own`): it is the stronger evidence. The agent's Ready is still listed in `said`, and
   the why names both ("Ready by oops6498 (review site); Claude for the owner's Ready on the same
   version too ..."). Only the credit changes, never the status (collegian1979-12-04, 2026-12-14).
2. Otherwise any Not ready that stands holds the puzzle for the owner: a person's, whatever
   version it was given on, or the AI proof reviewer's on the current version.
3. Otherwise one person's Ready ships it.
4. Otherwise it waits for a Ready.

### Who can give a Ready

`ship.kind_of` says whose a ledger record is, by its `via` matched exactly (an allow list, since
2026-12-14). The owner's:

- `review site`, made under one of the names in the rule's `owner` list (any other name there is
  a helper's);
- `blitz cli`: the owner's own run of `blitz proof-ready` (or `edition-publish`), by
  `<owner> (blitz cli)`;
- `agent for the owner`: an agent's run of `blitz proof-ready` on the owner's word, by
  `Claude for the owner`, only with his words quoted verbatim and the real day he said them
  (`owner_said: {quote, on}`; edition.owner_said). Without them it counts for nothing.

`agent review` is the AI proof reviewer's (or the ship check's, by `the ship check`). Anything
else counts as nobody's (kind `none`): no `via`, a label cased or spaced differently, any other
label. Before 2026-12-14 everything that was neither `review site` nor `agent review` counted as
the owner's, so a record written by hand with any label was his. Three older forms keep what they
had then, **only on records dated before 2026-12-14** (`ship.LEGACY_BEFORE`: the ledgers' own, the
latest of them 2026-12-13T19:44:23Z), so that no standing on a real ledger changes (checked on
every publication's ledger, and `blitz ship`'s dry run of every batch with packets here, before and
after: identical). The same record dated since counts for nobody:

- `watch`, the old pipeline's records (xword-ocr 0.x's watch page and its `decide`, which write
  `via: "watch"` whoever runs them, agents included: the remedy loop, the LLM steps). The owner's
  Ready from the 0.x watch page after that day needs `blitz proof-ready` or the review site;
- the GAMES set-asides of 2026-12-02..04 with `via: "owner's word"`, which record his word in
  `setaside.source`, not `owner_said`;
- the Collegian's 11 `via: "conversion"` records (2026-12-13: the AI reviewer's Readies rewritten
  into the page's header keys by its batch manager, `converted` says from what). They count as the
  owner's, as they did. They are the AI's, and counting them so is a decision for the owner: as
  the AI's, 10 of the 11 puzzles keep their status (4 shipped, 6 held proof-stale; only the rule
  and the reason's words change) and collegian1977-01-20 goes from shipped to held (no-ready).

**From the command line** (since 2026-12-14): `blitz proof-ready <pub> --packets <run's proof
packets> --pid <pid> [--pid ...] [--not-ready] [--note "..."] [--write]` writes a `proof:<pid>`
record in the publication's ledger, the shape of a review-site Ready with no edits, comments or
marks, on the packet's current version (its review.json `xd_fp`), so it goes stale like any Ready
when the puzzle changes. Nothing is applied with it: the packet's xd is what ships. The two modes
are `blitz edition-publish`'s (Publishing the edition, From the command line): the owner's own
shell records him (`blitz cli`); an agent's shell is refused unless it quotes him (`--owner-said
"<his words>" --said-on YYYY-MM-DD`, a real day no later than today) and records `Claude for the
owner` with the quote. As there, the shell is a guard against mistakes, not a security boundary.
The dry run (no `--write`) names the version and what `standing()` says now and would say after
(the rule without the grade; `blitz ship`'s dry run says the rest); a second run on the same
version writes nothing. `--not-ready` records his Not ready, which holds the puzzle (owner-hold)
on every version until he says otherwise. The ship record's `said` carries the quote (`said:
{quote, on}`), and the batch page and the proof page (The xd as it will ship) show who, when and
the quote; the public copy names `<owner> (blitz cli)` "the owner", as it names his review-site
account. This loosens the owner's Ready as it loosened Publish the edition: he can give it from a
device where he isn't signed in, and the quote in the ledger is what an auditor checks it against.

**Squares to settle** (since 2026-12-14, design/settle-squares.md): an answer on /review/settle/ (the print is
right, a misprint corrected to another letter, can't tell) is a `square:<pid>:<cell>` record, and the same
`kind_of` says whose it is: the owner's under one of the rule's `owner` names on the review site settles the
square; anyone else's is a proposal shown beside it. A local server's test rows (`via: "local test"`) count for
nobody.

A Ready counts only for the version of the puzzle it was given on (the packet's `xd_fp`, or one
of `xd_fp_same`). An AI reviewer's Not ready goes stale the same way (since 2026-11-11): once a
run has changed the puzzle's xd, what the AI asked about the earlier version no longer holds it,
its questions aren't asked, and the puzzle is held as `proof-stale` (not checked yet) until
someone reviews the new version. A person's Not ready does not go stale: it is a diagnosis, and
it stands across versions until the owner decides. One test decides both, `ship._stale()`, and
whose record it is comes from `ship.kind_of()` (the ledger's `via` and `by`). A stale decision
stays in `said`, marked `stale`, so the batch page shows it as given on an earlier version.

The version is the xd's fingerprint, nothing else. An AI Not ready on an xd the run left
unchanged still stands, even when a publication rule has since answered what it asked; the
reviewer's next round on that puzzle replaces it (each reviewer's latest record is the one
counted).

| option | default | what it does |
|---|---|---|
| `ai_ready` | `off` | `both`: with no person's Ready, the AI proof reviewer's Ready and a passing ship check together count as the one Ready. `either`: one of them is enough (xword-ocr docs/ship-gate.md's design). GAMES: `both`, the owner's decision of 2026-11-10. |
| `hold_codes` | `["clue-typed"]` | triage reason codes that hold a puzzle whoever said Ready. `clue-typed` is a clue the text step typed with no source crop recorded (2026-11-26; a clue read by a model from a recorded crop is `clue-model-read` and doesn't hold). |
| `owner` | `[]` | the owner's own accounts on the review site. Who the owner is isn't in the code: it is this list in the publication's `fixes/ship-rule.json` (GAMES: `oops6498`, confirmed by the owner 2026-11-10). The site's copy of the ship record shows such a decision as "the owner", a helper's as "a helper". |
| `ignore` | `[]` | review-site accounts whose decisions don't count (GAMES: `walkthrough test`, a scripted usability test that left a Ready and a Not ready on the live site). |
| `marks` | `people` | whose misprint marks and key corrections take effect (The record of every edit, "Whose marks take effect"). |
| `grid_fixes` | `people` | whose fixes to a linked-ends grid in a Not ready the re-place stage reads in (`awaits-replace`; xword-ocr `linkedends.hint` reads the same setting). |
| `typed_clues` | `people` | whose clue typed on the proof page, where the packet has no text for it, makes the puzzle whole (`incomplete`, below). |
| `ship_grades` | `[]` | the grades a puzzle ships by with no person's Ready (Shipping by grade, below). Empty: nothing ships by its grade. |

**Whose input counts** (the last three; `ship.counts_for`). The owner's rule of 2026-11-13, replacing the three "Owner
only for now" answers of 2026-11-12 and 2026-11-13: "I'm okay with a pretty broad sense that the other reviewers can
have power to mark shit up and do whatever they want. Given that we can always go back and fix it." Each is `people`
(any person's input counts as the owner's: a helper's, a guest's) or `owner` (the owner's only, per publication, in
`fixes/ship-rule.json`). Whatever they say: an account on `ignore` never counts; an AI reviewer's input keeps its own
limits (it never stands in for or overrides a person); every such input is applied only with its record (who, when,
what was there before); the owner's own decision overrides anyone's; and where two people's inputs disagree the
owner's stands, otherwise the puzzle is a question for the owner (`edits-differ`, `mark-disputed`; for grid fixes,
xword-ocr's hint). The ship record's `rule` carries all three.

A puzzle the rule passes can still be held by the import, each with its own reason:

| reason | meaning |
|---|---|
| `edit-unrecorded` | an edit with no whole record of what it changed (The record of every edit, below) |
| `incomplete` | the ship check found missing or empty clues, an unsolved grid, a partial second clue set: no Ready makes it whole. One exception since 2026-11-12 (`ship.filled_by`): an unsolved grid, when the edits that ship with the Ready give every square the check named its letter (a key square the packet left unread, read by a reviewer: a reading fix with its record), and only when a person's decision ships the puzzle (rule `owner` or `people`): an AI's Ready never lifts it with its own letter, under any `ai_ready`. The reason it shipped says so. It needs the finding's `cells`, which records made before xword-ocr named them don't have (GAMES run15-restart), so it takes effect for a batch at its next triage run. A second exception since 2026-11-13: clues with no text (`clue-empty`, which names them in `items`), when each one has its text in the own edits of a person whose typed clue counts (the rule's `typed_clues`: any person's by default), in a decision of a person's that ships the puzzle. An AI's edit never counts, not even beside the owner's Ready (the AI's Ready on No. 11 carries a D23; the owner's empty Ready beside it doesn't make D23 typed). Such a clue is typed by hand, not read: it ships with class `typed` (The record of every edit), in the xd's `Typed by hand:` block, and in the row's `typed`. A helper's typed clue under `typed_clues: owner` leaves the puzzle held, and the reason says so. A missing clue (no line for it in the xd), an extra one or a second set is never made whole by an edit. A third exception since 2026-11-23 (`ship.partial_of`, the owner's rule: "in the event of an incomplete puzzle, it should require human review"): a person's **Ready to ship as it stands** (the proof page offers it when the ship check says the puzzle isn't whole; the review's `partial` {missing: the check's lines it was shown, note: why we stop here}) waives exactly the gaps it names. Only an owner's or a helper's Ready, never an AI's under any `ai_ready`, never an ignored account's; a gap it doesn't name still holds. The puzzle ships as it stands (an unsolved grid keeps its `?` squares), the reason says whose word shipped it and why, the ship record's row carries `partial` {missing, note} and the provenance row `partial` {missing, note, by, kind, at}. The case it was made for: New York World No. 3, whose printed key was never found |
| `packet-stale` | the proof packet doesn't show its xd: rebuild the packet |
| `proof-stale` | all that was said (a Ready, or an AI's Not ready) was on an earlier version of the puzzle |
| `edits-differ` | two reviewers changed the same thing two ways |
| `edits-unapplied` | a proof-page edit the import doesn't apply: a line's keep or text that can't be applied as it stands (the xd's block isn't the packet's kept lines, a header's line dropped or edited away from its header: `keep:B3`, `line:B3`), a header's evidence line (`ev:title`), a fill-in blank, a rebus square; a line's label it can't hold (A printed line's label, below); in a linked-ends puzzle, an edit that can't be applied safely (Linked ends, below) |
| `xd-exists` | `xd/` already has another file under its id |
| `candidate-undecided` | the packet records a candidate clue list and no reviewer who said Ready has decided it (next section but one). A question, not a breakage |
| `candidate-partial` | a candidate was taken into the puzzle (as the clues, or as a second set) and doesn't cover its slots |
| `mark-invalid` | a misprint mark (`typos`, `key_corrections`) that can't be taken: malformed, or naming words the row doesn't have (The record of every edit) |
| `misprint-edit` | a row marked as a misprint whose edit would ship it other than as printed |
| `proposal-waits` | under `marks: owner`, a helper's or a guest's key correction, with their own edit to the square: a question for the owner |
| `fixes-disputed` | a linked-ends packet whose re-place found reviewers' grid fixes disagreeing on a square with none of them the owner's (xword-ocr `reviewer_fixes.undecided`): neither was read in; a question for the owner at each square (since 2026-11-13) |
| `mark-disputed` | a misprint mark on a row another person edited, disagreeing with the edit (an AI reviewer's mark on anyone's edit; a helper's or a guest's on another helper's), or two people's marks on one row or square that say different things, neither the owner's: a question for the owner |

The rule's own reasons: `owner-hold`, `not-ready`, `no-ready`, `needs-work` (no Ready that
counts, and triage's disposition isn't ready), and each hold code. `needs-work` takes the place of
`proof-stale` as it does of `no-ready` (since 2026-11-12): a puzzle whose new version triage says
needs work is the pipeline's (broken, with the stage triage's blocking parts point to), whoever
reviewed an earlier version; before, it showed under "not checked yet", which asks a person to
proofread it. What was said stays in `said`, marked `stale`, and in the reason.

Since 2026-11-25: `ai_ready` also takes `ai` (the AI's Ready alone, with no ship check), `fixes/ship-rule.json`'s
`"batches": {"<batch>": {...}}` gives one batch its own values (`rule_of(repo, batch)`), and `replace` lists xdids
the batch may write over in `xd/` although another batch shipped them (the provenance row says what it replaced).
Every passing puzzle's ship record row and provenance row carry `review`: how it was reviewed, in words
(`review_of`). design/hand-read.md has the case these were made for.

## Shipping by grade (since 2026-11-25, off by default)

Every puzzle of a batch gets a grade: `clean`, `reviewed`, `doubts`, `incomplete`, `held`, `deferred` or
`not-a-crossword` (`ship.grade_of`; the definitions and the fields are in `formats/ship-record.md`; the design is
`design/v3-agent-forward.md`, "Every puzzle exits with a grade"). The grade is worked out for every batch and
changes nothing by itself: it is a label on the row.

The rule's `ship_grades` option makes it count. It lists the grades a puzzle ships by with no person's Ready, any of
`clean`, `reviewed`, `doubts`, `incomplete`, for the publication or for one batch:

```json
{"ai_ready": "both", "batches": {"games-1980-82": {"ship_grades": ["clean", "reviewed", "doubts", "incomplete"]}}}
```

`blitz ship ... --ship-grades all` (or a list, or `off`) tries it on a dry run without changing the file. With a
puzzle's grade in the list:

- It ships with no Ready at all. The flags no review settled are the row's `doubts`, each with its proof-page row.
- **Any Not ready that stands still holds it, an AI reviewer's included.** The AI's record cannot say whether it names
  a structural problem (the wrong key linked) or a reading doubt, so until a second opinion exists none ships: the
  puzzle is graded `held`, diagnosis `ai-not-ready`, with the reviewer's words (`formats/ship-record.md` says what
  the reviewer would need to record). Its edits are not applied: only a Ready's are.
- `incomplete` ships as it stands, with its gaps named on the row (`gaps`) and the kind of incomplete it is (`lacks`:
  no key, a page never found, clues missing, unsolved squares, another part missing). This is the owner's decision of 2026-11-25
  and replaces, for a batch that opts in, the rule of 2026-11-23 that only a person's "Ready to ship as it stands"
  ships an incomplete puzzle. For every other batch that rule stands.
- A candidate clue list nobody decided stays out of the xd and is an open doubt on the row, not a hold.
- A header the text step typed with no printed line (`header-typed`) is a doubt about that one value, at its header's
  row, which only a person's Ready settles. It is not a missing part.

Every protection of a person's word stays (`tests/test_grades.py`): a person's Not ready holds the puzzle, on any
version; the owner's decision overrides, either way; the owner's Ready on an earlier version still asks them to look
again; an AI never overrides a person; a hold code holds; `clue-by-sequence` still needs a person's Ready; and no edit
ships without its record. Such a puzzle is graded `held`, with the hold as its diagnosis. `held` is worked out by
applying the rule once more with every grade on, so the grade and the rule cannot disagree.

The ship record's row carries `grade`, `grade_why`, `flags`, `settled`, `doubts`, `gaps` and `diagnosis`; the
provenance row and the as-shipped file carry `grade: {grade, why, flags, settled, doubts, gaps}`. Nothing is written
into the xd.

### The batch digest

One page per run on the batch page, `?b=<batch>&digest=1`, linked from the batch's queues: the puzzles sorted by
grade with a thumbnail each, each linking to its proof page at the row of its first open doubt; the counts per
grade; the kinds of failure ranked by puzzles; and a step-through of the xd files that ship, in the record's order
(`walk`). In the step-through, left and right step, `x` disagrees, Esc goes back. A disagreement records a Not ready
for the puzzle the way the proof page does (the site's `proofs` table, which `blitz ship` takes into the ledger), so
it holds the puzzle when the record is next made. It never writes over a review the person already has.

The record marks a reading sample for the owner (`sample`, the rows' `to_read`): up to 10 puzzles that ship from
each of `clean`, `reviewed` and `doubts`. The page draws the record and works nothing out; what the record does not
say shows as "not recorded" (the issue accounting and the run's cost are not in it yet).

### Scope, and the stubs of deferred puzzles

A publication states which kinds it imports now in `fixes/scope.json`: `{"crossword": "import", "cryptic": "defer",
"variety": "defer"}`, with `"batches"` for one batch's own values. A puzzle whose kind the rule defers is out of the
batch (`status` out, `reason` and `queue` deferred, grade `deferred`) with a stub on its row: id, issue, page, kind,
and what recorded the kind. The batch page lists stubs under "Known, not transcribed"; a person's set-aside gets one
too. `blitz ship ... --scope FILE` tries a rule on a dry run.

A kind is read from what a milestone recorded, never worked out by ship. Today only triage records one, and only
for some cryptics (`cryptic-no-key`, `cryptic-unflagged`: `ship.KIND_CODES`). No milestone records `variety`, or
that a cryptic with a key grid is a cryptic, so the rule defers neither yet. A puzzle already shipped is never
deferred by a rule written later.

## What it writes (publication repo)

- `xd/<xdid>.xd`: the packet's `puzzle.xd` with the Ready reviewers' edits applied (clue text,
  key squares with the answers worked out again, the header fields). Its headers are the
  packet's. A misprint in a clue or a header stays as printed; a misprinted key letter is
  corrected, with a line under `Answer key corrected:` in its notes (the next section).
- `fixes/xdids.tsv`: ids pinned for puzzles that had none. A puzzle keeps the id
  `pipeline/ids.tsv` or `fixes/xdids.tsv` already gives its place on the page.
- `provenance.jsonl`, append-only, the last row for an xdid stands:
  `{xdid, pid, batch, run, packet, packet_xd, xd, shipped: {at, rule, ai_ready, by, why}, said:
  [{who, kind, answer, at, stale}], edits: {applied, from, records, packet}, corrections, notes,
  check, codes, sources: {grid, clues, key}, printed: [{label, text}], typed}` (`typed` only when a person typed a
  clue where none was read: The record of every edit). `kind` is owner, helper,
  ai or check; `printed` is the kept printed lines with the text step's labels, which the
  export's Notes rule picks from; `edits`, `corrections` and `notes` are the next section.
- `gxd-exports.tsv`: judge's columns (`gxd_id xdid date number gxd_mr exported proof_url
  package_url scan_url ai_reviewed person_reviewed credit`), rebuilt from provenance.jsonl;
  `gxd_mr` and `exported` are filled by hand after a merge and kept.
- `edition/<xdid>.xd`, `pipeline/edition.json` and `shipped.tsv`: the edition step (The edition, below), run
  after the record by `--write` and `--record`.
- `pipeline/ship/<batch>.json`, the batch's ship record:
  `{batch, run, packets, rule, at, counts: {puzzles, shipped, shippable, held, out, held_by,
  ships_with, queues, reviewed, spot_check}, groups, spot, puzzles: [{pid, xdid, title, date,
  status, reason, rule, ships_with, why, said, check, queue, group, order, reviewed, spot_check,
  asks, also, broken}]}`. `status` is shipped (in `xd/` as it stands), shippable (passes, not
  written), held, or out (set aside, not a crossword). `ships_with` is the smallest `ai_ready`
  setting under which the rule passes the puzzle. Helpers' names are left out. The queue fields
  are the next section.

## The record of every edit

The owner's rule (2026-11-11): blitz is faithful to the original. Suggesting or making an edit is
fine; an edit with no record is not. Every change has a record of what it was, what it became,
who or what changed it and where to see it, and the record travels with the shipped xd (the
puzzle's `provenance.jsonl` row), not only in the ledger or on the proof page. There are three
cases, and where each is applied differs:

| case | what it is | the xd `blitz ship` writes | where it is recorded |
|---|---|---|---|
| 1. a reading fix | the scan or the OCR was bad: the reviewer makes our text match what was printed (a clue, a header, a key square) | applied | `edits.records`, class `reading` |
| 2. a misprint in a clue or a header | the scan is good and the original has a mistake | **as printed**: not applied | `corrections`, a proposal; `blitz ship-export` applies it and writes the editorial note into the exported xd |
| 3. a misprinted answer-key letter | the printed key has a wrong letter (the clue and the crossings call for another) | corrected, with an editorial note in the xd's notes | `edits.records`, class `key correction`, with the note; the row's `notes` |

The key is evidence for the answers rather than part of the puzzle, so its misprint is corrected
early and said (the project's standing rule for keys); a clue or a header is the puzzle itself,
so the publication's xd keeps what was printed and the correction is made where the puzzle
leaves for gxd.

A reviewer says a thing is a misprint in their review: a clue's or a header's in `typos`, `[{key,
printed, meant}]` (`clue:A71`; a header under the key the reviewer uses for its row, `ev:title`,
`ev:byline`, `ev:number`, or `meta:title`); a key letter's in `key_corrections`, `[{key:
"cell:r3c6", printed, corrected, edited, crop, text}]`, as xword-ocr's proof reviewer writes them
(xword-ocr docs/ship-gate.md). `edited: false` means the packet's grid already had the corrected
letter and the reviewer only records that the key prints otherwise. A `typos` entry with a
`cell:` key is taken as a key correction too. A `cell:` edit with neither is a reading fix.

`ship.edit_records()` makes the records, from the packet's `puzzle.xd`, that xd with the Ready
reviewers' edits applied, and those Ready records.

**`edits.records`**, one per value that ships changed: `{key, what, class, before, after, by, kind,
via, at, stage: "proof review", why, evidence: {proof, image, box}}`.

| edit | key | `before` | also recorded |
|---|---|---|---|
| a clue's text | `clue:A12` | the clue in the packet's xd | the clue's crop in the packet (`evidence.image`: the clue's own page image, `ocr.clues[..].image`, else the packet's `clue_image`; `box`) |
| a second-set clue | `clue:A12^Easy` | that line in the packet's xd; for a line a candidate's `second:<Key>` decision wrote, the candidate's own text (`written_by`) | |
| a key square | `cell:r3c4` | the letter in the packet's grid | `words`: each answer through it, before and after; `evidence.image`: the key's page |
| a header | `meta:title` (author, byline, puzzle_number, editor, feature) | the header in the packet's xd, "" when it had none | `header`: its name in the xd |
| a decision that isn't a value of the xd (a candidate clue list's) | `candidate:<id>` | "" | the clues it wrote, each as its own record with `decided_by` |

`by` is the reviewer as the ledger names them, `kind` owner / helper / ai / check, `why` their
comment on the row, `evidence.proof` the row on the proof page (`?p=<pid>&k=<key>`). An edit that
leaves the value as it was makes no record.

**Every applied edit has a class, and none is guessed:**

- `reading`: the reviewer commented on the row. The comment is the evidence that the page shows
  the new text; it is quoted in `why`, not parsed.
- `key correction`: a `typos` entry names the square (case 3).
- `decision`: not a value of the xd (a candidate list's decision, and the clues it wrote; a printed line kept or
  dropped; a printed line's label, `label:B1`, what "printed line label": what the line is, not a reading of it).
- `typed`: a clue a person typed where the packet had no text for it (the ship check's `clue-empty`; the
  `incomplete` row above). Nothing was read, so it is not a reading fix, whatever the comment says. The record is
  the typist's (their `by`, their comment as `why`), and its `note` is the line of the xd's `Typed by hand:` block:
  `The clue for 33-34 was typed by the owner on the proof page (2026-11-13): no text for it was read from the scan.
  Their comment: "That's what the scan says."` (a helper is "a helper"; no account is named in the xd). The block
  is ship's own, after the xd's other notes, like `Answer key corrected:`; it is not in the row's `notes`, so the
  gxd export never takes it (gxd's Notes are the printed text and misprint notes; this is provenance). The
  provenance row, the ship record's row and the as-shipped file carry it as `typed` (`[{key, by, kind, at,
  note}]`; the record's row `[{key, kind, note}]`), the record's `counts.typed` counts such clues in what ships
  (absent when none), and the batch card, the as-shipped view and the proof page's "Notes in the xd file" show it.
- `unclassed`: no comment on the row and no `typos` entry, so nothing says whether the reviewer
  fixed a reading or corrected the print. It is applied, and reported: `blitz ship` lists each one
  ("unclassed <pid> <key> by <reviewer>"), and the record says `unclassed`. Holding these instead
  would be one line; it is the owner's call.

**Case 2: `corrections`**, one per `typos` entry for a clue or a header: `{key, printed, meant, by,
kind, via, at, fits, says, evidence, edit}`. Nothing is applied. `fits` says what the export will
find: `printed` (the xd that ships has the printed word once: the export puts the word meant in
its place), `already` (it has the word meant and not the printed one: the text review had put it
right before any reviewer saw it, so the xd is not as printed there; the export writes the note
only), `unplaced` (neither, more than once, or the entry is incomplete: the export leaves it
alone and says so). `says` is the line the proof page draws ("A71 is printed 'cockail'; meant
'cocktail'.").

A reviewer names a misprint with no edit, and that is all the above. When ship meets both, an edit
and a `typos` entry for the same clue or header, what the edit says decides (words are matched
whole: "Tow" is not in "Towel"):

- the edit has the printed word: it is a reading fix and stands as it is. This is the reviewer's
  shape (xword-ocr proofreview): an earlier step had put the word right, so the reviewer puts the
  text back as printed and proposes the correction; or they fixed a reading elsewhere in a clue
  that also has a typo. The correction fits `printed`.
- the edit has the word meant, once, and not the printed word (an old-style edit toward the
  correction): the word meant goes back to the word printed, what is left of the edit is applied
  (its record is `unclassed`, with `beside`), and an edit that was the correction and nothing else
  leaves the clue untouched.
- the edit has neither: it is a reading fix like any other, and the correction comes out
  `unplaced`.

The reviewer's own text is kept on the correction as `edit`.

`blitz ship-export` applies them (`ship.corrected()`): each correction that fits becomes the word
meant in the exported xd, with the note `A71 is printed 'cockail'; corrected to 'cocktail'.` (a header: `The title is printed ...`), after the printed
lines the Notes rule takes. The export's `corrections.tsv` lists every correction and what was
done with it (`applied`, `noted`, `not applied`). The publication's xd is not touched.

**Case 3: a key correction.** The letter is corrected in the shipped xd: by the reviewer's own
`cell:` edit, or from their entry when they made none. The xd's notes get a block,
`Answer key corrected:`, one line each, naming the square, what the key printed and what it was
corrected to: the entry's own `text` ("The answer key printed 'C' at r3c6; corrected to 'D', which
the crossing clues require."), or, where it gives none, `The printed answer key gave 17 Across as RE (and so 2 Down as EMEERS), presumably
in error (E at row 3, column 4). It has been corrected to RB and EMBERS (B).`, the form of Judge's
notes. The record carries `misprint: {printed, meant}`, `note` and the entry's `crop` as
`evidence.image`; the lines are the row's `notes`,
which the gxd export adds to the puzzle's notes. When the packet's key already had the letter
meant (corrected before review), nothing changes and it is noted all the same (`stage: "before
review"`). A key correction that doesn't say what the key printed and what was meant, names no
square, or doesn't match the square doesn't ship. A `cell:` edit with a comment and no `typos`
entry is a reading fix; with neither it is `unclassed`, and listed.

**`edits.packet`** is what the packet had already changed before any reviewer saw it (the text
review's `corrections` in `review.json`): `{key, what, before, after, by, stage: "text review",
why}`, `before` being the reading the packet's `ocr.json` holds for that clue, printed line, key
square or header (`read: false` when it holds none). The xd's `Text-Review:` header says how many
there were; this is the list. These are not classed. A clue, printed line or answer square read again from its crop
(xword-ocr record-reads: its `clue_changes` / `line_changes` / `cell_changes` entry, while the correction is still that
read's text) is credited to whoever recorded the read: its `by`, `stage: "read from the crop"`, and `via`,
from the text the read started from (its `was`). When that is not the OCR's reading, the text review keeps
its own entry, OCR → the read's `was`, with its note (1979-12-04 A28: the text review restored the clue, the
read added an apostrophe); the pages count changes by key
(collegian #20, 2026-12-14: 13 re-read note lines had been listed as the AI reviewer's text review).

**On the proof page.** The packet's `puzzle.xd` shows neither the key notes ship adds nor the
corrections it holds back, so the ship record carries both per puzzle (`notes`, `corrections:
[{key, printed, meant, fits, says}]`) and "Notes in the xd file" draws them as two blocks that
say so: "Answer key corrected" (added when it ships) and "Corrections of the print, proposed"
(not applied here; the gxd export makes them).

**No record, no ship.** A puzzle is held as `edit-unrecorded` (the import's: broken) when
- an edit is to a clue or a square the packet's xd doesn't have, so nothing says what it
  replaced (before 2026-11-11 such an edit was dropped without a word);
- anything in the headers, the grid or the clues differs from the packet's xd with no edit
  behind it, or ships as something other than its edit;
- an edit sits beside a misprint entry that doesn't say what was printed and what was meant;
- a key correction has no whole record.

Puzzles shipped before this have rows with `edits: {applied, from}` alone. `blitz ship <pub>
--proof ... --backfill-records` lists the rows that would give them their records (the standing
row, its `edits` made again from the ledger and the packet, `backfilled: <date>`); with `--write`
it appends them and touches no xd. It can only do this for a puzzle whose xd in `xd/` is still
exactly what the ledger and the packet make.

Not recorded yet: a hand fix made upstream of the packet (the publication's `fixes.toml`, a typed
grid) reaches the xd inside the packet and is named in the xd's own headers and on the proof
page, not in `edits`.

**A person's own misprint mark (since 2026-11-13).** On the proof page a clue row and each row of
the headers table have "Printed this way, but wrong…", and the answer key has "A letter the printed
key got wrong…". They write the same `typos` and `key_corrections` into the person's review as the AI
reviewer's (the site keeps them in the review; `blitz site-import` and `from_site` carry them to the
ledger), so the three cases above apply unchanged: a clue's or a header's stays as printed and the
export corrects it; a key letter is corrected at ship with its note. The page accepts a mark only
when the printed words are in the row's text once, whole (what ship calls `fits: printed`); when
the reviewer had typed the correction, the page puts the printed words back (blitz ships what was
printed). Each mark shows on its row with what will happen to it ("Stays as printed here; corrected
to … at the gxd export").

**Whose marks take effect: the rule's `marks`.** A `typos` or `key_corrections` entry takes effect when it is
the owner's (an account in the rule's `owner` list, or the owner's own tools), the AI proof reviewer's (decided
2026-11-11), or, with `marks: people` (the default since 2026-11-13, "the other reviewers can have power to mark
shit up"), anyone's. A helper's or a guest's mark that takes effect is the owner's in every way but two: one that
can't be taken (malformed, or naming words its row doesn't have) is dropped and shown "not taken" instead of
holding the puzzle (a guest's slip doesn't hold a puzzle; it never reaches the export either way), and it never
changes another person's edit (the table). With `marks: owner` (the owner's "Owner only for now" of 2026-11-13,
still available per publication), anyone else's (a helper, a guest) is a **proposal**: kept in the ledger, carried as `proposals` (`{key,
printed, meant, what, says, status: "waiting for the owner", by, kind}`) on the ship record's row, the
as-shipped file and the provenance row, shown on the proof page and in the as-shipped view as
"Proposed: waiting for the owner", and never applied: `ship-export` reads only `corrections`, and a
key letter is not corrected in blitz. A helper who also changed the square to their proposed letter
holds the puzzle as `proposal-waits` (a question for the owner, at the square's row), since shipping
their edit would correct the letter on their word; on the page a helper's key mark leaves the square
alone. An account on the rule's `ignore` list counts for nothing, not even a proposal. (Later, not
built: an Accept button beside a proposal on the proof page, shown to the owner only, that writes the
proposal into the owner's own review as their mark; the batch page would list proposals per puzzle.)

**A marked row ships as printed** (the cold review, 2026-11-13, three passes). "The row check", below,
is: the edit to the row stands when it keeps the printed words once; when it has the words meant once
instead (and not the printed ones), those go back as printed; any other edit (the words meant typed
twice or in another case, the printed words gone) holds the puzzle as `misprint-edit`, since nothing
can tell which words are the misprint and the row would ship other than as printed. A mark says nothing
about the rest of an edit: that is classed on its own evidence (a comment on the row: a reading fix;
none: unclassed, listed for the owner). The whole rule, for a clue's or a header's mark; "own edit" is
an edit to the marked row by the marker, "another's edit" one by another reviewer whose Ready counts:

| who marked | mark | own edit on the row | another's edit on the row | no edit on the row |
|---|---|---|---|---|
| owner | valid | the row check; the correction is proposed for the export | the row check (the owner's mark governs the row, whoever edited it) | the correction is proposed for the export (`fits` printed, or already); the printed words and the words meant both absent: `mark-invalid` |
| AI reviewer | valid | the row check; the correction is proposed for the export | a person's edit is never changed, dropped or overridden by the AI's mark: where the edit keeps the printed words once, it ships as it is and the correction is proposed; otherwise held `mark-disputed`, a question for the owner showing the person's edit (with its comment) and the AI's mark (fourth pass, 2026-11-13) | as the owner's |
| owner, AI reviewer | malformed | `mark-invalid` | `mark-invalid` | `mark-invalid` |
| helper, guest (`marks: people`, the default) | valid | the row check; the correction is proposed for the export, as the owner's | the other's edit is never changed by the mark: where it keeps the printed words once, it ships as it is and the correction is proposed; otherwise the owner's edit stands and the mark is shown "not taken", and another helper's or guest's edit holds the puzzle `mark-disputed` (the owner decides); an AI's edit gets the row check, as under the owner's mark | the correction is proposed for the export; its words absent from the row: dropped, shown "not taken" (not `mark-invalid`) |
| helper, guest (`marks: owner`) | valid | the row check; a proposal waiting for the owner, never applied at the export | the other's edit ships as it is, with its own records; a proposal waiting for the owner | a proposal waiting for the owner; nothing changes (also when its words aren't in the row) |
| helper, guest (either) | malformed | dropped, shown "not taken"; when it still names a clue or header and printed words: the edit stands only if it keeps them once, else `misprint-edit` | dropped, shown "not taken"; the other's edit ships as it is | dropped, shown "not taken"; nothing changes |
| ignored account | either | nothing (its Ready doesn't count, so its edits aren't applied) | nothing | nothing |
| anyone's, **declined by the owner** | valid | not taken, whatever else: shown "declined by the owner"; never corrected at the export, never in `corrections.tsv`; the marker's own edit is classed on its own | as the left; the owner's own edit on the row keeping the printed words once declines another person's mark by itself, also a mark made after the edit, which the owner may not have seen (their edit says what the row is; not an AI's mark: that one is proposed, as above) | not taken, as the left |

A key letter's mark (`key_corrections`, or a `typos` entry for a square): the owner's or the AI's, and under
`marks: people` a helper's or a guest's, is corrected here with its note (case 3), or held `edit-unrecorded` when it
doesn't match the square; a malformed one is `mark-invalid` (a helper's or a guest's: dropped, "not taken"). Under
`marks: owner` a helper's or a guest's is a proposal; with their own edit of the square to that letter it holds as
`proposal-waits`; another person's edit of the square ships as it is.

**The owner declines a mark: "not a misprint"** (the second cold pass, 2026-11-13: "the owner's decision overrides"
has to hold for the one input that changes the corpus). On a row carrying someone else's mark, the owner's proof page
has a "not a misprint" button; it writes `declines: [{key, printed, meant, by}]` into the owner's review (the site and
`from_site` carry it to the ledger, beside `typos`), and the button takes the decline back. The owner's own edit on
the marked row that keeps the printed words once declines another person's (a helper's or a guest's) mark on those
words too, unless the owner marked them themself: their edit says what the row is, and the page says so on the mark.
A declined mark, a key letter's included, is not taken under either `marks` setting: it is carried as a proposal with
`status: "declined by the owner"` and `declined_by`, shown on the proof page and in the as-shipped view under "Declined
by the owner", never corrected at `ship-export` and never in `corrections.tsv`; a declined key correction leaves the
letter as the key printed it (the marker's edit to the letter meant goes back, recorded; where the packet already had
the letter meant, the printed letter is put back with a record of class `decision`, the owner's). An explicit decline
counts on an AI reviewer's mark too. Ship reads the declines in the Readys that ship the puzzle; `ship-export` also
reads each of the owner's accounts' latest proof record in the ledger (`ship.owner_declines`), so a decline given after
a puzzle shipped holds at the export before the record is made again: a clue's or a header's correction is simply not
made; a key letter, already corrected in the shipped xd with its note, holds the puzzle back from the export
(`held-back.tsv`, `key-declined: … re-ship it first`) until `blitz ship --write` ships it again with the letter as
printed. A decline in a helper's or a guest's review does nothing, and is shown "not taken" with the other untaken input. `tests/test_ship_whose.py` runs these cells,
with the cold review's probe for a guest and for a helper.

**Two marks on one row or square that say different things** (since 2026-11-13; same words from several reviewers
are one mark). The owner's is taken and the others are shown "not taken"; with no owner's among them, a person's is
taken over an AI's (an AI never overrides a person); two people's (helpers, guests) hold the puzzle `mark-disputed`,
a question for the owner with each mark as an ask, and neither is taken. `tests/test_ship_whose.py` runs these cells.

**What a mark may hold** (fix B). Ship takes a mark only when its key names a clue, a header or (a key
letter) a square; its printed and meant (corrected) words are text of one line, with no tab or
control character, at most 200 characters, and differ; a key letter's are one letter each; and the
printed words (or, already corrected, the words meant) are in the row's text. Otherwise the puzzle is
held as `mark-invalid` (`ship.mark_problem`), and the mark reaches neither the xd nor `ship-export`.
`corrected()` checks the same before it applies anything, and `corrections.tsv` never carries a tab or
a line break. A clue's or a header's edit with a line break, a tab or another control character is
refused at import (`edits-unapplied`); a printed line's text may hold line breaks and nothing else of
the kind.

A dry run writes none of this. Three options write the record alone and ship nothing (status
only, for a batch that isn't shipping yet): `--record` (the publication repo's
`pipeline/ship/<batch>.json`, with the editions and the manifest, after taking the review site's records it used
into the ledger: The edition, below), `--snapshot <folder>` (a `ship.json` there) and `--publish` (the
site's copy). Without `--write` a passing puzzle shows as ready to ship, never as shipped.

## The xd as it will ship

Each of those (and `--write`) also writes, for every puzzle the rule passes (ready to ship, or
shipped and unchanged), the exact xd text `--write` writes for it, made in the same run by the same
code, with the record of every edit behind it. One JSON file per puzzle beside the record:

| copy | where |
|---|---|
| the publication repo (`--record`, `--write`) | `pipeline/ship/<batch>/as-shipped/<pid>.json` |
| a snapshot (`--snapshot <folder>`) | `<folder>/as-shipped/<pid>.json` |
| the site (`--publish`) | `batch/<batch>/as-shipped/<pid>.json`, beside `ship.json` |

`{_about, pid, xdid, batch, run, at, status, xd, xd_fp, packet, packet_xd, decision: {rule, ai_ready,
why, said}, edits: {records, packet}, corrections, notes, printed, edition}`: the shape of the puzzle's
provenance row, with the text, and the edition made from it (The edition, below: `{status, path, xd, xd_fp,
sha256, held, corrections, declined, notes, kinds, notes_from, title}`). `at` is the record's; `xd_fp` is `fingerprint(xd)`, and the record's
row for the puzzle carries the same value as `as_shipped`, so a page can tell a file from another
making of the record. A helper is "a helper" and the owner's site account "the owner", as in the
record's public copy. A puzzle that no longer passes loses its file when the record is made again,
on the site too (`--publish` removes it: `ship.stale_as_shipped`). A file whose fingerprint isn't the
record's is drawn under a warning.

The batch page's "Ready to ship" and "Shipped" cards link to it (`?b=<batch>&ship=<pid>`): the text,
which decision ships it, every edit's record (each linking to its row on the proof page), the
misprints kept as printed with what the edition does, the text review's own changes, and the edition
made from the xd ("what the publication publishes"), labelled, with its corrections, the marks the owner declined and
its puzzle notes (or why it is held). The proof
page draws the same file under "The xd as it will ship". Both draw only what the file says, and say
"not recorded" when the record points to a file that isn't there.

## The edition (since 2026-11-16)

Since 2026-11-25 the manifest ends with three columns for a reader that takes it as a feed (gxd-downloader, which will
fetch it and import what changed): `updated_at`, the date the row's file last changed (its edition, or its
transcription while it has none; it moves only when that file's sha256 does); `form`, the file's shape (`v1` the
blank-line xd, `v2` EPP's field form, blitz design/xd-fields.md); `page_url`, a page that resolves for the puzzle (its
record page once one is published, else its proof page). A field-form transcription is its own edition: the edition step
rewrites nothing and adds no Puzzle notes block (its `## Printed` holds those lines). A misprint mark given on the review
site for such a puzzle is listed in the edition's corrections as not applied and holds nothing: it takes effect when
it is written into the transcription as a field (`^Correction:`, `<Header>-Correction:`).

The last step of a publication's process is **publishing its edition** (`design/publishing-editions.md`). EPP makes
two layers of every shipped puzzle (the owner's decision of 2026-11-13): the **transcription**, `xd/<xdid>.xd`, the
puzzle as printed (everything above: reading fixes applied, key letters corrected with their note); and the
**edition**, `edition/<xdid>.xd`, derived from it by rule and never edited by hand. The edition is what the
publication publishes, for any downstream reader; the transcription is its evidence. "Publish the edition" is never
the review site's publish (`site-publish`, `site-publish-batch`, `ship --publish`). The code is
`src/blitz/edition.py`; `corrected()` and the Notes rule (`NOTE_LABELS`, `notes_labels()`, the ledger's
`notes-rule:<pubid>`) moved there from the gxd export, which imports them back and works as before.

```
uv run blitz edition games                      # the editions and shipped.tsv, from the repo alone
uv run blitz edition judge --older-path         # Judge's one-off manifest (below)
```

`blitz ship --write` and `--record` run it too. **Nothing it writes rests on data the repo doesn't hold**: before
making anything, `blitz ship` (`--write` and `--record` alike) appends to the ledger the review site's records its
plan used (Ready and Not ready with their marks and declines, the publish marks: `take_in_site`), then makes the
editions and the manifest, then the ship record, all from the same ledger. `blitz edition` reads only the repo:
`xd/`, `provenance.jsonl`, the ledger and the as-shipped files. So `blitz edition` run after `blitz ship` gives the
same editions and manifest, and the record's `edition_published` and `editions_published` agree with the manifest.

It reads, for each puzzle in `provenance.jsonl`:

- the transcription in `xd/` (never written by this step);
- its **marks**: the corrections of the print that count under the ship rule (`marks`, whose marks take
  effect, as "The record of every edit" says), with the **evidence** of earlier swaps (the packet's text-review
  changes, the edit records). They come from the freshest record that describes this very transcription (same
  fingerprint): the ship plan being made (under `blitz ship`), else the as-shipped file the last record left
  (`pipeline/ship/<batch>/as-shipped/<pid>.json`), else the provenance row. When none of them has the
  transcription's fingerprint, nothing is guessed: the edition is held (`marks-stale`). When the source changes from
  one run to the next, the run says "made again from <source>". So a mark added on the site after a puzzle shipped
  reaches the edition at the next `blitz ship --record` or `--write` for the batch, which takes it into the ledger;
- the owner's **declines** ("not a misprint"), from each of the owner's accounts' latest proof record in the
  ledger: one given on the site after shipping reaches the ledger at the next `blitz ship`, and the edition with it;
- the **Notes rule** (`notes-rule:<pubid>`, else intro and instructions) and the row's kept printed lines
  with their labels;
- the transcription's key-letter corrections, for the hold below.

What it does, in this order:

1. Each mark that counts and wasn't declined is applied by `corrected()`, in a fixed order (key, printed, meant),
   where that is mechanical: the printed words, whole, exactly once in the clue or header the mark names; the
   words meant take their place, and the note "A3 is printed 'Tow'; corrected to 'Two'." (the pair's label in a
   linked-ends xd: "The clue for 1-2 is ..."). Where the row already reads the words meant (ship's `fits:
   already`), the note alone, but only when a record shows the printed words were there and were swapped (a
   text-review change or an edit record on that row, its before with the printed words and its after with the
   words meant); otherwise the edition is held, and that mark's row in `corrections` says `done: holds`, with no note
   (`NOTED_NEEDS_EVIDENCE`, the project manager's default pending the
   owner: the reviewer's probe, printed "ZZQX" meant "insect", wrote a false note without it). A malformed mark,
   or one naming a key square, is never applied.
2. **A Title from the feature heading.** A transcription with no `Title` and a `Feature` gets the feature heading
   as its edition's `Title`, written as the first header (`feature_title()`; the owner, 2026-12-02: the printed
   feature heading is the puzzle's name on the page when it has no other, and gxd's EDITORIAL.md says the same of a
   series heading). A heading read together with its byline (`Illustrated Crossword * by <Author>`, the Author being
   the xd's own) is cut before the byline, with whatever was read on after it (the Collegian's answers line), when it is plainly
   one (the Author has more than one word, or a star or separator stands before "by"), and stars and separators left at its end are dropped. An Author spelled another
   way than in the heading leaves the heading whole. A field-form xd is not given a Title this way: its edition is
   its transcription. The `Feature`
   header stays, and the transcription stays without a Title. A puzzle with a Title of its own keeps it, whatever its
   Feature. The record says so (`title: {text, from: "feature", feature}`, and `title` among `kinds`), and the batch
   page and the proof page's "as it ships" view say the Title is the printed feature heading. A heading that is only
   a number (`Crossword Puzzle #7`, read as `Number: 7`) is not covered: nothing records it as a feature.
   **Difficulty marks leave the Title.** The stars a paper prints after a puzzle's name (`Boo! ★★`, GAMES's
   difficulty) are not part of the name: the edition's Title is the name alone and the marks go in a `Difficulty`
   header after it (the owner, 2026-12-02), whether the name is the transcription's Title or the feature heading.
   An asterisk among the marks is the OCR's reading of a star and is written as one; the hollow star is kept. The
   marks must be set apart from the name by a space, or be two or more (`S.O.S.**`), or be a star itself; a single
   asterisk with no space (`Score: 3-0*`) is left alone. An xd with a `Difficulty` header of its own keeps its Title whole.
   A puzzle printed with two clue sets and no marks after its name takes them from the sets' printed headings, as the
   xd's `Clue sets:` note records them: `Difficulty: Hard: ★★★; Easier: ★` (`from: "clue sets"`).
   Not yet: the record pages and the batch list read the transcription, so they still show the name with its stars. The transcription keeps its Title
   as printed. The record says so (`difficulty: {marks, from, printed}`, and `difficulty` among `kinds`).
   **A header that runs on is cut** (2026-12-06, from the header review's findings). The box a heading is read from
   often holds the feature's name, the puzzle's name, its byline and a clue set's heading on one line, and the
   transcription keeps what was read. The edition cuts by what the xd's own other headers show, never by a guess at
   the page: a `Feature` before the puzzle's own Title where the Title stands in it after other words with the
   byline next, else before its byline (plainly one, as above), with the stars and separators left at its end
   dropped (a cut that would take difficulty marks out of an xd with no `Difficulty` header is not made); a `Byline` that ends
   "by <Author>" after the feature's name or the puzzle's begins at "by"; an `Author` followed by a comma and a job
   title (`, Crossword Puzzle Editor, The New York Times`) is cut at the comma before the title, and the Byline
   keeps the title. This
   is done last, so the Title and the Difficulty are taken from the heading as it was read. Words of the page before
   a feature's name (`FOLD THIS PAGE The World's ...`) are not covered: that is a reading fix, made on the proof
   page. The record says so (`headers: [{header, text, printed, why}]`, and `headers` among `kinds`), and the batch
   page and the proof page's "as it ships" view show each with what was read.
3. **The notes.** The edition's notes are the puzzle's own and EPP's editorial ones, close to gxd's editorial
   standard (the owner, 2026-12-14; `design/publishing-editions.md`, "The edition's notes"). Of the transcription's
   notes blocks, the edition leaves out the pipeline's working notes (`edition.PIPELINE_NOTES`: `Assembly flags:`,
   `OCR review flags:`, every `Text step, ...:` block, `Warnings:`) and the raw `Printed with puzzle:` block
   (`editorial_notes()`); it keeps `Answer key corrected:` and `Answer key illegible:` (ship's key-letter notes)
   and `Clue sets:` (the two-clue-set decision). A block it knows neither way stays, and is listed in the record
   (`notes_other`) and the run's summary, to be decided. Then it adds a `Puzzle notes:` block, the printed lines
   the Notes rule takes, one entry each, and a `Misprints corrected:` block, one line per correction. Nothing else
   in the file changes: headers, grid and clues are the same bytes, and a transcription with nothing to leave out
   is not rewritten. The record pages (`records.py`) leave out the same working notes, from the same list.
4. **A hold** writes no edition file (an old one is removed) and says why, with a code:

| code | when |
|---|---|
| `mark-unplaced` | a mark that counts whose printed words aren't in its row exactly once, and whose words meant aren't there either; or whose words meant are there with no record of the swap. The step never guesses which words are meant |
| `mark-invalid` | a mark that is malformed, or names no clue or header (a key square's mark is ship's) |
| `key-declined` | the transcription carries a key-letter correction the owner has since declined: the transcription itself is wrong until `blitz ship --write` ships it again |
| `marks-stale` | no record of the puzzle's marks has the transcription's fingerprint (the file in `xd/` was changed outside `blitz ship`) |
| `notes-head` | a printed line the Notes rule takes reads as one of the edition's block heads |

Same inputs, same bytes: nothing in the text depends on the time or the order of the ledger, and fingerprints are of
the text with LF line ends. **What it was made from** is in `pipeline/edition.json`, one entry per xdid: `{status
(made | held), inputs_sha256, inputs: {version, transcription_sha256, marks, evidence, unrecorded, declines,
notes_rule, printed, key_corrections}, marks_from, notes_from, made_at, held, corrections: [{key, printed, meant, by,
done, note, kind}], declined, notes, kinds, title (when the Title is the feature heading), notes_dropped and
notes_other (the heads of the transcription's notes blocks left out, and of those kept without being known; each only when
there are any), edition_sha256}`. `kinds` has `working-notes` when blocks were left out. Who marked a correction is kept in `corrections` but
not hashed (the public as-shipped copy names people differently). An edition whose inputs hash and file are as
recorded is left alone (`made_at` too); any change to the transcription, a mark, a decline, the Notes rule or the
printed lines makes that one again. `version` is `edition.code_version()`, a fingerprint of the code that makes the
text: a change to it makes every edition again.

**Publishing the edition.** The owner presses "Publish the edition" on the batch page; "Take the edition back"
undoes it (with a confirm: it recalls nothing a reader already took). It is an owner-only gate, and it goes by
account id, never by the name typed on the proof page:

- the site's `edition_publish` table (`site/schema-8-edition-publish.sql`) takes and changes a row only from an
  account listed in `edition_publishers`, and never deletes one (taking the edition back is a row with `published`
  false; a delete before `blitz ship` takes a row in would make a publish vanish); the batch page shows the button
  only to such an account;
- `blitz ship` takes a row into the ledger only for the batch it is shipping, as `{id: "publish-edition:<batch>",
  answer: publish | unpublish, by: "<name> (review site)", account: <user_id>, via: "review site", at}`
  (`from_site`), and it counts only when `account` is one of the ship rule's `owner_ids` (`edition.publications`).
  The only other records that count are those `blitz edition-publish` writes (below).

**From the command line** (since 2026-12-14): `blitz edition-publish <pub> --batch <b> [--batch ...] [--take-back]
[--write]` appends a `publish-edition:<batch>` record per batch to the publication's ledger, which the next `blitz
edition`, `blitz ship` or `blitz puzzle ship` reads like any other. Without `--write` it is a dry run: per batch, how
many shipped puzzles' editions would become published (or held again, with `--take-back`), each row that stays held
whatever the mark with its `why`, each row about to be published that the batch's ship record (`pipeline/ship/<batch>.json`)
doesn't count as shipped (held there since, e.g. the Collegian's `collegian1979-12-04`, `proof-stale`: published with
the rest, so the person publishing decides about it first), and the record it would write; nothing is written. A batch whose mark already says
what is asked gets no record, so a second run writes nothing; a batch the publication never shipped is refused. The
records are of two kinds, told apart by the shell the command runs in, never by a name typed:

- **the owner's own run**: a shell with no agent in it (no `CLAUDECODE` or `CLAUDE_CODE_ENTRYPOINT`, which Claude Code
  sets in every shell it runs). `{by: "<owner> (blitz cli)", via: "blitz cli"}`, the owner's name being the ship
  rule's first `owner` (else git's `user.name`). It counts as the owner's own tools always have. `--owner-said` is
  refused here, so the owner's run can't be written down as an agent's.
- **an agent's run on the owner's word**: a shell with an agent in it, only with `--owner-said "<the owner's words,
  verbatim>"` and `--said-on YYYY-MM-DD` (a real day, no later than today); without both it is refused.
  `{by: "Claude for the owner", via: "agent for the owner", owner_said: {quote, on}}`, as the `reread` reason credits
  Claude for the owner with the owner's words quoted (blitz #212). `--asked "<the question he was answering>"`, never
  required, keeps the question beside the quote (`owner_said.asked`): a short "Yes, publish" makes sense only next to
  it. The pages show it after the quote ("answering ..."); it is never counted, and a record without it is unchanged.

**The shell is a guard against mistakes, not a security boundary.** An agent that unsets the two variables (`env -u
CLAUDECODE -u CLAUDE_CODE_ENTRYPOINT blitz edition-publish ...`) is recorded as the owner, and its record can't be told
from his. What makes an owner's record checkable is the owner's own commit of the ledger line; what makes an agent's
checkable is the owner's words quoted in it. (The owner running it from a shell that carries the agent variables, such
as the Claude app's Terminal panel, is refused as an agent's run: that fails safe.)

`edition.counts_as_owners` is the whole rule, an allow list, each `via` matched exactly: a review-site record (`via:
"review site"`) with an `account` among `owner_ids`; the owner's run (`via: "blitz cli"`); an agent's on the owner's
word (`via: "agent for the owner"`, or the older `"owner's word"` the set-asides of 2026-12-02 use) with `owner_said`
holding a quote that isn't blank and a real day. Nothing else counts: no `via`, an AI reviewer's (`"agent review"`),
any other label (`agent`, `call`, `watch`, `conversion`), or one cased or spaced differently. Until 2026-12-14 the rule
counted every record that wasn't the site's or an AI reviewer's; every publication's ledger then held only the owner's
site records (games-1977-79, games-1980-82, nyw-1914-s1), which count under both rules. Among the records that count, each
batch's latest (by `at`) decides, whichever way it came: an older site record and a newer CLI one, the CLI one; a
take-back is a record like any other.

**This loosens the owner-only gate of 2026-11-16**, which was by account id alone. The reason: that account id belongs
to one browser (the site signs people in anonymously), and the owner, working from another device, can't see the button
at all ("Well I can't even find the publish button so i guess we're stuck unless we do something", 2026-12-14). An
agent's record is not a person's proof of who decided; what makes it checkable is the owner's words in the ledger, beside
the record, and the pages drawing them. The owner's standing instruction of 2026-12-13 ("if you can approve it from the
CLI you have my permission to do so") is what an agent quotes when he has asked for a batch's edition to be published.
The ship record's `edition_published` carries `said: {quote, on}` for such a record; the batch page and the results page
draw who published, when, and the quoted words. In the public copy the owner's own record (site or CLI) reads "the
owner"; "Claude for the owner" and the quote stay as they are.

**One-time setup** (the owner's). The site signs people in anonymously only, so the owner's account id belongs to
one browser: submit a review once on the proof page in the browser you will publish from; take that account's
`user_id` (its row in the site's `proofs` table, or Authentication -> Users in the Supabase dashboard); run
`site/schema-8-edition-publish.sql` once in the Supabase SQL editor; add the id to `edition_publishers` (the insert
line in that file) and to `owner_ids` in each publication's `fixes/ship-rule.json`. Repeat if that browser's site
data is cleared. A sign-in with a provider, one id on every browser, is a follow-up.

**Careful with `--decisions <file>`.** `blitz ship --record` and `--write` write the records they use into the
publication's ledger, including those from a file given with `--decisions`. Point a hand-made decisions file only at
a scratch copy of a publication repo.

The ship record carries `edition_published: {published, at, by[, said]}` ("the owner" in the public copy) and
`editions_published`, the manifest's count of this batch's published rows. The batch page draws both above the
queues, with the editions made and held (each held one linked to its xd as it will ship), and a mark given on the
site since the record as "since the record", not yet counted. Each shipped card says "Edition made" (with the
corrections) or "Edition held: <code>".

What the owner's publish covered: the publish-edition record lists the xdids it published (`editions`, from
`blitz edition-publish`'s plan), and the ship record's `edition_published.covers` says, of the puzzles whose editions are
published now, how many that record covered (`count`) and which were shipped into the published edition since
(`since`), with `how` it knows. A publish record from before the list goes by the as-shipped files' times: a puzzle
shipped, or shipped again changed, after the record's `at` is `since`; one with no as-shipped file is `unknown`. The
batch page puts only `count` under the owner's words, and names the `since` puzzles apart, on no recorded word (the
Collegian, 2026-12-14: "Yes, publish" covered 117 puzzles; 11 more were shipped into the published edition later, on
words recorded only in a PR).

**The manifest**, `shipped.tsv` at the publication repo's root: the publication's list of its editions, the contract
with any downstream reader (design/publishing-editions.md). It names no reader. Its exact format:

- UTF-8, LF line ends, tab-separated, a header line, then one row per xdid in xdid order; no tab or line
  break inside a value (`ship.CONTROL` turned to spaces).
- Columns, in this order: `xdid date number status why transcription transcription_sha256 edition
  edition_sha256 shipped_at batch published record_url proof_url updated_at form page_url`. The last three were
  added on 2026-11-25, at the end, so a reader of the first fourteen is unchanged.
- `updated_at`: the date (YYYY-MM-DD) the row's file last changed: its edition, or its transcription while it has no
  edition. It moves only when that file's sha256 does, so it is the one value in the manifest that depends on the day
  the step ran. `form`: `v1` (the blank-line xd) or `v2` (EPP's field form, `design/xd-fields.md`), read from the
  transcription. `page_url`: `record_url` when there is one, else `proof_url`.
- `date`, `number`: the transcription's `Date:` and `Number:` headers as they are. `transcription`,
  `edition`: paths in the repo (`xd/<xdid>.xd`, `edition/<xdid>.xd`); empty when there is no such file.
  `*_sha256`: the full sha256 of the file's text with LF line ends, lowercase hex. `shipped_at`, `batch`: the
  provenance row's. `published`: on a published row, the date (YYYY-MM-DD) the owner published the edition of its
  batch; empty on a held row (one in a published batch included); on a withdrawn row, the date it had (below). `proof_url`: the proof page. `record_url`: only a page recorded as published, in
  `pipeline/record-pages.tsv` (`xdid url`), never made from the URL pattern; today no publication has that file, so
  it is empty everywhere but Judge's one-off manifest, which copies Judge's live pages from its older list
  (`gxd-exports.tsv`). The World's list names record pages that were never published (404), and they are not copied.
- `status`: `published` (edition made, the batch's edition published, nothing holding it), `held`, or `withdrawn`.
  `why` is empty for a published row, except for a code on the edition's own list (`edition.CODES`: today
  `cryptic-no-key`, published with the code, pending the owner); for a held row it starts with a code (an edition
  hold above; `not-published`; `no-provenance` for a file in `xd/` that `blitz ship` didn't ship, as GAMES's
  `games1977-09-01`; `older-path` for Judge). A row is never dropped: a puzzle no longer in `xd/` stays, `withdrawn`,
  with its row's last values, and its edition file is removed. Those last values are kept on purpose: `transcription`,
  `edition` and their sha256s name the files that were there (neither file exists any more), and `published` is the
  date its edition had been published, so a reader can tell what it once took. So on a withdrawn row, and only
  there, `edition` names a file that is gone and `published` is not empty. **Taking a shipped puzzle out** is a
  person's decision, not a file deleted by hand: a set-aside or a "not a crossword" (`setaside:<pid>`, `drop:<pid>`)
  recorded by a person after the puzzle shipped makes its row out, and the next `blitz ship --write` removes its file
  from `xd/` (`take_out()`; the repo's history keeps it, its provenance row and its pinned xdid stay, so the id is
  never given to another puzzle). A record the pipeline wrote (triage's own drop, an AI's: `by_person()`) never takes
  a file out: the row's `withdraw.state` is `awaits-person`, the file and the edition stay, and the batch page and
  the run say so. The manifest's `why` carries the person's reason, read from the ledger so the repo alone gives it
  again, with the person named by role ("not in xd/: shipped, then taken out (set aside: <note> (the owner))").
  The record's row has `withdraw: {xdids, by_person, state}` (`to-take-out`, `taken-out`, `awaits-person`), which the
  batch page draws; a dry run lists what `--write` would take out. `--record` alone takes nothing out (the puzzle's
  as-shipped file goes with the record, and its edition stays published until the write). A puzzle gxd has already
  taken (`gxd_mr` or `exported` set in `gxd-exports.tsv`) keeps its row there. An edition
- A published puzzle that a later run holds (its Ready gone stale, or a Not ready on its current version) is not
  withdrawn: its file in `xd/`, its edition and its manifest row stay as published. The record's row is `held` with
  its reason and carries `published: {xdid, at, xd, packet_xd, why, held_on}`: the version it shipped on
  (`packet_xd`) and the one it is held on now (`held_on`). Its as-shipped file stays as it was published: neither
  `--write` nor `--publish` removes it (`kept_as_shipped()`), and the batch page says "Still published" with a link to
  it. (PM, 2026-12-14: a write had deleted the files of 10 published Collegian puzzles whose Ready had gone stale.)
  taken back puts the batch's rows back to `held: not-published` (not a withdrawal). The gxd export's own hold list
  (`NOT_EXPORTED`) is not consulted.

**Judge** was shipped by the older path, before this step: no provenance rows, no editions made by rule. Its `xd/`
files are transcriptions (they carry `Source:`, `Provenance:` and the OCR's flags), not editions. `blitz edition
judge --older-path` (a one-off, refused when the repo has `provenance.jsonl`) lists each with its transcription and
no edition, `held`, with `why` "older-path: shipped before the edition step; its edition went out by the older path,
not through this manifest, which lists the transcription only". So a reader has nothing to take from Judge's
manifest until Judge's editions are made by the step. Its older list gives `record_url` and `proof_url`; a puzzle
that list has and `xd/` lacks is withdrawn. `blitz edition judge` without the flag is refused.

## Where the printed lines land

The record's row for each puzzle carries `printed` (`ship.printed_place`): where the packet's printed
lines land in its xd and what the import does with a keep, a discard or a text edit of one: `{head:
"Printed with puzzle:", lines: [the numbers of the packet's lines the block is made of, in its order]
(null when the xd's block isn't the packet's kept lines), edits: applied | held, fixed: [the lines a
header was read from], says}`. `applied`: the import writes the block again from the kept lines in the packet's order (`apply_linked` for a
linked-ends puzzle, `apply_printed` for any other, since 2026-11-25). `held`: the xd's block isn't the packet's
kept lines, so nothing says where an edit lands; a Ready carrying such an edit holds the puzzle (`edits-unapplied`).

The proof page's "Notes in the xd file" draws that block with the review's own keeps, discards and
line edits, labelled "preview with this review's edits: not yet the shipped text", the packet's block
under it, and redraws it on each such edit. It works out nothing but which of the packet's lines are
kept (the page's `printedBlock`, which `tests/test_proof_edits.py` runs against `apply_linked` on real
packets). The record, not the packet, carries the place because it exists for every packet already
published (no packet is rebuilt for it), and because what the import does with the edit is ship's
to say. With no record of it, the page says so and shows the packet's notes. A kept printed line
over 300 characters is flagged on its row and in the preview.

### A printed line read again from its crop (since 2026-12-14)

The owner, 2026-12-14: "Yes correct ocr errors." (on the Collegian's "Answers in ..." notes). An agent reads a
kept printed line from its crop, blind, two or three times, and xword-ocr `record-reads` (a `line` read)
records it in the packet: `corrections['line:B6']` the text, `supplied['line:B6']` the crop and the readings,
`line_changes` {line, was, now, by, why, at} (formats/proof-packet.md). ocr.json keeps the line as read.

- **Where it lands.** The shipped xd's printed block is written from the kept lines as corrected, so it takes
  the new text. The packet's `puzzle.xd` changes only when its own block held the line (then it is a new
  version, and a Ready before it no longer counts); otherwise the packet's version, and the Ready on it, stand.
- **Its record.** It is the owner's case 1, a reading fix applied by `blitz ship` (above): one
  `edits.records` entry per line the shipped block takes and the packet's xd doesn't hold, `{key: line:B6,
  what: "printed line", class: reading, before, after, by, kind: ai, via, at, stage: "read from the crop",
  why, evidence: {proof, image, box, readings, decided?, cut?}}` (`ship.read_records`). `by` is whoever
  recorded it ("Claude for the owner", quoting the decision), not the text step or the AI reviewer. A
  Ready's own edit to the same line is that reviewer's record instead.
- **Shipping again.** A shipped puzzle whose xd the reads change ships again on their own reason, with no
  flag: the reads are a reading correction, not a rule (`--reform` is for what a publication rule gives).
  The provenance row carries `reread: {why, lines: [{key, was, now, by, at}], was: the old xd's
  fingerprint}`, and the batch record's reason says "shipped again: printed line(s) read again from the
  crop and corrected: ...". ship compares the shipped file with the new text with the reads undone
  (`ship.undo_reads`), so whatever else changed is judged as before (a rule's note still needs `--reform`;
  while it waits, the reads wait with it).
- **A key letter illegible in the print** (review.json's `illegible`, xword-ocr record-reads), recorded after the
  puzzle shipped: its `Answer key illegible:` note is a change to a shipped xd, so it waits for `--reform` like a
  rule's (`ship.inferred_added`). Without the flag the puzzle stays shipped, `reform: {pending, why}` on its row;
  with it, it ships again and the provenance row carries `inferred_added: {why, keys, was}` and the reform's why.
  If it ships again for another reason, the note goes with it and the reason says so.
  Any change to the note waits the same way: a square added to a note the shipped xd has (only the new
  squares are named), a line reworded or gone. ship compares the two files with the shipped note in place of the new one.
- A reading may carry its reader's doubts (xword-ocr #111). Where the readers doubted only a letter's case (the
  Collegian's i of "in" prints like an I), the line keeps its shipped case (`kept_case`, the PM's rule of
  2026-12-14): nothing ships for it, and its crop and readings are still recorded as the source. A read record's
  evidence carries `kept_case` when the corrected line kept one.

### What the rules gave stays recorded (since 2026-12-14)

provenance.jsonl is append-only and its last row for a puzzle stands, so a row must not drop what an earlier one
recorded about the publication's rules (the reviews of collegian #19 and blitz #212):
- a `--reform` row's `reform.headers` names every rule-given header the xd holds (`rule_headers_in`), each with
  `added` (this ship put it there) or not (the xd had it already, e.g. a batch manager's Feature the rule now gives):
  the standing row always says where the line came from.
- a shipped puzzle that ships again for another reason (a printed line read again) carries the earlier row's
  `reform` into its new row (`rules_kept`): its `why` and `was`, the rule-given headers and placed notes the new text
  still holds, and `carried: {from: <the earlier row's ship date>, why}`. The batch record's reason doesn't say
  "--reform" for it: nothing was reformed.
- A header that is in the packet's own xd (read from the page, as the Collegian's "Feature: Crossword" on some
  1979 pages) isn't a rule's: its source is the packet, shown on the proof page.

### A printed line's label (since 2026-11-13)

Each printed line the text step didn't take a header from has a label saying what it is (xword-ocr textstep:
`instructions`, `test-solver`, `intro`, `credit`, `kind`, `answers`, `section`, `furniture`, `other-puzzle`,
`other`; `ship.LINE_LABELS`). The label is not in the xd's text: the `Printed with puzzle:` block holds the kept
lines' text only. It is in the provenance row's `printed`, `[{label, text}]`, which the gxd export's Notes rule
picks from (`intro` and `instructions` unless the owner set the rule on the batch page), and it is what the text
step's keep went by (`section`, `furniture`, `other-puzzle` discarded; the packet records the keep it made). The
proof page's "the text step says it's …" menu on a line's row writes `label:B<n>`.

The import applies it to any puzzle, linked-ends or not: the line's label in `printed` (and so in the as-shipped
file) is the reviewer's, with a record of class `decision` (`before` the text step's label, `after` the
reviewer's, `line`, `kept`). It is a decision about what the line is, not a reading fix: nothing in the line was
read differently. It changes no keep: the line is in the block when it is kept (the packet's keep, or the
reviewer's `keep:B<n>`), as the page's preview of the block shows. It is refused (`edits-unapplied`,
`ship.label_problems`) when the value isn't one of the labels, the packet has no such line, the line is one a
header was read from (it has no label of its own), or the packet records no keep for the line (the page would
then keep or discard it by the new label, the import by nothing recorded).

**"This line is the title."** The menu has no title, and the import makes no header from a label. A title is a
header, given in the headers table (its value, `meta:title`, applied in any puzzle; or its line, `ev:title`, which
the import still refuses). So a `label:B<n>` of `title` (`ship.SAID_LABELS`) is taken as what the reviewer said of
the line, not as its label: the line keeps the text step's label, its keep is applied as any other, no `Title:` is
written, and the record (`printed line label`, `before` = `after`, `said: "title"`, a `note` saying so) keeps the
reviewer's word. That leaves the "no title printed" gap a publication rule records (the World's chain C1) as it
was, and a misprint mark on the Title row as it was: with no `Title:` in the xd, a mark there names words the row
doesn't have (`mark-invalid`). A printed line takes no misprint mark (a mark's key is a clue's, a header's or a
square's).

Why a line like this should not become the title, even when a reviewer calls it one: New York World No. 7 is read
from the Minneapolis Journal's reprint, whose heading is "CROSS-WORD PUZZLE NO. 5". That is the reprinting paper's
own series label, not the puzzle's title: the canonical number is the FUN series' 7 (`Number: 7`), and the owner
(2026-11-13) takes the Journal's "No. 5" as a misprint to discard, not a title ("it'd be a little bit weird to title
the puzzle number 5"). The owner's first Ready had kept B1 and relabelled it `intro` (a label, which the import
applies: it would ship first in the block); the owner discards B1 instead, and No. 7 ships with no `Title:` and
B1 out of the block.

A printed line's text may hold line breaks (a paragraph break: Shift+Enter, or "new line", on the
proof page). Each is a line of the block (`ship.block_lines`); an empty line is refused (the block
ends at one). A clue's or a header's text is one line of the xd, and the page refuses a break there,
saying so.

## Linked ends (the New York World's FUN, 1913-14)

Their xd is a different shape (xword-ocr `linkedends.py`): the header says `Clues: linked ends`,
each clue line is labelled by the numbers printed in its word's two end squares (`1-2. An insect.
~ BEE`; the slot's own label, `A4.`, where a number wasn't read), the across words' lines come
first and then the down words', a word printed in the grid has no line, the notes' `Numbering:`
section says which square has which number, and `_` is the template outside the puzzle. Since
2026-11-12 `blitz ship` applies a reviewer's edits to such an xd (`ship.apply_linked`), each with
its record under the same three cases. The proof page keys a clue by its word's standard label,
and so do the records (`clue:A6`, with the printed pair in `pair`).

| edit | what the import does | record (`what`) |
|---|---|---|
| `clue:A6` | the text of that word's line; the line keeps its pair | `clue`, with `pair` |
| `cell:r4c8` = a letter | the key's square; the answers of the words through it follow | `key square`, with `words` |
| `grid:r3c10` (`.`, `_`, `#`; the page writes `cell:r3c10` beside it) | the square's kind: `_` takes it out of the puzzle, `.` with a letter puts it in | `grid square`, under the `grid:` key, the `cell:` edit named in `with` |
| `num:r3c5` (a number, a letter, or empty) | the Numbering section is written again; a line whose word's end it touches takes the pair the ends then give, or its slot's own label when an end has no number | `square number`, with `pairs` (the lines relabelled) |
| `line:B4` | the line's text in the xd's `Printed with puzzle:` block, and in the row's `printed` (which the export's Notes rule reads) | `printed line` |
| `keep:B3` | the line joins or leaves that block and `printed` | `printed line kept`, class `decision`, with the line's text |
| `label:B3` | the line's label in `printed`; nothing in the xd's text (A printed line's label, below) | `printed line label`, class `decision` |
| `meta:title` and the other headers | as in any xd | `header` |

A key correction's note names the words by their pairs ("The printed answer key gave 5-6 as ...");
a proposed correction of a clue's print says "The clue for 5-6 is printed ...".

**What isn't applied holds the puzzle** (`edits-unapplied`, broken, stage import), with the reason
in words; nothing is applied in part (a printed line's text may hold line breaks, each a line of the
block, since 2026-11-13). The import places no clue and decides no number: those are
assembly's.

- A shape fix (`grid:`) is applied only when the grid keeps the same words: every word of the
  packet's grid still there under its label, longer or shorter. One that makes or removes a word,
  or shifts the words' numbering, means the clues have to be placed again.
- A shape fix or a number that leaves a printed number on a square outside the puzzle (the end of
  a word moved): the reviewer says where the number is printed (`num:`), or assembly runs again.
- A `num:` edit that changes which words are printed in the grid (and so have no clue); a number
  past 61, which the Numbering section has no symbol for.
- A clue, square or number edit when the xd's clue lines can't be put on its grid's words (not as
  many lines as words, or a line whose label names another word than its place in the list).
- A `clue:` edit whose row on the proof page isn't the line it would land on. The page keys a row
  by its word (`ocr.json` `clues`: `A12`, with the pair it was read with in `printed`); the import
  puts the edit on that word's line in the xd. When the row's pair (its own label when it has none)
  isn't that line's label, or the packet records no such row, the edit is refused: the page and the
  xd disagree, and the packet has to be rebuilt (No. 9 of c14: the page's A12 is the clue read as
  12-14, the xd's line for A12 is `7-8.`). For the same reason a linked-ends packet whose
  `review.json` has no `matches_xd` is held `packet-stale`, not taken as agreeing.
- A follow-on edit the import makes from a review's `typos` / `key_corrections` (a key letter
  corrected from its entry alone, a misprint taken back out of an edit) that can't be applied: held
  `edits-unapplied`, with no note and no record of a change that wasn't made. The export likewise
  says `applied` in `corrections.tsv` only for a correction it did apply.
- A new square with no letter; a letter for a square outside the puzzle; a rebus square.
- `line:` or `keep:` when the xd's block isn't the packet's kept lines (`ocr.json` `lines`, as the
  text review corrected them); `keep:` on a line a header was read from (`ocr.json` `evidence`);
  `line:` on such a line unless its new text still shows the xd's header (its Number, say): the
  page derives a header from its line, the import doesn't, so the header is given with it (`meta:`).
  Such a line isn't a kept line, so it isn't in the xd: the edit changes nothing that ships, and is
  still listed as applied with its `printed line` record (`kept: false`).
- `label:`, `ev:`, `candidate:`, a fill-in blank: as for any puzzle.

`line:` and `keep:` are applied to any puzzle since 2026-11-25 (`label:` since 2026-11-13): the same step
(`_printed_edits`) for both kinds, `apply_printed` after `apply_edits` for a puzzle that isn't linked-ends, with
the same records (`printed line`, `printed line kept`) and the same net under the block. It came with GAMES
1999-10's intro ("Scattershots"). The three GAMES 1977-79 puzzles held on them before become shippable at the
next `blitz ship` of that batch: 1977-09 L036 (`keep:B5`, which keeps a fragment, "go wrong will!", under the
line it repeats: worth the owner's look), 1978-01 L028 and 1978-07 L026b (an intro's text read again).

blitz doesn't depend on xword-ocr, so the Numbering section's reader and writer are in `ship.py`
as well as in xword-ocr `numbering.py`, whose format it is; `tests/test_ship_linked.py` reads
four real packets of batch `nyw-1914-c1` through both the reader and the writer. Not done:
`blitz ship-export` for a linked-ends xd (`to_gxd` keeps neither the `Clues` header nor the
Numbering section), and what gxd's Title and Author say for these puzzles, which is the owner's.

## The queues: what the batch asks of people

Every puzzle of the batch is in exactly one queue, and the record says which. This lives in the
ship record, not in the batch snapshot, because it is the ship rule's answer: the snapshot is
the watch's picture of the pipeline (triage's disposition, the boxes, the thumbnails), and what a
batch still needs from a person depends on the decisions in the ledger and on the site, the
rule's options and the import's own holds, which only `blitz ship` puts together. The batch page
draws these fields and works none of them out.

| `queue` | from | who it is for |
|---|---|---|
| `question` | held as `not-ready`, `owner-hold`, `edits-differ`, `candidate-undecided`, `proposal-waits`, `mark-disputed` or `fixes-disputed` | a person: answer on the proof page, and it can ship. The page's default list and its walk. |
| `unchecked` | held as `no-ready` or `proof-stale` | a person: nobody's Ready counts for it yet, so it wants a whole proofread. No question to lead with. |
| `broken` | every other hold: `needs-work`, `incomplete`, `sent-back`, `awaits-replace`, `edits-unapplied`, `packet-stale`, `no-packet`, `xd-exists`, a hold code | agents (as kinds of failure) and the maintainer (a diagnosis of the stage). Shown with its reason; no proofreading ask. |
| `shippable` | passes, not written | nobody: `--write` ships it |
| `shipped` | in `xd/` | nobody; a sample goes to the maintainer (`spot_check`) |
| `set-aside`, `not-a-crossword` | the ledger's `setaside:` / `drop:` | nobody |

Per puzzle:

- `asks` (a `question` puzzle): `[{who, kind, at, row, text, suggest, group}]`, one per comment of
  each Not ready that stands (a Not ready with no comments gives one ask with its note). `who` is
  the reviewer as the ledger names them (a helper: "a helper"), `kind` owner / helper / ai /
  import, `row` the proof page's key for what the question is about, so the link is
  `?p=<pid>&k=<row>` (`ev:title`, `clue:A12`, `cell:r3c4`, `line:B2`, `grid`; "" for the puzzle as
  a whole). `text` is the comment without the reviewer's "Flag for the maintainer:", `suggest`
  what follows its "Suggest:".
- `group` on an ask: the shared question it belongs to, by the header it is about (`ev:title` and
  `meta:title` are `title`; author is `byline`; note is `notes`); "" for a clue, a square or a
  printed line, which is that puzzle's own question. `group` on the puzzle: the largest group
  among its asks. The record's `groups` lists them largest first: `[{key, label, puzzles, asks}]`
  (`puzzles` counts by the puzzle's own `group`, so the groups and the ungrouped add up to the
  queue; `asks` counts every puzzle with a question in the group).
- `also` (a `question` puzzle): what the ship check found incomplete. An answer doesn't mend it,
  so the card says so beside the question.
- `broken` (a `broken` puzzle): `[{what, stage, code, detail}]`. For `needs-work` these are
  triage's blocking parts and the stage each restarts from. For `incomplete`, the ship check's
  lines, with the stage its finding points to (`grid-unsolved`: key reading; `clue-empty`: parts;
  `clue-missing`, `clue-extra`, `second-set-missing`: assembly). For the import's own holds:
  `packet-stale` and `no-packet` point to the proof packet, `edits-unapplied` and `xd-exists` to
  the import, `clue-typed` to the text step. A stage that nothing recorded is "".
- `order`: the puzzle's place in the batch's walk, so the page never sorts by its own idea.
  Questions first: the shared groups, largest first; inside a group the puzzles with nothing but
  shared questions, then the fewest questions; then the puzzles with only their own questions.
  After them the other queues in the table's order, by id.
- `reviewed`: a person (the owner or a helper) has said Ready or Not ready on it. An AI's review
  or the ship check never sets it. This is what "Reviewed" means on the page: a fact about a
  puzzle, shown on its card and as one count, not a queue.
- `spot_check`: in the maintainer's spot-check sample. The sample is fixed by the id alone
  (`sha1(pid) mod 10 == 0`, about one in ten), taken from the puzzles shipped on someone else's
  word than the owner's (`rule` is not `owner`). A puzzle is in it or out of it for good; the
  record's `spot` says how it was drawn.

`counts.queues` has every queue's count; they add up to `counts.puzzles`.

### A question that isn't a person's to answer: `sent-back`

A person who opens a question and finds it is the pipeline's (a block linked from a neighbour, a line
that has to be read again) says so with the proof page's existing send-back: a Not ready whose review
carries `sendback: {kind, part, note}` (the kinds and parts are xword-ocr problems.py's, which the
packet's `review.json` lists). It reaches the ledger like any helper's decision (`proof:<pid>`, by
`<helper> (review site)`), so there is no second ledger. A standing Not ready with a send-back makes
the hold `sent-back` instead of `not-ready`: the puzzle leaves `question` for `broken`, with what the
person said and the stage it points to (a part's stage: the clue lists and the grid are parts, the key
and the title assembly; else the kind's: missing or misread is parts, mixed is assembly; "" for
something else). The owner's later Ready still overrides, as it does any Not ready.

### A Not ready that waits on the pipeline: `awaits-replace`

**Whose fixes: the rule's `grid_fixes`.** With `people` (the default since 2026-11-13) any person's fixes to a grid
restart a puzzle as the owner's do: a helper's or a guest's Not ready with them waits on the re-place
(`awaits-replace`), and xword-ocr's stage reads them in (`linkedends.hint`, by the same setting, which the
publication's `fixes/ship-rule.json` gives both). Where two people's fixes disagree on a square, the owner's stands;
otherwise the stage applies neither and flags the puzzle for the owner. With `owner` (the owner's rule of
2026-11-12, "Owner only for now"), only the owner's fixes restart a puzzle: records made in the owner's own tools, or
on the review site under an account in the rule's `owner` list; a helper's or a guest's stay in the ledger, show in
the packet as not used, and restart nothing; their Not ready is a question for the owner as any other is. An account
on the rule's `ignore` list, and an AI reviewer, never count.

On a linked-ends puzzle (the New York World's) the owner mends the grid on the proof page: a square
that isn't one, a square's printed number, a key letter. The import applies only a Ready's edits, and
the words and the clues' places follow from the grid, so the owner's Not ready carrying such edits
(`grid:`, `num:`, `cell:`) is a diagnosis for the stage that places the clues, which reads them from
the ledger (xword-ocr `linkedends.hint`; `xword-ocr remedy replace` reads the puzzle again). Until the
packet says it was made from that decision (`ocr.json` `reviewer_fixes.decisions`: who and when, as the
stage recorded them), the hold is `awaits-replace` and the puzzle is in `broken`, pointing to
assembly, with how many fixes of each kind wait and the reviewer's note. What was said stays on the
row as `asked` (the shape of `asks`), so the card shows it under "Waiting on the pipeline: nothing to
answer here yet". Nothing is read out of the note's words. Once the packet records the decision, it
goes by triage: ready for review, and the Not ready is a question again (`owner-hold` or `not-ready`),
the reviewer's to look at; needs work, and the hold is `needs-work` (triage's blocking parts and their
stages), still in `broken`, with `asked` kept.

With no puzzle held on a question, the batch page opens on `unchecked` and its Start walks those.

**What the pipeline read in is shown and recorded.** A re-placed packet's own values include the
owner's squares, key letters and numbers, so no Ready's edit carries them. The packet says which
(`ocr.json` `reviewer_fixes.squares`: `{key, value, was, by, at}`, xword-ocr's record of what the
reading was made from). The proof page draws them and works nothing out: the blank grid lists every
one under "Read in from the owner's fixes on the proof page", with what the stage had there, where
the key disagrees (`key_disagrees`), where the owner's accounts disagreed, and whose fixes were not
used; a square or key letter the owner changed is outlined as a change by "the owner (read in by the
pipeline)" after the OCR's value. At ship each becomes an edit record in provenance
(`read_in_records`, stage `re-place`, before the Readys' own): a square's kind and a printed number
as class `reading`, a key letter as `unclassed` (nothing says whether the key was misread or
misprinted), a number with `before_recorded: false` (what stood there was not recorded). One the
owner gave that the stage already had is no change and no record.

**A clue placed by sequence** (triage's `clue-by-sequence`, xword-ocr) needs a person's Ready under
any `ai_ready` (`PERSON_CODES`); it is a doubt on the clue's row. **A clue with no printed pair**
holds the puzzle whoever said Ready, the owner included (`pair-unread`, broken, stage proof review;
the owner's rule, 2026-11-16): a clue line in what would ship still labelled by its slot (`A4.`) or
with a `?` end (`unread_pairs`). Its place wasn't read from the paper, and the original numbering
can't be shown for it. A reviewer gives the end squares' printed numbers on the proof page, or moves
the clue to the word its pair names; once every line carries its pair, the hold lifts.

### Proofreads a Ready ships come first

An AI's question on a puzzle the ship check finds incomplete stays a question (it was tried as a
hold of its own and dropped on the cold review of 2026-11-12: for 9 of the Collegian's 18 the
question is that a clue is not printed in the paper, which only a person can decide).

`also` is kept on an `unchecked` puzzle too (what the ship check finds incomplete: a Ready wouldn't
ship it yet), the card says so, and `order` puts the unchecked puzzles a Ready ships before those.

## Candidate clue lists

A clue list that fits the grid and is neither its clues nor a recognised second set is a
*candidate* (xword-ocr docs/ship-gate.md, "Candidate clue lists"): assembly records it, the proof
packet carries it (`ocr.json` `candidates`), and it is never in the xd until a person says what it
is. Before 2026-11-10 it was a block of text in the xd's notes ("Another list that fits the
grid"), which the ship check flagged and nobody could act on.

On the proof page it is a panel at the top of its direction's clues: what it is and which
milestone recorded it, how well it fits and why it wasn't taken as a second set, the block it was
read from cut from its page (opens the page with the block outlined), and its clues one by one,
each with the crop of the OCR lines it was read from, beside the puzzle's own clue at that number.
A box the packet doesn't have shows as "not recorded". Four buttons decide it; each is the edit
`candidate:<id>` in the reviewer's review, so it is saved, imported and credited like any edit
(the `proofs` table, then `proof:<pid>` in the ledger):

| button | edit value | what the import does |
|---|---|---|
| Not this puzzle's: remove it | `remove` | nothing to the xd (the list was never in it); the hold is released |
| A second clue set for this grid… (asks the set's name in place) | `second:<Key>` | each of its clues becomes the `D1 ^Key:` line under its clue; a note in the xd says so. Held as `candidate-partial` unless the set covers every clue of the puzzle |
| These are the real clues | `clues` | each of its clues replaces the clue at its number (as the OCR read it); a note says so. Held as `candidate-partial` if it lacks a number |
| The printed answers, not clues | `answers` | nothing to the xd; recorded as answers. Filling the key from them isn't built |

`ship.apply_candidates` does this before the other edits, so a reviewer's fix to one of the new
lines (`clue:D1^Easy`) lands on it.

**When a candidate is decided.** One function answers it, `ship.candidate_decisions`, for the
import, the record, the batch card and (by the same rule, in its own code) the proof page:

- a choice is a `candidate:<id>` edit with one of the four values, made by a person: the owner or
  a helper, not an account in the rule's `ignore` list. An AI reviewer's or the ship check's record
  never decides, under any `ai_ready` setting and with the owner's Ship on the batch page: an AI
  asks, a person decides;
- a choice **counts** when its review said Ready on the puzzle's current version. That is exactly
  when the import takes that review's edits. A choice made in a Not ready, or in a Ready on an
  earlier version, doesn't count.

The ship rule itself is unchanged: the puzzle ships when the rule passes it *and* every candidate
has a choice that counts. Otherwise it is held `candidate-undecided`, a question. While one is
undecided the ship check fails too, so an AI's Ready never ships it.

The proof page says which it is. A choice that counts shows as decided, with whose it is. A choice
that doesn't shows as "Not decided yet", with whose it is and why, and a button to make it your
own. Picking a value always writes it into your own review, even when it repeats someone else's,
so a Ready given on a page that shows your choice carries it. Saying Ready with a candidate you
haven't chosen for, and nobody's choice counting, asks first: it names any choice the page shows
that doesn't count, and offers to make it yours. (`tests/test_candidate_panel.py` runs the page's
rule under node against `candidate_decisions` on the same reviews.) xword-ocr's
`triage.candidate_decisions` is the same test less the `ignore` list.

In the record each such puzzle has `candidates: [{id, dir, clues, slots, reads_as, decision, kind,
at}]`: `decision` is the choice that counts, "" while there is none; then `pending: {decision,
kind, at, why}` is the latest choice that doesn't count, if any, which the card shows as such. Each
undecided candidate gets the pipeline's own question at its row (`candidate:<id>`, group
`candidate`, asked by "assembly"), saying so when a choice is pending. A reviewer's question stays
on the row the reviewer gave it: one about the notes' "another list" block (asked before candidates
had a place) stays on the notes, beside the pipeline's question. Nothing is re-pointed by its
wording.

## The question on the proof page

The batch page's "Answer it" opens `/review/?p=<pid>&k=<row>`. The proof page reads the puzzle's
batch from the site's puzzles table and that batch's `ship.json`, and when the record holds the puzzle
on a question it draws, from the record:

- a box at the top: each question with who asked, its text and what was suggested, and a button to
  its row; the incompleteness an answer won't mend; how to answer (fix the row or comment on it, then
  Ready or Not ready), and "It's a pipeline question: send it back", which opens the send-back form
  with the question as its note;
- the question again at its row, unless a reviewer's comment there already says it (the AI's round,
  from the packet's `ai_review.json`).

The ship record is the source, not `ai_review.json`: the record is what put the puzzle in the question
queue, it carries a person's and the import's questions as well as the AI's, and it exists for packets
published before the AI review did. A row the packet doesn't have (a clue number that isn't in the
grid, an answer key the packet doesn't show, the xd's notes when the packet went up without its xd) is
said so in the box, and the page stays there instead of landing somewhere else. In a walk, Next opens
the next puzzle at its own first question.

The xd's notes: `blitz site-publish` now uploads the packet's `puzzle.xd`, and the proof page shows
everything the xd carries after its clues, block by block as written, read-only, under "Notes in the
xd file" (`meta:note` and `notes` land there; comments on the notes are made there). Each block's
first line is its own heading and names what it is (Assembly flags,
OCR review flags, Text step, Printed with puzzle). This is not the header table's Notes row that the
2026-10-17 redesign left out: which printed lines go into the gxd export's notes is still the
run-wide Notes rule. It shows what the xd holds now, so nothing in it is hidden. A packet published
without its xd says "not recorded" there.

`tools/check_question_links.py` checks every question link of a ship record against real packets on
the dev server (does the row exist, is the question shown at the top and at the row, does the page land
there); design/batch-ask/link-check.md is its table of 2026-11-10.

## Where a person sees it

The batch page (`/review/batch/?b=<batch>`) reads `ship.json` beside the batch's `batch.json`
(`blitz ship --publish` puts it there; `--snapshot <folder>` for a local copy). The page is the
record's queues:

- One chip per queue, with counts that add up to the batch. It opens on **Held on a question**,
  in the record's order, a heading per shared question; the main button walks that list on the
  proof page, opening at the first question's row. Each card leads with its questions: who asked,
  the row (a link to `?p=<pid>&k=<row>`), the text, what was suggested.
- **Not checked yet** has a Proofread button and its own walk. **Broken in the pipeline** shows
  what is broken and the stage it points to (a filter per stage), and asks nobody to proofread.
- **Shipped** cards say the id and why it shipped. **Spot-check** is the recorded sample, for the
  maintainer, with its own walk.
- A puzzle the snapshot lists and the record doesn't (one triage dropped before the record's
  list was made) shows under Not a crossword when the snapshot recorded the drop, and says the
  snapshot is its source; any other shows as Not recorded.
- A batch with no record, or one from before the queues, says "not recorded": every puzzle is
  listed with triage's word, and no walk is offered.

Answers given on the site after the record was made show on the cards (the live tally); a puzzle
changes queue only when `blitz ship` makes the record again. The page draws the record; it never
applies the rule. To work on the page, `tools/review_dev.py --data <folder>` serves it over a
copy of the snapshots and reloads on every edit.

## Status and milestones on the EPP site

Nothing is published by `--write`. Two things carry a batch's status outward, both made from
the same plan:

- `<pub>/pipeline/ship/<batch>.json` in the publication's repo (public): `counts` (puzzles,
  shipped, shippable, held, out, held_by) and every puzzle's status. This is the input for a
  status page or a milestone note ("35 of 76 shipped"); `gxd-exports.tsv` lists the shipped
  puzzles with their proof pages.
- `ship.json` on the review site, which the batch page draws. To publish it, from a blitz
  checkout that has this code, with the publication's checkout beside it holding the shipped
  `xd/` (otherwise shipped puzzles show as "ready to ship"):

  ```
  uv run blitz ship games --proof ../xword-ocr/harvests/games-7779/proof/run15-restart --batch games-1977-79 --publish
  ```

  It needs the site's R2 settings (`R2_ACCOUNT_ID`, `R2_ACCESS_KEY_ID`, `R2_SECRET_ACCESS_KEY`,
  `R2_BUCKET`) and writes one object, `batch/games-1977-79/ship.json`.

## The gxd export

**Frozen since 2026-11-16** (design/publishing-editions.md, "gxd as one downstream reader"): nothing is added to it.
gxd will read the published edition instead (The edition, above); `corrected()` and the Notes rule it uses now live in the edition step.

`blitz ship-export <pub> --dest <folder>` writes files only: `<shelf>/<YYYY>/<gxd id>.xd`,
`receipts.tsv`, `publications.tsv`, `source-pages.tsv` (every page the puzzles were read from),
`source/` with `--pages`, `held-back.tsv`, and `COMMANDS.md`, the commands that would make
the merge request. Nothing is pushed. gxd branches go to the fork only, with the owner's
go-ahead.

An exported file is the puzzle only: Title, Author (tidied), Editor, Date, Number, Byline,
Rebus, Special; the grid; the clues with their `^Easy` lines; and the printed lines the Notes
rule takes (the ledger's `notes-rule:<pubid>`, else intro and instructions), then the row's
`notes` (key letters corrected) and a note for each correction of the print the export makes
(`corrections.tsv` lists them). Sources, OCR flags
and everything else stay in provenance.jsonl. `Feature` is left out until `--feature-as` says
which gxd header it becomes. A puzzle carrying `cryptic-no-key` stays in `xd/` and isn't
exported.

## Not done yet

- xword-ocr still has its own copy of the rule (`batchpage.standing`, where an AI's Ready
  always counts) and its own `import-batch`; the local watch's batch page shows that one. They
  should go, or read `pipeline/ship/<batch>.json`.
- `puzzles.tsv` and the publication's status page (`games/tools/render.py`) don't read the ship
  record yet; the EPP home page has no milestone line fed from it.
- A cryptic that has a key grid carries no code saying it's a cryptic, so the export can't hold
  it back.
- Pages v2 read that the scans repo never backed up have no capture date for the receipts.
