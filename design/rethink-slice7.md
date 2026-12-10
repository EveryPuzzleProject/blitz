# Rethink slice 7: Difficulty traced, circles and shading in xd v3

Run 2026-12-10, before the rest of GAMES goes hands-off (the owner's standing approvals, 2026-12-10). Both changes are
incremental on the GAMES 1983 batch that slice 6 shipped. PRs: blitz (branch `claude/rethink-slice7-30f833`) and
games (branch `claude/rethink-slice7`, worktree `~/Projects/games-rethink-slice7`).

xword-ocr was not changed: the run used the pinned 1.0.1.

## 1. Difficulty is traced

**The fault** (the owner's finding, 2026-12-08): `run/trace.py request()` never asked xword-ocr for Difficulty, so all
28 shipped 1983 puzzles showed it "not traced".

**The change** (`trace/3`, recorded as trace.json's `request`):
- Difficulty is asked for `within: header:Title`, as Author is within Byline.
- The tool can rarely box the marks on its own. Its text matching keeps only letters and digits, so "★★★" matches
  nothing. "Hard: ★★★; Easier: ★" keeps "hard" and "easier", and can match a set heading ("Hard Clues ***").
- When the tool gives Difficulty no box, the trace step gives it the Title's box (`trace.difficulty()`) and says so in
  the value's `from`:
  - **tight** when the Title's OCR line has marks (`*`, `★`) after the title's own text, for example "Echo Chamber
    ***". The box holds the title and the marks.
  - **loose** when it does not. The marks are printed on that line, but the OCR did not read them.
  - Never nothing while the Title has a box.
- The run-once check now also compares the request's version. Without that, a re-trace with the same readings and
  the same release would have reused the old file.
- The puzzle page shows the box's `from` beside the crop, in the call panel and in check mode.

**The re-trace:** only the 28 shipped puzzles were re-traced: no re-read, and no re-ship.
- **Difficulty is traced on 28 of 28:**
  - 14 are tight: the marks are in the Title's OCR line. "Tight" here means the Title's box, which holds the title
    as well as the marks (as Author's box is the Byline's).
  - 11 are loose with the Title's box: 10 where its OCR did not read the marks, and 07-L030, where it read them but
    the Title's own box is loose.
  - 3 are loose with a box of their own: the set heading "Hard Clues ***" (two-set puzzles).
- **No other value or square changed** in the 28 traces.
- decide ran again: the 28 transcriptions are byte-identical. ship found all 28 `unchanged` (the transcription it
  shipped) and wrote nothing but the state.
- **The results page now records the tight-box share** (`boxes` in results/games.json, shown under each batch). For
  games-1983 it is **97.0%**: 6,604 of 6,808 clue lines and headers, against 97.2% (6,590 of 6,780) before. The
  difference is the 28 Difficulty values, 14 of them loose. Difficulty is also counted on its own line: 14 tight, 14
  loose, and 18 not traced. Those 18 are the waiting and held puzzles, which were not re-traced in this slice; they
  will be traced when each is next re-run.

## 2. Circles and shading in xd v3

**The form** (xdformat doc/xd-format.md, "Special cells"): a `Special: circle` or `Special: shaded` header, with
those squares' letters in lower case. Only one kind is allowed per puzzle. gxd uses it in 5,417 files with circles and
344 with shading. (xd v4's `## Design` section replaces it, but the owner's word was v3.)

**The changes:**
- **READ.md, version 3:**
  - Readers write circled or shaded letter squares in lower case, with the Special header. They take it from the
    puzzle grid, not the key.
  - Answers stay upper case.
  - A `shape` doubt is now kept for what v3 can't hold:
    - several letters, a digit or a symbol in a square;
    - both circled and shaded squares;
    - runs of letters with no printed number or clue, where the usual numbering doesn't give the printed numbers;
    - a picture inside the grid, two diagrams, or no grid at all.
- **checks/5 `special`:** lower-case squares need a Special header of `circle` or `shaded`, and the header needs
  lower-case squares. `squares-letters` accepts lower case under the header. `answers-fit` compares in upper case, and
  merge writes answers in upper case.
- **adjudicate:** a square that differs only in case (one reader circled it) waits for a person, and so does a
  differing Special header. Both are a question about the puzzle grid, which the adjudicator's crop of the solution
  square doesn't show.
- **audit:** Special is not a header item. It is the grid's form, so it goes with the grid.
- **The puzzle page** draws circled squares with a ring and shaded squares with a tint. Under the grid it says where
  this comes from: the header and its lower-case squares.

**The 1983 re-runs.** Each puzzle was re-run from reading, the stage its hold came from: two new blind readings
under READ.md v3, superseding readings 1 and 2. Then compare, trace, adjudicate where needed, checks, decide and
ship.

| Puzzle | Readings 3 and 4 | Now |
|---|---|---|
| 12-L058 "Circles in the Squares" | Both `Special: circle`, with the same 77 circled squares. 826 of 827 values agreed. A70's spacing before "..." was settled by the adjudicator from sight on a tight crop | **Shipped** as games1983-12-01d, clean. xdlint finds nothing. Its edition row is held `not-published` with the batch |
| 05-L042 "Winding Down" | Both `Special: shaded`. Both kept a `shape` doubt: the bands' runs have no numbers, so 12- and 19-Across hold only their across runs, and answers-fit fails on A16 onwards | **Held** (shape). An honest hold: v3 marks the shading, but the numbering doesn't fit |
| 09-L052 "Quiet, Please!" | Both `Special: shaded` (47 squares), 492 of 492 values agreed | **Held** (shape). Each shaded square also carries an A-K key letter for the fact boxes under the grid, which xd can't hold |

- **Cost:** 6 readings took 741,435 tokens and 974 agent-seconds, with the 3 to 4 readers working in parallel in
  about 4 minutes of wall clock. The adjudicator took 72,699 tokens. The adjudication's tokens and seconds went into
  L058's compare.json by hand after collect, because collect had been given 0; the field `tokens_from` there says so
  (checks and decide ran again on it; the transcription is unchanged and ship found it unchanged).
- **games-1983 now:** 29 shipped (all clean), 9 waiting, 10 held (8 for shape, 2 with no solution), 5 counted but
  not located.
- **Tight boxes:** 96.99%, 6,606 of 6,811. Difficulty: 16 tight, 15 loose, 15 not traced.

## 3. The 1980-82 holds, checked the same way (not re-run)

- **The new pipeline's 1980-82 folders** say almost nothing yet: 74 are located but **not read**, 10 are only counted,
  and the 7 held have no solution found in the window. Only the 8 of games-1980-82-rethink were read, and none of
  them is held for shape. So the v2 run's list below is the only evidence for 1980-82.
- **The v2 hands-off run's 17 held and 9 set aside** (pipeline/ship/games-1980-82.json): **none would now ship**
  through circles or shading.
  - **1982-11 L068 "Riddle in the Middle":** its 7 circled squares in the centre column are the riddle's answer
    (VICTORY). They sit between across words that have no clue of their own, so the across entries run together and
    the numbering is off from A49. v3 can mark the circles, but it can't make the numbering fit. It stays held, like
    1983's Winding Down.
  - **Rebus or digit squares,** which v3's Rebus header might hold, but which this slice leaves held:
    - 1980-07 L046, POINT rebus squares;
    - 1981-07 L026, dollar signs;
    - 1981-09 L046 "Double Play", digit squares;
    - 1982-11 L044 "Phone Numbers", keypad digits.
  - **Neither:** the other holds are no-key warm-ups, wrong assembly, things that are not crosswords, the centre
    picture of 1980-07 L005, the two-player Matchwit, a typed clue, and 1982-01 L032 Cross-Fact (the owner set it
    aside as a number puzzle).

- **Not checked:** the 65 puzzles v2 shipped from 1980-82. A circled or shaded square they printed would have been
  shipped as a plain letter, and nothing here looked for that (follow-up below). Also seen: 1982-10 L030 "Cross Sets"
  is held for a bad key (its "key" is another grid), and that grid shows shaded squares; v3 shading doesn't change its
  hold.

## Follow-ups

- **Look for lost circles and shading in what already shipped:** the 65 v2 ships of 1980-82 (and 1977-79), from their
  grid crops. A puzzle that has them is re-read under READ.md v3 and re-shipped.
- **adjudicate collect takes the adjudicator's tokens** from the agent's usage (as read collect does), so they are
  never added by hand.

- **Rebus squares in xd v3's `Rebus:` header** (`1=CENT`, `2=TWO`, `$=DOLLAR`). This would unhold, in 1983, 02-L040
  (money symbols), 02-L050 (digits), 04-L048 (2 = TWO) and 09-L036 (box = SQUARE). In 1980-82 it would unhold the
  four listed above. The owner allowed holds for other features, so this waits for his word.
- Difficulty: the 18 not-traced values on the waiting and held 1983 puzzles get traced when each is next re-run.
  xword-ocr could box the marks themselves (a mark-aware match in a later release), in place of the Title's line.
- READ.md v3 still writes no special squares when there is no printed solution (`.`). Lower-case dots aren't
  possible, so v3 needs another way to mark them.
