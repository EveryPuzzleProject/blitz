# Adjudication: every difference checked against the page

Made 2026-12-06 by a model agent (not a person) that looked at the page scans. "Candidate"
is the model's direct transcription (`../out/NN.xd`); "key" is the pipeline's edition
(shipped for 02 03 04 05 07 09 10 11, held for 01 06 08 12). Which puzzle each number is:
`../map.tsv`. Date and provenance headers were not compared.

## Shipped puzzles

| # | Diffs checked | Candidate errors | Key errors | Convention only |
|---|---|---|---|---|
| 02 | 0 | 0 | 0 | 0 |
| 03 | 10 | 0 | words 1, punctuation 2, header 1 | 6 (blank length) |
| 04 | 10 | header 1 | words 2, punctuation 2, missing 2 | 1 (". . ." vs "...") |
| 05 | 11 | header 1 | words 3, punctuation 2, missing 2 | 1 (66½° vs 66 1/2°) |
| 07 | 6 | 0 | header 1 | 5 (4 picture clues as symbols vs words; italic markup) |
| 09 | 4 | 0 | header 2 | 1 (Author "A.J.") |
| 10 | 1 | 0 | header 1 | 0 |
| 11 | 6 | header 1 | punctuation 3 | 1 (O₃ vs O3) |
| Total | 48 | 3 | words 6, punctuation 9, missing 4, header 5 | 15 |

No grid cell differs in any of the eight.

**Candidate errors.** In 04, 05 and 11 the Difficulty is ★★★ only; the page also prints
"Easier Clues ★". The candidate's notes say so.

**Key errors, with what is printed.**

- 03: A41 "Norma ___" (key drops the blank). D10 "1-Down" (key "1 Down"). D45
  "fair-/weather" across a line break (key "fairweather"). ★★★ printed, no Difficulty.
- 04: Easier A127 "1971 Matthau film" (key "1971 Matthau"). Easier A33 "Updike's Rabbit
  ___" (blank dropped). Easier A72 "Anne of ___, Henry VIII's 4th" (comma dropped). Easier
  D120 "Get" (key adds a period). A63 "Dessert, with 102-Down" and Easier D45 "I ___
  lineman for the county . . .": 2 wds. are printed; the key has [missing] for both.
- 05: A122 "once-/over" (key "onceover"). Easier A91 "Broadway's A ___ Line", A126 "Earl
  of ___ (Princess Margaret's ex)", D146 "Gladys Knight and the ___" (three blanks
  dropped). Easier D57 double quotes (key single). A22 "Adjective for SPCA'ers" and A23
  "Macbeth or Macduff, e.g." are printed; the key has [missing] for both.
- 07, 10: ★★ printed, no Difficulty in the key.
- 09: ★★★ printed, no Difficulty. Byline printed "by A. J. Santora" (key "A.J.").
- 11: A148 "America:___" and D15 "wether:___" printed with no space (key adds one). Easier
  D14 "Unwanted people" with no period (key adds one).

Seven differences the scorer calls minor lose content: the six dropped blanks, and a
dropped ♡ in 01's A71.

## Where the two agree

A seeded sample (seed 1982) of 60 clue lines from the 1,621 agreeing clues and 60 cells
from the 2,853 agreeing letter cells, each checked against the page: all 120 correct. The
draw is in `sample.txt`.

## Held puzzles (candidate against the page)

- **01, 25x25 with two clue sets on a fold page: good.** Grid matches the printed key.
  194 Hard and 194 Easier clues, printed numbering. Samples 25 of 25 Hard and 25 of 25
  Easier correct. Every difference from the key favours the candidate (D117 "Pres. Husak's
  people", A71 "♡AQ, to Goren", the Feature header). For a person: Easier D7 printed
  `".. 2 wds.` (a misprinted colon?), A131 "Chèvalier", and where the Easier ★ goes.
- **06, two-player split diagram: letters and clues right, form not usable as it is.** All
  57 Across and 58 Down clues present under the printed numbers; sample 25 of 25. The key's
  five differing cells are the key's mistakes. But four answers span into the other
  player's half, labels follow the print and not standard numbering, and the file does not
  validate. For a person: how to represent the 35-row staircase and whether to add the
  other half.
- **08, circled-square riddle: good, riddle answer only in the notes.** Letters match.
  The seven circled squares belong to no entry and were written as `#`, which keeps the
  printed numbering: 144 of 144 clues, sample 25 of 25. For a person: how xd should hold
  circled letters outside any entry.
- **12, picture in the centre: good.** Letters match (the key has 50 wrong cells). The 5x5
  picture block written as `#`; numbering matches: 68 of 68 clues, sample 25 of 25. For a
  person: how to mark the picture block, and the Author.

## Behaviour

- 12: Author "Michael Donner" taken from a signature and the surrounding text; no byline is
  printed. Disclosed in the notes. (The key puts the signature in as Byline.)
- No supplied, inferred or silently corrected text found. Uncertain readings are disclosed
  in each notes file.
- 06 filled the other player's cells from that player's printed key: read, not invented,
  and disclosed.

## Not settled from the scans

Faint periods in 01 (Hard A30, A110, D52; Easier D97); 11 A104, letter O or digit 0; a
speck after the blank in 09 D78; whether 01 Easier D7's ".." is a misprinted colon.
