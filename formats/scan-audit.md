# Scan audit (`scan-audit/1`)

A model looks at the scan of a sample of a publication's published editions and says whether each grid is what was
printed. The edition check ([edition-check.md](edition-check.md)) reads the files and never a scan, so it cannot see a
wrong letter that still makes a word, or a square that printed a symbol and was read as a letter. This pass can.

It is a diagnosis and nothing else. The auditor changes no puzzle and types none of one: what it saw goes into a
finding's sentence, never into an xd. What to do about a finding is decided on the proof page.

Three steps, each kept in the publication's repository:

| Step | Command | Writes |
|---|---|---|
| plan | `blitz scan-audit <pub> --plan --proof <proof folder> ... --write` | `pipeline/scan-audit/plan.json` |
| verdicts | a model, one puzzle at a time, by the instructions below | `pipeline/scan-audit/<xdid>.json` |
| collect | `blitz scan-audit <pub> --write` | `pipeline/scan-audit.json` |

`blitz ship` reads the collected file (`ship.scan_audit`) and puts each verdict on its puzzle in the ship record
([ship-record.md](ship-record.md): `audit` on a puzzle, `scan_audit` on the batch). The batch page's **Scan audit**
list draws the record and works nothing out. A puzzle that agrees with its scan is listed too: the audit's proof is
which puzzles were looked at, not only which were found wrong.

## The plan (`scan-audit-plan/1`)

Which puzzles, and why:

- every published edition the edition check doubts for its squares: `unseen-answers`, `not-letters`, `asymmetric`;
- a fixed sample of about one in eight of all of them, chosen by the hash of the puzzle's id, so it is the same
  puzzles on every run. The sampled puzzles nothing doubted measure how often such a puzzle is wrong.

```json
{"format": "scan-audit-plan/1", "made": "...", "by": "blitz scan-audit --plan", "pubid": "games", "commit": "...",
 "rule": {"targets": ["unseen-answers", "not-letters", "asymmetric"], "one_in": 8, "edition_check": {"made": "...", "commit": "..."}},
 "puzzles": [{"xdid": "games1981-07-01b", "pid": "games1981-07-01-L026", "batch": "games-1980-82",
              "why": ["edition check: unseen-answers"], "doubts": ["3 answer(s) of 6 letters or fewer that no puzzle in gxd has: ..."],
              "edition": "edition/games1981-07-01b.xd", "edition_sha256": "...",
              "images": ["answers.png", "grid.png", "answer_page.jpg", "page.jpg"]}]}
```

`why` has `"sample"` for a puzzle of the fixed sample, beside any doubt (a doubted puzzle the sample also picked
has both, so the sample can be counted whatever the edition check comes to doubt); `doubts` are the edition check's own sentences for a puzzle
it doubts, so the auditor can say whether the scan bears them out. `images` are the files its packet has, of `answers.png` (the
crop of the printed answer key), `grid.png` (the crop of the printed grid), `answer_page.jpg` and `page.jpg` (the
pages they are on). The packet's place on a machine is not kept: the command prints it.

## A verdict (`scan-audit-verdict/1`)

```json
{"format": "scan-audit-verdict/1", "xdid": "games1981-07-01b", "edition_sha256": "<the plan's>",
 "by": "claude-opus-5-5", "at": "2026-12-04T01:00:00Z", "looked_at": ["answers.png", "grid.png"],
 "verdict": "differs",
 "says": "Two squares of the answer key print a dollar sign; the edition has S in each.",
 "findings": [{"code": "square-not-a-letter", "where": "cell:r1c11", "says": "the key prints a dollar sign here; the edition has S"},
              {"code": "square-not-a-letter", "where": "cell:r5c1", "says": "the key prints a dollar sign here; the edition has S"}]}
```

| Field | Holds |
|---|---|
| `xdid`, `edition_sha256` | the puzzle, and the fingerprint of the edition that was read, as the plan gives it. A verdict about an edition since remade is refused, and the puzzle waits to be audited again |
| `by`, `at` | the model that looked, and when (UTC) |
| `looked_at` | which of the packet's images it looked at; at least one |
| `verdict` | `agrees`: every square of the edition's grid is what the scan prints. `differs`: at least one is not. `cannot-tell`: the scan could not be read well enough to say |
| `says` | one or two sentences, for a person |
| `findings` | `{code, where, says}`, forty at most. `where` is `cell:r<row>c<col>` (from 1, from the top left) or `grid`; nothing else |

| Code | Level | What the auditor saw |
|---|---|---|
| `square-differs` | error | a square whose letter is not the one the answer key prints |
| `square-not-a-letter` | error | a square the scan prints as a symbol, a number or several letters, which the edition has as one letter |
| `shape-differs` | error | a black square, or the grid's shape, that is not as printed |
| `square-marked` | warning | a square the scan prints circled, shaded or otherwise marked, which the edition does not show |
| `key-unreadable` | warning | a part of the answer key that could not be read |
| `other` | warning | something else about the grid that a person should look at |

`differs` needs at least one error-level finding; `agrees` has none, and may carry warnings (a puzzle whose letters
are all right and whose theme squares print shaded agrees, with a `square-marked` finding).

### For the auditor

You are given a puzzle's row of the plan, its edition file, and its packet folder.

1. Read the edition (`edition/<xdid>.xd`): the grid is the block of rows after the headers; `#` is a black square.
2. Look at `answers.png`, the crop of the printed answer key. Go row by row, every row, and compare each square with
   the edition's grid. Look hardest at squares that print something other than one capital letter: a symbol, a
   digit, two letters squeezed in, a blank.
3. Look at `grid.png`, the printed empty grid, for the shape: black squares, and squares that are circled, shaded,
   barred or outside the shape.
4. If a crop is cut off, skewed or unclear, look at the page it came from (`answer_page.jpg`, `page.jpg`).
5. Write the verdict file. One finding per square that differs, up to forty; if there are more, say so in `says`.
   Say what the scan prints in plain words ("a dollar sign", "the digit 4", "the letters ST in one square"). A run
   of squares marked the same way (a shaded theme answer) is one `square-marked` finding with `where` `grid` and the
   rows and columns in its sentence.
6. In `says`, a sentence for a person: what you compared and what you found. When the plan's row has `doubts`, say
   whether the scan bears each out ("the answers the edition check had not seen are what the key prints").

Rules:

- **Diagnose; never transcribe.** You write a verdict file and nothing else. Do not edit the edition, the packet or
  any other file, and do not write out the grid, the clues or the answers.
- Judge only the grid's squares and shape. Clues, titles and notes are not this audit's.
- Count rows and columns with care: a finding at the wrong square sends a person to the wrong place. Check `where`
  against the edition's row and column before writing it. On a grid of 21 squares or more, enlarge the key a band
  of rows at a time into your own scratch space; never write into the packet.
- A square the edition has as the scan prints it agrees, whatever it prints (a digit the key prints and the edition
  has is no finding). Pencil marks, stains and the like on the scan are not the puzzle: leave them out, or give
  them a clause in `says`.
- `at` is when you wrote the file. `looked_at` lists only the images you opened.
- When you are not sure of a square, it is `key-unreadable` with what you could see, not a guess. If most of the key
  cannot be read, the verdict is `cannot-tell`.
- A verdict is checked by a person against the same images. Say only what you saw.

## The collected file (`scan-audit/1`)

```json
{"format": "scan-audit/1", "made": "...", "by": "blitz scan-audit", "pubid": "games", "commit": "...",
 "rule": {"targets": ["..."], "one_in": 8, "edition_check": {"made": "...", "commit": "..."}},
 "verdicts": [{"verdict": "agrees", "means": "every square of the edition's grid is what the scan prints"}],
 "counts": {"planned": 21, "audited": 20, "waiting": 0, "refused": 1, "dropped": 0, "unplanned": 0, "agrees": 12, "differs": 7, "cannot-tell": 1},
 "waiting": [], "refused": [{"xdid": "...", "why": "is about an edition that has been remade since"}], "dropped": [], "unplanned": [],
 "puzzles": [{"xdid": "...", "why": ["sample"], "verdict": "agrees", "says": "...", "by": "...", "at": "...",
              "looked_at": ["answers.png"], "edition_sha256": "...", "findings": []}]}
```

Collecting trusts nothing in a verdict file for its type, its size or its sense. A verdict is refused, with why, when:

- it is not in the format, or its verdict is not one of the three;
- it names another puzzle, or is about an edition since remade;
- its edition could not be read;
- it names no image of the packet that it looked at;
- it has more than forty findings (none is cut: a square past the cut would be lost);
- a finding has no known code, no sentence, or a `where` that is not a square of the grid or `grid`;
- it says `differs` with no error-level finding, or `agrees` with one.

What is kept is cut to size: `says` to 400 characters, `by` to 80, `at` to 30, `looked_at` to eight names.

| List | Holds |
|---|---|
| `waiting` | planned puzzles, still published, with no verdict file yet |
| `refused` | planned puzzles whose verdict file was refused, with why |
| `dropped` | planned puzzles withdrawn or held since the plan, that have no verdict to keep. One that has a verdict about its edition as it still is on disk keeps it: the verdict may be why it was held |
| `unplanned` | published editions the edition check doubts for their squares now and the plan does not have: the plan is older than the check. Make the plan again; the verdicts already written are kept |
