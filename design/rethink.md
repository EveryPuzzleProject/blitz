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

**Where the evidence is thin.**

- The readers were tested on 24 puzzles whose pages, and the part of each page, were pointed
  out by hand (B§4, B§4b). Harvest's new issue map (section 2b), adjudication and the
  no-solution path are **untested**.
- Every check of the readers was made by a model, not a person. Two readings by one model may
  share mistakes; the agreement samples (120 and 276 values, none wrong) are small.
- On poor scans the OCR cannot check the text (B§4c: 71% on the World); there the second reader
  is the only check. The trace figures were tuned on the puzzles they were measured on.
- It depends on tools not proven for this use: page OCR on every page a puzzle uses (harvest
  today OCRs only pages it ranks as likely), page OCR run apart from the layout stages, and the
  grid finder on diamond, split and fold-page grids.
- Per puzzle the reader costs more in model calls than the old pipeline did; it is cheaper only
  once building and operating tools is counted (B§3, B§4).

## 1. The puzzle is the unit

A puzzle's record is a folder in the publication repo: `puzzles/<pid>/`. Text only; page images
stay in the `-scans` twin and S3, named by source and leaf.

| File | Holds | Written by |
|---|---|---|
| `puzzle.json` | id, issue, date, kind (or out of scope, why), pages (source, leaf, role: grid, clues, continuation, solution; area on the page; how found), state and its log, batches | locate; every step logs |
| `readings/<n>.xd`, `.doubts.tsv`, `.json` | one reader's transcription; its doubts (B§4b's columns: where, wrote, confidence, how by sight or context, alternative, why); model, instruction hash, page hashes, tokens, seconds | read |
| `compare.json` | every value where readings differ, and how each was settled | compare, adjudicate |
| `checks.json` | each mechanical check, pass or fail, with the toolset version | checks |
| `trace.json` | for every clue, header and square (on the puzzle grid and on the solution grid): page, box, tightness, the OCR's text there | trace |
| `calls.jsonl` | every call on a value: the value, the choice, who (person or model), why, when | the call page, adjudication |
| `transcription.xd` | the puzzle as printed, made from the readings and calls by rule | decide |

`xd/`, `edition/`, `provenance.jsonl` and `shipped.tsv` stay the published face: ship copies
`transcription.xd` to `xd/<xdid>.xd`, the edition step runs as today, and the provenance row
points to the folder.

**States.** `counted` (in the issue count, pages not yet found), `located`, `read`, `settled`
(compared, checked, traced), then one of: `shipped`, `waiting` (one or more values need a
person's call), `held` (needs a decision or tool change: shape xd cannot hold, pages missing),
`out` (not in scope). A bug report puts a shipped puzzle in `waiting` on that value; its edition
stands until the call, then is remade and the manifest shows the change.

**One puzzle at a time.** A re-read adds `readings/3.xd`; nothing is overwritten. A call
remakes only that puzzle's transcription and edition. Nothing goes stale when a tool changes;
a puzzle is redone only by a decision (a report, a fixed hold, a named re-read list).

**A batch** is `batches/<name>.tsv`: puzzle ids, the issues' count (the denominator), and the
cost line (tokens, hours, owner messages) kept as the work goes. Nothing runs or goes stale per
batch; "Publish the edition" stays a per-batch mark, a grouping act.

## 2. The run for one puzzle

| Step | By | Writes | Guard against invented or silently changed text |
|---|---|---|---|
| **Count** (per issue) | harvest's issue map (section 2b) | `issues/<issue>.json`: every puzzle printed, its pages, kind | a puzzle exists only where the grid finder found a grid; every `out` is confirmed in bulk on the results page (six of eleven withdrawals were scope errors, B§1) |
| **Locate** | harvest's issue map and key match (section 2b) | `puzzle.json` pages and areas (the readers in B§4 were told by hand which part of a shared page was meant) | a solution is paired only if its black-square pattern fits; each link names the page and the printed pointer it came from |
| **Read** | two model readers, blind to each other, given only the pages and the shared rules (B§4's TRANSCRIBE and B§4b's RULES and CONVENTIONS, owned in blitz, versioned) | `readings/1`, `readings/2` | read, don't solve: letters from the printed solution only; `?` and `[unreadable]` where nothing can be seen; every value decided by context is listed as a doubt with `how: context` |
| **Compare** | code | `compare.json` | only values the two readers wrote independently and identically are accepted unseen |
| **Adjudicate** (untested) | a third model per differing value, given both readings and the traced crop | `calls.jsonl` (who: model, how: sight or context, crop tightness) | it may pick a reading or answer "cannot tell"; a pick by context, from a loose or page-only crop, or a third reading of its own sends the value to a person |
| **Checks** | code | `checks.json` | answer lengths fit slots, answers match the grid, clue labels match the grid's numbering, clue count equals slot count, no clue text twice, no second clue number inside a clue, required headers present (blitz `check.py` and xword-ocr `numbering` already do most) |
| **Trace** | `xword-ocr trace` (the B§4c aligner, made a tool), the grid finder for squares | `trace.json` | a clue with no box at all cannot ship unseen; an OCR reading that differs from both readers is shown on the puzzle page but never blocks (in B§4c the readers were right in all 40 such cases) |
| **Decide** | code, by rule | `transcription.xd`, state | below |

**Ships without a person** (judgement) when every check passes, every value is agreed or
settled by adjudication from sight, no `guess` doubt remains, and every clue has at least a
loose box. A clue neither reader could read ships as `[unreadable]`, graded `incomplete`, as
now. **Waits** for a person on "cannot tell", a third reading, a `guess`, or a failed check.
**Held** when the shape does not fit xd or pages are missing.

**Letters solved rather than read.** The readers' rules today call any value decided by context
a `guess`. This design splits the two fields: `confidence` decides whether a person is needed,
`how` whether the value is marked. A `likely` value decided by context may ship, listed in the
transcription under `Solved, not read:` (like `Answer key corrected:` today) and badged on the
puzzle page; RULES changes to match (question 4).

**Misprints** are read as printed (B§4b: kept every time); suspected ones become proposed
corrections for the existing edition step (`design/ship.md`).

**Cases the tests did not cover (untested).**

- **No printed solution.** Readers write the grid's shape with every letter square `.`, read the
  clues, and solve nothing. Checks that need letters are skipped and say so. It ships graded
  `unsolved`, which gxd accepts.
- **Special squares and shapes** (circles outside entries, pictures, digits, rebus, split
  diagrams). Held in xd v4's forms (decided, question 1: `Rebus:`, `## Design`, bars, `_`).
  The readers describe them in their doubts, as they did (B§4); a puzzle stays `held: shape`
  only until the readers' conventions and the edition step write those forms, then its read and
  later steps run again.
- **A page nobody found.** The count says the puzzle exists; it stays `counted` or `held:
  pages` with what is missing (clues, continuation, solution), is listed on the results page
  and in the manifest as a stub asking for help, and blocks nothing else.

## 2b. Harvest: finding every puzzle and its solution

Most of the old effort went here, so it gets its own design. What the record shows (from the
Collegian and GAMES notes, not from the baseline):

| Task | What happened | Verdict |
|---|---|---|
| Finding grids on a page | Collegian: 873 of 874 boxed, but on pages a person had already chosen, 44 boxes placed by hand, and some scans cut the grid. GAMES: a word pyramid and an ad logo taken as grids; pictures, circles and `$` squares read as letter cells | works on chosen pages; precision on every page unmeasured |
| Finding which pages carry a puzzle | Collegian: OCR-text ranking missed the puzzle on many days; the owner settled all 920 issues by hand on a contact sheet. GAMES: never measured (no count of what was printed, B§1) | weak, or unknown |
| Pairing a solution by black-square pattern | Collegian: 555 of 875 by the matcher, 234 by the owner, 75 to 86 none printed; the key ran in three places by era (same issue, same day's classifieds, next issue); 190 of 860 grids reuse a pattern; 1979-81 keys have no lattice. GAMES: six 5x5s took a wrong key on shape alone; one key printed months later | good where the pattern is unique and the window is right |
| Linking clue lists to grids across pages | GAMES: 15 of 17 holds in 1980-82 were structure (B§1); about 180 Down clues lost on fold pages; Easier sets mixed or missing; "(cont'd)" not recognised, so pages in the harvest went unread; five non-crosswords made into puzzles by borrowed lists | the main failure |

**Judgement.** The owner's instinct holds for the geometry: classical tools find lattices,
tell an empty grid from a filled one, and fingerprint patterns well. They fail at what needs
reading: which text belongs to which grid, what "continued on page 47" or "Answers in
tomorrow's classifieds" says, whether a grid is a crossword at all. A model reading the page
does that well (every B§4 reader found its key among several on a crowded answer page). So:
geometry by tools, links by a model, every link checked mechanically.

**The harvest** (untested as a whole):

1. **Fetch every page** of every scan of the issue, not only pages ranked by OCR text. Sources
   stay xword-ocr's (archive.org, a folder with `pages.tsv`); a new source (LoC, ProQuest) is
   per-publication code that writes a page folder. Each page records its scan and leaf.
2. **Find every grid and read every page** with the existing page stages (OCR, grid finder;
   answer grids also by the key finder's pattern fit, which needs no lattice; no per-page grid
   limit on answer pages). Box, block pattern, empty or filled. Seconds a page on the GPU.
3. **The issue map**, in two tiers. Code builds the folio-to-leaf map and finds pointer strings
   in the page OCR. A model then gets full-resolution images of the grid pages, the pages the
   pointers name and their neighbours, with the grid boxes numbered, and writes for each grid:
   kind (crossword, cryptic, variety, advertisement, answer grid), title, its clue and
   continuation pages and areas, and where its solution is said to be, quoting the pointer.
   Grids found twice in two scans collapse by pattern and place. The model may not add a grid
   the tools did not find, with one exception: a puzzle printed with no grid (diagramless) is
   counted and goes to `held: shape`. Any other puzzle it sees without a grid is a doubt
   ("grid missed") for a person.
4. **Pair the solution** as a step after every issue in the publication's key window is mapped,
   not per issue: pattern match, candidates ordered by the publication's era rule (where keys
   ran, then date), then the map's pointer, then printed title. A pairing already pinned by a
   person (pages.tsv `answers` column) is kept. Still several candidates: the readers choose and
   record it. None: `held: pages (solution)`; a later pairing is a recorded decision.
5. **Publication rules** in the publication repo: where keys run by era, page conventions,
   scope. Code only where a source needs it.

**What it is measured against** (slice 3), and what that truth lacks:

- **Collegian, 100 dates**: the owner settled every puzzle page and every key pairing. The old
  matcher and the new harvest are scored on the same 100 dates: pages found, keys paired right,
  false pairings among the dates with no key printed.
- **GAMES 1980-82, 20 issues**: links are scored against the state after xword-ocr #88, with the
  known wrong links (an Easy Across shipped as Hard, mixed sets) corrected first. There is no
  count of what was printed, so the owner counts four issues from page thumbnails (about an hour,
  starting from the census candidates) to measure recall, on a count page slice 3 builds (a
  contact sheet per issue: mark each crossword printed), never in chat.
- Cost of each tier per issue, unmeasured; my guess is $1 to $5 an issue.

**Stop for harvest** if, on those, it finds under 95% of the puzzles in the counted issues or
the Collegian dates, links a wrong clue page on more than 2% of puzzles, or pairs fewer
Collegian keys right than the old matcher on the same dates. Then the old harvest and assembly
stay for finding, and only reading moves to the new run.

## 3. Auditable artifacts

Every shipped value traces to its page through `trace.json`:

- **tight box**: the OCR lines the clue was aligned to (B§4c: 98.6% on GAMES, 77% on the 1914
  World);
- **loose box**: the column span between the nearest aligned neighbours (B§4c: 95% on the World,
  99.8% on Judge; not measured on GAMES);
- **page only**: the page and its role, when neither is found.

Each box names its tightness and the trace version. Squares trace to the grid finder's cells.

**Recorded:** readings, doubts, comparison, checks, boxes, calls, transcription. **On demand:**
crop images, cut by the view from the page and a recorded box. Views draw only what was
recorded; a value with no box shows "not traced" and the page.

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

**Today's pages.** Helpers and guests make calls as they now act on the proof page, recorded and
reversible. The proof page is frozen read-only for shipped puzzles (record pages and gxd
receipts link to it). Browse and the squares page are retired. The batch page keeps its
owner buttons (publish the edition, withdraw) and gives its queues and digest to the results
page. The watch page stays a developer's view of harvest.

## 5. xword-ocr and blitz

**xword-ocr 1.0, a versioned toolset.** Kept: sources, the fetch part of
`harvest.py`, page OCR and its stage cache, the grid finder, numbering, the key finder and
letter reader, scan quality; added: `trace` (from B§4c's `boxes/align.py`). About 6 to 8
thousand of today's 33 thousand lines. Everything else (regions, parts, assembly, clue layout,
text step, proof packets and review, triage, ship check, remedy, the watch server and the other
views: about 25 thousand) stays on a `0.x` branch for old puzzles and leaves main.

Releases are tags; blitz pins one; every file a tool writes names `xword-ocr==<version>`; a
release changes no existing file and must not lower the trace or check numbers on a regression
set (the baseline's 24 puzzles).

**blitz** owns the run, the checks, ship, the edition and the two views. Kept: `edition.py`,
`records.py`, `check.py`, `r2.py`, `site.py` (2.4 thousand lines). Frozen for old puzzles:
`ship.py`, `proof.html`, `batch.html` (9.2 thousand). New: about 2.5 thousand (run steps, folder
format and check, two pages, `check.py` adapted to one puzzle; estimate). The rest (`cli.py`,
`formats.py`, `packet.py`, `headers.py`, `handread.py`, `crops.py`, about 5 thousand) is sorted
in slice 5. The header review (#136) stays: headers were the readers' only errors in B§4.

**Per-publication code and rules** live in the publication repo's `rules/`: the scope rule,
notes for the readers (GAMES: where Hard and Easier print), and if needed a `locate` script.
Contract: it writes only `puzzle.json` page entries that pass `blitz check-format`, never a
value of the puzzle.

## 6. What is already shipped

Nothing is back-filled. The old records stay; the frozen proof page keeps working for them.

- **GAMES, 99 published.** Clue text is about one error in 70 lines on eight puzzles (B§2);
  grids are mostly right, but a 1-in-8 scan audit found 2 of 20 editions wrong and one grid
  letter was fixed in gxd (B§2). Worth one blind reading each ($1 to $4, B§4), compared with
  the shipped text, the adjudicator settling differences first: about 14,400 lines at that rate
  is 200 to 400 differences, leaving perhaps two to four hours of calls (estimate). It is also
  the largest test of the reader. Decided by the owner (question 6): yes, after slice 1.
- **GAMES held and withdrawn** (structure, gimmick squares, the two clue sets never linked):
  the first cases for the new run once the run writes xd v4's forms (question 1). Four were read correctly in B§4.
- **Judge, NY World, Collegian.** Judge was reviewed by people and World 1-33 were read by
  models; nothing measured justifies a re-read. Collegian's 69 have no audit: audit 10 first.

## 7. Build plan

Each slice: builder, independent reviewer, fixes, sign-off, merge. Costs are my estimate:
3.7 to 4.1 billion tokens over 213 merged PRs (B§3) is about 18 million per PR, operations
included; I assume a slice is two to four PRs. Hours are session hours including the review
loop, deliberately above the baseline's 0.3 active hours per PR.

| # | Slice | Ends in (visible, measured) | Tokens | Hours |
|---|---|---|---|---|
| 1 | Two readings, compare, checks, trace, decide, for 6 already-located GAMES 1980-82 puzzles (4 shipped, 2 held) not in the baseline's samples | their `puzzles/` folders on a games branch; a one-line results table: agreement, checks, boxes, tokens, minutes | 40-80M | 4-6 |
| 2 | The puzzle page and the call, on the review site from those folders | a call recorded from the site into `calls.jsonl` | 40-80M | 4-6 |
| 3 | Harvest (section 2b) on all 20 GAMES 1980-82 issues and 100 Collegian dates; a person counts four GAMES issues | found, linked and paired against the truth sets, on the results page; cost per tier | 60-120M | 6-10 |
| 4 | xword-ocr 1.0: `trace` moved in, tag, pin, regression set | release tag; regression numbers in its notes | 30-60M | 3-5 |
| 5 | Ship and edition from the folder; results page with the cost line | the six through ship; results page live | 40-80M | 4-6 |
| 6 | **First real run: GAMES 1983**, counted first | results page for the year; an audit by a person | 30-60M operating | 3-6 |

Building: about 220 to 440 million tokens and 22 to 34 session hours, against 3.7 to 4.1
billion for GAMES 1977-82.

**Per puzzle** (run, not build): two readings at $1 to $4 and one to six minutes each (B§4),
plus small adjudication and locate: about $3 to $9 and 10 to 20 minutes, puzzles in parallel.
No token figure: the baseline prices readers in dollars only, and its blended $1 per million
(mostly cache reads) does not fit image-heavy reads; slice 1 measures it. The count adds one
low-resolution pass per issue (unmeasured). A GAMES year is about 24 to 29 in-scope crosswords
(B§1): about $75 to $260 and a few hours.

**The audit** of GAMES 1983: 600 random clue lines and 10 random grids against the page on the
check mode, scored as B§2 scored (words, punctuation, missing, headers), reported with a
confidence bound; about two and a half hours of a person's time (estimate). 300 lines would
expect about four errors at 1 in 70, too few to tell 1 in 70 from 1 in 40.

**Stop and go back to finishing the old refactor (B§6, option 1) if** on GAMES 1983: the audit
finds any grid error, or a clue error rate whose bound is clearly worse than the old
pipeline's (about 1 in 70 lines, same scoring); fewer than four in five counted crosswords,
leaving out those held for shape, end shipped or waiting on at most three calls; tight boxes
(B§4c's "confident") fall under 90% of GAMES clues; or the run's cost, counting operating and
fix sessions but not the build slices, passes $15 or one owner message per five shipped
puzzles. A failure in one step (say, locate) sends only that step back to the old tools.

## 8. Decisions for the owner

1. **How xd holds squares that are not one letter in one entry.** *Decided by the owner,
   2026-12-06: xd v4 (draft, xdformat `doc/xd-format-v4.md`) holds what we need.* Digits,
   symbols and several letters are `Rebus:` cells; circles and shading are the `## Design`
   section; an entry broken with no black square is a bar (`## Bars`); a picture or a cell
   outside the outline is `_`. The readers' conventions and the edition step write these forms.
   This replaced the earlier recommendation (EPP's own field form, a stub in gxd). Five
   withdrawals and two of the four held test puzzles turn on it (B§1, B§4).

*The owner accepted the remaining recommendations as written on 2026-12-06 ("good to go with
what you have"); they are marked "accepted" below.*

2. **Who reads twice.** Accepted: Opus twice, the only tested setup; try a cheaper second
   reader in slice 1 and switch only if it agrees as well.
3. **Ship without a person** when both readings agree and every check passes? *Decided by the
   owner, 2026-12-06: yes, with the audit as the guard.* Second half: when a model adjudicator
   settled a difference from sight on a tight box? Accepted: yes; the audit reports
   adjudicated values separately.
4. **Solved letters:** may a value a reader rated `likely` but decided by context ship, listed
   under `Solved, not read:` in the transcription? Accepted: yes; `guess` always waits.
5. **No printed solution:** ship clues with a blank grid, graded `unsolved`, never solved by a
   model, including when the solution may be in an issue not yet harvested (it is added when
   found, as a decision, not a back-fill)? Accepted: yes.
6. **Re-read the 99 GAMES** once, blind, about $100 to $400, differences as calls?
   *Decided by the owner, 2026-12-06: yes, after slice 1.*
7. **The audit:** who audits, and is two and a half hours a GAMES year the right size?
   *Decided by the owner, 2026-12-06: the owner audits GAMES 1983 and counts the four GAMES
   issues for slice 3.* Later years: a helper (accepted).
8. **Scope calls:** confirm every `out` in bulk on the results page? Accepted: yes, the
   owner, until the count's scope calls have proved themselves.
9. **Freeze the proof page** for shipped puzzles and build no more on it? Accepted: yes.
