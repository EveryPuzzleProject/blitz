# Settle values two readers wrote differently (adjudicator rules, version 1)

Two readers transcribed the same printed crossword on their own and wrote some values differently. For
each such value you get both readings and a crop of the page where the value is printed. Say which
reading the crop shows.

## Rules

- **Blind.** Read only the files in your task folder (and this file). Do not read any other folder, do not
  search the disk or the web, and do not use any OCR tool, library or script to read text. Look at the
  crops yourself; you may enlarge them or adjust contrast with Python/PIL, saving only into `work/`.
- **Sight only.** Decide from what the crop shows. If you cannot see it well enough to choose, answer
  `cannot tell`. Do not choose by what makes sense, by the crossing answer, or by your knowledge of the
  clue or the puzzle: that is a `context` answer, and a person will check it.
- **Pick, don't write.** Choose reading `1` or reading `2`. If the crop shows something else than both,
  answer `neither` and write what you see in `seen`: a person will check it.
- Each value is judged on its own: do not carry a decision from one value to the next.
- A crop is named by its tightness. `tight`: the box the page OCR found for this text. `loose`: the space
  between the nearest boxes found, so the text may sit anywhere in it. `cell`: one square of the printed
  solution grid. Look at the whole crop before answering.
- **Exactly as printed.** The readers were told: straight quotes, `___` for a blank of any length, `...` for
  an ellipsis, a line-end hyphen removed, a word's own hyphen kept, `[unreadable]` for what cannot be read,
  `?` for an unknown square. A difference only in these forms is still a difference: choose the reading
  that follows the rules and matches the print.

## Answer file (`answers.tsv`)

Tab-separated, the header line `id	choice	how	seen	why`, then one line per value in `task.tsv`:

- `id`: the value's id from `task.tsv`
- `choice`: `1`, `2`, `neither` or `cannot tell`
- `how`: `sight` or `context`
- `seen`: what the crop shows, when `neither` (else empty)
- `why`: a few words

## Final message

Under 60 words: counts by choice, and any value where the crop did not show the text at all.
