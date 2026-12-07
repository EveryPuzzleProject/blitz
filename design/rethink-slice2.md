# Rethink slice 2: the puzzle page and the call

Built 2026-12-06 for `design/rethink.md` section 7, row 2 (design in section 4). It was built and tested only
against a local server over the six slice-1 folders (games branch `claude/rethink-slice2`). **Nothing was
published, and nothing was written to the live database.**

## What a person can do now

- **The puzzle page** (`/review/puzzle/?p=<pid>`, `src/blitz/puzzle.html`): every value of the transcription
  (headers, the grid's shape, every square, every clue), each clickable, with badges. The badges mark values where
  the readings differ, a reader guessed or doubted, a value was solved and not read, typed by hand, called by a
  person or a model, recorded on the site but not yet taken in, or has no tight box. The page shows the puzzle's
  state and every reason decide gave, each linked to its call, plus the folder's log.
  **Check mode** (`&check=1`) puts the grid beside the printed solution, cut at the grid finder's recorded cells,
  and each header and clue beside its crop. A **Wrong** button on each records a call.
- **The call** (`&v=<value id>`: this is also the deep link for bug reports from crossref or record pages) shows:
  - the value, reading A and reading B (and an extra reading, which has no vote), and compare.json's settle;
  - the readers' doubts;
  - the crop, cut from the page at trace.json's box, with its tightness named (tight / loose / page only / not
    traced; a square shows both the puzzle grid and the solution);
  - the OCR text recorded there;
  - the zoomable page with the box drawn;
  - earlier calls on the value.

  The buttons are: reading A, reading B (one button when both agree), typed (recorded as typed by hand), cannot
  tell, misprint (as printed, with a proposed correction), and wrong.
- **Recording.** A call is a row of the site's new `calls` table (`site/schema-9-calls.sql`). People sign in
  anonymously, as on the proof page. Each row is insert-only and holds who, when, and what the page showed.
  `blitz puzzle take-calls <puzzles>` appends each row not yet taken to the puzzle's `calls.jsonl`, with who and
  when, refusing any row that no longer matches the folder. `blitz puzzle decide <folder>` then remakes that one
  puzzle: it re-runs checks when only calls.jsonl changed.
- **The local loop.** `blitz puzzle serve <puzzles> --calls-file <f>` reads the page source and the folders on every
  request. The page reloads itself when either changes, and `<f>` stands in for the calls table. The server never
  writes a puzzle folder. The config is `.claude/launch.json` (`puzzle-page`).

How decide uses calls (decide/3, checks/3):
- A person's latest call on a value stands, over the readings and any model's settle. It settles a difference, a
  `guess`, or a clue with no box.
- A `wrong` mark makes the puzzle wait until a later call settles the value.
- The transcription's notes list the calls: `Called by a person`, `Typed by hand`, `Left unreadable by a person`,
  and `Misprint, as printed ... (proposed correction ...)`.
- decide records what the page badges (`doubts`, `unsettled`, `called_by_person`, `typed`, `misprints`,
  `marked_wrong`), so the page computes none of it.

## The three minor items from the review of #140

1. trace records `puzzle.json#pages` as an input: after `locate --force` with other pages, decide is stale and
   check-format says so.
2. A model's settle in compare.json counts only with a matching `settles: true` line in calls.jsonl (same value,
   same chosen value); without one, the value waits.
3. A reading changed after collect: the Stale message now says "Restore it, or re-read as a new number". It no
   longer says "re-run compare".

Tests: `tests/test_calls.py` (11), suite 456 passed.

## The six folders (games `claude/rethink-slice2`)

- **Commit 1** re-runs trace, checks and decide with the new code (inputs recorded, decide/3). The outcomes are the
  same six: four ship, L044 waits on D15, L020 is held. check-format: 0 problems.
- **Commit 2** is the demo below.

## The demo: one call, taken in, the puzzle re-decided

1. L044 (Going Places) waited on one value: D15 has no box, because the aligner scored 0.54 at the column top
   (slice 1).
2. The builder opened `?p=games1982-05-01-L044&v=clue:D15` on the local server. The call showed "page only" and the
   page (screenshot 2). I checked the print at the top of the second Down column: both readings match it.
3. I clicked "Both readings" under the name "Claude (slice-2 builder, demo)" with a note. The row went to the
   stand-in (`demo-site-calls.jsonl`), and the page showed it as "on the site, not taken in" (screenshot 3).
4. `blitz puzzle take-calls … --calls-file …` took in 1 call; run again, it took in 0 (already taken).
5. `blitz puzzle decide` re-ran checks, then gave **ship (clean)**. The transcription gained `Called by a person:
   D15 (Claude (slice-2 builder, demo), reading 1)` (screenshots 4, 5).

**Caveat:** the page can't tell a person from an agent, so this call is recorded as `kind: person` though an agent
made it. If the owner would rather make the call himself, drop games commit 2.

## Screenshots (built-in browser, local server, 1400x900)

| | |
|---|---|
| ![](rethink-slice2/1-index.jpg) the puzzles, each with a thumbnail, state and why | ![](rethink-slice2/2-call-D15-before.jpg) the call on L044 D15: page only, the page |
| ![](rethink-slice2/3-call-D15-recorded.jpg) recorded on the stand-in; buttons | ![](rethink-slice2/4-puzzle-L044-after.jpg) L044 after take-in and decide: ships |
| ![](rethink-slice2/5-call-D15-after.jpg) the call after: the call in calls.jsonl | ![](rethink-slice2/6-call-L048-D80-tight.jpg) a tight crop: L048 D80, doubts, the model's settle |
| ![](rethink-slice2/7-check-grid.jpg) check mode: grid beside the solution crop | ![](rethink-slice2/8-check-clues.jpg) check mode: each value beside its crop, Wrong |

## What a live publish would take (one step for the main session to ask the owner about)

All four parts together:

1. Run `site/schema-9-calls.sql` once in Supabase's SQL editor.
2. Run `blitz puzzle site-files <games>/puzzles --out <dir>` and upload `<dir>` to R2 under `puzzles/`. For the six,
   that is 117 files, 20 MB; page images are cut to 2400 px wide, and their full-scan size is recorded.
3. Run `blitz site-build` and commit `docs/review/puzzle/index.html` (deliberately not committed here) to main.
4. After calls come in, run `blitz puzzle take-calls <puzzles>` (with SUPABASE keys), then `blitz puzzle decide` on
   each puzzle it names, and commit the folders.

No packet, proof page or existing table changes.

## Not done, or not shown

- **No live test.** The supabase-js path (anonymous sign-in, insert, the anon read of `calls`) is written to match
  the proof page's, but has never run.
- **Misprint, cannot tell, typed and wrong** were exercised only by tests. In the browser, only a reading call was
  made through the page. Recording "wrong" from check mode was not clicked. Audit tallies ("right" marks, a sample
  counter) are not built; they belong to the results page (slice 5).
- **The grid's shape** takes only a reading or a wrong mark. A typed grid is not possible.
- **A typed square** is allowed even when it breaks the crossing answers: the answers follow the grid, and nothing
  waits on it. Whether a typed square should wait on a second look is a rule question.
- **Proof of identity.** Calls carry the name typed plus the anonymous account id, like Ready marks. The page does
  not say who may make a call; the owner's rule (reviewers have broad power) is assumed.
- **The page parses** the reader-form xd and draws the grid's numbers itself. That is display, not a value, but it
  is a second parser beside `folder.parse_xd`.
- **Cost.** One session, about an hour of wall clock; the context window reached 272k tokens (cumulative tokens not
  measured).
