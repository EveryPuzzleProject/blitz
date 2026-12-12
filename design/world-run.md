# The New York World in the run (2026-12-11)

The owner wants more of the World's FUN puzzles (1913-24) out by 2026-12-21, the first one's anniversary. Nos. 1-33
shipped hand-read (nyw-1914-s1, memory nyw-s1-shipped). This slice puts the World through the rethink run
(design/rethink.md) and pilots it on the 18 unshipped 1914 puzzles. The PM's plan, approved by the owner ("Yes, start
pilot"): the 18 left in 1914 first, then 1915-17; a puzzle with no key ships unsolved with the key advertised; the
edition stays the owner's click.

**The 18 are Nos. 35-52.** FUN never used No. 34 (newyorkworld README, "The dating rule"), so the 1914 numbers after
No. 33 are 35 to 52 (1914-08-30 to 12-27).

## What is World-only (src/blitz/world.py, `blitz world`)

- **No harvest.** newyorkworld already says, by hand, which page is which World puzzle (printings.tsv) and which page
  answers which (printings.tsv `solution_of`, links.tsv). `blitz world locate` makes the puzzle folders from those
  records. A page's place is its issue key and leaf in newyorkworld-scans, as xword-ocr's own folder source numbers them
  (`read_folder`, run with the pinned 1.0.1 code). The page OCR is `blitz world pages`: the pinned `xword-ocr pages --folder` for the
  issues the puzzles use, with the publication's `ocr.tiles` (below).
- **The copy read** is the Milwaukee Sentinel's where we have it (it carried FUN on the World's own Sundays), else the
  Minneapolis Journal's. The other copies are named in the grid page's `how`.
- **The key**, in this order, each page entry saying which: a page printings.tsv records as this puzzle's solution; a
  links.tsv row checked `yes`; else the printed pointer, the next Sunday's page of the same paper (14 days at most)
  whose solution box printings.tsv records ("Solution to last week's cross-word puzzle"), then another paper's. A
  pointer pairing is checked by the readers (WORLD.md tells them to say when the key is not this puzzle's).
- **The readers** get READ.md unchanged and the World's notes, newyorkworld `rules/read-world.md`, as WORLD.md in the
  task folder, named at the top of task.txt. `blitz world read-tasks` makes the task folders and lists them in the
  drive's tasks file, so `blitz drive` runs and collects them as it does any other. The notes say: write each clue as
  `A<n>.`/`D<n>.` with the modern number of its first square, and the printed square pair on its own line,
  `A2 ^Printed: 1-2` (design/xd-fields.md, as Nos. 1-33 have it); the centre panel is `_`; which figure on a page is
  the key.
- **The shipped form** is EPP's field form, as Nos. 1-33 shipped: `## Metadata` (the series title "FUN's Cross-Word
  Puzzle", Copyright, Date, Number, Description from printings.tsv `shape`, Source and Solution-Source as "Milwaukee
  Sentinel, 1914-08-30, p. 85"), `## Printed` (the heading and credit the readers wrote), `## Grid`, `## Clues` with
  the `^Printed` lines. `blitz.world.field_form` makes it; it passes `blitz check-format`.
- **The key report**, `blitz world keys`, is below.

## Shared code: three small changes, none of which changes a GAMES decision

| Where | Change | Acts only when |
|---|---|---|
| run/trace.py | a clue is asked for with its printed label ("1-2 Part of a fish.", the line as printed), and its `^Printed` line is given the clue's box (`within`), not asked for as a line of its own | a reading has `^Printed` lines |
| run/decide.py | `headers_not_printed` (rules/run.json): a missing Author is no reason to wait, with a `Publication rule:` note (provenance, kept out of the xd) | the publication's rules name it |
| run/ship.py | `xd_form` (rules/run.json): ship writes the publication's own form, by name (`FORMS`; "world" only) | the publication's rules name it |

**Why trace needed it.** Tested on shipped No. 33 read twice (its xd as both readings): before, the `^Printed` lines
were asked for as lines of their own ("2 1-2"); 29 of 64 got no box and one took D1's line, so No. 33 would wait. After,
28 tight, 4 loose, none page-only, and it decides `ship`.

**Proof that GAMES is unchanged.** All 748 GAMES puzzle folders at games main (c2ccef6) were copied to a scratch folder
and run through `trace.request` and `decide.run` with blitz main's code and with this branch's. The 152 with two
readings gave identical trace requests, identical decisions and identical transcriptions (88 ship, 37 wait, 23 hold;
4 refused as Stale by both). No GAMES rules file names `xd_form` or `headers_not_printed`. The readers' rules
(READ.md), compare, checks and adjudicate are not changed.

## The pilot: Nos. 35-52 (batch nyw-1914-s2)

Run 2026-12-11. All 18 have a key page (printings `solution_of` 9, links.tsv 3, the printed pointer 6). Readers: the two
blind Opus readers with READ.md and WORLD.md, run as Agent subagents in the session (at most 3 at a time; the headless
`claude -p` path bills pay-as-you-go credit, so it was closed by the PM after one reading). Then settle, adjudicate (6
values, as subagents with drive's prompt), ship and results with `blitz drive`.

**Result: 1 shipped, 10 waiting, 7 held.** No. 50 (12-13) shipped clean (edition made, not published). The 7 held are
held for their shape, as they should be: an X of diagonal bars (No. 43), an arrow whose across words skip black squares
(No. 44), seven figures under one title (No. 45), two puzzles in one with bars for word ends (Nos. 46, 48), a turkey
picture in the grid (No. 47), and a fill-in puzzle with no clues (No. 51). xd can't hold the first five; Nos. 47 and 51
are a person's call.

**Why the 10 wait** (a puzzle can wait for more than one reason):

| Reason | Puzzles | What answers it |
|---|---|---|
| a clue with no box on the page (text with no recorded crop) | 9 | the page OCR (below) |
| a reader guessed (a blotted label or word) | 6 | a person, on the calls page |
| a reader proposes a misprint correction (a printed pair that doesn't match the grid, mostly) | 6 | a person: misprint call or keep |
| readings differ and the value has no crop to adjudicate on | 3 | a person, or the crop once traced |
| a check (an unclued starter word printed in the grid; two lines labelled alike) | 2 | a person |

No. 41 (10-11) waits only for one clue with no box.

**Text with no recorded crop: the page OCR, not the readers.** The first trace left 519 of 920 clue values page-only.
The cause was the page OCR, which had read each 1914 page whole: on some Minneapolis Journal pages it found 157-420 lines
against about 800 on others of the same size (about 2650x3850), and the small clue type was what it missed. The World's
1913-14 pages (nyw-1914-s1) had been read in 2x2 tiles, set by hand; the setting is now newyorkworld rules/harvest.json
`ocr.tiles: 2`, and `blitz world pages` runs the pinned page OCR with it, re-reading a page whose record was made with
other settings. On the 1914-09-20 page the clue block went from 24 lines to 143. After it: **456 tight, 225 loose, 239
page-only** (from 278, 123, 519). Most of the 239 are in held puzzles; among the waiting ones, the misses left are clues
whose label the OCR found and whose text it did not (No. 49, 12-06, has 20). Re-running trace took a hand step:
trace's run-once check covers the readings and the pages but not the page OCR record, so each puzzle's trace.json was
removed and traced again (kept in blitz-work/runs/read/nyw-1914-s2-attempts/). Each puzzle's log has a `manual` entry
for it, at the place it happened: after drive's settle on the whole-page OCR (about 23:02 UTC) and a re-settle that
reused the old trace (about 23:09:3x, no trace entry), and before the first trace on the tiled OCR. That trace is the one
that let No. 50 ship: its one page-only clue got a box (25 tight, 6 loose, 1 page-only became 25, 7, 0). No code change
altered trace's request between the two. The check should cover the OCR record: a follow-up in shared code, after GAMES 1986.

**Grid and clue errors against the keys.** The readers took every letter from the printed key, so the check is the two
blind readings against each other and the answers against their clues. On the 11 puzzles that aren't shape holds, no
letter differs between the readings. The non-words are real old words (NEIF, ELOD, PLET, GORMAND, SIMITAR), or key
misprints the readers wrote as printed and flagged: WORM for WARM making TOUNT (No. 46), RIAD for RAID (No. 48), DEY
(No. 45), TAP where the clue wants TAG (No. 52), TEIC and ELET (No. 51). No. 50, the one shipped, has one to look at before its edition is published: A12 "Had knowledge of." (KNEW). The
page shows "Ma…" and the OCR read "Mad", so the print is probably "Mad", a misprint. Both readers wrote "Had" from
context and listed it as a doubt, but neither proposed a correction, so decide had nothing to wait on and the xd has no
note. A bug report on its proof page reopens it (ship.reopen). The reader notes should say that a word settled from
context against the letters printed is written as printed, with the correction proposed.

**The field form against Nos. 1-33.** The Metadata block and the `^Printed` pairs match. Description is printings.tsv's
short shape plus a sentence on the `_` squares (Nos. 1-33 have longer, hand-written ones). `## Printed` carries what the
readers read: the heading, and any feature or credit. Nos. 1-33 also carry `number`, `instructions` and
`solution heading`, typed from the page. The readers don't read the instructions paragraph or the key's heading, and
No. 50 prints no number. Carrying them would need the reader notes to ask for them (a new version, for the next batch);
until then these files lack those lines.

**Cost and time.** $50.41 for the 18, $2.80 a puzzle: 36 readings $48.53 ($0.69-$3.14 each; the odd shapes cost most)
and 6 adjudications $1.88, priced from the subagents' own usage at Opus 5.5 list. Wall clock: readers and adjudicators
54 minutes (22:17-23:11 UTC, 3 at a time; 129 reader-minutes); page OCR 97 s, tiles 2 re-read about 3 minutes; settle,
ship and results under a minute.

## Keys for 1915-17: mostly found, not linked

`blitz world keys` over newyorkworld's tables (docs/keys-1914-17.tsv in that repo):

| Year | Linked | Found, not linked | Missing | No page for the puzzle | Page in another scans folder |
|---|---|---|---|---|---|
| 1914 | 42 | 6 | 1 | 0 | 0 |
| 1915 | 24 | 10 | 4 | 14 | 0 |
| 1916 | 7 | 44 | 0 | 2 | 0 |
| 1917 | 7 | 26 | 3 | 2 | 14 |

- **Linked**: printings.tsv `solution_of` or a links.tsv `yes` row names the key page.
- **Found, not linked**: no record pairs them, but the next Sunday's page (14 days at most) has a solution box printings
  records. `locate` takes it as the key, and the readers check it is this puzzle's.
- **Missing**: no record and no saved solution box in the window.
- **No page**: printings.tsv has no page for the puzzle itself (the puzzle is known, the page isn't saved).
- **Page in another scans folder**: the 1917 keys are on Boston Globe pages, which are in bostonglobe-scans, not
  newyorkworld-scans; locate can't use them until the page is in the World's folder or locate learns a second folder.

So the 1915-17 keys are mostly there and only not linked. status.tsv's `solution_seen` counts only `solution_of`,
which is why it looked as if they were missing.
