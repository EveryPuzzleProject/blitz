# GAMES 1985 through the rethink pipeline (2026-12-10 to 11)

GAMES 1985 was run hands-off, the same way as 1983 and 1984 (rethink.md §2b and §7):
- harvest;
- two blind readings per puzzle;
- compare, trace, checks, decide;
- adjudication;
- ship and the audit draw.

**No §7 stop rule is met**, so the batch is ready for review and, after the merge, for site-upload. Publishing the
edition is the owner's button.

| Branch | What |
|---|---|
| blitz `claude/games-1985-run` | harvest pages joins a grid the finder split in two (blank grids, and answer keys that make a square); this write-up |
| games `claude/games-1985-run` | the 1985 sources, issues and puzzle folders; 26 xd files and editions; `batches/games-1985.tsv`, its cost file and its audit sample; `results/games.json` |

## The run

| | GAMES 1985 | GAMES 1984 |
|---|---|---|
| Issues, scans | 12 issues: 12 main scans and 4 backups | 12, 24 scans |
| Letter grids printed; in scope | 131 printed (118 letter grids); 52 in scope | 149; 55 |
| Shipped | **26** (25 clean, 1 unsolved) | 23 |
| Waiting for a person | 13 | 15 |
| Held | 11: 5 for shape, 6 with no solution | 11 |
| Counted, not located | 2 | 6 |
| Tight boxes | 97.8% of 6,879 clue lines and headers | 96.3% |
| $ per shipped puzzle | **$1.14** (2.12M tokens) | $1.29 |
| Owner messages | 0 | 1 |
| Wall clock | about 50 minutes of work: 18:00Z to 18:48Z on 12-10 (download, scan, map, count, pair, 88 readings 18:26Z to 18:42Z, drive), then 15:20Z to 15:35Z on 12-11 (1985-11 again, adjudication, ship, results). Between those the session sat idle overnight waiting for one map agent's usage notice, which had in fact arrived | about 55 minutes |

The cost comes to $29.64 for 26 shipped puzzles, all from the results page's cost line:
- **Readers and adjudicators:** $13.69 (10.51M tokens, 88 readings, 5 adjudications).
- **Map agents:** $2.71 (2.01M), plus $0.27 for the first 1985-11 map, which the re-map replaced.
- **This session's operating:** $12.97 (42.9M tokens, mostly cache reads).

Development is kept out of these figures: $3.24 for the two join fixes.

The downloads were prefetched 8 at a time from the start, as asked (1,013 leaves on hand, 201 fetched, 292 s). The
first scan failed on a locked sqlite store in xword-ocr's artifact store (a WAL race); running it again worked.

## The stop rules

| Rule | Value | Met? |
|---|---|---|
| Any grid error in the audit | this audit draws no grids | not scored |
| Error bound worse than 1 in 70 | 254 items drawn (150 lines, 104 headers), not marked yet | not scored |
| Shipped or waiting on at most 3 calls, of counted less shape holds | 39 of 47 = **83%** | no |
| Tight boxes | 97.8% | no |
| $ per shipped puzzle over $15 | $1.14 | no |
| Owner messages per five shipped over 1 | 0 | no |

## Split grids: fixed in the stage

The PM asked that a grid split by the finder be fixed in the stage, not counted by hand. `harvest pages`
(`issue-pages/4`) now joins two grids on one page when they meet all of these:
- the same rows (or columns);
- the same square size, within 10%;
- edges in line, within half a square;
- at most 0.3 squares apart, or overlapping by at most 0.25.

The joined grid keeps the first half's id and records `joined: {with, how, why}`.

**A wrong join can only be undone in code** for now. There is no "Undo: two grids" button on the count or pages
view, and the 0.3 threshold sits between the closest real split (0.18) and the closest real pair of separate grids
(0.38). If a person finds two puzzles joined into one, the fix is a change to `_lined_up` (or a pin the stage reads)
and a rebuild of that issue. A button that records the decision, as `confirm-part` does for the opposite case, is a
follow-up.

**Shipped issues are left alone.** Because `issue-pages/4` is a new version, a later `harvest pages` with no
`--issues` would have rebuilt every issue. That includes 1980-01 and 1981-09, whose keys would then join and lose
the second half's grid id. Two guards now stop this (blitz#162, after review):
- `pages` keeps the old file when the rebuild differs only in version, made and tool.
- `pages` and `pair` do not rewrite an issue that has shipped puzzles (a puzzle folder in state shipped, or a
  shipped.tsv row not withdrawn) unless `--issues` names it or `--force` is given. They print the issues they left.

Checked on the games repo: `pair` with no `--issues` now writes nothing, where before the guard it rewrote 1982-12 and
six 1984 issues.

- **Blank grids** (the puzzle grid): 1984-09-01 "R-r-r-rip!" (15x10 + 15x5, 0.18 squares apart) is the only pair in
  1983-85 that joins. A first threshold of 0.5 squares wrongly joined 1983-05-01's four 7x7 game grids (0.38-0.49
  apart), so it is 0.3. 1984's two halves were already counted once by the owner's part-confirmed decision, so 1984 is
  left as it is.
- **Filled grids** (answer keys) are often printed edge to edge, so two of them join only when neither half is square
  and together they make a square key at least 13 wide. Two whole keys side by side never do this, since each is
  square already.
  - Across 1980-85 this joins three keys: 1980-01-01 L063 (14x21 over 7x21), 1981-09-01 L075 (15x11 beside 15x4) and
    1985-11-01 L085 (6x15 over 9x15).
  - It leaves four other adjacent filled pairs apart: 9x6+6x6, 2x11+2x11, 15x6+15x3 and 5x11+5x7.
  - Only 1985-11 was rebuilt. Its pages changed, so its map was made again (one map agent), and the issue was counted
    and paired again.
  - Crypto-Cross (11-L030) was held with no solution. It now pairs with the joined key at 0 squares off, was read
    twice, and is held for shape: its cryptogram part does not fit an xd.
  - 1980 and 1981 were not re-run (incremental by default; their puzzles are already decided).

**Not fixed:**
- **Keys found only as corners or overlapping pieces.** The finder in pinned xword-ocr found these keys only in part:
  - 01-L030 "Land Sakes": 14x8 and 15x8 pieces that overlap.
  - 01-L032 "Deep Freeze" and 12-L034 "Bake-Off": a 9x9 corner only.
  - 08-L030 "Mined Reading": found one row short, 14x15.

  These four holds are finder work in xword-ocr: a follow-up.
- **Window and contest holds:**
  - 03-L040 "Circular Reasoning" is a contest answered in July, outside the key window.
  - 12-L042 "Christmas Party": its key would be in the January 1986 issue, beyond this batch's window.

## The kinds of wait (the PM's ask)

There are 13 waiting puzzles, against 15 in 1984 and 9 in 1983, holding 17 calls. Grouped by the check or call that
holds them:

| Kind | Calls | Puzzles | What would fix it |
|---|---|---|---|
| A reader's correction proposal | 8 | 8 | 3 wait because the printed word is a real spelling (decide's word guard, as the owner asked in 1984). 5 are one-off punctuation: a period, a comma, a space and apostrophe, and two others. Most are what a person should see |
| No box on the page for a clue | 5 | 5 | **New this year.** The trace found no box for one clue in each. This is the next thing to look at, in trace's line matching |
| The readings differ | 2 | 2 | 1 has a loose text box, so adjudication cannot show it. 1 is left for a person by the adjudicator's rules |
| A header | 1 | 1 | a Feature line the reader guessed from the page banner ("U.S. Open Crossword Championship") |

Adjudication settled 8 calls in 5 puzzles; 3 of those puzzles shipped. The bulk of 1984's waits was punctuation proposals.
In 1985 it is still the proposals, but the new "no box" kind is now a third of the waits.

## Holds

- **Shape** (5): 03-L032, 06-L028, 08-L036, 09-L034, 11-L030. These are features xd v3 is to hold: a second
  diagram, every square drawn as a circle, a doubled-letter rebus, pins, a cryptogram.
- **No solution** (6): the finder and window cases above.
- **Counted, not located** (2):
  - 04-L005 "Oh Yes": its clue blocks were not found.
  - 12-L046 "Two-Act Shows": the map calls it a repeat of s0-L048, but the repeat check failed (32 squares
    differ). It waits for a person's "same page" button.

## Follow-ups

- **An "Undo: two grids" decision** on the count or pages view, for a wrong join (above).
- **Why pair wants to re-pair published issues.** 1984-06, -08, -09 and -12 would pair differently from the same
  code today (1984-09 after its part-confirmed decision). The guard leaves them alone; whether their pairing should
  be redone is a separate question.
- **The finder's partial keys** in xword-ocr (the four above).
- **Trace's "no box for a clue"** (5 waits).
- Fixed here: the results page's audit line ended in "[object Object]". The audit record had two `how` keys, and
  the second (how each part was checked) replaced the first (how the sample was drawn). The second is now `methods`.

## The audit

The audit drew 150 clue lines and 104 headers, and no grids. The auditor is oops6498, alias alex. The sample is
`batches/games-1985.audit.json`, with seed 3197693951 (derived, so no one chose it). It never blocks publishing.
