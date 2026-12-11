# The run driver: a script drives the run, not a chat (2026-12-11)

The owner approved this slice ("Yes, cut it first"). In GAMES 1983-85, a long chat session drove each year. It
launched and waited on the map agents, the readers and the adjudicators, and ran every step in between. That session
cost $12.97 of 1985's recorded $29.64, about $0.50 per shipped puzzle. 1985 also sat idle for 20 hours, waiting on an
agent's usage notice that had already arrived.

**What changed: who drives, not what is decided.** `blitz drive` runs an issue range from one command:

```bash
uv run blitz drive ~/Projects/games --issues 1986-01-01 1986-02-01 --batch games-1986 \
  --xword-ocr ~/Projects/xword-ocr-v1.0.1 --device cuda --stages harvest map pair batch read settle adjudicate ship results
```

- **Model tasks run as separate headless runs.** Each map agent, reader and adjudicator is its own `claude -p` process
  on the subscription. It gets the same prompt the 1985 session gave its agent, word for word, and runs on Opus 5.5 at
  medium effort (the effort those agents ran at), 20 at a time. The rules (READ.md, ADJUDICATE.md, MAP.md) and the task
  folders are unchanged, and the readers stay blind: a run gets no settings, CLAUDE.md, memory or MCP server, and only
  the file tools. The second reading stays.
- **The driver waits on those processes itself.** No chat notification is involved, so nothing can hang on a missed
  one. A task that fails or times out (30 minutes) is tried again twice, after a pause. If it still fails, it is
  listed as an exception, and the rest of the drive goes on.
- **Everything else runs as code**, by the same functions the run's own commands call: scan, pages, map-task,
  map-collect, count, pair, the batch file, collect, compare, trace, checks, decide, adjudicate's prepare and collect,
  ship and results.
- **It resumes from disk.** A stage runs only where its output is missing or its inputs changed. An issue mapped from
  its current pages.json is not mapped again. A puzzle with two readings is not read again. A decided puzzle is not
  decided again. A model task whose run succeeded (recorded in its folder's `.claude-run.json`) is collected, not run
  again. A drive stopped halfway is started again with the same command.
- **A session is needed only** to start it, to read its summary (`runs/drive/<batch>-<time>.json` and the log), and
  for its exceptions: a failed task, a refused collect, a stage that stopped.

## What it records

Each model task's usage by kind (input, output, cache read, cache write) and its dollars, as `claude -p` reports
them, go into the record its collect step writes: `readings/<n>.json`, `map.json`, and compare.json's
`adjudication`. They sit beside `tokens` and `seconds`, and every attempt is counted. The results page uses those
dollars where they are recorded. Old records keep the blend, so old batches' figures are unchanged (checked: 1980-82,
1983, 1984 and 1985 give the same dollars as before). The driver adds one row to the batch's cost file: operating, 0
tokens, $0, its wall clock as hours, by "blitz drive (script, no model)".

Where a dollar figure is not whole, the page says so. A batch's cost line counts its model tasks with measured dollars
("measured for 28 of 28"). When any are unmeasured, the line is marked **a floor**, and the over-time table puts ≥
before those dollars. That covers 1983-85, whose tokens are the agents' last context sizes, and any attempt that
timed out or crashed: claude -p gives no report then, so the attempt is kept with `usage: null` and the reason why.

Before each attempt, a task's earlier answer files (out.xd, doubts.tsv, notes.md; answers.tsv; map.json, done.txt)
are moved into `attempts/<n>/`. A success then means this attempt wrote them.

The drive names only issues with no shipped puzzle to `harvest pages`. Re-driving an issue to settle a waiting
puzzle never rewrites a shipped issue's pages. Two later steps do reach a named shipped issue (blitz#165):
- **map-task** is made for every named issue, since a task touches only the run folder. A map shown other pages than
  a task shows now is mapped again, and the issue counted again.
- **pair** runs on every issue counted again, shipped or not, so a re-located puzzle keeps its answer key. Pair
  writes folders in state located, counted or held, never one already read and decided past those. **A held folder
  is re-paired too.** If its pages change (a key found or lost), its readings no longer match its pages and it is
  read again: a re-pair can spend on held puzzles.

So naming a published year to the drive can re-map, re-count, re-pair and re-read it. That needs the PM's go-ahead. A waiting puzzle whose printed title and
grid size match a puzzle shipped from the same issue is listed as an exception ("copy?"), so no one answers calls for
a second count of it until harvest matches copies across scans.

## Finding: 1983-85 recorded about a fifth of what their agents used

The `tokens` that 1983-85 recorded for each agent came from the Agent tool's usage notice. That number is the agent's
**last context size, not its whole use**. One 1985 reader was recorded as 98,280 tokens, but its transcript sums to
837,415: 768,689 cache reads, 62,854 cache writes, 5,850 output. The results page then priced the smaller number at
the blended $1.35/M. Re-priced from the subagent transcripts at Opus 5.5 list prices ($4 in, $20 out, $5 cache write,
$0.20 cache read):

| GAMES 1985 | Recorded | From the transcripts |
|---|---|---|
| 88 readings | $13.19 | **$81.85** ($0.93 a reading; 141M tokens) |
| 13 map agents | $2.98 | **$18.51** ($1.42 an issue) |
| 5 adjudicators | $0.50 | $1.32 |
| The driving session | $12.97 | $12.97 (this row was priced by kind) |
| **Total, per shipped (26)** | $29.64, **$1.14** | **$114.65, $4.41** |

1984 is alike: readers $82.90, not $13.57; map $17.37, not $2.75. The old records are left as they are (no
back-fill). From this slice on, a task's dollars are measured.

## Proof 1: the same decisions from the same inputs

All 44 GAMES 1985 puzzles that had two readings were copied into a scratch worktree of the games repo (merged 1985,
8f37b51) and reset to `read`: compare, trace, checks, transcription and calls were removed and the decision dropped.
`blitz drive --stages settle adjudicate` then ran them. The five adjudicators were replayed from the 1985 run's own
answers.tsv files, so their inputs were the same and no model ran.

**44 of 44 came out the same:** state, decision, grade, waits, holds, the values settled by the model, the
transcription's text and the calls. The 26 shipped puzzles settled again, the 13 waiting and the 5 held kept their
reasons, and there were no exceptions. It took 1.8 minutes, with trace run again by the pinned xword-ocr 1.0.1.

## Proof 2: GAMES 1986-01 and -02, from one command

The rows for both scans of each issue were added to sources.tsv (archive.org), then this ran:

    blitz drive ~/Projects/games-1986-drive --issues 1986-01-01 1986-02-01 --batch games-1986
      --stages harvest map pair batch read settle adjudicate ship results --xword-ocr ~/Projects/xword-ocr-v1.0.1 --device cuda

| Stage | Wall clock | What |
|---|---|---|
| scan | 8 min | 4 scans fetched and read by the page tools; archive.org timed out on 3 leaves |
| (stop, fix, restart) | 1 min | the drive was stopped before any model ran, so it could fetch the 3 leaves again (below); the restart resumed |
| scan again, pages, map-task | 1.5 min | the 3 leaves fetched (29 s) |
| map | 5 min | 2 map agents at once: $1.34 and $4.00 |
| count, pair | 0.4 min | 15 crosswords in scope, 15 keys paired (21 fits on the GPU in 20 s) |
| read | 10 min | 28 readers, 20 at a time: no failure, no retry |
| settle, adjudicate | 1 min | 2 adjudicators ($0.03, $0.05) |
| ship, results | 0.3 min | 4 shipped; 1 refused (a duplicate, below) |

**About 27 minutes of drive time**, unattended. Run again, the same command took 12 seconds. It launched nothing and
decided nothing again, and it listed the one exception (the refused ship).

**Found and fixed during the run:**
- `scan` never redoes a scan it has done, so a leaf whose download timed out stayed missing. 1985 met the same thing
  and ran the scan again by hand. The driver now runs `scan --force` on those issues (twice at most; the stage cache
  keeps the pages already done), then lists any leaf still missing as an exception and goes on.
- A puzzle `ship` refused was only a line in the log. It is now an exception in the summary.

**Found, not fixed (harvest): most crosswords were counted twice, once per scan.** The pairs are Parking Spaces, His
and Hers, both World's Most Ornery, Something's Brewing and Hi-Ho Pentomino. So the 15 in scope are about 9 distinct
puzzles, and 12 of the 28 readings were of a second copy.

- **Why:** the backup scans' folio map goes wrong partway through each issue. For example, games-71 leaf 30 is read
  as folio 6, where the main scan's grid pages are folios 25-31. `harvest pages` marks a grid of the second scan as a
  duplicate only on the same folio, so these twins were never matched. The main scans' finder also missed the 21x21
  and 25x25 grids, which only the backup scan has.
- **The shipped output is still right:** 4 distinct puzzles shipped. The fifth was the same puzzle as one already
  shipped, and ship's id guard refused it.
- **The fix** belongs in `harvest pages`: match large grids of the second scan by black-square pattern alone, when
  folios disagree. It is a follow-up.

## The cost, before and after

| | GAMES 1985 (recorded) | GAMES 1985 (from transcripts) | GAMES 1986-01/02 (blitz drive, measured) |
|---|---|---|---|
| Driver | $12.97 (a chat session, 42.9M tokens) | $12.97 | **$0.00** (a script; no model) |
| **Driver per shipped** | **$0.50** | $0.50 | **$0.00** |
| Map agents | $2.98 | $18.51 ($1.42 an issue) | $5.34 ($2.67 an issue) |
| Readers | $13.19 | $81.85 ($0.93 a reading) | $16.57 ($0.59 a reading) |
| Adjudicators | $0.50 | $1.32 | $0.09 |
| Total | $29.64 | $114.65 | $22.00 |
| Shipped / in scope | 26 / 52 | 26 / 52 | 4 / 15 (about 9 distinct) |
| **Total per shipped** | **$1.14** | **$4.41** | **$5.50** |
| Total per in-scope puzzle | $0.57 | $2.20 | $1.47 |
| Wall clock | about 50 min, plus 20 h idle waiting on a notice | | about 27 min for 2 issues; nothing waits on a notice |

- **The driver target is met.** The driver costs nothing in model use, against $0.50 per shipped puzzle. A person or
  session still starts the command and reads its summary. That is a few turns, not measured here; even at $0.50 a
  drive it is $0.02 per shipped over a year of about 25.
- **Total per shipped is not comparable on this slice.** It has 4 shipped of 15, and the duplicate count inflates it.
  Per in-scope puzzle, it is $1.47 against 1985's true $2.20.
- **A reading costs $0.59 here, against $0.93 in 1985.** The headless reader starts with a small context: no settings,
  CLAUDE.md, memory or MCP tool schemas, which every turn re-read in a session's subagent. The puzzles differ, so this
  is not a controlled comparison.
- **The owner's scale target, about $10 per 100 puzzles, is far off.** The model tasks alone cost about $1.50 per
  in-scope puzzle.

## Where the remaining dollars go, and next steps (not done here)

On this slice: readers 75% ($16.57), map agents 24% ($5.34), adjudication under 1% ($0.09).

1. **Count each puzzle once** (harvest pages, above). It would have saved 12 of 28 readings here, about $7, and holds
   and waits that are only second copies.
2. **Readers** are most of the cost. Each candidate needs an agreement measurement before it is used, and the driver
   makes that cheap: replay the 1985 puzzles with the new reader and compare decisions, as in proof 1. The candidates:
   - a cheaper second reader (rethink.md decision 2: Sonnet 5.5 at half the price);
   - effort `low` on small grids;
   - giving the reader the puzzle's area cropped at full resolution, rather than whole pages;
   - one reading of a pattern-matched duplicate, not two.
3. **Map agents** cost $1.34 to $4.00 an issue (69 page images for 1986-02). The candidates:
   - show fewer pages, or pages at lower resolution;
   - map only the grids whose links code could not settle;
   - measure a cheaper model against slice 3's truth sets.
4. **Prefetch the leaves 8 at a time**, as the 1985 session did by hand. The scan's own fetch took 8 minutes for 4
   scans.

## Follow-ups from the re-run on issue-pages/5 (blitz#164)

- **games1986-01-01-L048, "The World's Most Ornery Crossword" (January), held; the first run shipped its backup copy.**
  - **Where its clues are:** it is a 25x25 printed over three pages, and its Hard Across clues are on main leaf 46, two leaves before the grid.
  - **Why the map task lacks that page:** a map task gets the pages either side of a grid only when the grid is empty, plus one leaf either side of a "continued" line.
  - **Why this copy is affected:** a previous owner's answers in it make the finder call it filled, so its map task never had leaf 46.
  - **Next fix:** give a map task the pages a "(Continued)" title chain reaches, two leaves out for a big grid. Then re-map the issue and re-read this puzzle.
- **A reading task is reused by puzzle id** (`read/<batch>-tasks.tsv`) without checking it was prepared from the current puzzle. The 1986 re-run set the old run's folders aside by hand. The task list should record the puzzle's fingerprint.
- **A blank-and-filled pair within 3 leaves still chains with no anchor.** Suppose a puzzle's answer is printed within 3 pages of it, and the main scan lacks the puzzle's leaf. Then the puzzle could still be taken for a copy of its key. No such case is known in GAMES, where keys are printed at the back. Needing an anchor for every blank-and-filled pair would close it.
- **Blockless or barred grids never align** between scans (they have fewer than 8 black squares). The drive's `copies()` lists a waiting copy of a shipped puzzle, and count could flag two in-scope grids from different scans with the same size and title.

## How a run goes now

1. Add the issues' scans to sources.tsv.
2. Run `blitz drive <repo> --issues ... --batch <name>`, with `--stages ... ship results` to ship. Run it again after
   any stop; it resumes.
3. Read its summary (`runs/drive/<batch>-<time>.json`, the last lines of `runs/drive/<batch>.log`) and its exceptions.
4. The batch's results page has the counts and the cost. The cost file has the driver's own row.
5. After the merge, site-upload the year from main, covering **every in-scope folder of the batch**
   (`batches/<name>.tsv`), not only the shipped ones, so the waiting puzzles' call pages work. That means
   `blitz puzzle site-files <the batch's puzzle folders> --out <dir> --harvest <repo>`, then `blitz puzzle
   site-upload <dir> --dry-run` against the live bucket, then the same without `--dry-run`. Check that
   `puzzles/index.json` only grows and keeps every earlier entry (it shrinks only by a deliberate `--drop`). 1985
   and 1986 went up this way (2026-12-11: 182 to 242 entries); 1983 and 1984 went up before this step was written.

The publish and the audit draw stay the owner's and the PM's, as before.
