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
  (`read_folder`, run with the pinned 1.0.1 code). The page OCR is `xword-ocr pages --folder`, run once for the issues
  the puzzles use (27 issues, 97 s).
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

PILOT

## Keys for 1915-17: mostly found, not linked

`blitz world keys` over newyorkworld's tables (docs/keys-1914-17.tsv in that repo):

KEYS
