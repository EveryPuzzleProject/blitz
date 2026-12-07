# Rethink slice 4: xword-ocr 1.0, a versioned, pinned toolset

2026-12-07. Spec: design/rethink.md section 5 and section 7 row 4. Nothing was merged, published to the
review site, written to the site's database, or changed in gxd.

## What was built

- **xword-ocr main is now the 1.0 page toolset** (branch `claude/xword-ocr-1.0`, PR
  EveryPuzzleProject/xword-ocr#94). It keeps:
  - sources and the page fetch
  - page OCR and its stage cache
  - the grid finder and numbering
  - the key finder, with the whole-page pattern fit on the CPU and the GPU
  - the letter reader and scan quality
  - trace, moved in from blitz
  - a regression set with its command

  Its commands are `pages`, `fit-keys`, `trace`, `regress`, `inventory` and `version`. Any old command exits 1
  and says how to run it from 0.x.
- **The old pipeline is kept reachable.**
  - Branch `0.x` is pushed. Its tag `v0.x-final` (pushed) is main at 4f6daa5, as it was before 1.0.
  - The 0.x checkout is a worktree at `~/Projects/xword-ocr-0.x`, made from the `xword-ocr` clone.
  - Old commands run from `~/Projects/xword-ocr`, the folder that holds `harvests/` and `.cache/`, using the
    0.x code: `uv run --project ../xword-ocr-0.x xword-ocr ...`.
- **Versioning.**
  - **The stamp.** Every file a 1.0 tool writes names its release:
    - `"tool": "xword-ocr==1.0.0"` in page-scan, key-fits, trace results and inventory
    - `"code": "xword-ocr==1.0.0"` in stage records

    Code that is not exactly a release says so: `+g<sha>` for another commit, `+g<sha>.dirty` for changed
    files (`version.py`).
  - **Stage versions are unchanged** (image/1, ocr/4, layout/10, keyfit/2). Records made before 1.0 stand and
    are reused, so a release changes no existing file. A re-scan of GAMES 1982-12 on 1.0 writes back nothing
    and leaves both record files byte-identical (after the fix described under "Found and fixed").
  - **Release notes.** RELEASES.md holds the 1.0.0 notes.
- **The pin in blitz** (`src/blitz/toolset.py`, branch `claude/xword-ocr-1.0-pin`, PR EveryPuzzleProject/blitz#146).
  - `XWORD_OCR = "1.0.0"`. `blitz puzzle trace` and `blitz harvest scan|pair` run the checkout given by
    `--xword-ocr`, else `$XWORD_OCR`, else `~/Projects/xword-ocr`.
  - They refuse a checkout whose version is not the pin. `BLITZ_XWORD_OCR_UNPINNED=1` overrides this while a
    next release is built.
  - The pin also asks the checkout whether it is the release itself (`xword-ocr version --json`, about a
    second, once per process). A checkout of the right version that is not the release (main after it, a
    changed worktree) runs with a warning; the files it writes name that code (`xword-ocr==1.0.0+g<sha>`).
  - `blitz sync` and the other old-pipeline steps run 0.x through `toolset.old()`: `--xword-ocr-0x`, else
    `$XWORD_OCR_0X`, else `~/Projects/xword-ocr-0.x`.
  - xword-ocr is a private repo, and blitz allows Python 3.10 where xword-ocr needs 3.12, so it stays a
    subprocess (`uv run --project <checkout>`), not a pip dependency.
- **trace.json names the toolset that made it** (`"toolset": "xword-ocr==1.0.0"`). blitz's trace step now only
  builds the request (`trace-request/1`) and writes the result (`trace-result/1`).
- **Trace runs once.** When the readings, the pages and the release's stamp are those of the trace.json there,
  the step does not run the tool again and does not rewrite the file. A trace run again (a stand-in tool, or
  no stamp to go by) whose result is the same leaves the file and its `made` as they were.

## Lines kept and moved, per module

xword-ocr `src/` held 34,140 lines of Python, plus 2,360 lines of templates. 1.0 has **5,405**, inside the
6-8k target. 29,756 lines in 63 files now live only on 0.x. Tests went from 9,523 to 1,083 lines.

| module | before | 1.0 | note |
|---|---|---|---|
| grid.py | 739 | 776 | + `find_grids`, moved from pipeline.py |
| keyfind.py | 622 | 622 | |
| letters.py | 536 | 536 | |
| trace.py | (blitz 409) | 503 | moved from blitz `run/trace.py`, method unchanged; blitz's step is now 89 lines |
| numbering.py | 292 | 292 | |
| sources/ (3 files) | 630 | 630 | |
| pagescan.py | 271 | 274 | the tool stamp; the answer-layout reuse fix |
| regress.py | | 253 | new: the regression set and its check |
| inventory.py | 236 | 236 | |
| cli.py | 2,100 | 235 | the 1.0 commands, and the 0.x message for every old one |
| artifacts.py | 219 | 224 | `CODE` is the version stamp |
| stages.py | 591 | 223 | image, ocr and layout only (regions, parts and assembly are 0.x's) |
| ocr.py | 158 | 204 | + `read_page`, moved from pipeline.py |
| statefile.py | 163 | 163 | |
| gpufit.py | 119 | 119 | |
| scanquality.py | 65 | 65 | |
| version.py | | 46 | new |
| everything else (63 files) | 29,756 | 0 | on 0.x: harvest.py 2,898, watch.py 2,079, textstep.py 1,655, clues.py 1,328, triage.py 1,209, linkedends.py 941, pipeline.py 920, proofpacket.py 893, assembly.py 855, proofreview.py 853, ... |

**Churn.**
- xword-ocr: 201 files changed, +6,996 / −81,331. Most of the additions are the regression set's data: 24
  .xd files and 35 saved OCR files.
- blitz: the pin, the trace step's rewrite (−320 lines), docs and tests.
- The six other repos: comment and doc lines only, 1 to 6 each.

## The regression set

`xword-ocr regress` runs the baseline's 24 puzzles (`origin/claude/games-baseline:design/games-7782-baseline/`):
12 GAMES 1980-82, 6 Judge 1925-37 and 6 New York World 1914. It measures:
- trace on the saved OCR: clues and headers tight, loose, or page only
- the grid finder on the page images: the exact black squares
- the key finder's whole-page fit on the answer page
- the transcription's numbering

It exits 1 when any puzzle is lower than the last release's numbers (`regress/numbers.json`). This was shown by
raising one stored number: `LOWER than xword-ocr==1.0.0: g02: tight clues 73 -> 72`, exit 1. With the numbers
restored, it exits 0.

**1.0.0's numbers** (41.5 to 44.8 s on the RTX 4080):
- clues 3,191: **tight 3,009 (94.3%)**, loose 166, page only 16
- headers: tight 57, loose 11, page only 3
- checks: grid 16 of 24, key 17 of 24, numbering 16 of 18

These are the baseline's B§4c numbers on the same OCR:

| source | tight |
|---|---|
| GAMES | 2,336 of 2,369 (98.6%) |
| Judge | 450 of 534 |
| World | 223 of 288 |

The failing checks are expected:
- three held GAMES puzzles: g06 (numbering: a Matchwit split diagram), g08 (circled squares) and g12 (a centre
  picture)
- six World shapes the grid finder does not take
- o08's numbering: one clue with no slot

The per-puzzle table is in xword-ocr RELEASES.md.

## Shown by running

| what | result |
|---|---|
| blitz tests on the 1.0 pin | 480 passed. The aligner tests moved to xword-ocr; added: a trace-step test with a stand-in tool, and pin tests |
| xword-ocr 1.0 tests | 75 passed; ruff clean |
| xword-ocr 0.x tests (`~/Projects/xword-ocr-0.x`) | 553 passed, 2 skipped (the same as main before 1.0) |
| slice 1-2: `blitz puzzle trace` on the six GAMES puzzle folders (a copy of games main) | trace.json identical to the committed one in every field (values, squares, counts, pages, inputs, version) except `made`, `seconds` and the new `toolset`; 17 s for all six |
| slice 3: `blitz harvest scan` on GAMES 1982-12 (a copy of games main, run folder in scratch) | page-scan JSON identical to slice 3's run except the new `tool`; stage records byte-identical, nothing written back; 11 s |
| slice 3: `blitz harvest pair` on the same issue, pairing.json removed so the fit runs | `fit-keys` on 1.0, 9 fits in 10.8 s on CUDA; pairing.json identical except `made` |
| an old entry point from 0.x: `task-packets --current-review` (games-7779, one puzzle, packets to scratch) | 1 packet written; `watch --help` and `--help` answer |
| an old command on 1.0 (`task-packets`) | exits 1, naming the 0.x branch and the command line |
| a checkout of the wrong version | blitz stops with how to get the pinned one (tests) |

## Callers repointed

| repo | what changed | PR |
|---|---|---|
| blitz | `toolset.py` (the pin, 0.x); `run/trace.py` (calls the tool); the CLI's `--xword-ocr` for puzzle and harvest and `--xword-ocr-0x` for sync; `harvest/cli.py`; `sync.py` (old commands via 0.x); messages in `ship.py` (triage) and `sitebatch.py` (watch); MAINTAINING.md (every old command, the checkouts); CLAUDE.md; site/README.md; formats/README.md; tools/collegian/scan.py | EveryPuzzleProject/blitz#146 |
| games | fixes.toml comments (docs/fixing.md, checkpoint); editorial.md (textstep) | EveryPuzzleProject/games#52 |
| judge | CLAUDE.md (where the tools are, 0.x) | EveryPuzzleProject/judge#9 |
| collegian | fixes.toml comments (collegian-run2.md, pubrules); manager/README.md (the run worktree, watch) | EveryPuzzleProject/collegian#11 |
| newyorkworld | fixes.toml comments (fixing.md, pubrules, linkedends); docs/SENTINEL-BATCH.md (the harvest command) | EveryPuzzleProject/newyorkworld#40 |
| bostonglobe | fixes.toml comments (fixing.md) | EveryPuzzleProject/bostonglobe#8 |
| tools | `epp scans restore`'s next-step message (relink via 0.x) | EveryPuzzleProject/tools#2 |

**Left as they are on purpose:**
- **Dated records** (blitz design/*.md, the manager reports): they describe what ran then, with the commands
  of the day.
- **`tools/collegian/grids.py` and `answers.py`**: they import `xword_ocr.grid.detect_grids`, which 1.0 keeps.
- **`tools/blog/judge_images.py`**: it reads `docs/img`, which 1.0 keeps.
- **xword-ocr's `.claude/agents`**: kept. They name no xword-ocr commands.

## Found and fixed

**The answer-layout stage was never reused** (a slice 3 bug).
- **Cause.** `pagescan.answer_layout` kept its grids in the `layout` store, but its reuse check looked in its
  own `answer-layout` store. It never found them, so every scan made each answer-layout record again: the same
  output, with a new `code` and `made`.
- **Effect.** 10 to 12 records per GAMES issue were rewritten on every re-scan. This breaks "run once" and "a
  release changes no existing file".
- **Fix.** `_current` now takes the store that holds the output, with a test that fails without the fix.
- **Result.** The re-scan of GAMES 1982-12 went from 20 s to 11 s, with 0 files written back.

**After review (2026-12-07; the reviewer's text is on xword-ocr#94).**
- **The regression set's page OCR was not committed** (blocking). `regress/ocr/*.json.gz`, 35 files, were
  dropped by the owner's global `*.gz` git ignore, so `regress` failed on any clean checkout. xword-ocr's
  `.gitignore` now keeps them (`!regress/ocr/*.gz`). A test checks that every file `set.json` names is in the
  tree and committed. From a fresh clone of the branch at 7328e95 (`--images ~/Projects`), `regress` gives
  the same numbers, 0 of 24 puzzles lower, exit 0, in 53 s.
- **`regress` fails when a puzzle drops out of the set.** Without `--only`, a puzzle in the release's numbers
  that the run left out counts as lower.
- **The pin checks the release itself, not only the version string** (see "The pin in blitz"). It warns
  rather than refuses, so main between releases still runs; the stamp records which code it was.
- **trace.json is not rewritten when nothing changed** (see "Trace runs once"). On games1981-01-01-L030, a
  second `blitz puzzle trace` returned in 2 s with the file and its `made` unchanged.
- **The local tag on f17e38e was deleted.** v1.0.0 goes on main's merge commit (checklist below).

## Wall clock and cost

- **Wall clock.** About 40 minutes, from the 0.x tag (16:27 local) to the PRs. The machine time inside that
  was small:
  - regression run about 45 s
  - xword-ocr tests 1 minute
  - 0.x tests 2 minutes
  - blitz tests 40 s
  - slice 1-3 re-runs under a minute
- **Tokens** for this session, on Opus 5.5 (a few earlier turns were summarised before compaction):
  - output 0.32M
  - cache read 73.7M
  - cache write 1.27M
- **Model API spend.** None: no model reads.

## Architectural issues

1. **MUST DO BEFORE SLICE 6: trace's squares read 0.x's `extract` records.** The squares check finds the
   grid's lattice in the page's `extract` stage record, a 0.x stage. It works for the six GAMES folders and the
   regression set because those records exist. GAMES 1983's pages, harvested only by 1.0 (scan and pair), will
   have page-scan layout grids but no extract record, so their squares come out "no extract record for the
   page".

   The fix is to read the layout or answer-layout grids 1.0 records (`find_grids` is in 1.0). That is a trace
   change, so it bumps trace's version and needs a regression run. Slice 6 does not start until it is done.
2. **The tag goes on main after the merge** (checklist below). `version.local()` stamps the plain release only
   when HEAD is the tagged commit, so a tag on the branch head would make every file from the main checkout
   say `+g<merge>`.
3. **The pin warns, not refuses,** when the checkout is the right version but not the release. Refusing would
   stop blitz on main between releases. The stamp in every file records the difference either way. Switch to
   refusing in `toolset.pinned` if the owner prefers.
4. **The data folder is a checkout.**
   - **The layout.** `~/Projects/xword-ocr` holds `harvests/` and `.cache/` (images, artifacts) and is also the
     main checkout. After the merge, that checkout is 1.0, and the old commands need the 0.x worktree beside it.
   - **Setup.** The worktree must be made once on each machine: `git -C ~/Projects/xword-ocr worktree add
     ../xword-ocr-0.x 0.x`. blitz's messages say so.
   - **The main checkout today.** It is on main at 6f99b69 (local, behind origin's 4f6daa5) and was not
     touched.
   - **Fix.** Moving the data out of the checkout (EPP_RUNS for harvests, a cache root) would end this.
5. **Two copies of the old code can drift.** Fixes to the old pipeline go to branch 0.x only, and nothing comes
   back to main. The old pipeline's own runs (task-packets, triage) still use 0.x's copy of grid and OCR,
   which 1.0 may improve. That is fine while 0.x only serves puzzles already on the old flow.
6. **The regression set uses saved OCR for trace,** so the trace numbers measure the aligner, not the OCR. The
   grid and key checks read the page images from `~/Projects` (`--images`), which another machine must
   have.
7. **Seen, not fixed:** forcing a re-pair of an issue (deleting its pairing.json) dropped the `held` reason from
   a held puzzle's puzzle.json while its log kept the entry. This is blitz pair's re-run behaviour and does not
   come from the toolset (the pairing decisions were identical).

## What works and what doesn't

- **Works.**
  - The 1.0 toolset gives the same numbers and the same files as before.
  - blitz runs only the pinned release.
  - The old pipeline runs from 0.x with its tests green.
  - Old commands on 1.0 say where to go.
  - A lower regression number fails the check.
- **Doesn't yet.**
  - Trace's squares for puzzles harvested only by 1.0 (issue 1; must be done before slice 6).
  - The v1.0.0 tag does not exist yet: it goes on main's merge commit.

## Merge checklist (for the PM session; not done here)

1. Merge xword-ocr#94 and blitz#146 together (the six doc PRs with them or after). blitz main before #146 runs
   old commands as `uv run xword-ocr ...` in `~/Projects/xword-ocr`, which break once that checkout is 1.0.
2. Pull `~/Projects/xword-ocr` straight away (it is clean; its data is all git-ignored, so the pull leaves
   `harvests/`, `.cache/`, `out/` and `logs/` alone).
3. Check `git diff <branch head 7328e95 or later> <merge commit>` is empty, tag the merge commit
   `v1.0.0`, run `uv run --extra gpu xword-ocr regress` there (exit 0, stamp `xword-ocr==1.0.0`), and push the
   tag.
4. Nothing scheduled runs old commands from that checkout. Checked 2026-12-07: the app's two scheduled tasks
   (gxd corpus growth, AMOC stats) don't touch it; Windows Task Scheduler has no xword-ocr entry; the
   `.claude/scheduled_tasks.lock` there is a stale in-session lock from 2026-10-18 (its process, pid 55968, is
   gone).
5. On the laptop, make the 0.x worktree before using any old command there:
   `git -C ~/Projects/xword-ocr worktree add ../xword-ocr-0.x 0.x`.
