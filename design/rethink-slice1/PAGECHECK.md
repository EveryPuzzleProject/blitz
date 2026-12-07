# Check values against the printed page (slice 1 page-check)

Each line of `task.tsv` is one value of a printed crossword (a clue's text, or a header: title, author,
byline, feature, difficulty marks) with a crop of the page where it is printed and two versions, A and B.
Say which version is what the page prints.

- Read only the files in this folder; write only `answers.tsv` and `work/`. No other folder, no web, no OCR
  tool: look at the crops yourself (you may enlarge them with Python/PIL into `work/`).
- Judge by sight against the print. The house conventions: straight quotes; a fill-in blank of any length is
  `___`; a printed ellipsis (". . ." or "...") is `...`; a hyphen that only splits a word at a line end is
  removed, a word's own hyphen (stage-door) is kept; `(nothing)` means the version has no such value.
  A difference only in these conventions is answered `convention`.
- A crop may show only the clue line; for a header the crop is the title's box and the value may sit beside it.
  If the crop does not show the value at all, answer `not shown`.

`answers.tsv`: tab-separated, header `id	answer	why`, one line per item; `answer` is `A`, `B`, `both wrong`
(then say what is printed in `why`), `convention`, `cannot tell` or `not shown`.

Final message: under 80 words, counts by answer.
