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

**Redone after the review** (games b5d2ebb). The branch's first ships were undone: xd/, edition/, provenance.jsonl,
shipped.tsv and pipeline/edition.json went back to e74fc0e, and each folder's `shipped` record came off, with a log
line. Then the eight folders were decided again (decide/4) and shipped by blitz 80d1ba0, from a clean tree. Same
xdids, same states. What changed:

- **Proof links.** Every shipped.tsv row links the puzzle page, `https://blitz.xwordapp.com/review/puzzle/?p=<pid>`.
  `edition.run` now takes the provenance row's own `proof_url`; before, it rebuilt the old proof page's link.
- **No provenance notes in the xd** (below).
- **Misprints are recorded.** decide/4 turns a reader's suspected misprint into a proposed correction
  (`decision.misprints_proposed`). A proposal comes from a "misprint?" doubt, or from a reader saying a space is
  missing, on a value that ships as printed. Ship hands each one to the edition as a correction of kind "proposed by a
  reader". The xd keeps the print, and the edition applies the correction with a note. A person's call on the value
  stands instead. There are five:

  | Puzzle | Value | Printed | Edition |
  |---|---|---|---|
  | 1981-01 L048 | D80 | New,in | New, in |
  | 1981-07 L044 | A90 | "timid' | "timid" |
  | 1981-07 L044 | A131 | Chèvalier | Chevalier |
  | 1981-07 L044 | D127 ^Easier | ___nunc | ___ nunc |
  | 1982-05 L050 | A73 | Ètre | Être |

  One spacing doubt is not a proposal: D1 ^Easier "spacing of printed dots". The reader was unsure how the dots were
  spaced; nobody said a space was missing.
- **The stamp** is `blitz 0.1.0+g80d1ba0`, a commit on blitz#148. `blitz puzzle ship` now refuses an uncommitted blitz
  checkout (`--allow-dirty` is for tests). Trace's stamp in these folders stays `xword-ocr==1.0.1+gd82f708`: the
  folders were traced before v1.0.1 was tagged, and trace was not re-run.

### xd diffs (old shipped xd against new)

The full diffs are in `design/rethink-slice5/xd-diffs/` (made by `xd_diffs.py`). **No grid square differs on any of
the four.**

| xdid | headers changed | main clues differ | other-set lines old / new | notes lines old / new |
|---|---|---|---|---|
| games1980-11-01c | Assembly, Difficulty, Solution, Text-Review, Title | 2 | 0 / 0 | 5 / 0 |
| games1981-01-01 | Assembly, Difficulty, Solution, Text-Review, Title | 0 | 0 / 0 | 8 / 0 |
| games1981-01-01f | Assembly, Clue-Source, Difficulty, Solution, Text-Review | 4 | 0 / 194 | 28 / 0 |
| games1982-05-01d | Assembly, Clue-Source, Difficulty, Feature, Solution, Source, Text-Review | 3 | 190 / 190 | 31 / 0 |

**Every puzzle:**
- The difficulty stars move from the Title to `Difficulty:`.
- The old pipeline's own headers (`Assembly`, `Solution: matched`, `Text-Review`, `Clue-Source`) and its notes
  blocks ("OCR review flags", the review's change list) are dropped. They are provenance, which belongs in
  `provenance.jsonl` and the folder (memory: what goes in gxd Notes), not in the xd.
- So are decide's own notes ("Solved, not read", "Settled by a model, from sight", and the rest): since the review,
  ship keeps them out of the xd (`ship.PROVENANCE_NOTES`). They stay in the transcription, `provenance.jsonl`
  (`decision`) and the puzzle page's badges.
- The old xds of L048 and L050 also carried "Printed with puzzle" blocks ("FOLD THIS PAGE...", how to use the two clue
  sets). Those were printed instructions, not provenance, and are lost here: the readers do not transcribe a puzzle's
  printed notes, and the transcription has no place for them. The edition's Notes rule (intro, instructions) would
  keep them if they were read. A follow-up: the readers' rules should transcribe printed instructions as notes.

**L045:** A25 and A41 change `. . .` to `...` (the readers' convention).

**L048:**
- The 194 Easier clue lines are added. The old ship had none: the clue-page failure slice 3 diagnosed.
- A17 gains its "___".
- D16 loses a period.
- D80 keeps "New,in" as printed in the xd. The edition corrects it to "New, in", with a note: a missing space, which
  reader 1 recorded ("no visible space after comma").

**L050:**
- The run-on Feature is cut.
- A14 changes `/B` to `JB`, and D124 changes "ades" to "address".
- A73 changes to "Ètre", as printed, in the xd. The edition corrects it to "Être", with a note (reader 1's doubt:
  "misprint? grave accent printed on the E").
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

> 8 puzzles: 6 shipped (6 clean), 1 waiting, 1 held, $0.65 and 478,914 tokens per shipped puzzle.

Since the review, a cost row has a `kind`: `operating` or `development`. The session that built slice 5 is
development. It shows on a line of its own and stays out of the totals and the per-puzzle figures, which before the
review read $5.41 per shipped puzzle. The model's and the map's hours are now recorded in `results/games.json`; the page
no longer works them out from seconds.

| Cost line | Tokens | Hours | $ |
|---|---|---|---|
| Readers and adjudicator (22 readings, extras included) | 2,524,882 | 0.92 | 3.41 |
| Harvest map, its share | 348,604 | 0.07 | 0.47 |
| **All, the batch's running cost** | 2,873,486 | 0.99 | 3.88 |
| Development, apart: the session that built slice 5 (0 owner messages) | 81,509,996 | 2.7 | 28.60 |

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
2. **Database** (Supabase, in the SQL editor, in this order; both scripts are safe to run again):
   1. `select to_regclass('public.calls');`. If it returns null, run `site/schema-9-calls.sql` (the `calls` table, from
      slice 2) first.
   2. `site/schema-10-audit-marks.sql`: `via` and `right` on `calls`. It alters `calls`, so it fails if schema-9 has
      not run.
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
     games1982-05-01d. Their editions change on merge, and their manifest rows stay `published`. Their `proof_url`
     and `page_url` move from the old proof page (`/review/?p=<old packet id>`) to the puzzle page
     (`/review/puzzle/?p=<pid>`), so publishing the R2 `puzzles/` folders comes first, or with the merge.
   - Two of those editions now carry misprint corrections with notes: games1981-01-01f (D80) and games1982-05-01d
     (A73).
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
| blitz | 21 files, +1,932 / −160 against main before the review; the review fixes added about +250 / −30. New: ship.py (~300), results.py (~260), run/cli.py (204), tests (6 tests), formats/batch.md, schema-10. |
| xword-ocr | 6 files, +144 / −19, and the review's fallback and RELEASES fix (+30 / −5) |
| games | data: 6 puzzle folders, the L050 folder with its readings, edition/, xd/, provenance, shipped.tsv, pipeline/edition.json, batches, results |

## Architecture issues found

1. **The batch of a re-shipped puzzle.** A re-ship keeps the batch it first shipped in, so the four replacements are
   published at once on merge, under batch games-1980-82's old publish mark. The results page shows this
   ("re-shipped puzzles keep the batch they first shipped in"). If the owner wants a re-ship to wait for a fresh
   publish, that needs a rule. Today no such rule exists.
2. **The blitz stamp ended in `.dirty`.** The first ships ran from an uncommitted tree. Fixed after the review: ship
   refuses a dirty tree, and the six were re-shipped from 80d1ba0.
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
8. **Printed instructions are lost.** The readers don't transcribe a puzzle's printed instructions ("FOLD THIS
   PAGE..."), so neither the xd nor the edition has them, where the old pipeline's did. This needs a READ.md rule.
9. **Misprint proposals rest on the readers' words.** A proposal needs a doubt that says "misprint" or says a space is
   missing. A reader who reads a misprint silently, or "corrects" it while reading (readers 2 and 3 wrote "New, in"),
   is caught only when the two readings differ. The edition applies a reader's proposal without a person; a person's
   call stands instead. The owner may want a person to confirm each one.
10. **The puzzle list's labels.** The puzzle page's list says "passes every rule: ships" for every located or out
   puzzle: it draws a decision those puzzles never had. Seen while testing, not fixed (out of scope).

## What works and what doesn't

**Works:**
- One puzzle ships alone, and its edition and manifest row are remade without touching the other 117.
- Re-ships keep their xdids. The pins and the twin found every old id.
- Calls reopen a puzzle and re-ship it.
- The results page is a pure view, on the local server and as a site page.
- After the review, the manifest links the puzzle page, the xd carries only the puzzle, and readers' misprints become
  edition corrections with notes.
- The 1.0-only page traced tight.

**Doesn't yet:**
- No audit has been done, so accuracy reads "no audit yet".
- The publish button is untested against a real database: it needs the owner's account on staging or live.
- Neither page is on the site.
- 1982-05 L044 still waits on D15, which trace cannot box (the down-list-start failure, memory: down-list-start
  diagnosis).
- 1981-11 L020 is held for shape. That is right: it is a gimmick puzzle.

## Follow-ups

1. **Only accent, quote-mark, spacing and letter proposals apply on their own** (the reviewer's should-fix,
   accepted 2026-12-08, and widened to letters by the owner the same day). Today decide/4 hands every reader's misprint proposal to the edition, and the edition applies it
   unless a person's call stands on the value. The rule to build:
   - **Applies on its own** only if the printed and meant forms are equal, compared case-sensitively, after three
     steps:
     1. Drop accents: NFKD, then remove the combining marks.
     2. Fold quote marks (`'` `"` `‘` `’` `“` `”`) to one form.
     3. Add whitespace to the printed form, never remove it: the meant form may have whitespace where the printed
        form has none, and nothing else.
   - **Letter changes also apply, with a note** (the owner's decision, 2026-12-08). The question was whether a
     reader's proposed letter correction should ever publish without a person confirming it; the owner answered
     "Yes, with a note". So a proposal that differs only in letters, after the three steps, applies too.
     - The edition's note says that a reader proposed the correction and that no person confirmed it.
     - It is listed on the results page apart from the accent and spacing fixes, so a person can find it and undo it
       with a reading call that keeps the print.
     - The decision covers letters only. Blanks, apostrophes, hyphens, periods, commas and case changes still wait,
       since they are where puns and wordplay live (the 10-12 Judge audit).
   - **Waits for a person:** anything else. That includes a blank (`___`), an apostrophe, a hyphen, a period, a
     comma, or a case change. The puzzle waits on that value until a person makes a misprint call, or a
     reading call to keep the print. On the results page, it is listed under "What waits for a person", and its
     link opens the call with the proposal shown.
   - The rule as test cases (printed → meant). All five current proposals are in the first list; each case was
     checked against the three steps above.

     | Applies on its own | Why |
     |---|---|
     | A73 `Ètre` → `Être` | an accent |
     | A131 `Chèvalier` → `Chevalier` | an accent |
     | A90 `"timid'` → `"timid"` | a quote mark |
     | D80 `New,in` → `New, in` | a space added |
     | D127 ^Easier `___nunc` → `___ nunc` | a space added |

     | Waits for a person | Why |
     |---|---|
     | `Summit` → `___ Summit` | a blank added |
     | `its` → `it's` | an apostrophe |
     | `recover` → `re-cover` | a hyphen |
     | `etc` → `etc.` | a period |
     | `New in` → `New, in` | a comma |
     | `may` → `May` | a case change |
     | `New, in` → `New,in` | a space removed |

     | Applies, with an unconfirmed note | Why |
     |---|---|
     | `Felin` → `Feline` | a letter (owner, 2026-12-08) |
2. **The readers transcribe printed instructions** ("FOLD THIS PAGE...", how to use the two clue sets) as notes, so
   the edition's Notes rule (intro, instructions) can keep them. Today they are lost (xd diffs, above).
3. **The puzzle list's labels** (issue 10): draw each puzzle's own decision, or none.
4. **A slice that changes page code also commits the built pages.** blitz#148 merged the code of the puzzle and
   results pages but not the built `docs/review/` output, so `/review/puzzle/` and `/review/results/` returned 404
   until blitz#150 committed it. Either the slice's PR runs `blitz site-build` and commits `docs/review/`, or the ship
   checklist (MAINTAINING.md) says to, before merge. A CI check catches it: `blitz site-build`, then
   `git diff --exit-code -- docs/review`. It runs only on PRs that touch `src/blitz/*.html`, `src/blitz/xd.js` or `src/blitz/site.py`.
