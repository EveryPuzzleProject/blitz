# Mapping an issue (map rules, version 4)

You are given pages of one issue of a periodical, as images. On each image the grid finder's grids are drawn
in red and labelled with their id (`L024 g1` is grid `s0-L024-g1`: scan 0, leaf 24, grid 1), and the text
blocks the OCR found are drawn in thin blue and labelled `b1`, `b2`, ... (per page). `task.md` lists every
page, every grid and every block (its first line of OCR text and the clue numbers it starts lines with), and
the pointer phrases code found in the OCR ("Answer Drawer, page 72", "continued on page 47", "Answers in
tomorrow's classifieds").

Your job is to say, for every grid listed, what it is and where its parts are. You link; you do not read
puzzles. Never transcribe clues or answers.

## For each grid in the list, write one entry

- `grid`: its id, exactly as listed. Every grid listed must have exactly one entry.
- `kind`: one of
  - `crossword`: a grid of numbered squares with Across and Down clues (themed, plain, with a gimmick: all
    crosswords);
  - `cryptic`: a cryptic crossword (wordplay clues, often British style, "Cryptic" in its heading);
  - `diagramless`: a diagramless crossword printed with a **blank grid**: an empty lattice with no black squares
    and no numbers, where the solver places the black squares (its answer grid, printed elsewhere, has them). A
    diagramless printed with no grid at all goes under `gridless` (below);
  - `variety`: a word puzzle that uses a grid but is not a crossword (a word search, a fill-in or
    criss-cross with a word list and no clues, a number puzzle, a logic grid, a word pyramid);
  - `answer grid`: a filled-in grid: the solution to a puzzle (letters in the squares);
  - `advertisement`: a grid that is part of an advertisement or a logo;
  - `other`: anything else the finder took for a grid (a table, a chart, a pattern). Say what in `notes`.
- `letters` (`variety` only): `true` when the solver writes letters into the grid's squares (an acrostic or
  double-crostic, an anagram crossword, Right Angles, a criss-cross or fill-in, a word pyramid), `false` when
  the grid takes numbers, symbols, pictures or marks (a number puzzle, a logic grid, a maze, a word search
  whose letters are printed). Leave it out for other kinds. The project counts every letter-grid puzzle
  printed, whether or not it is in scope.
- `title`: the puzzle's printed title, as printed (empty if none is printed). For an answer grid, the
  heading printed over it, if any.
- `clues`: where the clue lists are: a list of `{"page": "<page id>", "blocks": ["b3", "b4"], "set": ""}`.
  Name every block that holds this grid's clues (Across and Down), and only those. If the puzzle prints two
  clue sets (a Hard and an Easier set, for instance), give each block its `set` as printed ("Hard Clues",
  "Easier Clues"); otherwise leave `set` empty. A clue list may be on a page other than the grid's.
- `continuation`: blocks on another page where a clue list goes on ("continued on page 47", "(cont'd)"), in
  the same form; empty if none.
- `solution`: where the issue says its solution is: `{"quote": "<the pointer, copied exactly from the
  pointer list or the page>", "page": "<page id>" or "", "where": "page" | "later issue" | "not said"}`.
  Copy the quote from the pointer list in task.md when it is there; if the pointer is printed but code
  missed it, copy it as printed. Give `page` only when the pointer names a page you were given. For an answer
  grid, `solution` is about the puzzle it answers: give `answers` instead (below).
- `answers` (answer grids only): the puzzle it answers, as printed over it ("Armchair Safari (Page 25)",
  "Answers to yesterday's puzzle"): `{"quote": "...", "title": "...", "folio": 25}` (any you can see).
- `same_as` (only when it applies): the id of another grid listed that is the **same printed grid**: the scan
  photographed the same page twice (once with a reply card over it, say). Give it the other grid's `kind` and
  `title`; no clues or solution are needed. Use it only for a second photograph of one printed page, never for
  two printings of one puzzle (a puzzle and its answer grid are two grids).
- `notes`: anything a person should know: two puzzles sharing a page, a grid cut by the scan, a clue list
  that seems to be missing. Short.

## Puzzles with no grid drawn, and grids the finder missed

- **The model may not add a grid.** If a puzzle is printed with no grid at all (a diagramless crossword,
  where the solver draws the grid), add it under `gridless` with `kind: "diagramless"`, its title, page and
  clue blocks.
- If you see a crossword or other puzzle whose grid is printed but is **not** in the grid list (the finder
  missed it), do not add it to `grids`: add a `doubts` entry `{"page": "<page id>", "what": "grid missed",
  "why": "<what you see, where>"}`.
- If a page you need is not in the task (a pointer names a page you were not given), add a `doubts` entry
  `{"page": "", "what": "page not given", "why": "<the pointer>"}`.

## Output

Write `map.json` in the task folder:

```json
{"grids": [{"grid": "s0-L024-g1", "kind": "crossword", "title": "New Year's Cheer",
            "clues": [{"page": "s0-L024", "blocks": ["b2", "b5"], "set": ""}],
            "continuation": [], "solution": {"quote": "Answer Drawer, page 72", "page": "s0-L073", "where": "page"},
            "notes": ""}],
 "gridless": [],
 "doubts": [],
 "notes": "anything about the issue as a whole"}
```

Then write one line to `done.txt`: how many grids you mapped. Be exact with ids; code checks every link you
make against the page's OCR (the blocks you name must hold clue lines whose numbers fit the grid; the quote
must be on the page you name), and a link that fails goes to a person.
