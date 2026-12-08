# Rethink slice 5: ship and the edition from the puzzle folder, and the results page

Built 2026-12-07 for `design/rethink.md` §1, §2, §4, §5 and §7 row 5. PRs: EveryPuzzleProject/blitz#148,
EveryPuzzleProject/games#55, EveryPuzzleProject/xword-ocr#95 (none merged). Branches:

| Repo | Branch | What |
|---|---|---|
| blitz | `claude/rethink-slice5` | `run/ship.py`, `run/results.py`, `run/cli.py` (the puzzle commands, moved out of `cli.py`), the results page's run section, the puzzle page's ship line and audit marks, the site build and R2 bundle for both pages, `site/schema-10-audit-marks.sql`, formats, pin xword-ocr 1.0.1 |
| games | `claude/rethink-slice5` | `batches/games-1980-82-rethink.tsv` and its `.cost.tsv`, L050 read by the new run, six ships (xd/, edition/, provenance, shipped.tsv, pipeline/edition.json), `results/games.json` |
| xword-ocr | `claude/trace-layout-squares` | 1.0.1: trace's black-square check reads the 1.0 layout records (trace/3) |

**Nothing was published:**

- Nothing was written to the live database, no edition was pushed to the public site, and gxd was not touched.
- Everything was built and tested against the local server, its local stand-in for the calls table, and a local copy
  of the R2 layout served with a dummy database.
- The publish list is at the end. It waits for the owner's go-ahead.

## Ship from the folder

`blitz puzzle ship <folders>` (src/blitz/run/ship.py, ship/1; formats/puzzle-folder.md, "Shipping"):

1. It takes the site's calls in.
2. It reopens any shipped puzzle that has a new call on it. A `right` audit mark reopens nothing.
3. It runs decide again where calls came in.
4. It ships each ready folder.

A folder is ready when its state is `settled`, its decision is `ship`, the transcription is the one decide named, and
no input has changed since decide.

A ship touches only its own puzzle:

- `xd/<xdid>.xd`: the transcription, plus the headers the ship adds (Date, Source, Solution-Source). Each added header
  records where it came from.
- One line in `provenance.jsonl`. When the ship replaces an old-pipeline ship, the line carries `replaces`: the old row.
- That xdid's edition, its row in `shipped.tsv` and its entry in `pipeline/edition.json`. `edition.run` gained
  `only=`, and every other row and entry is carried over byte for byte.
- `puzzle.json` records `shipped` (and `ships` for earlier ones), the state `shipped`, and a log line.

Ship runs once: a folder whose transcription and xd are the ones it shipped comes back `unchanged`.

A call on a shipped puzzle puts it in `waiting` on that value, and its xd and edition stand meanwhile. The next ship
re-ships it under the same xdid and batch, remaking only that puzzle's xd and edition. Tests cover:

- the ship records
- a ship touching only its own puzzle
- a wait followed by a re-ship, with a misprint call corrected in the edition
- the xdid coming from the pins or from the other scan's twin
- audit marks

## The puzzles shipped (GAMES 1980-82, batch `games-1980-82-rethink`)

The batch holds the six slice-1 folders, 1981-07 L044, and 1982-05 L050. L050 was read in this slice: it is the
1.0-only page, below.

Its reading:

| Step | Model | Tokens | Seconds |
|---|---|---|---|
| Reader 1 | Opus | 175,262 | 254 |
| Reader 2 | Opus | 159,657 | 212 |
| Adjudicator | Opus | 72,366 | 17 |

- The two readers agreed on 1,010 of 1,011 values.
- The one difference was A73: the readers had "Ètre" against "Être", and the printed form is "Ètre". The
  adjudicator settled it from sight.
- 10 of 10 checks passed. Decide: ship, clean.

| Puzzle | xdid | Grade | How it shipped | Edition (shipped.tsv) |
|---|---|---|---|---|
| 1980-11 L045 | games1980-11-01c | clean | replaces the old pipeline's ship | published (batch games-1980-82, published 2026-12-01) |
| 1981-01 L030 | games1981-01-01 | clean | replaces the old ship | published (games-1980-82) |
| 1981-01 L048 | games1981-01-01f | clean | replaces the old ship | published (games-1980-82) |
| 1982-05 L050 | games1982-05-01d | clean | replaces the old ship; its xdid was found through the other scan's twin (count.json `twins`) | published (games-1980-82) |
| 1981-07 L044 | games1981-07-01e | clean | first ship | held: not-published (games-1980-82-rethink) |
| 1982-11 L040 | games1982-11-01 | clean | first ship | held: not-published (games-1980-82-rethink) |
| 1981-11 L020 | | | not shipped: held for shape (the gimmick puzzle) | |
| 1982-05 L044 | | | not shipped: waiting on D15, which has no box on the page | |

Decide said which puzzles ship; nothing else was shipped.

### xd diffs (old shipped xd against new)

The full diffs are in `design/rethink-slice5/xd-diffs/` (made by `xd_diffs.py`). **No grid square differs on any of
the four.**

| xdid | headers changed | main clues differ | other-set lines old / new | notes lines old / new |
|---|---|---|---|---|
| games1980-11-01c | Assembly, Difficulty, Solution, Text-Review, Title | 2 | 0 / 0 | 5 / 0 |
| games1981-01-01 | Assembly, Difficulty, Solution, Text-Review, Title | 0 | 0 / 0 | 8 / 0 |
| games1981-01-01f | Assembly, Clue-Source, Difficulty, Solution, Text-Review | 4 | 0 / 194 | 28 / 1 |
| games1982-05-01d | Assembly, Clue-Source, Difficulty, Feature, Solution, Source, Text-Review | 3 | 190 / 190 | 31 / 2 |

**Every puzzle:**
- The difficulty stars move from the Title to `Difficulty:`.
- The old pipeline's own headers (`Assembly`, `Solution: matched`, `Text-Review`, `Clue-Source`) and its notes
  blocks ("OCR review flags", the review's change list) are dropped. They are provenance, which belongs in
  `provenance.jsonl` and the folder (memory: what goes in gxd Notes), not in the xd.

**L045:** A25 and A41 change `. . .` to `...` (the readers' convention).

**L048:**
- The 194 Easier clue lines are added. The old ship had none: the clue-page failure slice 3 diagnosed.
- A17 gains its "___".
- D16 loses a period.
- D80 keeps "New,in" as printed.

**L050:**
- The run-on Feature is cut.
- A14 changes `/B` to `JB`, and D124 changes "ades" to "address".
- A73 changes to "Ètre", as printed.
- 10 Easier lines change.
- `Source` changes to the main scan's page, the grid page the run located. The old ship pointed at the other scan.

## The black-square fix (xword-ocr 1.0.1, trace/3)

**The change:**
- Before this fix, trace read the black squares from the 0.x `extract` record. A page with only 1.0 records got
  `loose` squares ("the grid's area divided evenly").
- trace now reads the 1.0 grid records first (the `answer-layout` and `layout` stage outputs in the store) and falls
  back to `extract`.
- Every square box names its stage and fingerprint.

**The proof:**
- On a copy of the L050 folder, 1.0.0 gave the grid `loose`. 1.0.1 gave it `tight` with 0 mismatches: "the grid finder
  (layout stage layout/10 6922dac39b6a)". The solution grid is tight from answer-layout.
- On the 7 earlier folders (14 pages), the cells and tightness match the extract-based results exactly.

**The regress numbers are unchanged:**
- clues: tight 3,009, loose 166, page 16
- grid 16, key 17, numbering 16

The regression set does not trace squares, so it shows only that nothing else moved. The L050 run and the 14-page
comparison are the proof of the fix. blitz pins `XWORD_OCR = "1.0.1"`, and v1.0.1 is tagged after the xword-ocr PR
merges.

## The results page

`/review/results/` gains a run section above the harvest's. It draws `results/<pub>.json` (`blitz puzzle results`,
run-results/1; formats/batch.md) as recorded. Per batch it shows:

- what the batch's issues printed, and the batch's puzzles by state: shipped by grade, waiting (and which were shipped
  before a call reopened them), held by reason
- accuracy from the audited sample ("no audit yet" until someone checks)
- the edition's publish state, and the batches the re-shipped puzzles belong to
- the cost line, with tokens, hours, owner messages and $: in total, and per shipped puzzle
- what waits for a person, each line opening its call (`?p=<pid>&v=<value>`)
- the puzzles

There is also an over-time table across batches.

GAMES batch `games-1980-82-rethink`, as recorded:

> 8 puzzles: 6 shipped (6 clean), 1 waiting, 1 held, $5.41 and 14,063,914 tokens per shipped puzzle.

| Cost line | Tokens | Hours | $ |
|---|---|---|---|
| Readers and adjudicator (22 readings, extras included) | 2,524,882 | 0.92 | 3.41 |
| Harvest map, its share | 348,604 | 0.07 | 0.47 |
| Operating session (this one; 0 owner messages) | 81,509,996 | 2.7 | 28.60 |
| **All** | 84,383,482 | 3.69 | 32.48 |

**Accuracy** comes from audit marks. In check mode, the puzzle page now has **Right** and **Wrong** on every value.
Both are recorded with `via: check`. A `right` mark settles, waits on and changes nothing, and is never the standing
call on a value. The results page counts the latest mark per value, from people only. A local test's marks count for
nothing, and neither do an agent's.

**Publishing an edition:**
- The owner's **Publish the edition** button shows on the site only to a member of `edition_publishers`, as on the
  batch page. It writes `edition_publish`, and the next `ship` takes the mark in.
- On the local server the page shows the mark as recorded, with no button.

**Site mode:**
- The page reads `results/index.json` and the files it names from R2.
- The local server's confirm buttons are hidden.
- Count-page links become plain text, since the count page exists only on the local server.

**What was checked:**
- On the local server over the games branch.
- As the built site page (`site.build` into a scratch folder) over a local copy of the R2 layout. Both the results
  page and the puzzle page (opening the call on 1982-05 L044 D15) loaded from it.
- Calls end to end, on a scratch copy of the games repo:
  1. A right mark and a wrong mark were made in check mode on the local server, with `via: check` in the local rows.
  2. `ship` took them in. The right mark reopened nothing.
  3. The local-test wrong mark reopened the puzzle. Decide shipped it again, `unchanged`, because a local test's mark
     settles and holds nothing.
- The person path (wait, then re-ship) is covered by the unit tests, with `supabase:test` rows.

## The module sort (§5)

**Moved:** `cli.py`'s puzzle commands go to `run/cli.py`: `add_parser` and `main`, now with `ship` and `results`.
`cli.py` keeps a 3-line delegate: −109 lines there, +204 in `run/cli.py`.

Not moved, and why:

| Module | Lines | Sorted as | Why |
|---|---|---|---|
| `cli.py` | 1,097 → ~990 | kept, as the one entry point | Its other commands are the old pipeline's (packets, review, import, site-publish, header review) and stay until those are retired. |
| `formats.py` | 1,243 | kept | `check-format` covers every handoff, the puzzle folder included (`check_puzzle_folder`; ship's tests use it). Its proof-packet checks are frozen with the packets. |
| `headers.py` | 207 | kept | The header review (#136) stays, per §5. |
| `packet.py` | 628 | frozen for old puzzles | It reads proof packets. `run/locate.py` still uses `from_packet` to place the old run's puzzles. |
| `handread.py` | 497 | frozen | It makes proof packets from hand reads. The new run's blind readers replace that path. |
| `crops.py` | 197 | frozen | Packet crops and contact sheets for the old reviewers. The new pages crop from trace's boxes. |

Freezing changes no code. Splitting the frozen modules out of the package is left until the old pipeline's last
batch ships, so that working code is not moved twice.

## The publish list (waits for the owner's go-ahead)

1. **Pages** (GitHub Pages, from `blitz site-build` committed to `docs/review/`):
   - `docs/review/puzzle/` (index.html, xd.js): new on the site
   - `docs/review/results/` (index.html): new
   - The other review pages are rebuilt by the same command, unchanged.
2. **Database** (Supabase, run once each in the SQL editor):
   - `site/schema-9-calls.sql`: the `calls` table. It is from slice 2, and this check did not confirm whether it is
     already run.
   - `site/schema-10-audit-marks.sql`: `via` and `right` on `calls`.
   - `edition_publish` and `edition_publishers` (schema-8) are already live.
3. **R2 files**: `blitz puzzle site-files <folders> --out <dir> --harvest ../games`, with `<dir>` uploaded to the
   bucket's root.
   - `puzzles/`: 22 folders, with their 46 page images and `index.json` (217 files, 62 MB). Approved 2026-12-07:
     8 + 14, not all 287.
     - The 8 batch folders: games1980-11-01-L045, games1981-01-01-L030, games1981-01-01-L048,
       games1981-07-01-L044, games1981-11-01-L020, games1982-05-01-L044, games1982-05-01-L050,
       games1982-11-01-L040.
     - The 14 folders the harvest results' "what waits" lists link to: games1980-01-01-L022, games1980-03-01-L046,
       games1980-09-01-L050, games1980-11-01-L064, games1980-11-01-L066, games1981-03-01-L032,
       games1982-01-01-L002, games1982-03-01-L044, games1982-09-01-L034, games1982-09-01-L050,
       games1982-09-01-L063, games1982-10-01-L032, games1982-10-01-L052, games1982-12-01-L062.
     - An earlier draft said 13: that was a miscount.
     - The page's tables and details name about 110 more puzzles. On the site, a puzzle whose folder is not in
       `puzzles/index.json` is named, not linked.
     - Checked as the built site page over this exact bundle: 22 links, none broken, and no count-page links.
   - `results/`: games.json, harvest-games.json and index.json (3 files, 61 KB).
4. **Editions** (games repo, on merge):
   - Batch `games-1980-82`, already published: games1980-11-01c, games1981-01-01, games1981-01-01f and
     games1982-05-01d. Their editions change on merge, and their manifest rows stay `published`.
   - Batch `games-1980-82-rethink`: games1981-07-01e and games1982-11-01. They stay held as `not-published` until the
     owner publishes that batch's edition (the button on the results page or the batch page).
5. **gxd**: nothing.

## Wall clock and tokens

| What | Wall clock | Tokens | $ |
|---|---|---|---|
| This session (22:52Z to about 01:45Z) | about 2.9 h | 81.5 M (79.85 M cache read, 1.37 M cache write, 0.29 M output) | about $28.60 |
| L050 readers | about 4 min (in parallel) | 334,919 | |
| L050 adjudicator | 17 s | 72,366 | |

Ship itself takes about 1 s per puzzle. `results` takes under 2 s, and `site-files` 7 s for 8 folders.

## Code churn

| Repo | Churn |
|---|---|
| blitz | 21 files, +1,932 / −160 against main, before this report and the final commit. New: ship.py (~300), results.py (~260), run/cli.py (204), tests (6 tests), formats/batch.md, schema-10. |
| xword-ocr | 6 files, +144 / −19 |
| games | data: 6 puzzle folders, the L050 folder with its readings, edition/, xd/, provenance, shipped.tsv, pipeline/edition.json, batches, results |

## Architecture issues found

1. **The batch of a re-shipped puzzle.** A re-ship keeps the batch it first shipped in, so the four replacements are
   published at once on merge, under batch games-1980-82's old publish mark. The results page shows this
   ("re-shipped puzzles keep the batch they first shipped in"). If the owner wants a re-ship to wait for a fresh
   publish, that needs a rule. Today no such rule exists.
2. **The blitz stamp of these ships ends in `.dirty`.** The ships ran from an uncommitted tree (`blitz
   0.1.0+g06a17d8.dirty`). Ship runs once, so committing the code does not restamp them. Either accept this for the
   slice, or add a `--restamp`.
3. **The whole-publication line leaves out operating costs.** Cost rows are per batch, so the whole-publication line
   ($3.29 per shipped) counts only the model and map costs. Operating cost needs a publication-level file, or the
   whole line should sum the batches.
4. **The blended rate misprices operating sessions.** The blend ($1.35/M) suits agent readers, but an operating
   session is 98% cache reads: the blend would say $110, while the token kinds say $28.60. The cost file's `dollars`
   column now stands where it is given, and readers' rows still take the blend. Recording token kinds per reading
   would remove the estimate.
5. **The Source header can change on a re-ship.** The ship's Source header is the run's grid page. Where the old ship
   chose the other scan (L050), the re-ship changes it. Both scans are true. Should a re-ship keep the old Source?
6. **Extra readings count in the cost.** The cost line counts every reading in a folder, including the earlier
   slices' extra readings (22 for 8 puzzles). That is the true cost, but it is not the cost of one reading pass.
7. **Local-test marks.** A local test's `wrong` still sends a shipped puzzle through reopen and decide, and it comes
   back `unchanged`. That is harmless, but it is noise in the log.
8. **The puzzle list's labels.** The puzzle page's list says "passes every rule: ships" for every located or out
   puzzle: it draws a decision those puzzles never had. Seen while testing, not fixed (out of scope).

## What works and what doesn't

**Works:**
- One puzzle ships alone, and its edition and manifest row are remade without touching the other 117.
- Re-ships keep their xdids. The pins and the twin found every old id.
- Calls reopen a puzzle and re-ship it.
- The results page is a pure view, on the local server and as a site page.
- The 1.0-only page traced tight.

**Doesn't yet:**
- No audit has been done, so accuracy reads "no audit yet".
- The publish button is untested against a real database: it needs the owner's account on staging or live.
- Neither page is on the site.
- 1982-05 L044 still waits on D15, which trace cannot box (the down-list-start failure, memory: down-list-start
  diagnosis).
- 1981-11 L020 is held for shape. That is right: it is a gimmick puzzle.
