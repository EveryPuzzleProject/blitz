# Rethink slice 3: the harvest

Built 2026-12-07 for `design/rethink.md` §2b (row 3 of §7). It was run on GAMES 1980-82 (20 issues) and on the
Daily Collegian (110 issues, holding the 100 scored dates and the issues their keys fall in). Results are in the
publication repos' branches: `issues/<issue>/` folders, puzzle folders, and `harvest/results.json`. **Nothing was
published, nothing was written to the live database, and gxd was not touched.**

## The verdict against the stop conditions

| Stop condition | GAMES 1980-82 (20 issues) | Collegian (100 dates) | Met? |
|---|---|---|---|
| Under 95% of puzzles found (recall of what was printed) | **28 of 33 (84.8%) as marked; 28 of 28 (100%)** with the 4 letter-grid variety pages left out (a scope difference: below) | 95 of 98 crossword pages (96.9%); old finder 47 | GAMES: **as marked, yes; as a finding failure, no** (every miss is a scope difference); Collegian: no |
| Wrong clue page on more than 2% | **1 of 78 (1.3%)** with the 2 truth corrections, both confirmed by the owner (3 of 78, 3.8%, without them) | not measured (clues beside the grid) | **not met** (2026-12-07, after the owner confirmed both corrections) |
| Fewer Collegian keys right than the old matcher | n/a | **58 vs 61** (+2 where the readers choose and the right key is offered); re-scored with `pattern_fit: "window"`: **58 vs 61** again | **yes** |

Not a stop condition, kept apart: **agreement with the old run**, 118 of the old run's 119 GAMES puzzles found
(99.2%). The old run is not a count of what was printed, so this is not recall.

**The Collegian stop condition is met: the harvest pairs 58 keys right; the old matcher paired 61.** It also makes 3
pairings on dates the owner's truth says printed no key, where the old matcher made none (but see "disputed" below).
Per the brief, nothing was tuned after this score. The diagnosis follows, so the next slice knows what to fix.

The Collegian truth includes keys the old matcher found and the owner accepted, so it favours the old matcher: 58
against 61 is a conservative comparison.

After the re-review, count trusts a `same_as` only when its check ran and passed, so the Collegian maps were
re-collected from the saved map answers (code only, no model calls) under the repeat check and numbers-fit at 90%.
Its one repeat, the 1980-04-16 spread, passes. Re-counting changed no puzzle's state, kind or scope; 83 issues
changed only in the wording of the numbers-fit doubt. The changed hashes invalidated pairing, so it was re-run
(blind, `--no-pins`, as before; 3.5 s on cached fits): all 95 pairings came out the same as the committed ones,
so **the Collegian numbers do not move** and the scores were not re-run. Nothing was tuned.

### The re-score with `pattern_fit: "window"` (2026-12-07): it still misses

The owner asked for one re-score with a single change: `pattern_fit: "window"` in the Collegian rules, which fits
the puzzle's black squares on every main-scan page of every issue in its key window (below, "why the keys fall
short"). No threshold, era rule or tie-break changed. The same 100 dates and truth, pairing blind (`--no-pins`), run
once. The results page shows both scores side by side ("The first score and the re-score").

| | first score | re-score (window) | old matcher |
|---|---|---|---|
| Keys paired right | 58 of 92 | **58 of 92** | 61 of 92 |
| Readers choose, the right key among them | 2 | 2 | |
| False pairings on the 6 no-key dates | 3 | **5** | 0 |
| Crossword pages found | 95 of 98 | 95 of 98 | |
| Whole-page key fits | 147 | 3,192 (1,523 pages, 92 puzzles) | |
| Pairing wall clock | 3 to 5 min | **183 min** (11,000 s of fits, 3.44 s a fit, CPU) | |
| Model tokens for pairing | 0 | 0 | |

**It still misses: 58 keys right against the old matcher's 61, and 2 more false pairings.** The added cost is
wall clock only (about 3 hours on the CPU, no tokens). Per the brief, nothing was tuned after this score.

The window did what it was meant to: every 1980-81 puzzle now has its next-issue pages fitted. But the seven puzzles it
changed went from no pairing to a **wrong** pairing (1980-04-16, 04-22, 09-22, 09-24, 10-01, 1981-03-13) or to a
choice without the right key (1980-04-15), and
two no-key dates (1981-03-16, 03-18) gained a false one. (The first version of this list left out 1980-04-16; the
review caught it.) Looking at the fits (a crop or two, to diagnose):

- **The best fit is the next day's puzzle, not its key.** Mike Shenk's daily grids repeat block patterns: the
  1980-09-25 puzzle's empty grid fits the 1980-09-24 puzzle with 2 squares off. The grid's clue numbers pass the
  "lettered" check (0.6 against a floor of 0.5), so pairing takes it as a key.
- **The clearest case is a puzzle paired with its own grid.** `collegian1980-04-16-L007` is paired with leaf 8,
  box [2005,263,2237,495], 0 squares off, lettered 0.80. That is the puzzle's own empty grid, photographed again
  on the second scan of the spread: `s0-L008-g1`, the map's `same_as` twin of `s0-L007-g1` (count.json `twins`).
  `pair` leaves out the puzzle's own grid but not its twins. Window mode is the first to fit pages that are not
  answer pages, so it is the first to hit this. The score already counts it wrong; the code is not changed here
  (no tuning after the re-score), and leaving out a puzzle's twins goes with leaving out the window's puzzle grids
  (next steps, below).
- **The real key fits badly.** On the page the owner marked, the boxed "Answers" key with heavy, outlined letters
  fits at 30 squares off. Most likely the fit's "least inky patch in a cell's middle" calls its heavily lettered
  cells black (not checked further).

So fitting more pages was not the missing piece on its own. Two next steps (not done, for the next slice): leave
out the window's own puzzle grids (count.json already knows every puzzle grid's page and box), and make the
fit's black-square test hold for heavy boxed lettering. Pages fitted per puzzle could also come down (era limits,
classifieds only: see the GPU fit below). That matters for the wall clock, not the score; on the GPU the window takes
10 minutes, not 3 hours.

### The whole-page fit on the GPU (2026-12-07)

The window re-score spent 183 minutes on 3,192 whole-page fits on the CPU. The fit now also runs on a CUDA GPU
(xword-ocr `gpufit.py`, torch, the `gpu` extra). It is the same search, not a new one: the same cell sizes, places,
patch ink, threshold and tie order, with the jobs on one page fitted together. The CPU path stays as the fallback.
`blitz harvest pair --device auto|cpu|cuda` picks the device. auto uses the GPU when the xword-ocr checkout has the
extra and the machine has CUDA. A fit made on either device is reused by the other (keyfit/2). They differ only in how exact ties are ordered (below),
so the record says which device made it (`device: cpu|cuda`; "not recorded" on records made before xword-ocr kept it, which
includes all 3,192 window fits of the re-score: they were made on the CPU).

It was checked against the window re-score: the same 3,192 jobs, re-fitted on the GPU into an empty record
folder, and the same 95 issues re-paired from those fits.

| | CPU (the re-score) | GPU (RTX 4080) |
|---|---|---|
| Seconds a fit | 3.44 | **0.19** |
| 3,192 fits (the 100 dates) | 10,996 s (183 min of pairing) | **618 s** (10.4 min) |
| Pairings (95 issues, 92 puzzles) | | **all the same** (0 differ) |
| Fits with the same placement | | 3,146 of 3,192 |
| Mismatch counts | | all the same |

The other 46 fits are **exact ties**: two places with the same mismatches and the same tie-break ("soft") score.
The GPU keeps that score as whole counts of ink pixels, so it is exact, and takes the first tied place. The CPU
keeps it as float32 shares, and rounding (under 1 part in 10^5) picks one of the tied places. Re-scored with the
CPU's own arithmetic, every one of the GPU's 46 places ties with the CPU's choice. All 46 are 13 or more squares
off (not a key), except two at 0, which are the puzzle's own grid on its own page (1977-01-19, 1979-04-16). None
changes a pairing.

Tolerance: mismatches exact; soft score within 1e-5; the place the same, or an exact tie. The CPU timing ran while
I was profiling on the same machine, so it may be a little high.

What is left on the table, not in this change (it changes which pages are fitted):
- **Era limits.** Before September 1978 the key ran in the puzzle's own issue (all 319 truth keys of that era), but
  the window fits the next issue too: 666 of the 3,192 fits (21%), saved at no cost in keys. In the later era,
  dropping the same issue (624 fits) or the issue after next (607) would lose keys (23 of 469 truth keys are in
  the same issue; a few ran two issues on).
- **Classifieds only.** The window fits about 14 pages an issue; the 1978-81 keys are on the classifieds page, 1 or
  2 of them. That is about 85-93% fewer fits (about 230-460 instead of 3,192). But it needs a classifieds signal
  that OCR does not reliably give on these scans, which is why the window was tried.
- **The puzzle's own grids.** Leaving out the window's puzzle grids (count.json has their pages and boxes) saves
  few fits but is the fix for the re-score's wrong pairings (above).

### Why the Collegian keys fall short (diagnosis, not fixed)

Of the 29 keys not paired right, **24 are in the 1980-81 era** (the key in the next issue's classifieds, printed
white on black inside a box headed "Answers to yesterday's puzzle"). For each one:

- The grid finder doesn't see those keys. The map agents raised them as "grid missed" doubts, as expected.
- The key finder's pattern fit is meant to catch them. But pairing runs the fit only on pages that hold an answer
  grid, carry an "answers" heading tier one found, or are named by the puzzle's pointer (`pair.py`, `fit_pages`).
- On these low-resolution 1980-81 scans, OCR reads neither the classifieds heading nor the puzzle's "Answers in
  tomorrow's Collegian classifieds" line as a page number. So **no page qualifies, no fit runs, and the puzzle gets
  `held: pages (solution)`**.
- The old matcher fitted every page of the next issue, so it found them.

The fix is a rules setting, `pattern_fit: "window"`, that fits on every page of the issues in the key window. For
these eras that is about 14 pages × 2 issues × ~3.5 s (keyfit/2), about 100 s a puzzle, or about 3 hours for the
100 dates. Coarse-to-fine could be pushed further (`COARSE_PITCH`) before paying that.

The other misses:
- **1979-04-11 and 1979-04-12** were paired with each other's keys. In that era the window is 2 issues, and both
  keys fit both puzzles within the limit. The era rule ranks "next issue" first, and no pointer or title breaks the
  tie.
- **1978-12-11, 1979-04-24**: no candidate.
- **1978-12-07**: readers choose.

**Disputed, for the owner** (puzzle pages linked):
- 1976-04-01, 1976-04-30 and 1977-01-17 are the 3 "false pairings". In each, the harvest found a same-issue answer
  grid whose black squares fit the puzzle, and the map agent read a printed pointer to that page ("answers on page
  6").
- The owner's truth says no key was printed. Either the truth is wrong, or the key answers another puzzle with the
  same pattern. Each is a link on the results page.

**Missed pages** (3):
- 1980-09-23: the grid finder found no grid in the issue, so the map task had no pages.
- 1981-02-18: the map was given only an appliance price table.
- 1980-04-16: the harvest counted leaf 7, a two-page spread photographed twice and mapped `same_as`; the owner's page
  is seq 9.

## GAMES 1980-82

Scored against the old run's links after xword-ocr #88, before and after two truth corrections
(`design/rethink-slice3/games-truth-corrections.tsv`): Easier Clues sets the old run never linked, 1981-01 L048 and
1981-07 L044. The results page lists each with a link to its proof page and Confirm / Wrong buttons; a decision goes
to the games repo's `harvest/decisions.jsonl` with who and when. The owner confirmed both on 2026-12-07, after the
puzzle page showed each Easier clue beside its Hard clue (blitz #145) and L044 was read through the slice 1 run
(games #53), so the clue-page verdict is a result: **not met**, 1 of 78 (1.3%) against 2%. The one difference left is
1982-11 L040 "On the Rise": the old run linked leaves 31 and 65, the harvest only 31.

Re-scored after the review fixes (same-as checks, numbers-fit at 90%, run-once pairing):

- **Recall:** 28 of 33 as marked, 28 of 28 without the scope differences (the next section).
- **Agreement with the old run:** 118 of 119 found. The one miss, 1982-11 L114, is a 4x4 the old run held; the map
  calls it an advertisement.
- **Clue pages:** 1 of 78 differ with the corrections, 3 of 78 without. The one left is 1982-11 L040 "On the
  Rise": the old run linked a continuation on folio 65; the map links only folio 31.
- **Solutions: 59 of 65 the same page, in-sample**, plus 4 for the readers to choose, 0 wrong, 2 none (1982-09
  Gridlock: no fit on the named page; 1982-10 L030b Kiddie Lit: its key found in three pieces). This is in-sample:
  `pattern_fit: "named"` was chosen after the first, blind run, which had **48 of 71** (on the earlier basis that
  included the six folders below). There are no held-out issues, so nothing is scored as held out.
- **The six slice 1-2 folders** (1980-11 L045, 1981-01 L030 and L048, 1981-11 L020, 1982-05 L044, 1982-11 L040):
  count leaves folders a later step has worked on as they are, so the first scoring read their old pages. Now their
  clue pages are scored on the map's own links (count's output for them, not written), and their solutions are left
  out (pairing does not pair a folder already worked on). That is why the totals are 78 and 65, not 74 and 71.
- **12 puzzles in scope that the old run did not have**: Picturegram, Secret Message, World's Most Ornery 1980-09
  and 1982-10, both Complementary Copies grids, Mirror Mirror, Amazement and others. Listed on the results page.
- **344 outs and not-puzzles** (variety puzzles out of scope, advertisements, other grids) are listed per issue on
  the count page, each with a crop of its grid, the map's kind and the reason, and one Confirm button that records
  who and when in `issues/<issue>/decisions.jsonl`. **All 344 are doubts until confirmed.**

Changes the run needed:

- **Every `same_as` is checked by code** (map-collect, since the review). The smaller grid's black squares must fit
  a window of the larger one with at most `max(4, squares/12)` differing, and where each page prints one folio,
  the folios must agree. Of 151 GAMES repeats, **139 pass and 12 fail**; a failing one is counted as its own grid
  with a `repeat unchecked` doubt. Among the 14: the two Complementary Copies grids in 1980-11 (59 squares differ:
  two puzzles, now both counted); a 14x37 variety in 1982-01 (429 differ); two pieces of the 1982-10 Kiddie
  Lit key (7x15 and 9x15), which don't fit inside its 15x14 piece; and eight small grids (out-of-scope puzzles,
  answer grids, an advertisement). Earlier the map's word was
  taken.
- **numbers-fit tightened:** at least 90% of the clue numbers read in the linked blocks must be start squares of the
  grid (both shares recorded). It now fails on two in-scope crosswords, 1982-01 L002 (31 of 71) and 1982-09 L034
  "A Puzzler's Crossword" (48 of 96), which stay `counted` with the doubt.
- **Pairing runs once:** pairing.json records the hashes of every window issue's count.json and pages.json, the
  rules and the pins (`pins: none` when there is no pins file), and is not written again when they are the same; a
  puzzle.json whose pairing comes out the same is not rewritten and gets no log line. A second run over GAMES wrote
  nothing.
- **Map rules v2 (`same_as`).**
  - GAMES scans photograph some pages twice, once with a subscription card laid over them, and the second scan
    repeats the whole issue.
  - Under v1 the map could only say so in prose, so count made two puzzles of one (1982-01 had 9 in-scope puzzles
    for 5).
  - v2 lets the map mark a repeat. 1980-07, 1980-11, 1982-01 and 1982-03 were re-mapped under v2: the 4 v1 maps whose
    repeats touched an in-scope puzzle. The other v1 maps stand, since their repeats are out-of-scope grids. That is
    incremental, not a batch re-run.
- **A repeated key stays a key** (count): the map may mark a whole key `same_as` a fragment of it. Pairing takes the
  best-fitting copy of each key, and the issue's other scan's copy of a titled key is the same key.
- **A key headed with the puzzle's title outranks a page pointer** when one key fits two puzzles (1980-01, 1980-05,
  1981-03: two keys on one page, one of them missed by the finder).
- **`pattern_fit: "named"` for GAMES.**
  - The first pairing run fitted every answer page of every issue in the window: 248 whole-page fits, still running
    after 20 minutes, so it was stopped.
  - GAMES keys are ruled grids the finder sees, so the fit now runs only on the page the puzzle points to (the
    "Answer Drawer, page N" quote). That still catches 25x25 keys the finder splits into pieces. GAMES solutions went
    from 48 to 65 of 71 right (in-sample: the setting was chosen after seeing the 48).

### Recall from the owner's count (2026-12-07)

The owner marked every page of the four count issues on the count page (374 pages, 33 crosswords; games
`claude/games-count-marks`, `issues/<issue>/marks.jsonl`). The harvest's finds were hidden from him until each issue
was fully marked. His rules, in his words, summarised:

- Any letter-grid puzzle is 1: crossword, cryptic, diagramless, acrostic (and he would allow Right Angles). Scope
  is filtered afterwards, so his count is wider than the harvest's scope on purpose.
- Answer keys, and number or logic puzzles, are 0 even when they have a grid.
- A crossword hidden by an insert is 0: a better copy of the page has none.
- A 5x5 warm-up cryptic beside the full cryptic counts as its own puzzle (he re-marked those three pages 2).

Recall compares each main-scan page's mark with the crossword-kind puzzles (crossword, cryptic, diagramless) the
harvest counted there, a puzzle found on the other scan placed on its twin's page.

| | GAMES, the four count issues |
|---|---|
| Recall as marked | **28 of 33 (84.8%)** |
| Recall with the letter-grid variety pages left out | **28 of 28 (100%)** |
| Pages marked more than counted (misses) | 4 pages, 5 puzzles, all `variety` in the map |
| Pages counted more than marked | 1 (a crossword under an insert) |

**Every miss is a scope difference, not a finding failure.** The map found each grid and called it `variety`;
the harvest's scope has no kind for it, so the owner counts it and the harvest does not:

- 1980-01 L029 "You're Invited to a Party": an acrostic-style cryptic (clue answers transfer to a lettered grid).
- 1980-11 L068 Anagram Crossword: two grids (scrambled and solving), marked 2.
- 1980-11 L069 and 1982-09 L061 "Double Cross": double-crostics.

**The one page counted more than marked** is 1980-11 L064 "Complementary Copies", photographed with the GAMES
subscription card over most of the grid. It is the same printed page as L066, which is counted. The map says so
(`same_as`), but the check that L064's black squares repeat L066's failed (59 squares differ: the card hides
them), so count kept it as its own puzzle with the doubt "repeat unchecked". The owner marked it 0 by his rule, so
the page is out of the recall denominator; for the harvest it is a duplicate puzzle, not a miss.

The stop condition is shown both ways on the results page rather than one chosen here: met as marked, not met
with the scope differences left out. Each miss and the insert page are listed there with the map's kind, title and
reason, and link to the page on the count sheet (`/review/count/?pub=games&issue=<issue>&page=<page>`, new).

Still open when scored (the owner said to score):
- **Outs and not-puzzles: 14 of 344 confirmed** (1980-01-01's); 330 on the other 19 issues are still doubts.
- **Truth corrections: 0 of 2 confirmed** when scored, so the clue-page verdict waited. Both confirmed later the
  same day; re-scored: 1 of 78 (1.3%), not met (the GAMES section above).

Next steps (not in this change):
- **Finer kinds for letter-grid varieties.** To match the owner's count, the map would name acrostic, Right
  Angles, anagram crossword and the like instead of `variety`, and the scope rules would then filter them. Recall
  could then be scored against every letter-grid puzzle, with scope a separate step.
- **An insert over a repeat.** A repeat whose check fails because something covers the grid is counted twice
  (1980-11 L064). Count could keep it as a doubt tied to its `same_as`, not as a puzzle of its own.

## Cost per tier

Dollars: Opus 5.5 at about $1.35/M tokens, the blend in `score.py` (85% cache reads). Per-issue rows are in each
repo's `harvest/results.json` and on the results page.

| | GAMES (20 issues) | Collegian (110 issues) |
|---|---|---|
| Pages | 3,349 (two scans an issue) | 1,536 |
| Tier one (code), wall clock | scans 3,287 s with 3 workers (9,802 s of worker time); pages, map tasks, count: seconds | fetch 1,417 s; scans 1,921 s with 3 workers; pages, count: seconds |
| Tier two (map model), kept maps | 3.64M tokens, about $4.92, 182k tokens an issue (**$0.25 an issue**), 133 s an agent | 1.78M tokens, about $2.41, 16k tokens an issue (**$0.022 an issue**; 10 issues an agent, split evenly) |
| Tier two, spent and discarded | 0.78M tokens: v1 maps of 1982-07, 1980-07, 1980-11, 1982-01, 1982-03 (about $1.06) | none |
| Pairing (code + key fits) | 5 min (fits on named pages), 1 s without fits | 3 to 5 min a run (fits on answer pages); 183 min with `pattern_fit: "window"` (3,192 fits on the CPU), 10.4 min on the GPU |

## Wall clock, and what cost time

- **GAMES scans:** about 55 minutes for 40 scans.
- **Collegian:** fetch 24 minutes; scan 32 minutes once it ran.
- **Map agents:** 2-4 minutes each, 4-6 run in parallel.
- **Lost:**
  - A Collegian scan stalled for about 50 minutes because my issue list had trailing slashes (`ls -F`). Workers asked
    archive.org for item keys no folder source knew. blitz now refuses an issue that isn't `YYYY-MM-DD`.
  - A first restart ran the default xword-ocr checkout instead of this branch's.
  - Earlier, the workers' folder registry wasn't loaded in spawned processes. xword-ocr now loads it.

## Code churn

- **blitz:** 24 files, +2,890 / -2 (new `src/blitz/harvest/` package: pages 267, map 343, count 183, pair 352,
  rules 95, views 111, cli 114 lines). Also the count and results pages, `formats/issue-folder.md`, 11 tests, and the
  scoring scripts in `design/rethink-slice3/` (~800 lines).
- **xword-ocr:** 4 files, +342 / -4 (`pagescan.py`: every page through OCR and the grid finder, and the whole-page
  key fit keyfit/2, coarse to fine).
- **games, collegian:** rules (`rules/harvest.json`), issue folders and puzzle folders (data).

## Architectural issues found

1. **§1's single `issues/<issue>.json` became a folder** (pages, map, count, pairing, marks, census candidates):
   each step writes its own file and records the hashes of what it read.
2. **Pairing's fit-page choice depends on OCR.** On low-resolution scans, pointers and headings are not read
   (Collegian 1980-81), so no page qualifies for the fit. This is the Collegian stop condition. Fit-page choice
   should come from the rules' era (`"window"`), not only from what OCR read.
3. **Whole-page pattern fits are expensive.** About 165 cell sizes are tried per page. Coarse-to-fine (keyfit/2)
   halves it; fewer, better-chosen pages matter more.
4. **Folios.**
   - Some main scans have no folios read at all (GAMES 1982-10); others get an offset from three weak votes, which
     is wrong (GAMES 1982-11 and 1982-12: the map agents said so and linked by printed numbers).
   - Folios could be borrowed from the other scan through tier one's cross-scan duplicates, as scoring now does.
     pages.py should do the same.
5. **Cross-issue page cites:** a pointer to "May/June, page 26" resolves to this issue's page 26 (GAMES 1981-09).
   Pointers need an issue.
6. **Tier-one text blocks on newspapers.** Collegian clue columns merge with the news beside them, or have no block
   at all. Nearly every Collegian puzzle stays `counted`, its clue links failing the check, and a later text step
   will find gaps. GAMES links are fine.
7. **The grid finder misses unruled and white-on-black grids** (word searches, 3-D grids, Collegian 1980-81 keys).
   The map raises them as doubts, as designed, but the count of what was printed needs the count page.
8. **GPU contention:** OCR runs on one GPU. Three workers and other jobs on the same card make a page take 25 s
   instead of 2.6 s.

## What works, and what doesn't

**Works:**
- Finding pages, on both publications, including 12 GAMES puzzles the old run lacked.
- GAMES clue links.
- GAMES pairing, once repeats are expressed.
- The two-tier split, with code checks on every link the model makes.
- Incremental re-runs: re-mapping 4 issues and re-pairing reused every cached fit.
- Map cost is small for a daily paper ($0.02 an issue).

**Doesn't, yet:**
- Collegian 1980-81 keys (above).
- Recall of what was printed: not measured until the four count issues are marked on the count page.
- Confirming the 344 outs and not-puzzles, and the 2 truth corrections.
- Collegian clue blocks.
- Folios on scans with inserts.

## How to open the count page and the results page

From the blitz branch, with the two publication branches checked out beside it:

```
uv run blitz puzzle serve ~/Projects/games-rethink-slice3/puzzles --harvest ~/Projects/games-rethink-slice3 --harvest ~/Projects/collegian-rethink-slice3 --calls-file <scratch>/calls.jsonl
```

- `http://127.0.0.1:8765/review/count/?pub=games&issue=1980-01-01` is the contact sheet for an issue, census
  candidates first (1980-01, 1980-11, 1982-01 and 1982-09 have them). Each mark is a decision with who made it and
  when, appended to `issues/<issue>/marks.jsonl`. On these four the harvest's tags and boxes stay hidden until every
  page is marked. Every issue (not only the four) has "Left out of the count" below the sheet: the outs and
  not-puzzles with their crops, and the Confirm button.
- `/review/results/?pub=games` (or `collegian`) is the scores, stop conditions, cost table, and every miss, each
  linked to its puzzle page or count sheet.

The results page links each puzzle to `/review/puzzle/?p=<pid>`, served from the one `puzzles` folder the server was
given: run it with `~/Projects/collegian-rethink-slice3/puzzles` to open the Collegian's.

To score again after changes: `uv run python design/rethink-slice3/score.py games|collegian <repo> <out.json> ...`,
then `blitz harvest results <repo> --truth <out.json>`.
