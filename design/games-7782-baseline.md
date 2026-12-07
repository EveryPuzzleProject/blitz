# GAMES 1977-82: the baseline

GAMES 1977-82 is the first publication to go all the way from scans to gxd. This is what it
produced, what it cost, how accurate it is as far as we can tell, and what that says about
blitz and xword-ocr before the next batch. Written 2026-12-06, from the repos at blitz
`c994fdc`, xword-ocr `4c5f029`, games `22f3a74`, and gxd upstream master of that day.

Numbers were gathered by four agents working independently (funnel, cost, architecture, and
a transcription test), and the headline counts were checked against the repos. Where a
number is an estimate or rests on an assumption, it says so.

## The short version

- **99 editions published, 98 in gxd as full puzzles**, from 201 packets built. About 56 of
  the 201 were out of scope (cryptics, variety puzzles), so roughly 99 of 145 crosswords in
  scope got through: about two in three.
- **18 of the 99 shipped incomplete**: 6 with no solution at all, 14 with unreadable clues
  (79 clue lines), 2 with both.
- **It cost about 3.7 to 4.1 billion tokens and 54 to 80 active session hours** on one
  machine, which at assumed list prices is about $3,700 to $4,300: on the order of **$40 and
  half an hour or more per shipped puzzle**. About 6% of that was the puzzle work itself.
  The rest was building and operating the tools.
- **There is no audited error rate.** The one test made here suggests the shipped text has
  roughly one clue-level error per 70 clue lines, most of them small.
- **A model reading the page directly did better than the pipeline on a 12-puzzle sample**:
  no grid or clue errors found, all four held puzzles read, about $2 and three minutes each.
  It records no crops, so it is not a replacement as it stands. It does change what the
  refactor should be.
- **The same held on old scans** (six New York World 1914, six Judge): no grid or clue-word
  errors, misprints kept as printed, and its stated doubts were honest. And each clue can
  be traced to its place on the page from the OCR we already record, with no layout stages.
- **Recommendation:** do not start GAMES 1983-85 on the current tools, and do not finish the
  old refactor as planned either. Redesign around a model reading the page, with the puzzle
  as the unit, and prove it on one fresh GAMES year (section 6).

## 1. What came out

| Stage | 1977-79 | 1980-82 | Total |
|---|---|---|---|
| Crosswords printed | not recorded | not recorded | |
| Packets built | 76 | 125 | 201 |
| Got any reviewer verdict | 55 | 82 | 137 |
| Ever shipped | 37 | 73 | 110 |
| Withdrawn after ship | 3 | 8 | 11 |
| Edition published now | 34 | 65 | 99 |
| In gxd as a full .xd | 33 | 65 | 98 |

Where the other 102 packets went:

| Kind | 1977-79 | 1980-82 |
|---|---|---|
| Cryptic, deferred by scope | 11 | 28 |
| Cryptic or number puzzle, set aside | 3 | 1 |
| Not a crossword | 1 | 6 |
| Withdrawn after ship: out of scope | 3 | 3 |
| Withdrawn after ship: special squares lost (rebus, digits, $) | 0 | 5 |
| Held: structure failure at assembly | 0 | 15 |
| Held: AI Not ready on a reading, header or second clue set | 11 | 2 |
| Held: incomplete (unsolved squares, clues missing) | 5 | 0 |
| Held: answer key missing | 3 | 0 |
| Held: owner's hold or process state (stale packet, unapplied edit) | 5 | 0 |

Things to notice:

- **No denominator.** Nothing records how many crosswords the issues printed, so "how many
  did we miss at harvest" has no answer. The next batch should count before it runs.
- **Structure is the main reason a real crossword is held** in 1980-82 (15 of 17 holds).
- **Eleven puzzles shipped and were then pulled.** Six should never have been candidates
  (scope), five lost squares the edition format could not hold. Four of those had already
  reached gxd and are stubs there now.
- **1980-82 mostly shipped over the reviewer's objection.** 40 of its 65 shipped on the
  ship-grade rule, 37 of those carrying an AI "Not ready"; 28 are graded incomplete.
- **Rework after ship:** 14 puzzles were re-shipped with a changed xd, and 52 of 110 edition
  files were written more than once (17 of them three to seven times).

## 2. How accurate is it

What exists:

- **Reviewer edits were few.** 46 proof-review edits across 14,412 clue lines and 29,113
  squares; 70 of 99 puzzles needed none. The text step before review (a model) changed
  about 1,100 values.
- **Nothing was typed by hand.** 24 values were supplied by the text-step model with no OCR
  reading behind them.
- **Found after ship:** one wrong grid letter fixed in gxd; a scan audit of a 1-in-8 sample
  of grids found 2 of 20 editions wrong; the header review found 18 problems across 99.
- **Open community work:** nine draft review PRs on the games repo, eight of them empty
  claims; one (#24) carries real corrections to a held puzzle that were never applied.

What the transcription test adds (section 4): on 8 shipped puzzles, checked against the
page, the shipped editions had **24 errors in 1,654 clue lines and 40 headers**: 6 wrong
words, 9 punctuation, 4 clues marked missing that are plainly printed, 5 headers (four of
them a Difficulty that is printed and absent). **No grid errors.** A random sample of 120
values where both readings agreed found none wrong.

So: grids are reliable. Clue text is good but not clean, at very roughly one error per 70
lines, and the errors are of the kind a reviewer skims past (a dropped blank, a dropped
word at a line end). That is eight puzzles; it is an indication, not a rate.

## 3. What it cost

Tokens and hours are from Claude Code transcripts on one PC (laptop sessions are missing, so
these are lower bounds). Dollar figures use list prices the cost agent assumed without
looking them up, and the top-tier price is a guess; treat them as relative.

| | Low | High |
|---|---|---|
| Tokens, GAMES 1977-82 (2026-10-12 to 12-03) | 3.7 billion | 4.1 billion |
| Of which not cache reads | 77 million | 87 million |
| Dollars at assumed prices | $3,700 | $4,300 |
| Sessions | 50 | 78 |
| Active session hours | 54 | 80 |
| Messages from the owner | 505 | 880 |
| Of those, opening with an approval word | 223 | 342 |

- **Per shipped puzzle:** about $37 to $43, 33 to 48 minutes of session time, and 5 to 9
  messages from the owner.
- **Puzzle work is the small part.** Text step and review together were about 211 million
  tokens, roughly $370: under a dollar per puzzle per pass. Everything else was development
  and operations.
- **The "15 to 20 thousand tokens per puzzle" figure** in earlier notes holds only if cache
  reads are left out. With them, a GAMES review pass is about 371 thousand.
- **Calendar time:** first GAMES commit 2026-09-29, first ship 11-10, in gxd 12-03. Nine
  weeks for two batches.
- **Code churn since 10-12:** 130 merged PRs in blitz and 83 in xword-ocr, about 40 thousand
  lines added in each. Median time from PR opened to merged was 6 to 12 minutes, so PRs
  were not waiting long; the cost was the number of round trips. In the last two weeks
  about 30% of commits in each repo were fixes or review fixes.

## 4. The test: just transcribe it

The question: do blitz and xword-ocr add value over telling a model to transcribe the page?

**Method.** Twelve GAMES 1980-82 puzzles, chosen by a seeded rule: 8 shipped (spread over
years and sizes) and the 4 real crosswords the pipeline held for structure. A fresh model
agent (Opus) per puzzle got only the page scans and a note saying which puzzle was meant.
It was told to transcribe what is printed, never supply text it could not read, take grid
letters from the printed answer key, and list every doubt. No OCR tools, no access to the
shipped files (checked afterwards from each agent's tool calls). A separate agent then
checked every difference between the two readings against the page.

**Result, 8 shipped puzzles.**

| | Model reading the page | Shipped edition |
|---|---|---|
| Grid squares wrong | 0 | 0 |
| Clues with wrong words | 0 | 6 |
| Clues with wrong punctuation | 0 | 9 |
| Printed clues missing | 0 | 4 |
| Header errors | 3 | 5 |

The model's three header errors are one mistake three times (it left the Easier set's star
out of Difficulty, and said so in its notes). All four clues the pipeline shipped as
unreadable were read correctly.

**Result, 4 held puzzles.** All four came back complete, with letters and clues matching the
page on every difference and every sampled clue:

- The 25x25 with two clue sets on a fold page: right, both sets, headers right.
- The circled-square riddle and the picture-in-the-centre grid: right, numbering matching
  the print. Each needs one decision about how xd should hold the special squares.
- The two-player split diagram: every clue and letter right, but the shape does not fit an
  xd grid, so it needs a decision about representation, not a better reading.

**Behaviour.** No invented text, no silent corrections, no clue inferred from its answer was
found. Uncertain readings were disclosed. One Author was taken from a signature where no
byline is printed, and disclosed.

**Cost.** One to six minutes and about $1 (a 15x15) to $4 (a 25x25 with two clue sets) per
puzzle, about $24 for all twelve at the same assumed prices.

**What this does not show.**

- Twelve puzzles, one magazine, clean scans, one model. Newspapers on microfilm will be
  harder to read.
- The checker was also a model. Nobody has looked at these by hand.
- **The transcription has no provenance.** It records no crop for any clue or square. That
  is the thing blitz exists to provide, and "the model read it and a second model agreed"
  is not the same as a reviewer seeing the text beside its crop.
- The puzzle to transcribe was pointed out by hand (page numbers, "the top half"). Finding
  the puzzles, their continuation pages and their keys is harvest's job and was not tested.
- Per-puzzle cost is higher than the pipeline's per-puzzle cost. It is only cheaper once
  the cost of building and running the pipeline is counted.

## 4b. The same test on old scans

Twelve more puzzles, same method (seed 1924): six from the New York World's Fun supplement,
1914 (poor newsprint scans, diamond and X-shaped grids, clues labelled by square pairs) and
six from Judge, 1925-37 (clean microfilm, crowded pages). All twelve had a printed solution
in the sample. This time each reader also had to list every value it was unsure of, with
how sure it was and whether it decided by sight or by context.

**Result, against the page.**

| | Model reading the page | Reviewed file |
|---|---|---|
| Grid letters wrong | 0 | 2 |
| Clue text wrong (words) | 0 | 0 |
| Clue text wrong (punctuation) | 2 | 1 |
| Clue labels wrong | 0 | 2 |
| Answer string not matching its own grid | 1 | 0 |

- 931 clues compared: 920 identical, 11 differing only in punctuation or quote style.
- A sample of 276 values where both readings agreed (180 from the World, 96 from Judge) was
  checked against the page: 275 confirmed, none wrong, one label that no one can read from
  the scan.
- Nothing was left unreadable. Printed misprints were kept as printed every time, including
  a misprinted answer-key letter and five misprinted clue labels.

**Were its doubts honest?** Of 57 doubts listed: 51 were in fact right, 1 wrong (a hyphen
taken for a smudge), 3 cannot be settled by anyone from the scan, 2 were conventions. Both
values marked as a guess are among the three that cannot be settled. Three problems were
not flagged: two punctuation marks, and one answer string that disagreed with the reader's
own grid, which a mechanical check catches. Two values were in effect solved rather than
read (a blotted solution letter, an ambiguous label); both were disclosed as guesses from
context.

**Limits.** The six World reference files were themselves read by model agents from the same
scans, which is why the agreement sample went back to the page. The checker is a model. No
puzzle in the sample lacked a printed solution, so "read, don't solve" was only lightly
tested. These are twelve puzzles.

## 4c. Crop boxes without layout analysis

Can each clue of a transcription be traced to its place on the page using only the page OCR
we already record? The test aligned each clue's text to the OCR's text lines; no regions,
parts or assembly. A sample of the resulting crops was looked at.

| | GAMES 1980-82 | Judge 1925-37 | New York World 1914 |
|---|---|---|---|
| Clues | 2,369 | 534 | 288 |
| Confident box | 98.6% | 84% (about 97% with one scoring fix) | 77% |
| Doubtful box | 1.1% | 13% | 5% |
| No box | 0.3% | 2% | 17% |
| At least a loose box (the column between aligned neighbours) | | 99.8% | 95% |
| Confident boxes showing the wrong clue, of those looked at | 0 of 40 | 0 of 15 | 0 of 15 |
| OCR text agrees with the transcription | 98.9% | 97% | 71% |

- It takes seconds per puzzle and needs only the recorded OCR, the transcription and which
  pages the puzzle is on.
- Where it fails, it fails to no box or a partial box, not to a confident wrong one.
- The grid needs the existing grid finder; OCR alone falls a cell short on two sides.
- **OCR as a second witness** works on GAMES and Judge. On the World it does not: of 40
  disagreements looked at across all three sources, the transcription was right in all 40.
  On poor scans the OCR can show a person where to look but cannot check the text.
- The fixes that reached these numbers on GAMES were tuned on the same twelve puzzles, so
  those figures are optimistic.

**What this means for crops.** Tracing a value back to the page is cheap once the text is
right: tight on good scans, loose on bad ones. That is enough for the case crops were
wanted for (a reader's doubt, a disagreement, a bug report: open that value beside the scan
and make a call). It does not have to be a crop for every element, built before ship.

## 5. The state of blitz and xword-ocr

From an independent read of both codebases and their history:

- **Size.** xword-ocr is 33.6 thousand lines of Python with 53 commands; blitz is 11.8
  thousand plus 6.6 thousand of page code, with 33 commands. `ship.py` alone is 3,962 lines
  and was touched by 62 commits in five weeks.
- **Orchestration lives in the wrong repo.** The text step, proof packets, triage, proof
  review and the ship check are all in xword-ocr. Assembly runs as a method of the watch
  server.
- **Run-once holds only up to assembly.** After it there are no stage records. Re-running
  correctly is a hand recipe, including two scripts that are in neither repo, with known
  traps (a repack that drops earlier replacements, a stale triage that over-counted ships).
- **A version bump invalidates everything.** Each stage has one global version; seven
  assembly fixes in two weeks each marked every batch's records stale. The "no back-fill"
  rule exists as policy and the code does the opposite.
- **Rules exist in two or three copies.** The repos do not import each other; they mirror
  each other's logic, kept in step by comments. Header rules live in three places.
- **Recent work is mostly symptom-chasing.** Seven xword-ocr PRs for GAMES fold-page and
  heading layouts, one fixing a regression from the one before; nine blitz PRs repairing or
  checking headers at edition time, downstream of headers being read weakly upstream.
- **What is sound.** Publication rules are in config, with no publication names branched on
  in code. Milestone records up to assembly are real. Both test suites are green and fast.
  Per-value provenance is real, though added late and with known holes.

**The planned refactor.** Of the eight V3 slices (2026-11-25): formats documentation, the
assembly record, grades, the second opinion and the missing-parts search landed. Moving the
batch and the run into blitz (slice 3), the regression test on real packets, the assembly
repair actions, the last-resort read and the viewer did not start. Since then both
codebases grew, and nothing moved. Each time, the choice was one more batch.

## 6. What to do

Three readings of the evidence, and what each implies:

1. **The tools mostly work; finish the planned refactor.** A run driver in blitz with
   per-puzzle staleness and pinned tool versions, assembly out of the watch server, one
   header model, a regression set of real packets, `ship.py` split. This is what the
   architecture read recommends. It fixes the operating cost. It does not fix structure
   holds or clue errors.
2. **Loosen up: per-publication code.** Keep the packet format as the contract; let each
   publication's repo hold whatever gets its pages into packets, and move a quirk upstream
   only when a second publication needs it. Cheap to adopt and compatible with either of
   the others.
3. **Reader-first.** The test in section 4 says a model reading the page beats regions,
   parts, assembly, OCR and the text step put together on this material, including on the
   layouts those stages fail on. If that holds up, most of the code the refactor would
   reorganise is code we should stop depending on, and the tools' job narrows to what the
   reader cannot do for itself: find the pages, cut the crops that prove each value, check
   the result (numbering, answer lengths, grid against the printed key, two independent
   readings compared), and show it for review.

**Recommendation: design for the third, and prove it on a fresh batch before retiring
anything.** Sections 4b and 4c were run after this recommendation was first written, and
they answered the two questions it left open: the reader holds up on old scans, and tracing
a clue to the page does not need the layout stages. What remains untested is everything
around the reader: finding the puzzles and their pages, puzzles with no printed solution,
and a person's audit of a sample.

The owner's direction for the rethink (2026-12-06):

- Agent-forward, producing auditable artifacts that trace back to the source.
- The puzzle is the main unit: its own record, state, tool versions and history. A batch
  is a grouping for reporting and publishing; nothing runs or goes stale at batch level.
- xword-ocr is versioned, so finished work is not rebuilt when the tools change.
- Per-publication code is acceptable where it gets a publication's pages to the same
  artifacts.
- Crops serve doubts, disagreements and bug reports: a way back to a view where a person
  can make a call. They are not a precondition for every element.

What the evidence here adds to that:

- Two independent readings and a mechanical comparison, with the checks we have (numbering,
  answer lengths, each answer against the grid, grid against the printed key), are the
  guard against invented text. A reader's listed doubts are worth collecting: they were
  honest in the test.
- Letters that are solved and not read must be marked as such, always.
- OCR is a second witness on good scans and only a locator on poor ones.
- Count the crosswords in an issue before running it, so yield has a denominator.
- A cost line per batch (tokens, hours, owner messages, against puzzles shipped), kept as
  the work goes, not reconstructed afterwards.

The first run of the new design should be one fresh GAMES year, measured the same way as
this report, with a sample audited by a person.

**Decisions for the owner:**

- How xd should hold squares that are not one letter in one entry (circles outside
  entries, pictures, digits, rebus): five withdrawals and two of the four held puzzles turn
  on it.
- Whether clue errors at the rate found here are acceptable in what has already shipped, or
  the 99 should be re-read and compared.

## Where the numbers came from

- Funnel and accuracy: `games` `pipeline/ship/<batch>.json`, `provenance.jsonl`,
  `shipped.tsv`, `edition/`; gxd `upstream/master`.
- Cost: Claude Code transcripts on one PC, 2026-09-29 to 12-06, deduplicated by response;
  GAMES attribution by keyword share per session (low: GAMES-labelled sessions only; high:
  plus a share of mixed and tooling sessions). Git and `gh` for churn.
- Transcription test: `games-7782-baseline/` beside this file holds the instructions the
  readers got (`TRANSCRIBE.md`), the sample (`map.tsv`, `README.md`), each reader's task,
  transcription and notes (`out/`), the scorer, and the adjudication (`judge/`). The page
  scans and crops are not in the repo. The sample was drawn with seed 8082, the agreement
  sample with seed 1982. Per-reader tokens came from the readers' transcripts.
- Old-scan test: `games-7782-baseline/old-scans/` (rules and conventions given to the
  readers, each transcription with its doubts file, the scorer, the rulings and the
  agreement sample). Sample seed 1924, agreement sample seed 1914.
- Crop boxes: `games-7782-baseline/boxes/` (the alignment and verification scripts, the samples
  looked at and the old-scan summary; the boxes themselves and the crops are not in the
  repo).
