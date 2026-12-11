# GAMES 1986 through `blitz drive` (2026-12-11)

GAMES 1986 is the first year run end to end by the run driver (run-driver.md). One command drove the twelve issues:
- harvest;
- map;
- pair;
- two blind readings per puzzle;
- settle and adjudicate;
- ship;
- results.

The audit draw followed. Every model task was a headless `claude -p` run on Opus 5.5 at effort medium, and its cost
was measured from its own usage.

**No §7 stop rule is met**, so the batch is ready for review and, after the merge, for site-upload. Publishing the
edition is the owner's button.

| Branch | What |
|---|---|
| blitz `claude/games-1986-year` | map tasks follow a clue list past the page beside a grid; the drive re-maps an issue whose page selection changed, and re-reads a puzzle whose readings were made from other pages; this write-up |
| games `claude/games-1986-year` | the 1986-03..12 sources, issues and puzzle folders; 22 more xd files and editions (25 for the year); `batches/games-1986.tsv`, its cost file and its audit sample; `results/games.json` |

## The run

| | GAMES 1986 | GAMES 1985 |
|---|---|---|
| Issues, scans | 12 issues: 12 main scans and 5 backups | 12 issues: 12 main, 4 backups |
| Grids printed; crosswords in scope | 172 printed; 60 in scope | 131; 52 |
| Shipped | **26** (24 clean, 2 unsolved) | 26 |
| Waiting for a person | 16, on 23 calls | 13 |
| Held | 11: 9 for shape, 2 with no solution | 11 |
| Counted, not located | 7 (4 of them one puzzle, below) | 2 |
| Tight boxes | 97.7% of 7,400 clue lines and headers | 97.8% |
| $ per shipped puzzle | **$2.82** (3.00M tokens) | $1.14 |
| $ per in-scope puzzle | **$1.22** | $0.57 |
| Owner messages | 0 | 0 |
| Wall clock | **64 minutes** for the year's drive (03-12, and 01 re-mapped), plus 11 minutes for 01/02 earlier in the day and 11 for the review fix below | about 50 minutes |

The cost is $73.29 for 26 shipped puzzles, all measured, from the results page's cost line:
- **Readers and adjudicators:** $58.04. That is 110 readings and 14 adjudications; each task's own usage was priced,
  with no blend. It includes $2.27 for four readings made with no answer key (the review fix below).
- **Map agents:** $14.16 for the twelve issues' current maps, plus $1.09 for January's first map, which the re-map
  replaced. That first map is an operating row in the cost file.
- **The driver:** $0. It is a script.

Development is kept out of these figures: $22.11 for the discarded first 01/02 run and an empty restart.

**Why a shipped puzzle costs more than in 1985.** 1985's readers ran as subagents of one session, and their cost
was a blended estimate from token totals, plus $12.97 for that session's own operating. 1986's tasks are separate
`claude -p` runs, each priced from its own usage:
- a reading averaged 530k tokens and $0.52;
- a map averaged $1.18 an issue.

The driver itself costs nothing, but each headless run carries its own context. As asked, the readers were left as
they are; cheaper readers wait for the owner's answer.

## The stop rules

| Rule | Value | Met? |
|---|---|---|
| Any grid error in the audit | this audit draws no grids | not scored |
| Error bound worse than 1 in 70 | 258 items drawn (150 lines, 108 headers), not marked yet | not scored |
| Shipped or waiting on at most 3 calls, of counted less shape holds | 41 of 51 = **80%** | no, but only just |
| Tight boxes | 97.7% | no |
| $ per shipped puzzle over $15 | $2.82 | no |
| Owner messages per five shipped over 1 | 0 | no |

The production rule passes at its threshold:
- **Against it:** the 7 counted puzzles that were never located, the 2 no-solution holds, and 11-L058, which waits on 4 calls.
- The Ornery moving from waiting to shipped (below) leaves the share as it was.
- **What would lift it to 85%:** counting the four FOUR BY FOUR BY FOUR grids once (below).

## The Ornery hold: fixed in the stage

**The puzzle.** 1986-01's "World's Most Ornery Crossword" is a 25x25 spread over three pages:
- the grid is on leaf 48;
- its Easy clues are on leaf 47;
- its Hard Across clues are on leaf 46, two leaves before the grid.

**Why the map missed leaf 46.** A previous owner had filled the grid in by hand, so the grid finder called it filled.
The map task then gave the model only the pages beside a "continued" pointer, so leaf 46 was never shown.

**The rule now.** `harvest map.task_pages` follows a clue list past the page beside a grid:
- from the page beside a grid, it goes on to the next page while that page holds a clue list;
- a page holds a clue list when it has an ACROSS or DOWN heading, or 20 clue lines;
- it goes at most `CLUE_RUN` = 1 leaf further.

Across 1983-86 the rule adds 37 pages to 1,660, and 1986-01 gains exactly leaf 46. With 2 leaves it also took leaf 45,
which holds no clues of the puzzle.

**Re-running only what the rule touched.** These were general rules, not a patch to one puzzle:
- **The drive re-maps an issue when its page selection changed.** A map stands only while it was shown the same pages
  a task would show now. The drive makes map tasks for every issue it is given, shipped ones too: a task touches only
  the run folder, never the repo. So 1986-01 was mapped again; 1986-02's selection did not change, and its map stood.
- **The drive re-reads a puzzle whose readings came from other pages.** If a voting reading was made from other pages
  than the puzzle has now, two new readings take the old ones' places (`collect --supersedes`). The old readings stay
  on disk and in the cost.
- **A puzzle located again from the same pages** keeps its readings and is decided again, with no model run.
- **A re-made map task** moves the last agent's answer to `previous/<when>/`, so a runner cannot take the old map
  for the new task.

**What the review found, and the fix.** The drive re-counted 1986-01 but did not pair it again: pair ran only on
issues with no shipped puzzle. Count re-locates a puzzle from the map, and its answer key comes only from pair, so
L048 (the Ornery, key on leaf 74) and L036 (Parking Spaces, key on leaf 73) were read again with no key. L048's
readings had an all-blank grid and it would have shipped unsolved.
- **Code:** the drive now pairs every issue it counted again, shipped or not, before reading. Pair writes only
  folders not yet read, so shipped puzzles stay as they are. Tested.
- **Data:** 1986-01 was paired again (both keys back). L048 was waiting, which pair does not touch, so a logged
  count step set it back to located first. Both were read again: readings 5 and 6 supersede 3 and 4. The keyless
  readings ($2.27) stay on disk and in the model line; a development row in the cost file names them.

**The result.** L048 was read from leaves 46, 47 and 48 and its key, leaf 74. 1,026 of 1,027 values agreed, the
adjudicator settled the last, and it **shipped clean** as games1986-01-01d. L036 is held for shape: its key shows a
car pictogram (CAR) in six squares, which xd cannot hold yet.

**The scope.** The drive touches only the issues it names (here 1986-01..12). The new page rule would re-map 22
issues of 1983-85 if those years were driven again. Those years are published, so **re-driving a published year
needs the PM's go-ahead**, and none was done.

## The kinds of wait

16 puzzles wait on 23 calls. Grouped by the check or call that holds them:

| Kind | Calls | Puzzles | What would fix it |
|---|---|---|---|
| The readings differ | 5 | 5 | 4 are headers: a Feature line (3, two of them with loose boxes) and a Byline the adjudicator saw in neither reading. 1 is a clue, a pick by context |
| A reader's correction proposal or guess | 8 | 6 | 1 waits because the printed word is a real spelling ("Swelled"). The rest are punctuation and apostrophes, which wait by the owner's rule |
| No box on the page for a clue | 6 | 6 | trace's line matching: the follow-up 1985 named, and as common again |
| Text twice | 4 | 4 | **New this year.** The check flags a clue text printed twice in one puzzle ("See puzzle title: 4 wds."). Most are likely real repeats; a person confirms them |

Adjudication ran 13 times and settled 32 calls; 5 of those puzzles shipped.

## Holds

- **Shape** (9): 01-L036, 02-L036, 04-L036, 05-L030, 08-L043, 09-L044, 09-L046, 11-L052, 12-L045. These are what xd
  v3 is to hold:
  - multi-letter squares (CAR, BLACK and WHITE, CAN);
  - a symbol in a square (a star);
  - hexagonal grids (two);
  - small printed key letters or numbers in squares;
  - a second diagram.
- **No solution** (2): 03-L050 "The First Step" and 12-L026 "Any Way You Spell It". No key was found in the window.
- **Counted, not located** (7):
  - 05-L005 "FOUR BY FOUR BY FOUR" is one puzzle, counted four times. Its four 4x4 layers are four grids to the
    count, and none of them located its clues (5 of 7 numbers fit).
  - 02-L028 and 10-L024 are two "Split Ends". All their clue numbers fit, but they were not located.
  - 06-L028 "Pathfinder": none of its OCR lines starts with a clue number.

## Follow-ups

- **A puzzle printed as several grids** (a 3-D 4x4x4) is counted once per grid. It needs a count or map rule, or a
  person's "parts of one puzzle" call on the count view.
- **"Split Ends" counted but not located** although every clue number fits. Why locate refuses it is the next thing
  to read.
- **Trace's "no box for a clue"** (6 waits, as in 1985).
- **The cost of a headless reading** ($0.52, against 1985's blended $0.16). This is for the owner's decision on
  cheaper readers. Nothing was changed here.
- **The new page rule over 1983-85.** It would re-map 22 published issues and add 36 pages to their tasks. This is for
  the PM's go-ahead only.

## The audit

The audit drew 150 clue lines and 108 headers, and no grids. The auditor is oops6498, alias alex. The sample is
`batches/games-1986.audit.json`, with seed 2372074339 (derived, so no one chose it). It was drawn again after the
Ornery shipped, before anything was marked; the first draw is recorded with it. It never blocks publishing.
