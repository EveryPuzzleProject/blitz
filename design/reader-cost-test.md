# Cheaper readers: do they keep accuracy? (2026-12-11, interim)

The owner approved this test ("Yes, test them"). Readers are about 75% of a run's model spend (run-driver.md).
The test re-reads shipped GAMES puzzles with cheaper readers and scores them against the shipped xd. It changes no
default, ships nothing and publishes nothing.

**Status: interim.** At 21:57Z every headless `claude -p` on the account began failing with "Credit balance is too
low": the plan's usage ran out into an empty extra-usage balance. The runs stopped there and resume on the PM's word.

| Arm | Status |
|---|---|
| Opus 5.5, medium effort (today's reader) | done for 15 of 20 puzzles |
| Haiku 5.5 | done for 10 of 20 puzzles |
| Opus + Haiku (mixed pair) | 9 puzzles |
| Sonnet 5.5 | not run |
| Opus at low effort | not run |
| Opus + Sonnet (mixed pair) | not run |

The rest of the budget goes to the mixed pairs and Sonnet, not more Haiku pairs (the PM, 12-11).

## How

**The sample** is 20 shipped GAMES puzzles:
- **10 from 1983, in the owner's audit.** His marks are ground truth: 744 marks, all "right" but one, a Feature that a
  publication rule now drops. Six of the ten also have their grid marked.
- **1983-12 "Circles in the Squares"**: circled squares.
- **9 from 1984-85**: sizes 15, 17, 19, 21 and 25, including "*O*O" and the 25x25 "Formidable Interlock".

**The reading setup.** The games checkout is a detached worktree at `origin/main` in
`~/Projects/blitz-work/reader-cost-test/`. Nothing there is committed.
- **Task folders:** one per reading, prepared by the run's own `read.prepare`. Each gets the same crops and READ.md as
  today, under a blind name.
- **Runs:** as `blitz drive` runs them (`claude_once`, `run_task`): headless, on the subscription, the same prompt,
  file tools only.
- **Pairs:** compare, trace (pinned xword-ocr 1.0.1), checks and decide ran on a scratch copy of each puzzle folder.
  Adjudication was not run.

**The reference** is the shipped `transcription.xd`. One difference is normalized: `^Easier` is written `^Easy`, as
ship writes it. The shipped run's own two Opus readings match it on every value of all 20 puzzles, with two
exceptions:
- "Pencilwise": a publication rule drops this Feature.
- The circles of 1983-12-L058: a person's call added them after the reading.

The harness and every output are in `~/Projects/blitz-work/reader-cost-test/`: `rct.py`, `index.tsv`, `tasks/`,
`scores.json`, `settle.json` and `summary.py`.

## Results so far

Dollars are `claude -p`'s own `total_cost_usd` at list prices: Opus $4/$20, Haiku $0.10/$0.50 per million tokens.

| Readers | Readings (puzzles) | Grid errors | Clue/header values wrong | Audited values wrong | $ a reading: mean (15x15 / 21x21 / 25x25) |
|---|---|---|---|---|---|
| Opus 5.5 medium | 29 (15) | **0** of 10,000+ squares | 4 of 14,513 values (below) | 2 of 560 (both the Pencilwise rule) | **$0.49** ($0.31 / $0.44 / $1.08) |
| Haiku 5.5 medium | 20 (10) | **0** | 10 of 8,898 values (below) | 4 of 416 | **$0.04** ($0.02 / $0.03 / $0.19) |

**The Opus misses** are a mis-encoded "Señoritas" (written as UTF-8 read back as cp1252), a dropped comma in
"Tu, ___ di gel", and the two Pencilwise Features. Each misses in one reading of the pair, so the pair differs and the
value waits; it is not accepted unseen. The Features are dropped by the publication rule.

**The Haiku misses:**
- `. . .` written for `...` four times.
- "Faces: SI." for "Sl.", in both readings.
- In the same puzzle, the "Easy: ★" difficulty dropped, in both readings.
- A joint clue "95 & 96" copied into both slots.
- Its second clue set named `^Easier` where the page prints "Easy Clues". Decide's sets-named check caught it.

**Pairs** (decide's own decisions, no adjudication):

| Pair | Puzzles | Values the two readings differ on | Agreed but wrong (accepted unseen) | Would ship | Those ships' errors |
|---|---|---|---|---|---|
| Opus + Opus | 14 | 2 | 0 (the Pencilwise Feature aside, which the rule drops) | 10 | 0 |
| Haiku + Haiku | 10 | 5 | **2**: 1983-02-L058's Difficulty and D94^Easy | 6 | 0 |
| Opus + Haiku | 9 | 5 | **0** | 5 | 0 |

- **A Haiku pair is unsafe**, though no Haiku pair shipped an error here. The two readings made the same two mistakes
  on the 25x25 "Centerpiece": they share a model's blind spots. A value both readers write is accepted with no person
  looking, so a correlated misread ships. Haiku also missed the shape problem that held the puzzle for both Opus
  readers: a joint clue the format cannot hold. "Centerpiece" did not ship only because two other values differed.
- **The mixed pair kept every Haiku miss out of the accepted values.** Opus read them correctly, so the readings
  differed, and each went to adjudication or a person.
- **The cost of a mixed pair is more waits, not more errors.** On the same 9 puzzles, the Opus pair would ship 7 and
  the mixed pair 5. The two extra waits:
  - 1983-06-L042: a `. . .` clue.
  - 1983-09-L044: the Haiku reader proposed correcting "Gagwriter" to "Ghostwriter".

  A slip in reading (a difference) goes to the adjudicator ($0.03-0.05 a puzzle in 1986), which would likely settle
  the `. . .` ones. A correction proposal waits for a person. Telling Haiku how to write an ellipsis (READ.md already
  says how) would remove most of these.

## What it would save (provisional)

Reader cost per puzzle, at this sample's mix:

| Readers | $ a puzzle (two readings) | Saved vs today |
|---|---|---|
| Opus + Opus (today) | $0.98 | |
| Opus + Haiku | $0.53 | $0.45 (46%) |
| Haiku + Haiku | $0.08 | not safe (above) |

At 1985's rate of one ship for two puzzles in scope, Opus + Haiku saves about **$0.90 per shipped puzzle**. Against
1986-01/02's measured $0.59 a reading, it saves about $0.55 per puzzle in scope. Sonnet's numbers, and Opus at low
effort, are to come.

**Recommendation so far:** if the Sonnet and Opus-low arms show nothing better, use a mixed pair, one Opus reader and
one Haiku reader:

    blitz drive ... --reader-model claude-opus-5-5 claude-haiku-5-5

Not two Haiku readers. Decide after the remaining runs and a larger mixed-pair sample; 9 puzzles is too few to rule
out a grid error.

## The code (this PR)

- `blitz drive --reader-model M [M2]`: the readers' model, one for both readings or two for a mixed pair.
  `--reader-effort`: the readers' effort. Left out, both are `--model` and `--effort`, as before.
- Each reading's record names the model it ran on, and its effort when it is not the run's usual.
- A re-read (a reading made from other pages, read again in its place) runs on the model of the reading it replaces.
  So a mixed pair stays one reading from each model.
- **Readers run at most 4 at a time by default** (`--reader-workers`, at most `--workers`); map agents and
  adjudicators keep `--workers`.
  - Each headless `claude -p` is **about 200 MB**. On 12-11 the machine held about 11 GB in Claude processes, with
    this test's 18 readers beside the 1986 drive.
  - At 4 at a time, a 30-reading issue takes about 4x as long as at 20 at a time: roughly 40 minutes instead of 10.
- Tests: `test_reader_model_and_effort_by_reading_default_to_the_drive`, `test_a_mixed_pairs_re_read_runs_on_the_model_of_the_reading_it_replaces` and
  `test_readers_run_at_most_four_at_a_time_by_default` (tests/test_drive.py).

## Several puzzles in one process (not built)

A reading's fixed cost is the headless run's own context:
- claude's system prompt and the six tool schemas;
- READ.md;
- the first look at the pages.

It is written to the cache once and read on every turn. The smallest 15x15 reading here wrote 41K tokens to the cache.
The probe to measure the base context alone failed on the credit balance, so the share that is fixed is not
measured.

If one process read several puzzles one after another, it would save:
- **Memory:** about 200 MB for each process not started, which is the real gain.
- **The fixed context written again for each puzzle:** at a guess of 15-20K tokens, $0.08-0.10 a reading on Opus and
  under $0.01 on Haiku.

But every later turn re-reads the earlier puzzles' images and transcriptions as cache reads, unless the context is
cleared between puzzles. That would likely cost more than it saves, and the readers would no longer start clean for
each puzzle. Worth measuring only for small grids on Opus, where the fixed share is largest.

## Run log, and what is unmeasured

- **18 readings killed, unmeasured.** The first launch ran 12 + 6 readers at once. On the PM's word they were cut to 3.
  Stopping the runners also ended the readers then in progress: up to 18 Opus and Haiku readings. `claude -p` reports
  usage only at the end, so their spend is not recorded anywhere. Their task folders ran again later.
- **Failed attempts that are recorded.** When the credit ran out, 3 Opus readings failed partway ($0.13, $1.13 and
  $0.15 recorded) and their retries failed at once ($0). These are in the tasks' `.claude-run.json` and left out of the
  per-reading means above, which count successful runs.
- **A finding outside the test.** The Opus mis-encoding ("SeÃ±oritas") is a reader writing UTF-8 text through a
  cp1252 path, likely a Python write on Windows. It appeared once in 29 Opus readings. The pair caught it, but READ.md
  could ask for `encoding="utf-8"` when a reader writes files from Python.
