# h2h2: "transcribe this puzzle from the page" on POOR old scans (Judge 1920s-30s, New York World 1914)

Set up 2026-12-06. Nothing has been run. All repos and scan folders were only read from
(`git show`/`git archive` of `origin/main` for judge and newyorkworld; plain file copies from
the judge-scans and newyorkworld-scans checkouts). Nothing in them was changed.

## Layout

| path | what | who may see it |
|---|---|---|
| `input/NN/` (01..12) | page images and `task.txt` | the transcribing agent: only its own folder |
| `CONVENTIONS.md` | how to write the output (grid characters, clue labels, answers, notes); no puzzle content | the transcribing agents (put it in the shared prompt) |
| `score.py` | `python -I score.py candidate.xd key/NN.xd [--all-headers] [--json]` | anyone |
| `key/` | `NN.xd` (the reviewed/shipped xd), `map.tsv`, `README.md` | scorer only |
| `build/` | the scripts that made all this (`sample.py`, `build_images.py`, `build_keys.py`, `write_tasks.py`, `selfcheck.py`, `altered.py`), copies of the repos' xd/fixes/notes, thumbnails, self-check outputs | scorer only (it holds the keys' sources) |

Give each agent the path of its own `input/NN/` folder and CONVENTIONS.md (or its text),
never `h2h2/` itself: `key/` and `build/` sit beside `input/`.

## What is in an input folder

`pN.jpg` / `pN_full.<ext>` (puzzle page, or clue page and grid page) and `sol.jpg` /
`sol_full.<ext>` (the printed solution page). `*_full` is the original scan copied byte for
byte (JPEG for Judge, PNG for the World). `pN.jpg` is a JPEG q90 copy scaled so the long side
is at most 2400 px; the World pages are smaller than that already, so their `.jpg` is the same
pixel size as the original (just re-encoded). `task.txt` names the files, which is the puzzle
page and which the solution page, and says which puzzle on a crowded page is meant (by
position and shape only). Checked: no puzzle id, date, archive name, OCR text or xd title in
any folder or file name or in task.txt (grep for the publication names, archive names and
years finds nothing); the images' metadata holds only resolution/orientation tags. The images
themselves of course show what the page prints (headings, puzzle numbers, the magazine's page
furniture), as a reader would see them.

All 12 puzzles have their printed solution supplied. Only three puzzles in the two pools have
no printed solution (Judge Nos. 414-415, World No. 3), and the seeded draw did not pick them.

## Sampling rule (seed 1924), `build/sample.py`

Pools: every puzzle whose reviewed/shipped xd is in the repo's `origin/main` and whose puzzle
page image(s) exist locally.
- Judge: `judge/xd/*.xd` (531), pages from `judge-scans/sources.tsv` (`puzzle:`, `clues:`,
  `answers:` rows) under `judge-scans/pages/`. All 531 have their pages; 529 have a solution
  page. Two strata by Judge's two numbered runs: run 1 (dated before 1927-04-30: 122 puzzles)
  and run 2 (1927-04-30 to 1939: 409, 2 without a solution).
- New York World: the 33 shipped puzzles (`newyorkworld/xd/`, Nos. 1-33, 1913-12-21 to
  1914-08-23), pages from `newyorkworld/hand-read/puzzles.tsv` under
  `newyorkworld-scans/pages/`. All 33 have the page; 32 have a solution page (No. 3 has none).

Draw with `random.Random(1924)`: for each stratum in turn (Judge run 1: 3, Judge run 2: 3,
World: 6), take a random permutation of the stratum (sorted by id first) and keep puzzles in
that order, skipping one without a solution page only once 2 such are already taken for the
source. Then shuffle the 12 with the same generator into 01..12. No puzzle was picked or
replaced by eye.

## Sample and scans

| nn | source | grid | printed solution | image | pixels | scan quality |
|---|---|---|---|---|---|---|
| 01 | World 1914 | 13x13 diamond with a centre panel | y | p1 | 1600x1942 | Newspapers.com full page from microfilm, greyscale, speckle and grain; clue type about 17 px per line, worn type (e reads as o/c) |
| | | | | sol | 1600x2120 | same kind; solution letters large and clear |
| 02 | World 1914 | 13x13 diamond, shaded centre cross | y | p1 | 1299x2818 | Newspapers.com clipping (puzzle only), very low contrast and blotchy; broken letters and blotted numbers in the clue list |
| | | | | sol | 1600x2096 | full page from microfilm, grainy; solution grid readable |
| 03 | Judge 1927 | 15x15 | y | p1 | 3116x4360 | archive.org microfilm of a bound volume, grey, sharp; small but clean type (about 34 px per clue line) |
| | | | | sol | 3116x4400 | same; solution grid small but clear |
| 04 | World 1914 | 21x28 X-shaped | y | p1 | 1600x2047 | full newspaper page, grainy; tiny condensed type in the clue list (3/8, 5/6 hard to tell), tiny numbers in the grid squares |
| | | | | sol | 1600x2001 | same; solution letters clear |
| 05 | Judge 1925 | 15x15 | y | p1 (clues) | 3236x4416 | microfilm of bound volume, clean; clue page facing the grid |
| | | | | p2 (grid) | 3236x4416 | clean, but a reader's pencil letters in the top-left of the empty grid |
| | | | | sol | 3236x4440 | clean; the large grid on it is pencilled in by a reader (the wrong puzzle); the right solution is the small printed grid |
| 06 | Judge 1932 | 17x17 | y | p1 | 3306x4346 | microfilm, clean, small type; edge of facing page at right |
| | | | | sol | 3306x4346 | clean; solution grid small (bottom left) |
| 07 | World 1914 | 20x20 X-shaped | y | p1 | 1600x1982 | full page, heavy grey speckle over the whole page, faint grid lines and numbers; clues in three places |
| | | | | sol | 1600x2024 | same speckle; solution letters readable, a couple blotted |
| 08 | Judge 1926 | 15x15 | y | p1 | 3116x4368 | microfilm, clean |
| | | | | sol | 3116x4368 | clean; solution is a small grid |
| 09 | World 1914 | 21x13 pyramid | y | p1 | 1600x2008 | full page, grainy, clue pairs in a face where 8 reads as S; hatched squares |
| | | | | sol | 1600x2063 | same; hatched blacks in the solution |
| 10 | World 1914 | 12x12 stepped diamond | y | p1 | 1600x2038 | full page, heavy speckle and bold smeared type (worst of the set to read); black-letter given letters |
| | | | | sol | 1600x2050 | same speckle; solution readable |
| 11 | Judge 1937 | 15x15 | y | p1 | 3306x4762 | microfilm, clean, sharp |
| | | | | sol | 3306x4762 | clean; two unlabelled solutions side by side |
| 12 | Judge 1937 | 15x15 | y | p1 | 3306x4762 | microfilm, clean, sharp |
| | | | | sol | 3306x4762 | clean; two unlabelled solutions stacked |

Honest summary: the **World** pages are the poor ones (1600 px wide full newspaper pages,
microfilm grain and speckle, clue type 6-8 px high, worn and broken letters). The **Judge**
pages are archive.org microfilm of bound volumes and are mostly clean; their difficulty is
small type and crowded pages (another puzzle's solution on the same page, unlabelled
solution grids, a reader's pencil marks), not image quality. Input size: about 50 MB in all.

## score.py

Copied from `h2h/score.py` and adapted (its docstring lists every change): reads both xd
layouts (the World keys are sectioned: `## Metadata`, `## Grid`, `## Clues`, `## Labels`);
matches clues by their PRINTED label (a key's `A4. ...` + `A4 ^Printed: 1-2` matches a
candidate's `1-2. ...`; pair labels match without direction; `A25-61.` matches `25-61.`);
treats `^Printed/^Correction/^Fits/^Note/^Answer-Correction` as attributes, not clue sets;
does not score unclued words; classes grid cells as letter / left unknown / shape (letter vs
non-square) / `#`-vs-`_` (convention only); compares only Title, Author, Byline by default.

Self-check (`build/selfcheck.py`, output in this run): each of the 12 keys against itself
(`--all-headers`): 0 differences in every class. Each key against a transcriber-style rewrite
of itself (plain layout, printed labels, no attribute lines, unclued words left out, as
CONVENTIONS.md asks): 0 differences for all 12. Clue lines counted in each key = clues parsed.
Altered copies (`build/altered.py`, `build/selfcheck/altered.txt`): in a rewrite of 09 one
letter, one `?`, one `#`->`_`, one letter->`_`, a deleted clue, a mislabelled clue, a
punctuation-only change, a word change, an answer change, a title case change and a
direction-prefixed pair label were each reported in the right class (the prefixed label
matched); in an altered 03 the three changed cells, a changed answer, a "corrected"
misprint (reported as words) and an author spacing change were all reported.

## Things the scorer should know (details per puzzle in key/map.tsv)

- **The World keys are themselves model readings.** Nos. 1-33 were read by hand from these
  same images by Claude (Opus) agents, given a blind second read, and disagreements settled
  against the scan (some by the owner). Agreement with them is agreement with a careful
  double model read, not with an independent human transcription.
- **Key 03 probably has two wrong letters.** The printed solution's last row reads ETHMOID
  (checked on the scan while setting up); the key has EHIMOID (r15c10 H, r15c11 I), so A74
  and D61 (ARCI for ARCH) in the key are likely wrong. Key 03 also deliberately corrects a
  printed answer-key letter (r12c5 P where the key prints D: DANDORA -> PANDORA), so a
  faithful transcription differs from it in r12c5, r15c10, r15c11.
- **Key 04 keeps two misprinted answer-key letters as printed** (CRATES, HAS), so a faithful
  copy of the solution matches.
- **Printed-label misprints are matched as printed**: 01 (7-2, 31-22), 04 (59-72),
  09 (25-61). A transcriber who "fixes" one shows as one missing plus one extra.
- **Unclued words** (01: 17-18; 04: 63-77; 09: 10-26; 10: 1-2 and 33-34) are not scored.
- **Headers are convention.** Judge keys title the puzzle by its printed heading and cut
  the byline before "Judge pays $25..."; the World keys use an editorial series title
  ("FUN's Cross-Word Puzzle") chosen by the project, not the page's heading. Treat Title and
  Byline differences as convention unless a name is misread.
