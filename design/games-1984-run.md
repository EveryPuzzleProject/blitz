# GAMES 1984 through the rethink pipeline (2026-12-10)

GAMES 1984 was run hands-off, the way GAMES 1983 was (rethink.md §2b and §7; rethink-slice6.md, rethink-slice7.md):
harvest, two blind readings per puzzle, compare, trace, checks, decide, adjudication, ship and the audit draw.
**One §7 stop rule is met: the four-in-five shipped-or-waiting share is 79%, below 80%.** So the edition is not
published, and the batch waits for the owner (below).

| Branch | What |
|---|---|
| blitz `claude/games-1984-run-5974b9` | three fixes found by the run (below); the stop rules on the results page; this write-up |
| games `claude/games-1984-run` | the 1984 sources, issues and puzzle folders; 24 xd files (23 shipped, and 03-L048 reopened) and 23 editions; `batches/games-1984.tsv`, its cost file and its audit sample; `results/games.json` |

## The run

| | GAMES 1984 | GAMES 1983 |
|---|---|---|
| Issues, scans | 12 issues: 12 main scans and 12 backups | 12 |
| Letter grids printed; in scope | 149; 55 | 53 in scope |
| Shipped | **23** (22 clean, 1 unsolved) | 29 |
| Waiting for a person | 15 (35 calls in the ship queue) | 9 |
| Held | 11: 8 for shape, 3 with no solution | 10 |
| Counted, not located | 6 | 5 |
| Tight boxes | 96.3% of 6,554 clue lines and headers | 97.0% |
| $ per shipped puzzle | **$1.29** (2.45M tokens) | $1.11 |
| Owner messages | 1 (the GPU reminder, relayed by the PM session) | 2 |
| Wall clock | about 55 minutes, 15:50Z to 16:46Z: scan 20.5 min, map and count, readings from 16:28Z, then drive, adjudicate and ship | |

The cost is $29.70 for 23 shipped, all from the results page's cost line. That is $14.27 for readers and adjudicators
(10.57M tokens, 92 readings, 8 adjudications), $2.75 for the map agents (2.04M) and $12.68 for this session's
operating (43.9M, mostly cache reads). Development is kept out of these figures: $1.00 inside the run, with the rest
in the cost file.

## The stop rules (rethink.md §7), as the results page now scores them

| Rule | GAMES 1984 | Met? |
|---|---|---|
| Any grid error in the audit | this audit draws no grids (clue lines and headers only, as asked) | not measured |
| An error bound clearly worse than about 1 in 70 | 241 items drawn (150 clue lines, 91 headers), 0 marked | not measured yet |
| Fewer than 4 in 5 counted crosswords, leaving out shape holds, shipped or waiting on at most 3 calls | 23 shipped + 14 waiting = 37 of (55 - 8) = 47 = **79%** | **met** |
| Tight boxes under 90% | 96.3% | not met |
| Cost over $15 per shipped | $1.29 | not met |
| More than one owner message per five shipped | 1 for 23: 0.22 per five | not met |

Of the 10 that fall short of the 79%:
- **6 were counted but never located.** The grid finder clipped or split their grids. 06-L045 and 06-L045b, and
  09-L030 and 09-L030b, are each one printed grid split in two. MAP.md has no way to say one part belongs to another,
  so each split grid counts twice. Counted once each, the share would be 37 of 45 = **82%**.
- **3 have no solution** (03-L050 "Fair and Square" is a contest; 07-L028 "Fruit Basket"; 10-L046 the Ornery).
- **1 waits on 4 calls** (11-L056-s1, the Ornery "Puzzling Potpourri"): Title and Feature (the readers split them
  differently), the slur sign in D164 (the adjudicator could not tell), and a proposal on A68^Easy.

The rule is met as written. Whether to call it met, or to count each split grid once, is the owner's call; the
results page shows the working.

## What the run found, by kind of failure

Fixed in this run (blitz):
1. **A reading with no headers lost its grid** (6966a29). The 4x4 at 12-L021 is printed inside "Escape from the
   Dungeon" with no heading. `parse_xd` took its grid rows for the header block, so collect refused both readings.
   A first block with no `name: value` line is now the grid.
2. **A reader's whole-word deletion applied as a letter fix** (7b8de15). For 03-L048 D66, "The Silent Spring" → "Silent
   Spring" was classed `letters`, with an empty meant text. The edition step refused the mark, so the puzzle shipped
   with its edition held. A word added or removed now waits for a person. 03-L048 was decided again and now waits; the
   results page lists it as reopened. Its xd and its held shipped.tsv row stay, as a re-ship expects; the row's why
   now says it was reopened and waits on D66. No 1983 puzzle
   changes.
3. **The stop rules were scored only in the write-ups** (85aeea0). Each batch on the results page now has a stop-rules
   table: value, threshold, verdict and what it was worked out from. 1983 scores as its write-up did.

Follow-ups (not fixed here):
4. **Downloads are the scan's bottleneck.** CPU was at 15% and GPU at 3%. Each worker fetches one leaf at a time, with a
   1 s pause. Prefetching the 765 missing leaves 8 at a time took 457 s, and cut a scan from about 330 s to about 85 s.
   The whole scan took 20.5 min. Harvest's scan should fetch in parallel itself.
5. **The grid finder clips and splits grids** (xword-ocr). This causes the 6 counted-not-located above, and a
   diagramless drawn as a blank lattice. **MAP.md needs a `part_of` link**, so a split grid counts once.
6. **Answer keys the finder missed.** 01-L034 "Bending the Rules" (its key is on p64) shipped unsolved. 04-L030 "The
   Question Mark" (key on p72) waits. Both had another puzzle's key as their only candidate. The readers saw this and
   wrote blank grids rather than borrow it.
7. **A proposal whose alternative is a fragment.** At 07-L048 D23^Easy a reader gave "Motorcycle" as the meant text
   for the whole clue. Decide compares the whole clue with the fragment, so it waits on odd reasons ("a space
   removed, an apostrophe"). That is safe, but the reason is wrong.
8. **Letter corrections applied unconfirmed that a person should look at:** 07-L040 A70 "Tranquillity" →
   "Tranquility" (both spellings are in use), and 01-L046 D1 "Berkhampshire" → "Berkhamsted". They are listed under
   "Letter corrections applied, unconfirmed" on the results page, where a reading call undoes them. READ.md could say
   that a known variant spelling is not a misprint. Berkhamsted is a different word, not a misprint of
   Berkhampshire; **decide should wait when more than two letters of a word change** (follow-up, from the review).
9. **Shape holds that are design questions for xd v3:**
   - Siamese Twins (10-L034/b, two grids sharing one clue list): three readers chose three layouts.
   - Turnabout (08-L036): half the answers are entered reversed.
   - Number-only clues (01-L045).
   - A joint "3&4" clue (01-L050).
   - Hole dots (02-L038).
   - A picture set into the grid (05-L038).
   - Chess-piece rebus squares (06-L034).
10. **Backup scan gaps.** archive.org itself returns 404 for 15 leaves of games-50-1984-april. The main April scan is
    complete, so nothing was lost. The May backup's id is `games511984may`, which breaks the naming pattern; it is
    noted in sources.tsv.
11. A run slip of mine: one reader (f7914789) was launched twice. I stopped the copy before it wrote anything. Its
    tokens are not recorded (the cost file says so).

## The audit

`blitz puzzle audit-sample --lines 150 --grids 0`: 150 clue lines and the 91 headers of the 22 puzzles they fall in.
The auditor is oops6498, also marking as alex. It was redrawn once before any mark (seed 1595297494), when 03-L048 left
the shipped set; the redraw records the sample it replaces. Accuracy reads "no audit yet". The audit never blocks
publishing.

## Publish list (for the owner; none of it done)

Because a stop rule is met, **the edition is not published.** These steps wait for the owner's call on the share:
1. After the PRs merge: run `blitz puzzle site-files` for the 55 games-1984 folders, the results record and the audit
   sample, then upload them to R2 from main. puzzles/index.json must be merged with the bucket's, never overwritten:
   use blitz PR #159 if it has merged, otherwise merge by hand the way upload_1983.py did.
2. Check that the live results page and puzzle pages load; the owner can then mark the audit as oops6498.
3. **Owner question before publishing: undo two letter corrections?** 01-L046 D1 "Berkhampshire" → "Berkhamsted" (a
   different word, not a misprint) and 07-L040 A70 "Tranquillity" → "Tranquility" (a variant spelling) were applied
   unconfirmed. A reading call on each (results page, "Letter corrections applied, unconfirmed") keeps the print.
4. The games-1984 edition (23 puzzles in `edition/` and `xd/`; their shipped.tsv rows held as `not-published`):
   only if the owner decides the share rule is not a stop. The "Publish the edition" button is the owner's.

## The owner's decision (2026-12-10)

Asked through the PM session "Publish GAMES 1984 (count split grids once, undo both corrections)?", the owner said
"Yes, publish". Recorded as his, relayed (source names the PM session):
- **Both letter corrections undone**: reading calls by oops6498 on 01-L046 D1 and 07-L040 A70 keep the print
  ("Berkhampshire", "Tranquillity"); both puzzles re-shipped clean.
- **Split grids count once**: `part confirmed` decisions (issues/1984-06-01 and 1984-09-01, decisions.jsonl) put
  06-L045b and 09-L030b out of the count as parts of 06-L045 and 09-L030. The share reads 37 of 45 = 82%: no stop
  rule is met. Fixing the grid finder's splits stays a follow-up (item 5).
- **decide's guard** (blitz#161): a letters-only correction waits for a person when it changes more than two letters
  of a word or the printed word is already a real spelling (wordfreq zipf ≥ 1.5).
- Then: publish from main with `blitz puzzle site-upload` (it merges the index); the edition button stays his.
