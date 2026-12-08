# Rethink slice 6: the first real run, GAMES 1983, and the audit

Run 2026-12-08 for `design/rethink.md` §7 row 6 ("The audit") and "Stop and go back". Branches (no PR merged):

| Repo | Branch | What |
|---|---|---|
| blitz | `claude/rethink-slice6-4f88e7` | follow-ups 1 and 4 from slice 5; the audit (`blitz puzzle audit-sample`, check mode, the score with its bound, `take-calls --person`); map rules v3 and count/2 (every letter-grid puzzle counts, scope filters after); readers get a puzzle's candidate keys when no solution is paired; this write-up |
| games | `claude/rethink-slice6` | the 1983 sources, harvest, map and count, pairing; 53 puzzle folders run through the pipeline; 28 ships (xd/, edition/, provenance, shipped.tsv); `batches/games-1983.tsv`, `.cost.tsv`, `.audit.json`; `results/games.json` |

xword-ocr was not changed: the run used the pinned 1.0.1.

**Nothing was published.** Nothing went to the live site, R2, Supabase or gxd. The edition's shipped.tsv rows are held
as `not-published`. The only download was the one the owner approved: the missing page images of the two
archive.org scans of each 1983 issue, into the existing xword-ocr cache.

## Where to look

Run the local server from the blitz worktree:

```
uv run blitz puzzle serve ~/Projects/games-rethink-slice6/puzzles --harvest ~/Projects/games-rethink-slice6 --port 8766 --calls-file ~/Projects/blitz-work/runs/audit/games-1983-calls.jsonl
```

- **The audit:** http://127.0.0.1:8766/review/results/?pub=games#audit-games-1983. This is the batch's "The audit" section.
  It lists the 28 puzzles to check. Each one opens in check mode (`/review/puzzle/?p=<pid>&check=1`), which shows only
  that puzzle's drawn values, each beside its crop, with Right and Wrong buttons. A Wrong mark asks which kind of fault
  it is. Marks are recorded as calls with `via: check`. On the local server they go to the calls file named above;
  `blitz puzzle take-calls --person <name>` takes them in as that person's.
- **The results:** the same page, the "Batch games-1983" section. It shows the counts, what waits for a person (each
  line opens its call, with a thumbnail) and the cost line.

## The numbers

| | |
|---|---|
| Printed in 1983 (12 issues, count/2) | 53 counted crosswords in scope, 97 records out (not crosswords, or out of scope) |
| Shipped | **28** (all graded clean) |
| Waiting | **9**, each on 1 or 2 calls |
| Held | **11**: 9 for shape, 2 with no solution found |
| Counted, never located | **5** (04-L046, 06-L047, 06-L048, 12-L053, 12-L055) |
| Tight boxes | **97.2%** of traced values (6,590 of 6,780; 184 loose, 6 page-only). Squares: grid 45 tight, 1 loose; solution 34 tight, 9 loose, 3 none |
| Readings | 92 (two per located puzzle): 9.97M tokens, 14,582 agent-seconds, about 25 to 28 min of wall clock in parallel |
| Adjudication | 11 tasks, 15 values, all settled from sight; 3 puzzles became settled by it |
| Operating cost | **$32.64**, 68.0M tokens: readers and adjudicator $14.53; the harvest map's share $3.00; this session's operating part $15.11 (03:28Z to 04:50Z) |
| Per shipped puzzle | **$1.17**, 2.43M tokens |
| Development (kept apart) | $5.09, 15.5M tokens: the build work before the scan |
| Owner messages | **2** ("Yes, download them" and "let the 1983 scan finish"), both relayed by the main session |
| Wall clock | 03:06Z to 04:50Z, about 1 h 44 min: build 22 min, scan 44 min, map/count/pair and preparing reads about 4 min, reads 25 to 28 min, drive, adjudicate, ship, results and audit the rest |

The dollars are estimates. Token totals are not split by kind, so the results page uses a blended $1.35/M, except for
the cost rows that give their own dollars, which are priced from the transcript's own split at Opus 5.5 list prices.

### Waiting (9), each on 1 or 2 calls

- 01-L046: D11^Easier has a loose box, and A68^Easier has no box.
- 02-L036: a blank was proposed in A6.
- 04-L034: a blank in D26.
- 04-L054: a space in A156^Easy.
- 07-L032: A34 is printed as 24.
- 07-L046: "wds.." with a doubled period.
- 08-L044: Grey or Gray, and the A68 quote.
- 08-L052: a quote and an apostrophe.
- 11-L056: Adrian or Hirschfield.

### Held (11)

| Puzzle | Why |
|---|---|
| 02-L040 | money-symbol squares |
| 02-L050 | digits in squares |
| 04-L048 "Digital Readout" | "2" squares, no solution box; 7 values for a person |
| 05-L034, 05-L034b | Siamese Twins: two grids that share clues |
| 05-L042 "Winding Down" | shaded bands; 3 checks failed |
| 09-L036 | box/SQUARE rebus |
| 09-L052 | Crossfact |
| 12-L058 | circles |
| 03-L050, 04-L032 | no solution found or paired |

## The stop rules

| Rule (rethink.md §7) | GAMES 1983 | Met? |
|---|---|---|
| Any grid error in the audit | 0 of 10 grids marked | **Waits for the owner's marks** |
| A clue error bound clearly worse than about 1 in 70 | 0 of 600 lines marked | **Waits for the owner's marks** |
| Fewer than 4 in 5 counted crosswords, leaving out those held for shape, shipped or waiting on at most 3 calls | (28 + 9) of (53 - 9) = 37 of 44 = **84%** | Not met |
| Tight boxes under 90% of GAMES clues | 97.2% | Not met |
| Operating cost over $15 per shipped puzzle | $1.17 | Not met |
| More than one owner message per five shipped puzzles | 2 for 28 | Not met |

The 84% has little room to spare. Of the 7 that fall short:
- 5 were counted but never located: harvest found them, and locate didn't place them.
- 2 have no solution.

Counting all 53, with none left out for shape, it would be 37 of 53, which is 70%.

**So far no stop rule is met.** The two audit rules wait for the owner's 600 line marks and 10 grid marks.

## The audit sample

- **Seed and sample:** seed `19830101`, recorded in `batches/games-1983.audit.json` (audit-sample/1). The sample holds
  the population's sha, each transcription's sha, the drawn lines and the drawn grids.
- **Population:** the 28 shipped puzzles, with 3,436 clue lines. 600 lines were drawn; 1 of them was settled by the
  model adjudicator and is reported apart. 10 grids were drawn from the 28.
- **The draw:** `random.Random(seed)`. First comes `sample()` of the clue-line indexes, with puzzles in pid order and
  each transcription's lines in its order. Then `sample()` of the shipped pids with a grid.
- **Drawn once:** drawing again with the same seed over the same population writes nothing. Any other redraw needs
  `--again`.
- **Scoring:**
  - The faults are scored as the baseline scored them: words, punctuation, missing, header, grid, other.
  - The rate's bound is an exact Clopper-Pearson interval at 95%.
  - The stop rule is met only if the low end of the bound is above 1 in 70. With 0 wrong in 600, the upper bound is
    about 1 in 160.

## The scan's time, by stage (as asked)

Split from the stage records' `made` times in `pipeline/ia/<scan>.json`. Each gap between consecutive records goes to
the later record's stage.

| Stage | Records | Wall clock | Ran on |
|---|---|---|---|
| image: fetch from archive.org and straighten (all on leaves downloaded this run) | 997 | 20.7 min | network-bound; straightening on the CPU |
| layout: the grid finder | 1,991 | 8.4 min | CPU (numpy) |
| answer-layout: the grid finder again on answer pages, with no limit | 186 | 3.5 min | CPU |
| ocr: full-page OCR (RapidOCR, PP-OCR via onnxruntime) | 1,748 | 7.0 min | GPU, DirectML (`XWORD_OCR_DEVICE=auto` chooses `dml`: the venv has `DmlExecutionProvider`, not CUDA's). Small line and cell recognitions stay on the CPU |
| keyfit: the whole-page key fit | 55 | 4.0 min | GPU, CUDA (torch 2.11 cu128) |
| **Total** | 4,981 | **43.5 min** (03:28:43Z to 04:12:16Z), 3 workers | |

How rough this is:
- The three workers interleave, and the times are to the second, so this is a wall-clock split, not CPU time per stage.
- The scan has no timer per stage. That is a finding below.

No CPU-bound stage passed 30 minutes:
- The grid finder took 11.9 min in all.
- Fetch, at 20.7 min, is mostly the network, and runs only once per leaf.

So nothing goes on the list as a GPU candidate under the 30-minute rule. The grid finder is still the largest CPU part,
and the first to move if the scans grow.

## Findings

1. **Variety forms are the main reason puzzles are held.** Of the 11 held, 9 are held for shape:
   - rebus, digit and symbol squares;
   - circles and shading;
   - Siamese Twins.

   The owner decided that xd v4 holds these forms (rethink.md §8.1). The readers' conventions and the edition step
   don't write them yet, so the pipeline holds the puzzles. This is the largest gain available.
2. **Five counted puzzles were never located.** Their folders hold only `puzzle.json` (state `counted`), and locate
   recorded nothing for them:
   - 04-L046 "Digital Readout", the same title as the held 04-L048;
   - 06-L047 "House Party";
   - 06-L048 "In a Knot";
   - 12-L053 and 12-L055 "Fun's New Year Word-Cross", 13x13 and 6x11.

   Why locate skipped them isn't diagnosed yet. Next: a patch run of locate on these five, not a batch re-run.
3. **A reader's proposed correction often gives only a fragment as its "meant" text** (for example "Hirschfeld", or
   "label 24 as printed"), not the whole corrected clue. So classify sees `other`, and the value waits for a person
   when a letter rule could have applied it.
4. **Readers split Title and Feature differently** (for example "The World's Most Ornery Crossword"). This shows up as
   header differences that go to a person.
5. **A reader's choice of key isn't fed back as a recorded pairing.** When candidate keys go to the reader, the key it
   names should become the pairing record.
6. **Candidate text repeats** in reader tasks when one key is a candidate for several puzzles.
7. **The Feb repeat is counted twice:** a reprinted puzzle counts in both issues. Count/2 should mark it as a reprint.
8. **Line-end hyphens:** the two readers judge a hyphen at a line break differently, and it is a common reason for a
   value to wait.
9. **The scan has no timer per stage.** The split above is rebuilt from `made` times. Each stage record should carry
   its own seconds and device. keyfit already does; the others don't.
10. **sqlite lock contention on the first scan attempt:** the stage store's database was locked between workers, and
    the scan had to be restarted.

## Follow-ups

- Write the xd v4 forms from readers and the edition (rebus, digits, symbols, circles, shading, Siamese Twins). This
  unholds 9 of the 11.
- Locate the five counted puzzles that were never located, as a patch run per puzzle.
- Classify: rebuild the whole meant clue from a fragment before deciding the kind of correction.
- Record the reader's named key as a pairing.
- Count/2: mark reprints.
- Add seconds and device to every stage record in the scan (xword-ocr).
- Fix the stage store's lock between scan workers.
- GPU candidates: none under the 30-minute rule. The grid finder (11.9 min on the CPU) is the next one to move if it
  grows.

## Publish list (for the owner's approval; none of it is done)

1. **The games-1983 edition:** 28 puzzles in `edition/` and `xd/`. Their shipped.tsv rows are held as `not-published`.
   Publishing the edition releases them.
2. **The site files for R2:** `blitz puzzle site-files` for the 53 games-1983 puzzle folders (puzzle pages, crops,
   check mode), the results page's record (`results/games.json`), and the audit sample (`batches/games-1983.audit.json`
   with each drawn puzzle's `audit.json`), so the audit can be marked on the live site.
3. **The docs/review/ build** with the slice 6 pages (check mode, the results page's audit section).
4. **Supabase:** no schema change in this slice. Audit marks use the calls table as slice 5 left it.
5. **gxd:** nothing until the edition is published, and then through the gxd-downloader feed as before.
