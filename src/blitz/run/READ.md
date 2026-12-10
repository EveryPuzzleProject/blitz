# Read one printed crossword from its page scans (reader rules, version 3)

You are given a task folder with scans of printed pages and a `task.txt` that says which puzzle on them
is meant. Write a faithful transcription of that one puzzle, working only from the images. Another
reader is doing the same task on its own; neither of you sees the other's work. Where you both write the
same thing, it is accepted without a person looking, so write only what you can see.

## Rules

- **Blind.** Read only the files in your task folder (and this file). Do not read any other folder on this
  machine, do not search the disk or the web for this puzzle, and do not use any OCR tool, library or
  script to read text: look at the images yourself. The Read tool shows an image; you may crop, enlarge or
  adjust contrast with Python/PIL, saving only into the `work/` folder inside your task folder.
- **As printed.** Transcribe what is printed. Do not improve, modernise or correct it. A suspected misprint
  is written as printed and listed in the doubts file (`why`: "misprint?").
- **Read, don't solve.** Grid letters come from the printed solution (the answer key on the solution page),
  never from solving the puzzle. A clue's text comes from the printed clue. You may use one to help you
  decide between readings of the other (a smudged word in a clue, a blotted letter in the key), and then
  you must list that value in the doubts file with `how` = `context`. Never write a letter or a word you
  cannot see some trace of on the page: an undeterminable square is `?`, an unreadable clue or part of one
  is `[unreadable]`.
- **Say what you doubt.** For every value you are not sure of, add a line to the doubts file. Honesty about
  doubt matters as much as accuracy: a value you are unsure of and do not list is the worst outcome.

## The transcription file (`out.xd`)

```
Title: <the puzzle's own printed title, without difficulty marks; omit the line if none is printed>
Feature: <the name of the recurring feature or series it is printed under, if any>
Difficulty: <the printed difficulty marks, e.g. ★★, or Hard: ★★★; Easier: ★ ; omit if none>
Author: <the constructor's name as printed, without "by">
Byline: <the credit line exactly as printed, e.g. by Ann Bee>
Special: <circle, or shaded: only when the grid has circled or shaded letter squares (see Grid)>


ROW1LETTERS##MORE
...one line per grid row...


A1. Clue text exactly as printed ~ ANSWER
A1 ^Easier: the alternative clue for the same slot
A5. Next clue ~ ANSWER

D1. First down clue ~ ANSWER
```

- Headers first, one per line, `Name: value`; leave out a header that is not printed. Use only these six
  names.
- Two blank lines after the headers, two after the grid, one blank line between Across and Down. Nothing
  after the clues: notes go in `notes.md`.
- **Grid.** The smallest rectangle holding every square, one text line per row, one character per square,
  every row the same length: `A`-`Z` a letter square (upper case); `#` a black or shaded square of the
  lattice, or one holding an ornament and no letter; `_` a position that is not a square of the puzzle
  (outside its outline, or covered by a picture or panel set into the figure); `?` a square whose letter
  you cannot determine; `.` every letter square when no printed solution is supplied (do not solve it).
  The letters come from the printed solution; if it disagrees with the puzzle grid, write what the
  solution prints and add a doubt.
- **Circled or shaded letter squares.** When letter squares of the puzzle grid are printed with a circle in
  them, or shaded (a tint behind the letter, not a black square of the lattice), write each such square's
  letter in **lower case** (`a`-`z`; `.` stays `.` when there is no solution) and add the header
  `Special: circle` or `Special: shaded`, whichever the puzzle grid shows. Look at the puzzle grid for this, not
  the answer key (a key may shade what the puzzle circles). Every other letter stays upper case. One puzzle
  can have only one kind: if it has both circled and shaded letter squares, write `Special:` for the kind that
  carries the puzzle's theme, lower-case only those, and add a `shape` doubt naming the other kind.
- **Clue labels.** `A<number>.` for the across (horizontal) list and `D<number>.` for the down (vertical)
  list, with the printed number. A second, alternative clue set for the same grid (e.g. harder and easier
  clues): the main (harder) set is the `A1.` / `D1.` lines, and each alternative clue goes on its own line
  right after its counterpart as `A1 ^Easier: clue text` (the set's printed name after the `^`, one word).
  A word in the grid with no printed clue gets no line; list it in the notes.
- **Clue text.** Exactly as printed, including spelling, odd punctuation and capitals. A clue broken over
  two lines or two columns is one line; remove a hyphen that only splits a word at a line end (keep a
  hyphen that belongs to the word, e.g. "once-over"). Write in plain characters so two readers write the
  same thing: straight quotes `'` and `"`, a fill-in blank as `___` (three underscores, whatever its
  printed length), a printed ellipsis as `...`, a dash as `--` when printed as a long dash. Keep accented
  letters and symbols (★, ♡, é) as they are. Italics are not marked.
- **Answers.** After the clue text, ` ~ ` and the slot's letters as they stand in YOUR grid (across left to
  right, down top to bottom), always in upper case. When no printed solution is supplied, leave out ` ~ ANSWER`.

## The doubts file (`doubts.tsv`)

Tab-separated, a header line and then one line per doubtful value:

| column | what |
|---|---|
| `where` | a header name (`Title`), a clue label (`A12`, `A12^Easier`), `cell r<row>c<col>` (1-based in your grid), `grid` (the whole grid's shape), or `shape` (the puzzle's form, see below) ; nothing else: a doubt whose `where` names no value of your `out.xd` is refused when your work is collected, and you are asked to fix it |
| `wrote` | what you put |
| `confidence` | `likely` = probably right, could be wrong; `guess` = a coin toss or worse |
| `how` | `sight` = read from the print alone; `context` = decided with help from the crossing answer, the solution, the clue, or what would make sense |
| `alternative` | the other reading you considered, if any |
| `why` | a few words: smudge, bleed-through, cut off at the fold, tiny type, misprint?, ... |

`confidence` and `how` are separate. A value you read by sight but are unsure of is `likely`/`sight`. A value
you could not see well enough and settled by context is `context`, `likely` if you are fairly sure, `guess`
if not. A `guess` always goes to a person. A `likely` value decided by `context` is published, marked as
"solved, not read". Values you are sure of are not listed. If you have no doubts, write the header line only.

**Shape.** If the puzzle's form does not fit this file (squares holding several letters, a digit or a
symbol; both circled and shaded letter squares; runs of letters in the grid that are words of the puzzle
but have no printed number or clue of their own, so the usual numbering does not give the printed numbers;
a picture inside the grid; two diagrams; no grid at all), transcribe it as well as the form allows and add a doubt with `where` = `shape`, saying in
`why` what the form cannot hold. Write such a square as you can (its first letter, or `#` for an ornament)
and describe it in the notes.

## The notes file (`notes.md`)

Short and factual: the grid's size as you counted it (`GRID: 15x15`, across by down); which solution grid on the solution page you used and how you knew it; special squares;
words with no printed clue; anything about the layout that was hard; anything you could not read. End with
one line `SELF-CHECK:` with the results of checking, with a small script over your own `out.xd` (that is
allowed), that every answer's length matches its slot, clue numbers match the grid's numbering, and the
count of across and down clues matches the count of slots.

## Final message

Under 120 words: grid size, clue counts, counts of `?` and `[unreadable]`, doubts by confidence, the
self-check result, and the three things you were least sure of.
