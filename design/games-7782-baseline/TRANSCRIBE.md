# Transcribe one printed crossword from its page scans

You are given a folder with scans of magazine pages and a task.txt that says which puzzle on them is
meant. Produce a faithful transcription of that one puzzle as an .xd file, working only from the images.

## Rules
- Read ONLY the files in your input folder (and this file). Do not read any other folder on this
  machine, do not search the disk or the web for this puzzle, and do not use any OCR tool, library or
  script to read the text: look at the images yourself (the Read tool shows an image; you may crop or
  enlarge parts of an image with Python/PIL to see them better, saving crops only into your own
  work folder). This is a blind test; reading anything else voids it.
- Transcribe what is PRINTED. Do not improve, modernise or correct it. If you believe the page has a
  misprint, transcribe it as printed and list it in your notes.
- Never supply text you cannot read. A clue or part of a clue you cannot read is written `[unreadable]`;
  a grid square you cannot determine is `?`. Do not fill gaps from your knowledge of crosswords or by
  inferring from crossing answers; a clue's ANSWER comes from the printed answer key via the grid.
- The grid's letters come from the printed answer key on the answers page (find this puzzle's key among
  the others there; say in your notes how you identified it). Black squares are `#`. A square holding
  something other than one letter (several letters, a digit, a symbol) or marked specially (circled,
  shaded): do your best, and describe it in the notes.

## Output: `<your output file>` in this shape

```
Title: <the puzzle's own printed title, without difficulty stars; omit the line if none is printed>
Feature: <the name of the recurring feature/series it is printed under, if any>
Difficulty: <the printed difficulty marks, e.g. ★★ ; omit if none>
Author: <the constructor's name>
Byline: <the byline exactly as printed, e.g. by Ann Bee>


ROW1LETTERS##MORE
...one line per grid row...


A1. Clue text exactly as printed ~ ANSWER
A5. Next clue ~ ANSWER

D1. First down clue ~ ANSWER
```
- Two blank lines before the grid, two after it, one blank line between Across and Down.
- Clue numbers are the printed ones. ANSWER is the letters from your grid for that slot.
- If the puzzle prints a second, alternative clue set (e.g. harder and easier clues for the same grid),
  the main (harder) set is the `A1.` / `D1.` lines and each alternative clue goes on its own line right
  after its counterpart as `A1 ^Easier: clue text` (use the set's printed name after the ^).
- If the puzzle's structure does not fit this shape (e.g. a diagram shared by two players), transcribe
  the part task.txt names as well as the shape allows and explain in the notes.

## Also write `<your notes file>`
Short, factual: how you found the key; every place you were unsure (clue number, what you see, what you
wrote); suspected misprints; special squares; anything you could not read; anything about the layout a
program would find hard. Then one line: `SELF-CHECK:` with the results of checking that every answer's
length matches its slot, clue numbers match the grid's numbering, and the count of across/down clues
matches the count of slots. Do that check with a small script over YOUR OWN output file (that is allowed).

## Final message
Under 150 words: grid size, clue counts, count of `[unreadable]`/`?`, self-check result, and the three
things you were least sure of.
