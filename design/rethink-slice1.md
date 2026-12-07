# Rethink slice 1: two readings, compare, trace, adjudicate, checks, decide

Built and run 2026-12-06/07 for `design/rethink.md` section 7, row 1. Six GAMES 1980-82 puzzles, not
among the baseline's 12, went through the new run on the games branch `claude/rethink-slice1`
(`puzzles/<pid>/`). Evidence: `design/rethink-slice1/` (the draw, the results table, the page-check).
Nothing was published, gxd and xword-ocr were not touched.

## What was built (blitz)

- **The puzzle folder**, `formats/puzzle-folder.md` (puzzle-folder/1), checked by `blitz check-format
  puzzles/` (all six: 0 problems).
- **The steps**, `blitz puzzle <step> <folder>`, each on one folder (`src/blitz/run/`):
  `locate` (slice-1 form: puzzle.json from the old run's packet and recorded milestones, no scan read),
  `read` (a blind task folder: page images, a where-image, task.txt, the rules) and `collect`, `compare`,
  `trace` (the baseline aligner ported unchanged in method and thresholds; squares from the grid finder's
  recorded lattice), `adjudicate` (task with crops of tight boxes only; `--collect` applies the guards),
  `checks`, `decide`.
- **One versioned reader rules file**, `src/blitz/run/READ.md` (read/1): TRANSCRIBE + RULES + CONVENTIONS
  merged; doubts columns `where, wrote, confidence, how, alternative, why` with `confidence` (likely,
  guess) and `how` (sight, context) separate; a `shape` doubt for forms xd cannot hold; plain-character
  conventions (straight quotes, `___`, `...`) so two readers write the same thing. Adjudicator rules:
  `src/blitz/run/ADJUDICATE.md`.
- Tests: `tests/test_run.py` (9), suite 433 passed.

## The six (seed 1206, `design/rethink-slice1/sample.py`)

4 shipped, one each of 15x15, 16-22, 25x25 from the shipped pool with a key and recorded pages, plus one
more; 2 held: the only held puzzles not in the baseline that are crosswords with right pages and key per
the 2026-11-30 holds check (1981-11 L020 Unorthodox Crossword, 1982-11 L040 On the Rise), so both.

## Results

| puzzle | was | grid | values | agreed | differ, settled how | checks | clues tight / loose / page | state | Opus pair: tokens, agent-min | Sonnet: tokens, min, differs on the pair's agreed values |
|---|---|---|---|---|---|---|---|---|---|---|
| 1980-11 L045 | shipped | 15x15 | 307 | 100% | none | 8/8 | 76 / 0 / 0 | settled, ship (clean) | 177k, 3.4 | 87k, 1.8, 2 |
| 1981-01 L030 | shipped | 15x15 | 311 | 100% | none | 8/8 | 80 / 0 / 0 | settled, ship (clean) | 169k, 3.9 | 86k, 1.5, 0 |
| 1981-01 L048 | shipped | 25x25, 2 clue sets | 1,019 | 99.9% | D80: model adjudicator, sight, tight | 9/9 | 382 / 6 / 0 | settled, ship (clean) | 233k, 8.1 | 121k, 2.8, 4 |
| 1981-11 L020 | held | 4x4 | 30 | 100% | none | 7/8 (no Author) | 8 / 0 / 0 | held: one reader's `shape` doubt | 152k, 2.7 | 81k, 0.9, 0 |
| 1982-05 L044 | shipped | 21x21 | 591 | 100% | none | 8/8 | 143 / 0 / 1 | waiting: D15 has no box | 220k, 5.8 | 96k, 2.4, 2 |
| 1982-11 L040 | held | 15x15 | 305 | 100% | none | 8/8 | 74 / 0 / 0 | settled, ship (clean) | 192k, 4.1 | 89k, 1.4, 0 |

Values are headers, the grid's shape, every square and every clue's text. Squares traced tight on both
grids for all six. Totals: 2,562 of 2,563 values agreed (99.96%); clues tight 99.1%, loose 0.8%, page
only 0.1% (1 of 770). Four of six reach "ship" with no person; the two that stop each stop on one value.

**Cost and time.** Opus readers 1.14M tokens for 12 readings (95k a reading, 190k a puzzle), 28
agent-minutes; run in parallel, the slowest reading took 4.3 minutes. Adjudicator 68k tokens, 11 seconds
(one value). compare, checks and decide under a second each; trace 0.1-6.7 seconds. Token counts are the
agents' totals as the harness reports them (mostly re-read context); dollars were not measured.
Building and running this slice: one session, about 4 hours.

**Shipped editions against the new transcriptions** (4 shipped puzzles), each difference checked against a
crop of the page by a separate blind Opus agent (`design/rethink-slice1/pagecheck/`): no grid square
differs. 13 differences (11 clue texts, 2 Difficulty lines): the new transcription is right on 9, 2 are
convention only (". . ." vs "..."), 2 were not shown (L044 D15 has no box; L048's Difficulty crop was the
title's box), and the shipped edition is right on none. The shipped ones lost a blank (L048 A17; L044 D68
moved it), a word ("1975 Wimbledon winner"), word hyphens across line ends (stage-door, Emmy-winning,
pick-me-up) and a space after a comma, added a period, and lacked L044's ★★★. The shipped L048 also lacks
its whole Easier set (194 clues): a seeded 10 of them checked, all 10 right.

**Sonnet as an extra reading** (decision 2): half the tokens and 40% of the time of an Opus reading. On the
2,562 values the Opus pair agreed on, Sonnet differed on 8; the page-check found Sonnet wrong on all 7 it
could see (J ROVE for I ROVE, IS GAC for IS GAG, a colon read as a period, a period added, "Thanksgiving
role" for "Thanksgiving", ellipsis spacing twice) and the pair right; 1 not shown. On the one value the
pair split on, Sonnet took the reading the adjudicator chose. Recommendation: keep Opus twice; with Sonnet
as the second reader, at least those 7 values would have gone to adjudication instead of shipping agreed,
and a Sonnet error that matched an Opus error would have shipped unseen.

## What did not work, or is not shown yet

- **Trace across a column break.** L044 D15 starts at the top of a column and the aligner scored 0.54
  (quotes and an ellipsis in a short line); the loose rule only spans neighbours in one column, so the
  clue has no box and the puzzle waits. Fixing it needs a rule for the column top, measured on more than
  this one clue.
- **One box per value** in the aligner: the Author printed inside the Byline had no box until trace was
  told to share the Byline's (written down in trace.py).
- **Difficulty marks** have no box: the OCR does not read stars, so a differing Difficulty always waits
  and the page-check could not see L048's.
- **The rules held a sound puzzle.** L020 (Gardner's 4x4 MMMM/OOOO/LLLL/EEEE) fits xd as it is; one
  reader flagged `shape` and the rule holds on any shape doubt. It also fails `headers-present` because no
  author is printed. Both are a person's quick call; whether a lone shape doubt or an agreed absent Author
  should stop a puzzle is a design question for the owner.
- **Adjudication barely exercised**: one value, picked from sight on a tight crop. No `cannot tell`, no
  context pick, no loose crop and no cell came up; those paths are covered only by tests.
- **Locate from old records** worked but shows the old records' faults: L048's grid finder had rejected
  the 25x25 grid (its area comes from the rejected grid, and says so), and L040's recorded clue page (leaf
  78) holds another puzzle; both readers said so and ignored it.
- **Small sample.** Six puzzles of clean print, 2,563 values; the two Opus readings agreed so well that
  compare and adjudicate were nearly idle. It says nothing yet about poor scans (B§4c), where the second
  reading is the only check.
- Token counts are not dollars; per-step minutes for readers are agent wall clock, not billed time.
