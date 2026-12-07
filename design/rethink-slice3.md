# Rethink slice 3: the harvest

Built 2026-12-07 for `design/rethink.md` §2b (row 3 of §7). It was run on GAMES 1980-82 (20 issues) and on the
Daily Collegian (110 issues, holding the 100 scored dates and the issues their keys fall in). Results are in the
publication repos' branches: `issues/<issue>/` folders, puzzle folders, and `harvest/results.json`. **Nothing was
published, nothing was written to the live database, and gxd was not touched.**

## The verdict against the stop conditions

| Stop condition | GAMES 1980-82 (20 issues) | Collegian (100 dates) | Met? |
|---|---|---|---|
| Under 95% of puzzles found | 118 of 119 old puzzles (99.2%) | 95 of 98 crossword pages (96.9%); old finder 47 | no |
| Wrong clue page on more than 2% | 0 of 74 (0.0%), after 2 corrections to the old links | not measured (clues beside the grid) | no |
| Fewer Collegian keys right than the old matcher | n/a | **58 vs 61** (+2 where the readers choose and the right key is offered) | **yes** |

**The Collegian stop condition is met: the harvest pairs 58 keys right; the old matcher paired 61.** It also makes 3
pairings on dates the owner's truth says printed no key, where the old matcher made none (but see "disputed" below).
Per the brief, nothing was tuned after this score. The diagnosis follows, so the next slice knows what to fix.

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

Scored against the state after xword-ocr #88, with known wrong links corrected first
(`design/rethink-slice3/games-truth-corrections.tsv`). Both corrections are Easier Clues sets the old run never
linked: 1981-01 L048 and 1981-07 L044, the second confirmed from the OCR heading on folio 42.

- **Found:** 118 of 119. The one miss, 1982-11 L114, is a 4x4 the old run held; the map calls it an advertisement.
- **Clue pages:** 0 of 74 differ.
- **Solutions:** 65 of 71 in-scope puzzles have the same page, plus 4 left for the readers to choose (the right key
  among the offers), 0 wrong and 2 none:
  - 1982-09 Gridlock: no fit on the named page.
  - 1982-10 Kiddie Lit: the finder found its key in three pieces, 15x14, 7x15 and 9x15.
  - Six old solutions belong to puzzles out of scope (warm-up cryptics, Cross Sets, Triple Cross); pairing does
    not pair those.
- **11 puzzles in scope that the old run did not have**: Picturegram, Secret Message, World's Most Ornery 1980-09,
  Complementary Copies, Mirror Mirror, Amazement and others. They are listed on the results page.

Changes the run needed:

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
    from 48 to 65 right.

## Cost per tier

Dollars: Opus 5.5 at about $1.35/M tokens, the blend in `score.py` (85% cache reads). Per-issue rows are in each
repo's `harvest/results.json` and on the results page.

| | GAMES (20 issues) | Collegian (110 issues) |
|---|---|---|
| Pages | 3,349 (two scans an issue) | 1,536 |
| Tier one (code), wall clock | scans 3,287 s with 3 workers (9,802 s of worker time); pages, map tasks, count: seconds | fetch 1,417 s; scans 1,921 s with 3 workers; pages, count: seconds |
| Tier two (map model), kept maps | 3.64M tokens, about $4.92, 182k tokens an issue (**$0.25 an issue**), 133 s an agent | 1.78M tokens, about $2.41, 16k tokens an issue (**$0.022 an issue**; 10 issues an agent, split evenly) |
| Tier two, spent and discarded | 0.78M tokens: v1 maps of 1982-07, 1980-07, 1980-11, 1982-01, 1982-03 (about $1.06) | none |
| Pairing (code + key fits) | 5 min (fits on named pages), 1 s without fits | 3 to 5 min a run (fits on answer pages) |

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
- Finding pages, on both publications, including 11 GAMES puzzles the old run lacked.
- GAMES clue links.
- GAMES pairing, once repeats are expressed.
- The two-tier split, with code checks on every link the model makes.
- Incremental re-runs: re-mapping 4 issues and re-pairing reused every cached fit.
- Map cost is small for a daily paper ($0.02 an issue).

**Doesn't, yet:**
- Collegian 1980-81 keys (above).
- Recall of what was printed: "not counted yet" until someone marks pages on the count page.
- Collegian clue blocks.
- Folios on scans with inserts.

## How to open the count page and the results page

From the blitz branch, with the two publication branches checked out beside it:

```
uv run blitz puzzle serve ~/Projects/games-rethink-slice3/puzzles --harvest ~/Projects/games-rethink-slice3 --harvest ~/Projects/collegian-rethink-slice3 --calls-file <scratch>/calls.jsonl
```

- `http://127.0.0.1:8765/review/count/?pub=games&issue=1980-01-01` is the contact sheet for an issue, census
  candidates first (1980-01, 1980-11, 1982-01 and 1982-09 have them). Each mark is a decision with who made it and
  when, appended to `issues/<issue>/marks.jsonl`.
- `/review/results/?pub=games` (or `collegian`) is the scores, stop conditions, cost table, and every miss, each
  linked to its puzzle page or count sheet.

The results page links each puzzle to `/review/puzzle/?p=<pid>`, served from the one `puzzles` folder the server was
given: run it with `~/Projects/collegian-rethink-slice3/puzzles` to open the Collegian's.

To score again after changes: `uv run python design/rethink-slice3/score.py games|collegian <repo> <out.json> ...`,
then `blitz harvest results <repo> --truth <out.json>`.
