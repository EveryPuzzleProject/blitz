# The pipeline rethink

Design for the owner to decide on, 2026-12-06. Nothing here is built. It answers the GAMES
1977-82 baseline (`design/games-7782-baseline.md`, PR #138; cited below as **B§n**) and the
owner's direction of the same day. Three kinds of statement are kept apart: **evidence** (cites
the baseline), **judgement** (mine), **untested** (nobody has tried it).

## The shape

Each puzzle runs on its own: **count** what the issue printed, **locate** the puzzle's pages
and its printed solution, **read** it twice from the page images by two blind model readers,
**compare** the readings, run the **mechanical checks**, **trace** every value to a box on the
page from the OCR already recorded, then **decide**: ship, wait for one person's call, or hold.
Every step writes a file into the puzzle's folder in the publication repo, naming the tool and
version that made it. A person sees one value at a time beside its scan, and one results page.

xword-ocr shrinks to a pinned toolset (page fetch and OCR, grid finder, key finder, trace).
blitz runs the steps, checks, ships and serves the views. Regions, parts, assembly, the text
step, proof packets and triage are not part of the new run.

**Where the evidence is thin.** The readers were tested on 24 puzzles whose pages were pointed
out by hand (B§4, B§4b); finding them was not tested. Every check of the readers was made by a
model, not a person. Only three puzzles with no printed solution existed in the old-scan pools
and none was drawn (B§4b). Two readings by the same model may share mistakes; the agreement
samples (120 and 276 values, none wrong) argue against that but are small. On poor scans the
OCR cannot check the text (B§4c: 71% agreement on the World), so there the second reader is the
only check. And per puzzle the reader costs more in model calls than the old pipeline did; it
is cheaper only once building and operating tools is counted (B§3, B§4).

## 1. The puzzle is the unit

A puzzle's record is a folder in the publication repo: `puzzles/<pid>/`. Text only; page images
stay in the `-scans` twin and S3, named by source and leaf.

| File | Holds | Written by |
|---|---|---|
| `puzzle.json` | id, issue, date, kind (crossword or out of scope, with why), its pages (source, leaf, role: grid, clues, continuation, solution; how each was found), state, a log of state changes, the batches it is in | locate; every step appends to the log |
| `readings/<n>.xd`, `readings/<n>.doubts.tsv`, `readings/<n>.json` | one reader's transcription, its doubts (the old-scan test's columns: where, wrote, confidence, how by sight or context, alternative, why), and who read it: model, instruction file and its hash, page files and hashes, tokens, seconds | read |
| `compare.json` | every value where readings differ, and how each was settled | compare, adjudicate |
| `checks.json` | each mechanical check, pass or fail, with the toolset version | checks |
| `trace.json` | for every clue, header and square: page, box, tightness, the OCR's text there | trace |
| `calls.jsonl` | every call on a value: the value, the choice, who (person or model), why, when | the call page, adjudication |
| `transcription.xd` | the puzzle as printed, made from the readings and calls by rule | decide |

`xd/`, `edition/`, `provenance.jsonl` and `shipped.tsv` stay the published face: ship copies
`transcription.xd` to `xd/<xdid>.xd`, the edition step runs as today, and the provenance row
points to the folder.

**States.** `counted` (in the issue count, pages not yet found), `located`, `read`, `settled`
(compared, checked, traced), then one of: `shipped`, `waiting` (one or more values need a
person's call), `held` (needs a decision or tool change: shape xd cannot hold, pages missing),
`out` (not in scope). A bug report moves a shipped puzzle to `waiting` on that value only.

**One puzzle at a time.** A re-read adds `readings/3.xd`; nothing is overwritten. A call
remakes only that puzzle's transcription and edition. Nothing goes stale when a tool changes;
a puzzle is redone only by a decision (a report, a fixed hold, a named re-read list).

**A batch** is a file `batches/<name>.tsv`: a list of puzzle ids, the issue count for those
issues (the denominator), and the cost line (tokens, hours, owner messages) kept as the work
goes. Nothing runs or goes stale per batch. "Publish the edition" stays a mark per batch, since
that is a grouping act.

## 2. The run for one puzzle

| Step | By | Writes | Guard against invented or silently changed text |
|---|---|---|---|
| **Count** (per issue) | a model looking at every page of the issue at low resolution, beside the grid finder's count of puzzle grids | `issues/<issue>.json`: every crossword printed, its page, kind | the two counts must agree; a disagreement is a doubt on the results page, not a guess |
| **Locate** | harvest's page ranking and download, the grid finder, the key finder (answer grid by block pattern, same and later issues), a model confirming from thumbnails; per-publication code where the general tools miss | `puzzle.json` pages | the solution page is matched by block pattern, not by eye; a reader who finds the key does not fit records a doubt |
| **Read** | two model readers, blind to each other, given only the pages and the shared rules (B§4's TRANSCRIBE and B§4b's RULES and CONVENTIONS, owned in blitz, versioned) | `readings/1`, `readings/2` | read, don't solve: letters from the printed solution only; `?` and `[unreadable]` where nothing can be seen; every value decided by context is listed as a doubt with `how: context` |
| **Compare** | code | `compare.json` | only values the two readers wrote independently and identically are accepted unseen |
| **Adjudicate** | a third model per differing value, given both readings and the traced crop | `calls.jsonl` (who: model) | it may pick a reading or answer "cannot tell"; a third reading of its own sends the value to a person |
| **Checks** | code | `checks.json` | answer lengths fit slots, answers match the grid, clue labels match the grid's numbering, clue count equals slot count, no clue text twice, no second clue number inside a clue, required headers present (blitz `check.py` and xword-ocr `numbering` already do most) |
| **Trace** | `xword-ocr trace` (the B§4c aligner, made a tool), the grid finder for squares | `trace.json` | a clue with no box at all cannot ship unseen; on a page whose OCR agrees with the readers above a threshold, an OCR disagreement with both readers is a doubt |
| **Decide** | code, by rule | `transcription.xd`, state | below |

**Ships without a person** when every check passes, every value is agreed or settled by
adjudication, no doubt marked `guess` remains, and every clue has at least a loose box. A clue
neither reader could read ships as `[unreadable]` with the `incomplete` grade, as now.
**Waits** for a person when an adjudicator says "cannot tell" or offers a third reading, when a
`guess` doubt is left, or when a check fails. **Held** when the shape does not fit xd (below)
or pages are missing.

**Letters solved rather than read.** Any value with `how: context` that ships is listed in the
transcription under `Solved, not read:` (cell or clue label), like `Answer key corrected:`
today, and shown on the puzzle page. (Judgement; the owner decides, question 4.)

**Misprints** are read as printed (B§4b: kept every time); suspected ones become proposed
corrections for the existing edition step (`design/ship.md`).

**Cases the tests did not cover (untested).**

- **No printed solution.** Readers write the grid's shape with every letter square `.`, read the
  clues, and solve nothing. The checks that need letters are skipped and say so. It ships with
  the grade `unsolved`, which gxd already accepts. Solving is a separate, marked layer if the
  owner ever wants it.
- **Shape or squares xd cannot hold** (circles outside entries, pictures, digits, rebus, split
  diagrams). The readers describe them in their doubts, as they did (B§4). The puzzle is `held:
  shape` with the description until the owner's xd decision (question 1); then only its read
  and later steps run again.
- **A page nobody found.** The count says the puzzle exists; it stays `counted` or `held:
  pages` with what is missing (clues, continuation, solution), is listed on the results page
  and in the manifest as a stub asking for help, and blocks nothing else.

## 3. Auditable artifacts

Every shipped value traces to its page through `trace.json`:

- **tight box**: the OCR lines the clue was aligned to (B§4c: 98.6% on GAMES, 77% on the 1914
  World);
- **loose box**: the column span between the nearest aligned neighbours (95% or better on all
  three sources);
- **page only**: the page and its role, when neither is found.

Each box names its tightness and the trace version. Squares trace to the grid finder's cells.

**Recorded at settle time:** readings, doubts, comparison, checks, trace boxes, calls, the
transcription. **Computed on demand:** crop images, cut by the view from the page image and a
recorded box. The rule that views draw only what was recorded holds: a view never aligns,
matches or finds anything; a value with no box shows "not traced" and the page.

## 4. The person's views

Two pages, on the review site, built from the puzzle folders.

1. **The puzzle page** (replaces the proof page for new puzzles): the xd's values, each
   clickable, with badges for doubts, solved letters, typed values and calls; a **check mode**
   for audits (grid beside the solution crop, each clue beside its crop, "wrong" on any value).
   A value opens
   **the call**: the value, both readings, the doubt text, the crop with its tightness named,
   the zoomable page, the OCR's text. Buttons: reading A, reading B, typed (recorded as typed by
   hand), cannot tell (stays unreadable), misprint (as printed, with a proposed correction).
   Calls go through the site's database into `calls.jsonl` at the next ship, as Ready marks do
   now. A bug report link (crossref, a record page) opens the call at that value.
2. **The results page** (replaces Browse and most of the batch page). Per batch and over time:
   printed (the count), located, shipped by grade, waiting, held by reason, out; accuracy from
   the audited sample with its size; tokens, hours, owner messages and cost per shipped puzzle;
   a list of what waits for a person, each line opening its call.

**Today's pages.** The proof page is frozen read-only for shipped puzzles (record pages and
gxd receipts link to it). Browse and the squares page are retired. The batch page keeps its
owner buttons (publish the edition, withdraw) and gives its queues and digest to the results
page. The watch page stays a developer's view of harvest.

## 5. xword-ocr and blitz

**xword-ocr 1.0, a versioned toolset.** Kept: sources, the fetch-and-rank part of
`harvest.py`, page OCR and its stage cache, the grid finder, numbering, the key finder and
letter reader, scan quality; added: `trace` (from B§4c's `boxes/align.py`). About 6 to 8
thousand of today's 33 thousand lines. Everything else (regions, parts, assembly, clue layout,
text step, proof packets and review, triage, ship check, remedy, the watch server and the other
views: about 25 thousand) stays on a `0.x` branch for old puzzles and leaves main.

Releases are tags; blitz pins one; every file a tool writes names `xword-ocr==<version>`; a
release changes no existing file and must not lower the trace or check numbers on a regression
set (the baseline's 24 puzzles).

**blitz** owns the run (count, locate, read, compare, adjudicate, decide), the checks, ship,
the edition, and the two views. Kept: `edition.py`, `records.py`, `check.py`, `r2.py`, `site.py` (2.4 thousand
lines). Frozen for old puzzles: `ship.py`, `proof.html`, `batch.html` (9.2 thousand). New:
roughly 2.5 thousand (run steps, the folder format and its check, two pages; an estimate).

**Per-publication code and rules** live in the publication repo's `rules/`: the scope rule,
notes for the readers (GAMES: where Hard and Easier print), and if needed a `locate` script.
Contract: it writes only `puzzle.json` page entries that pass `blitz check-format`, never a
value of the puzzle.

## 6. What is already shipped

Nothing is back-filled. The old records stay; the frozen proof page keeps working for them.

- **GAMES, 99 published.** Clue text is about one error in 70 lines on eight puzzles; grids
  checked clean (B§2). Worth one new blind reading each (about $1 to $4 apiece, B§4), compared
  with the shipped text; differences open as calls. It doubles as the largest test of the
  reader. Recommended once slice 1 works (question 6).
- **GAMES held and withdrawn** (structure, gimmick squares, the two clue sets never linked):
  the first cases for the new run after the xd decision. Four were read correctly in B§4.
- **Judge, NY World, Collegian.** Judge was reviewed by people and World 1-33 were read by
  models; nothing measured justifies a re-read. Collegian's 69 have no audit: audit 10 first.

## 7. Build plan

Each slice: builder, independent reviewer, fixes, sign-off, merge. Costs are my estimate:
3.7 to 4.1 billion tokens over 213 merged PRs (B§3) is about 18 million per PR, operations
included; I assume a slice is two to four PRs.

| # | Slice | Ends in (visible, measured) | Tokens | Hours |
|---|---|---|---|---|
| 1 | Two readings, compare, checks, trace, decide, for 6 already-located GAMES 1980-82 puzzles (4 shipped, 2 held) | their `puzzles/` folders on a games branch; a one-line results table: agreement, checks, boxes, tokens, minutes | 40-80M | 4-6 |
| 2 | The puzzle page and the call, on the review site from those folders | a call recorded from the site into `calls.jsonl` | 40-80M | 4-6 |
| 3 | Count and locate for three issues | counted against located on the results page | 40-80M | 4-6 |
| 4 | xword-ocr 1.0: `trace` moved in, tag, pin, regression set | release tag; regression numbers in its notes | 30-60M | 3-5 |
| 5 | Ship and edition from the folder; results page with the cost line | the six through ship; results page live | 40-80M | 4-6 |
| 6 | **First real run: GAMES 1983**, counted first | results page for the year; an audit by a person | 30-60M operating | 3-6 |

Building: about 200 to 400 million tokens and 20 to 30 session hours, against 3.7 to 4.1
billion for GAMES 1977-82.

**Per puzzle** (run, not build): two readings at $1 to $4 each and one to six minutes (B§4),
adjudication and locate small: about $3 to $9 and 10 to 20 minutes of wall clock, run in
parallel. Tokens: I do not have per-reader token counts (the baseline gives dollars at assumed
prices); at the baseline's blended rate of about $1 per million, that is 3 to 9 million tokens a
puzzle, mostly cache reads. A GAMES year is roughly 30 to 40 in-scope crosswords (judgement from
B§1): about $100 to $350 and a few hours.

**The audit** of GAMES 1983: 300 random clue lines and 10 random grids against the page on the
check mode, about 90 minutes of a person's time (estimate).

**Stop and go back to finishing the old refactor (B§6, option 1) if** on GAMES 1983: the audit
finds any grid error or a clue error rate worse than the old pipeline's (about 1 in 70 lines);
fewer than four in five counted crosswords end shipped or waiting on one clear question;
confident trace boxes fall under 90%; or operating cost passes $15 or one owner message per five
shipped puzzles. A failure in one step (say, locate) sends only that step back to the old tools.

## 8. Decisions for the owner

1. **How xd holds squares that are not one letter in one entry.** Recommendation: EPP's field
   form (`formats/annotated-xd.md`, its `## Design` section) declares each special square and any
   entry break; the edition maps what gxd can hold (`Rebus:`, circled or shaded squares) and
   ships the rest to EPP only, a stub in gxd. Alternatives: wait for an xdformat change with
   Saul, or leave such puzzles out. Five withdrawals and two of the four held test puzzles turn
   on it (B§1, B§4).
2. **Who reads twice.** Recommendation: Opus twice, the only tested setup; try a cheaper second
   reader in slice 1 and switch only if it agrees as well.
3. **Ship without a person** when both readings agree and every check passes? Recommendation:
   yes; the audit is the guard.
4. **Mark solved letters** under `Solved, not read:` in the transcription? Recommendation: yes.
5. **No printed solution:** ship clues with a blank grid, graded `unsolved`, never solved by a
   model? Recommendation: yes.
6. **Re-read the 99 GAMES** once, blind, about $100 to $400, differences as calls?
   Recommendation: yes, after slice 1.
7. **The audit:** who audits, and is 90 minutes a year of GAMES the right size? Recommendation:
   the owner for GAMES 1983, then a helper.
8. **Freeze the proof page** for shipped puzzles and build no more on it? Recommendation: yes.
