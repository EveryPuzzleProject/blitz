# Transcription conventions (h2h2)

These rules say how to WRITE what you read. They are the same for every puzzle in the test.
They say nothing about any particular puzzle. Old puzzles are not always rectangles and
are not always numbered in the modern way, so most of the rules below are about shape and
clue labels.

## The output file

A plain text file in this shape:

```
Title: <the heading printed over the puzzle, as printed; omit the line if there is none>
Author: <the contributor's or constructor's name, if printed>
Byline: <the credit line naming the contributor, as printed; omit if none>


<grid row 1>
<grid row 2>
...


<label>. <clue text> ~ <ANSWER>
<label>. <clue text> ~ <ANSWER>
...

Notes:
<free text>
```

- Two blank lines after the headers, two after the grid.
- Clues one per line, in the order they are printed. A blank line between groups (for
  example between the across and down lists) is fine.
- After the clues, a blank line and then a line `Notes:`. Everything after it is free text
  and is not parsed.

## The grid

Write the grid as the smallest rectangle that contains every square of the puzzle, one
text line per row of squares, one character per position:

| character | meaning |
|---|---|
| `A`-`Z` | a square of the puzzle, holding that letter (upper case) |
| `#` | a black, shaded or hatched square that is part of the puzzle's lattice of squares; also a square that holds an ornament and no letter |
| `_` | a position inside the rectangle that is not a square of the puzzle: outside the puzzle's outline, or covered by a panel, picture, number or heading set into the figure (not divided into squares) |
| `?` | a square whose letter you cannot determine |
| `.` | every letter square, when no printed solution is supplied (the letters are then unknown: do not solve the puzzle) |

- Every row must have the same length. If the figure is staggered (pieces offset by half a
  square), place each square in the nearest whole column and say so in the notes.
- Letters printed in the empty puzzle grid itself (given letters, a starter word) are
  written as letters in their squares, like any other letter, and mentioned in the notes.
- The letters come from the printed solution. If the solution disagrees with the puzzle
  (a given letter, a word that does not fit), write what the solution prints and say so in
  the notes.

## Clue labels

Write each clue's label as the puzzle labels it, so that it can be matched to the printed
list:

1. **Clues listed under direction headings** ("Across"/"Down", "Horizontal"/"Vertical"),
   each with a square number: write `A<number>.` for the across/horizontal list and
   `D<number>.` for the down/vertical list, with the number as printed: `A1.`, `D14.`.
2. **Clues labelled by two squares or marks** in a single list (for example a word from
   square 2 to square 3 printed as "2-3", or a label that uses a printed letter in place of
   a number): write the label exactly as printed, as two parts joined by one hyphen, with
   no direction letter: `2-3.`, `14-27.`, `F-4.` Leave out the dash, period or other mark
   printed between the label and the clue text.
3. **A label that looks misprinted** (it names squares the word does not run between, or a
   number is blotted): write it as printed, or as you read it, and explain in the notes
   which squares the word really runs between.
4. A word in the grid that has no printed clue gets no clue line. List it in the notes.

## Clue text

- Exactly as printed, including spelling mistakes, odd punctuation and capitals. Do not
  correct anything; put suspected misprints in the notes.
- A clue broken over two lines or two columns is one clue line. Remove a hyphen that only
  splits a word at a line end. Write letter-spaced words normally.
- A blank to fill in is `___`.
- Text you cannot read is `[unreadable]`. Do not fill gaps from knowledge or from the
  crossing words.

## Answers

- After the clue text, ` ~ ` and the word's letters as they stand in YOUR grid: an across
  word left to right, a down word top to bottom. For a two-square label, the word runs
  between the two named squares; read it from the first-named square to the second.
- When no printed solution is supplied, leave out the ` ~ ANSWER` part.

## Notes

Short and factual: which solution grid on the solution page you used and how you knew it;
every place you were unsure (label, what you see, what you wrote); suspected misprints;
special squares (given letters, panels, ornaments, staggered pieces); words with no printed
clue; anything you could not read.
