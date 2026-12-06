# h2h: pipeline vs "transcribe this from the page" (GAMES 1980-82)

Set up 2026-12-06. Nothing has been run. All repos and harvest folders were only read from. Files were copied out of them, and nothing in them was changed.

## Layout

| path | what | who may see it |
|---|---|---|
| `input/NN/` (NN = 01..12) | the page images (`pNNN.jpg` at 2000 px on the long side, `pNNN_full.jpg` as the original scan) and `task.txt` | the transcribing agents: **only this one folder each** |
| `key/NN.xd` | the answer key: the shipped edition .xd, or the pipeline's held transcription | scorer only |
| `key/map.tsv` | nn → puzzle id, xdid, shipped/held, grid size, pages, source scan leaves, where the key came from, why held | scorer only |
| `key/build/` | `sample.py` (the draw), `build.py` (made input/ and key/), `slots.py` (key sanity check). These are kept as a record. Their paths point at a work folder that has since been deleted. | scorer only |
| `score.py` | `python -I score.py candidate.xd key/NN.xd [--all-headers] [--json]` | anyone |

Give each agent the path of its own `input/NN/` folder only, never `h2h/` itself. The folder names under `input/` carry no puzzle id. Image names are printed page numbers. `task.txt` names the pages and says which puzzle on them is meant. It carries no OCR, no milestone output and no titles. The images show the magazine's own running heads ("GAMES July/August 1981") and the printed titles, as any reader would see them.

## Sampling rule (seed 8082)

Source: games `origin/main` `pipeline/ship/games-1980-82.json` (125 puzzles: 65 shipped, 17 held).

**8 shipped.** The pool is shipped puzzles that have a linked answer-key page and do not lack a key (`no-key` excluded: contests and cryptics with text answers). Each puzzle goes into a stratum of year × size class: S = 15x15, M = 16-22 (19x19, 21x21, 21x22), L = 25x25 (the fold-page "World's Most Ornery Crossword", whose clues run over 3 pages). The pool sizes were 1980 S12/M4/L5, 1981 S9/M3/L5, 1982 S12/M6/L3. Draw with `random.Random(8082)`: for each year in order, one S and then one L (`rng.choice` over the sorted pid list); then `rng.sample` picks 2 years, and one M is chosen in each. The result is 3×15x15, 2×21x21, 3×25x25. All 8 have the answer key on a different page from the grid, and the three 25x25s have clues on two other pages, so the "continues on another page" requirement is met.

**4 held.** The pool is held puzzles that are real (non-cryptic) crosswords held for a structural fault, per the 2026-11-30 holds check (blitz memory `games-8082-holds-check.md`): kinds 3 (grid gimmick read as plain cells), 4 (Ornery 25x25 clue-set fault) and 5 (split diagram). The pool has exactly 4 puzzles, so all four are taken. Excluded: the six cryptic warm-up 5x5s (key linked by shape; deferred as cryptics anyway), the five not-crosswords, 1982-11 L040 (one bad clue, not structure) and 1981-11 L020 (a false flag). The fold-page 25x25s that lost Down clues are no longer held: they shipped `incomplete` and are in the shipped pool (04 and 05 are two of them).

The 12 were then shuffled with the same generator into the order 01..12, so the held ones are not grouped together.

## Map

| nn | kind | grid | puzzle pages | key page | status | key grade / why held |
|---|---|---|---|---|---|---|
| 01 | Ornery 25x25, 2 clue sets | 25x25 | 41, 42, 43 | 62 | held | Hard set only. The Easier set (p.42) was never linked, and the Feature header runs title, byline and set heading together. |
| 02 | standard | 15x15 | 27 (top half) | 66 | shipped | clean |
| 03 | standard | 21x21 | 37 | 62 | shipped | reviewed |
| 04 | Ornery 25x25, 2 clue sets | 25x25 | 45, 46, 47 | 68 | shipped | incomplete: A63 and D45^Easier are `[missing]` in the key |
| 05 | Ornery 25x25, 2 clue sets | 25x25 | 43, 44, 45 | 72 | shipped | incomplete: A22 and A23 are `[missing]` in the key |
| 06 | two-player Matchwit (split diagram) | 15 wide x 23 tall | 53, 54, 55 | 88 | held | split diagram (below) |
| 07 | standard | 15x15 | 25 (top half) | 62 | shipped | reviewed |
| 08 | crossword with circled-square riddle | 21x21 | 57 | 90 | held | circled squares read as plain cells (below) |
| 09 | standard | 21x21 | 49 | 89 | shipped | reviewed |
| 10 | standard | 15x15 | 31 (top half) | 70 | shipped | reviewed |
| 11 | Ornery 25x25, 2 clue sets | 25x25 | 63, 64, 65 | 96 | shipped | doubts (one open AI doubt) |
| 12 | crossword with a picture in the centre | 15x15 | 4 | 66 | held | centre gimmick read as plain cells (below) |

Puzzle ids, xdids and source leaves are in `key/map.tsv`. 01 and 03 come from the same issue and share the answer page (p.62).

## What is known wrong or missing in the held keys

These keys are the pipeline's own transcriptions (`proof/run1-handsoff/<pid>/puzzle.xd`). Score against them only to see where the pipeline and the model disagree, never as ground truth.

- **01:** It has the Hard clue set only, and the Easier set printed on p.42 is absent (two undecided candidate lists: Across 65 of 97, Down 97 of 97). The AI reviewer asked whether Down 1-2, joined from p.41, really are Hard clues. The Feature header reads "The World's Most Ornery Crossword Word for Word by Henry Hook Hard Clues **★", which is run together and has the wrong star count. A110 is printed "Science deg" (a misprint, kept). The grid matched the key.
- **06:** It holds only the "A" player's clue list, set against the whole merged 15x23 diagram from the answer page. The "B" list (p.54, printed upside down) was never read. The grid's numbering drifts from the printed numbers: A68 GOO, A89 DANGO, A105 STAN and D87 AIDEO have no "A" clue, printed D92 "The U. S. in 1869" has no slot, and A105's text belongs to ESTE. The key prints some letters mirrored or inverted (r15c1-3 and r23c1-4), and they may be misread (GOO vs GOD). The 2 `[missing]` clues are not scored.
- **08:** Seven circled squares down the centre column (r8-r14 c11) spell the riddle's answer and split the across entries. The xd reads them as ordinary cells, so several across entries run together (THECASPIAN+I+PEKOE...), every number from A49 on is off, and 25 clues sit on numbers the page never prints (`[missing]`, not scored). The letters are probably right. The slots and numbering are wrong.
- **12:** A miniature copy of the whole grid is printed in the centre squares (r6-r10 c6-c10). The xd's grid shape and numbering are not the printed puzzle's: its slots number to 57 where the page numbers to 61, and every clue from A31 on is on the wrong slot. Many key letters were read as Z (ZHIRZYTWOAZROSS for THIRTYTWOACROSS). The grid letters are also unreliable.

## What a transcriber will find ambiguous (decide this in the shared prompt, the same for every agent)

1. **Output format.** score.py reads `Key: value` headers, a blank line, the grid (`#` for black squares), a blank line, and then clue lines `A1. text ~ ANSWER`. Tell the agents to use exactly this. Any other line after the clues (notes) is ignored.
2. **Two clue sets (01, 04, 05, 11).** The key writes the Hard set as the plain clues (`A1. text ~ ANSWER`) and the Easier set as `A1 ^Easier: text` on the line after each one. A candidate that uses another convention for the Easier set will show those clues as missing or extra. In the key, Hard is under the grid and on the fold page; Easier is on the middle page.
3. **Header names and splitting.** The shipped keys use `Title` (without the stars), `Difficulty` (★, ★★, or "Hard: ★★★; Easier: ★"), `Author`, `Byline` ("by ..."), `Date` (YYYY-MM-01, the issue's first month), and `Feature` ("The World's Most Ornery Crossword"). Unless the prompt names these, header differences will mostly be about convention. The provenance headers (Source, Solution, Assembly, Text-Review, ...) are skipped by default.
4. **Misprints.** The project corrects plain printer's typos in clues and misprinted letters in the answer key, and notes them. A faithful "as printed" transcription can therefore differ from the key in a few clues. Words-level differences need a glance before anyone counts them as errors.
5. **Blanks and quotes.** The key writes fill-in blanks as `___`. Blank length, curly versus straight quotes, and punctuation are scored as "minor", not as word differences.
6. **"See 63-Across" style and continued clues.** One clue may be printed across a column break or be cut off at a fold. In 04 the key itself lacks A63.
7. **06 (Matchwit).** Is the target the "A" half only (what the held key has) or the whole two-player diagram with both lists? task.txt says the "A" half (p.55) is meant and mentions the "B" half. The answer page prints both halves merged, with B upside down.
8. **08 and 12 (gimmick grids).** It is open how to represent circled squares that sit between across words (08) and a picture filling the centre squares (12). The held keys are wrong here anyway, so score these two by reading the output, not by the numbers alone.
9. **Pages with two puzzles.** The pages of 01, 04, 05 and 11 (the left half of the fold page), 02, 07 and 10 (bottom half), 06 (top half of p.53) and 08 (a strip at the top) carry another puzzle as well. task.txt says which one is meant.
10. **Answer pages** carry many puzzles' answers. The transcriber has to find the right block (by the printed page number in its heading, e.g. "37 Inflation" — the agent will see the title on the page).

## Images: size on disk per puzzle

Every page is copied twice: `pNNN.jpg` (2000 px on the long side, JPEG q90) and `pNNN_full.jpg` (the original scan, copied byte for byte, about 4900x6400 px or about 2200x2800 px). No JPEG metadata was found in the originals.

| nn | pages (incl. key) | total MB | 2000 px copies MB | originals MB |
|---|---|---|---|---|
| 01 | 4 | 10.8 | 3.8 | 7.0 |
| 02 | 2 | 7.1 | 1.9 | 5.2 |
| 03 | 2 | 7.4 | 2.1 | 5.4 |
| 04 | 4 | 18.4 | 3.6 | 14.8 |
| 05 | 4 | 18.8 | 3.8 | 15.0 |
| 06 | 4 | 16.4 | 3.7 | 12.7 |
| 07 | 2 | 10.3 | 2.0 | 8.3 |
| 08 | 2 | 11.8 | 2.0 | 9.8 |
| 09 | 2 | 9.2 | 1.8 | 7.4 |
| 10 | 2 | 9.4 | 1.9 | 7.5 |
| 11 | 4 | 18.1 | 3.6 | 14.5 |
| 12 | 2 | 9.5 | 1.9 | 7.6 |

All 12 puzzles: about 147 MB. Source images: `~/Projects/xword-ocr/.cache/ia/<scan>/leafNNNN.jpg`. Every needed page was there, including the facing pages of 06 (p.53-54) that the pipeline never used.

## score.py self-check

Each of the 12 keys was scored against itself with `--all-headers`. All 12 give 0 cells differing, 0 missing, 0 extra, 0 minor, 0 words-level and 0 header differences. Clue counts equal a grep of the clue lines. Keys 04, 05, 06, 08 and 12 report their `[missing]` placeholders as "key has no text, not scored" (2, 2, 2, 25 and 1 clues). A perturbed copy of 02 showed that each kind of difference is detected: one cell changed; one clue deleted (missing); one clue changed only in case and punctuation (minor); one clue changed in words, with a curly quote (words, both strings printed); one answer changed; and the title changed.
