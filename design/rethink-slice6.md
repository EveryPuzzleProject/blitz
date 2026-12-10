# Rethink slice 6: the first real run, GAMES 1983, and the audit

Run 2026-12-08 for `design/rethink.md` §7 row 6 ("The audit") and "Stop and go back". PRs, none merged:
EveryPuzzleProject/blitz#152 and EveryPuzzleProject/games#56.

| Repo | Branch | What |
|---|---|---|
| blitz | `claude/rethink-slice6-4f88e7` | follow-ups 1 and 4 from slice 5; the audit (`blitz puzzle audit-sample`: clue lines and header items, a derived seed, a named auditor; check mode; the score with its bound; `take-calls --person`); map rules v3 and count/2 (every letter-grid puzzle counts, scope filters after); readers get a puzzle's candidate keys when no solution is paired; counted-not-located puzzles on the results page, with a button to confirm a repeat; this write-up |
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

- **The audit:** http://127.0.0.1:8766/review/results/?pub=games#audit-games-1983. This is the batch's "The audit"
  section, and it lists the 28 puzzles to check.
  - Each puzzle opens in check mode (`/review/puzzle/?p=<pid>&check=1`). Check mode shows only that puzzle's drawn
    values (its clue lines and its headers), each beside its crop, with Right and Wrong buttons.
  - A Wrong mark asks which kind of fault it is.
  - Marks are recorded as calls with `via: check`. On the local server they go to the calls file named above, and
    `blitz puzzle take-calls --local-ok --person oops6498` takes them in as the auditor's.
  - Only the auditor's marks are scored. The auditor is oops6498, the owner's review-site account.
- **The results:** the same page, the "Batch games-1983" section. It shows the counts, what waits for a person (each
  line opens its call, with a thumbnail) and the cost line.
  - The five counted-not-located puzzles are under "What waits". Each shows the gate count recorded and links to the
    count page at its grid's page.
  - The two the map named as repeats have "The same page as …" and "Not the same" buttons for the owner.

## The numbers

| | |
|---|---|
| Printed in 1983 (12 issues, count/2) | 53 counted crosswords in scope, 97 records out (not crosswords, or out of scope) |
| Shipped | **28** (all graded clean) |
| Waiting | **9**, each on 1 or 2 calls |
| Held | **11**: 9 for shape, 2 with no solution found |
| Counted, never located | **5** (04-L046, 06-L047, 06-L048, 12-L053, 12-L055; finding 2) |
| Tight boxes | **97.2%** of traced values (6,590 of 6,780; 184 loose, 6 page-only). Squares: grid 45 tight, 1 loose; solution 34 tight, 9 loose, 3 none |
| Readings | 92 (two per located puzzle): 9.97M tokens, 14,582 agent-seconds, about 25 to 28 min of wall clock in parallel |
| Adjudication | 11 tasks, 15 values, all settled from sight; 3 puzzles became settled by it |
| Operating cost | **$31.26**, 63.9M tokens: readers and adjudicator $14.53; the harvest map's share $3.00; this session's operating part $13.73 (03:28Z to 04:50Z, less 8 minutes of candidate-keys code) |
| Per shipped puzzle | **$1.12**, 2.28M tokens |
| Development (kept apart) | **$11.27**, 34.4M tokens: the build before the scan ($5.09); the candidate-keys code during the run ($1.45, 04:10Z to 04:18Z, commit 48acb80); the write-up, PRs and the review's fixes after it ($4.73, 04:50Z to 05:11Z) |
| Owner messages | **2** ("Yes, download them" and "let the 1983 scan finish"), both relayed by the main session |
| Wall clock | 03:06Z to 04:50Z for the run, about 1 h 44 min: build 22 min, scan 44 min, map/count/pair and preparing reads about 4 min, reads 25 to 28 min, drive, adjudicate, ship, results and audit the rest. The review's fixes took 04:50Z to 05:11Z |

The dollars are estimates. Token totals are not split by kind, so the results page uses a blended $1.35/M. The
exception is a cost row that gives its own dollars, priced from the transcript's own split at Opus 5.5 list prices.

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
| Any grid error in the audit | **10 of 10 right on a spot check; not a letter-by-letter audit** | Not met, but **not fully measured** (below) |
| An error bound clearly worse than about 1 in 70, scored as B §2 scored (clue lines and headers) | **1 wrong of 716** (600 clue lines, 116 headers): 1 in 716, 95% bound 1 in 28,281 to **1 in 129** | Not met: the whole bound is better than 1 in 70 |
| Fewer than 4 in 5 counted crosswords, leaving out those held for shape, shipped or waiting on at most 3 calls | (28 + 9) of (53 - 9) = 37 of 44 = **84%** | Not met |
| Tight boxes under 90% of GAMES clues | 97.2% | Not met |
| Operating cost over $15 per shipped puzzle | $1.12 | Not met |
| More than one owner message per five shipped puzzles | 2 operating messages for 28 shipped: 0.36 per five | Not met |

The 84% has little room to spare. Of the 7 that fall short:
- **5 were counted but never located** (finding 2). Two of them, 04-L046 and 12-L055, look like the same page
  photographed again with an insert over it. Count's repeat check failed on them, so each is counted on its own until a
  person confirms. If the owner confirms both on the results page, they leave the count and the share becomes 37 of
  42 = **88%**.
- **2 have no solution.**

Counting all 53, with none left out for shape, it would be 37 of 53, which is 70%.

**No stop rule is met** (scored 2026-12-10 on the marks taken in). One caveat is on the grid rule, below.

## The audit result (2026-12-10)

The owner marked all 716 items and 10 grids, as `alex` on the local server. `blitz puzzle take-calls --local-ok
--person oops6498` took in all 744 rows (marks plus re-marks; the latest mark on a value stands): 0 refused, 0 left
pending. `blitz puzzle results` re-recorded `results/games.json`.

| | Marked | Wrong | Rate, 95% bound (Clopper-Pearson) |
|---|---|---|---|
| Clue lines and headers (the stop rule's basis) | 716 | 1 | 1 in 716; 1 in 28,281 to 1 in 129 |
| · clue lines | 600 | 0 | none; up to 1 in 163 |
| · headers | 116 | 1 | 1 in 116; 1 in 4,582 to 1 in 21 |
| · settled by the model adjudicator | 2 | 0 | too few to say |
| Grids | 10 | 0 | a spot check (below) |

- **The one wrong item:** games1983-11-01-L050 `header:Feature` "Pencilwise", fault `header`. Pencilwise is the name
  of the magazine section every GAMES puzzle sits under, not a feature. It stays scored as he marked it; he also
  called it "almost acceptable as is": a section header, not a feature title, "but not wrong exactly".
- **The grids were spot-checked, not audited letter by letter.** In the owner's words: "it's not really feasible for me
  to review the grids letter by letter in this tool... i spot checked and what i saw looked good". This is recorded
  in `batches/games-1983.audit-how.jsonl` (`blitz puzzle audit-how`), and the results page shows it beside the grids'
  result. So the grid rule is not fully measured. What else backs the 10 grids: the two readings agreed on every
  square of all 10 (compare.json) and every check passed on all 10 (checks.json: squares-letters, squares-known,
  answers-fit, labels-match and the rest). Bringing the proof page's grid-compare tools into check mode (follow-ups)
  is what would let the next audit measure grids.
- **Owner messages:** the 2 operating messages are counted against the rule. The owner's messages about the audit
  and its UI are evaluation, not operating, and are counted apart. At least 7 reached this session through the PM
  session: the printed-form suggestion, the Difficulty finding, marking as "alex", not seeing which puzzles were done,
  not finding the one unmarked item, and the two caveats above. The PM session holds the exact count.

## The audit sample

**It was drawn twice. Only the second counts, and nobody marked the first.**

- **The first sample** used seed `19830101`.
  - The session that ran the batch picked that seed by hand, after the batch had shipped.
  - It drew clue lines only. The old pipeline's "about 1 in 70" counts 5 header errors among its 24 errors (B §2).
    Without them, clue lines alone are about 1 in 87.
  - The review asked for headers in the sample, so the first sample was replaced. Its sha is recorded in the new
    sample (`replaces`), and its per-puzzle `audit.json` files were rewritten.
  - No calls.jsonl has a `via: check` mark.
- **The second sample** used seed **`3161337433`**.
  - The seed was fixed at **2026-12-08 05:10:16Z** (the sample's `made`), before anyone marked.
  - Nobody chose it: it is the first 8 hex digits of sha256("games-1983 <population sha>"), and anyone can compute it
    again from the recorded population.
- **Population:** the 28 shipped puzzles, with 3,436 clue lines and 116 headers.
- **Drawn:**
  - 600 clue lines, and every header of each puzzle drawn: since all 28 were drawn, that is 116 header items.
  - 716 items in all, 2 of them settled by the model adjudicator and reported apart.
  - 10 grids of the 28.
- **The draw:** `random.Random(seed)`. First comes `sample()` of the clue-line indexes, with puzzles in pid order and
  each transcription's lines in its order. Then `sample()` of the shipped pids with a grid. Then every header of each
  puzzle with a line or its grid drawn.
- **The auditor:** `oops6498`, the owner's review-site account. Only the auditor's marks are scored. Other people's
  marks are shown apart on the results page and never replace the auditor's. This matters once check mode is on the
  live site, where guests can mark too.
- **Each item beside its evidence:** check mode shows each clue line and header beside its traced crop. Difficulty has
  no box, because its stars are marks, not text the OCR reads. It shows "not traced" and opens its call, which shows
  the page.
- **Scoring:**
  - The basis is clue lines and headers together, against 1 in 70, as B §2 scored them.
  - Clue lines alone and headers alone are also reported.
  - The faults are scored as the baseline scored them: words, punctuation, missing, header, grid, other.
  - The rate's bound is an exact Clopper-Pearson interval at 95%.
  - The stop rule is met only if the low end of the bound is above 1 in 70. With 0 wrong in 716, the upper end of the
    bound is about 1 in 195.
- **Drawn once:** drawing again with the same seed over the same population writes nothing. Any other redraw needs
  `--again` and `--why`, and records what it replaces.

## The scan's time, by stage (as asked)

Split from the stage records' `made` times in `pipeline/ia/<scan>.json`. Each gap between consecutive records goes to
the later record's stage.

| Stage | Records | Wall clock | Ran on |
|---|---|---|---|
| image: fetch from archive.org and straighten (all on leaves downloaded this run) | 997 | 20.7 min | network-bound; straightening on the CPU |
| layout: the grid finder | 1,991 | 8.4 min | CPU (numpy) |
| answer-layout: the grid finder again on answer pages, with no limit | 186 | 3.5 min | CPU |
| ocr: full-page OCR (RapidOCR, PP-OCR via onnxruntime) | 1,748 | 7.0 min | GPU, DirectML: `XWORD_OCR_DEVICE=auto` chooses `dml`, since the venv has `DmlExecutionProvider` and not CUDA's. Small line and cell recognitions stay on the CPU |
| keyfit: the whole-page key fit | 55 | 4.0 min | GPU, CUDA (torch 2.11 cu128) |
| **Total** | 4,981 | **43.5 min** (03:28:43Z to 04:12:16Z), 3 workers | |

How rough this is:
- The three workers interleave and the times are to the second, so this is a wall-clock split, not CPU time per stage.
- The scan has no timer per stage (finding 9).

No CPU-bound stage passed 30 minutes:
- The grid finder took 11.9 min in all.
- Fetch, at 20.7 min, is mostly the network, and runs only once per leaf.

So nothing goes on the list as a GPU candidate under the 30-minute rule. The grid finder is still the largest CPU part,
and the first to move if the scans grow.

## Findings

1. **Variety forms are the main reason puzzles are held.** 9 of the 11 held puzzles are held for shape:
   - rebus, digit and symbol squares;
   - circles and shading;
   - Siamese Twins.

   The owner decided that xd v4 holds these forms (rethink.md §8.1). The readers' conventions and the edition step
   don't write them yet, so the pipeline holds the puzzles. This is the largest gain available.
2. **Five counted puzzles were never located.** Each puzzle.json records which of count's gates it failed:
   - **06-L047 "House Party" and 06-L048 "In a Knot":** numbers-fit failed. Only 62% and 53% of the numbers read are
     start squares of the grid, and 90% is needed.
   - **12-L053 "Fun's New Year Word-Cross":** clues-text failed: 0 of 31 lines start with a clue number. This is the
     reprint of Arthur Wynne's 1913 puzzle, whose clues are numbered by pairs of squares ("2-3. Wild animals").
   - **04-L046 and 12-L055:** "repeat unchecked". The map says they repeat L048 and L053, but count's pattern check
     failed (43 and 11 squares differ), and neither has clue blocks of its own.
     - I looked at each page at low resolution, to diagnose only. Each is the same printed page photographed again
       with an insert over it: a subscription card on L046, a business reply card on L055. The insert covers squares,
       so the pattern check fails.
     - Whether each is a repeat is the owner's call. The results page lists both under "What waits", with "The same
       page as …" and "Not the same" buttons.
     - A yes records `repeat confirmed` in `issues/<issue>/decisions.jsonl`. Count then treats the grid as a repeat,
       and the counted folder goes out at the next count of that issue.

   All five now show under "What waits" on the results page, each with its thumbnail and a link to the count page.
3. **A reader's proposed correction often gives only a fragment as its "meant" text** (for example "Hirschfeld", or
   "label 24 as printed"), not the whole corrected clue. Classify then sees `other`, and the value waits for a person
   when a letter rule could have applied it.
4. **Readers split Title and Feature differently** (for example "The World's Most Ornery Crossword"). This shows up as
   header differences that go to a person. The audit's header items now measure it.
5. **A reader's choice of key isn't fed back as a recorded pairing.** When candidate keys go to the reader, the key it
   names should become the pairing record.
6. **Candidate text repeats** in reader tasks when one key is a candidate for several puzzles.
7. **The Feb repeat is counted twice:** a reprinted puzzle counts in both issues. This is the same kind of gap as the
   two "repeat unchecked" puzzles.
8. **Line-end hyphens:** the two readers judge a hyphen at a line break differently, and it is a common reason for a
   value to wait.
9. **The scan has no timer per stage.** The split above is rebuilt from `made` times. Each stage record should carry
   its own seconds and device. keyfit already does; the others don't.
10. **sqlite lock contention on the first scan attempt:** workers locked the stage store's database, and the scan had
    to be restarted.
11. **"Pencilwise" in Feature comes from the reading stage.** Both readers wrote `Feature: Pencilwise` for
    games1983-11-01-L050, so compare agreed and nothing waited. They followed READ.md, whose Feature line asks for
    "the name of the recurring feature or series it is printed under": a magazine section fits those words. Nothing
    checks Feature against the publication's own names. Count: **1 shipped puzzle** carries it (games1983-11-01c,
    i.e. L050); **none** of the 1977-82 shipped xd do (6 + 13 + 16 + 22 + 19 + 26 = 102 files). L050 is not remade
    in this PR (the owner lowered the fix to a follow-up).

## Follow-ups

- Write the xd v4 forms from readers and the edition (rebus, digits, symbols, circles, shading, Siamese Twins). This
  unholds 9 of the 11.
- Patch count's gates: numbers-fit on 06-L047 and 06-L048, and clues-text for Wynne's pair numbering (12-L053). Then
  re-count those issues only.
- After the owner's call on the two repeats, re-count 1983-04 and 1983-12 only.
- Count: a repeat is marked, not counted. This covers finding 7 and the "repeat unchecked" puzzles.
- Commit the audit's seed rule before the population exists. The seed is now derived from the population; a batch
  could also name its audit seed in `batches/<batch>.tsv` when it starts.
- Classify: rebuild the whole meant clue from a fragment before deciding the kind of correction.
- Record the reader's named key as a pairing.
- Add seconds and device to every stage record in the scan (xword-ocr).
- Fix the stage store's lock between scan workers.
- Printed-form features as clue annotations (the owner's suggestion, 2026-12-08). Readers record a feature of the
  printed form, and the transcription carries it as a clue annotation. The xd spec allows any annotation key on a
  clue, and the ^Easy lines are our precedent. The proof page shows it with the reading it came from.
  - Example: games1983-01-01-L030 A66 ECHO, clued "HELLO!... HELLO!... HELLO!... HELLO!". In print each HELLO! is
    smaller than the one before. Both readers noticed this but had nowhere to put it.
  - Call panel: a person can't add one there today. A call's note stays in calls.jsonl and shows with the call, but
    nothing carries it to the transcription. That needs a call kind, such as "printed form", that decide writes as the
    annotation.
- Trace the Difficulty header (owner's finding, 2026-12-08).
  - All 28 shipped games-1983 puzzles have Difficulty (★★★) "not traced". games1983-01-01-L040 is one example.
  - The stars are printed on the title line, and the title traces as a tight fit.
  - The fault is in blitz's trace request: `run/trace.py request()` leaves Difficulty out (`h != "Difficulty"`), so
    xword-ocr is never asked for it.
  - The fix: ask for it `within: header:Title`, as Author is asked within Byline. Where the stars aren't found there,
    record the title's box and say so.
- **High priority, before the next audit: the proof page's grid-compare tools in check mode** (the owner, 2026-12-10).
  Check mode shows our grid beside a crop of the printed solution, which is fine for a spot check but not a
  letter-by-letter one. The old proof page (src/blitz/proof.html) has three views of the answer key in
  `gridSection()` (about line 3245): "Side by side", "Our letters on the scan" (`.typedgrid.over`, our letters drawn
  on the scan) and "Blink" (`.blinking`, `@keyframes blink`, flipping between the two in place); the mode switch is
  near line 3495 and the CSS near lines 372-437. It places letters on a straightened key image (`answers.png`); check
  mode would place them by the trace's solution squares (trace.json `squares.solution.cells`). The owner also wants
  the overlay's transparency adjustable: proof.html has no slider for it, so that part is new.
- ~~A GAMES publication rule: section names are not features.~~ Done 2026-12-10 (the owner: "Fix L050, then
  publish"). decide applies the publication's `rules/run.json` `not_features`; GAMES lists Pencilwise. The rule sits
  in decide, the stage that makes the transcription from the readings, so it applies whatever the readers write.
  games1983-11-01-L050 was re-decided (Feature left out, with a provenance note) and re-shipped as games1983-11-01c.
  The audit's wrong mark stays scored: it records what shipped then. Other Feature values were looked at and left
  alone: "Centerpiece" (02-L058, marked right in the audit), "A Crossfact Puzzle" (09-L052, held) and "A puzzle
  sampler" (games1981-11-01-L020, waiting), each the owner's call to add. Still open: telling readers the section
  names in their task.
- GPU candidates: none under the 30-minute rule. The grid finder (11.9 min on the CPU) is the next one to move if it
  grows.

## Publish list (for the owner's approval; none of it is done)

The order matters: the audit goes live first, and the edition comes after it.

1. **The site files for R2.** The review's two preconditions, the redraw and the auditor fix, are both done.
   - Run `blitz puzzle site-files` for the 53 games-1983 puzzle folders (puzzle pages, crops, check mode), the results
     page's record (`results/games.json`) and the audit sample (`batches/games-1983.audit.json` and each drawn
     puzzle's `audit.json`).
   - Build the bundle from this redraw, so each `audit.json` matches the sample.
   - The owner can then mark the audit on the live site as oops6498.
2. **The docs/review/ build** with the slice 6 pages: check mode, the results page's audit section, and the
   counted-not-located list. The repeat buttons work only on the local server, like the other confirmations.
3. **Supabase:** no schema change in this slice. Audit marks use the calls table as slice 5 left it.
4. **The games-1983 edition, only after the audit is marked and the stop rules are scored.**
   - 28 puzzles in `edition/` and `xd/`. Their shipped.tsv rows stay held as `not-published` until then.
   - Scored 2026-12-10: no stop rule is met (the grid rule on a spot check). The edition waits for the owner.
   - If the audit trips a stop rule (any grid error, or the error bound clearly worse than 1 in 70), the edition is not
     published. The batch goes back per rethink.md "Stop and go back", and the 28 are re-shipped or withdrawn there.
5. **gxd:** nothing until the edition is published, and then through the gxd-downloader feed as before.
