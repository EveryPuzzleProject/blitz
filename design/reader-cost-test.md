# Cheaper readers: do they keep accuracy? (2026-12-11)

The owner approved this test ("Yes, test them"). Readers are about 75% of a run's model spend (run-driver.md).
The test re-reads shipped GAMES puzzles with cheaper readers and scores them against the shipped xd. It changes no
default, ships nothing and publishes nothing.

**Recommendation: a mixed pair, one Opus reader and one Haiku reader.**

    blitz drive ... --reader-model claude-opus-5-5 claude-haiku-5-5

- **Cost.** On the 15 puzzles every pair read, it costs **$0.65 a puzzle** against $1.03 for two Opus readers: **37%
  less**.
- **Accuracy.** In 20 puzzles it accepted no wrong value unseen.
- **What it costs instead: more waits.** On those 15 puzzles it would ship 7 against Opus's 11 before adjudication.
  - Three of the four extra waits are readings that differ, which the adjudicator settles for cents.
  - One is a correction the Haiku reader proposed, which waits for a person.
- **Not two Haiku readers, and not two Sonnet readers.** Two readers on one model make the same mistakes, and a value
  both write is accepted with no person looking:
  - **Haiku pair:** two such values on one puzzle.
  - **Sonnet pair:** a would-be ship with two wrong clues. Both readers silently "corrected" a printed "Pharoah's".

**Saving per shipped puzzle.** About **$0.75**: $0.38 a puzzle in scope, at 1985's rate of one ship for two puzzles in
scope. Adjudicating the extra differences costs back $0.03-0.05 for each puzzle it touches.

## The table

Dollars are measured usage at list prices: Opus $4/$20, Sonnet $2/$10 and Haiku $0.10/$0.50 per million tokens, with
Haiku's long-prompt rates above 100K tokens. The subagents bill to the plan; the dollars measure how much of it they
use.

**Each model's readings**, scored against the shipped xd:

| Reader | Readings (puzzles) | Grid letters wrong | Clue/header values wrong | Audited values wrong | $ a reading: mean (15x15 / 21x21 / 25x25) |
|---|---|---|---|---|---|
| Opus 5.5 (today's) | 35 (20) | **0** | 6 of 18,395 | 2 of 624 (the Pencilwise rule) | $0.60 ($0.34 / $0.57 / $1.21) |
| Sonnet 5.5 | 40 (20) | **0** (1 circle mark, below) | 21 of 21,262 | 2 of 624 | $0.41 ($0.30 / $0.37 / $0.70) |
| Haiku 5.5 | 30 (20) | **0** | 22 of 15,081 | 6 of 520 | **$0.10** ($0.03 / $0.10 / $0.29) |

**The pairs.** Decisions are decide's own; adjudication was not run.

On the same 15 puzzles:

| Pair | Would ship | Wait | Hold | Ships with an error | $ a puzzle |
|---|---|---|---|---|---|
| Opus + Opus (today) | 11 | 3 | 1 | 0 | $1.03 |
| Opus + Sonnet | 10 | 4 | 1 | 0 | $0.94 |
| **Opus + Haiku** | **7** | **7** | **1** | **0** | **$0.65** |
| Sonnet + Sonnet | 10 | 3 | 2 | 0 | $0.82 |
| Haiku + Haiku (9 puzzles) | 5 | 4 | 0 | 0 | $0.09 |

On all the puzzles each pair read:

| Pair | Puzzles | Values the readings differ on | Agreed but wrong (accepted unseen) | Would ship | Ships with an error |
|---|---|---|---|---|---|
| Opus + Opus | 15 | 2 | 0 | 11 | 0 |
| Opus + Sonnet | 20 | 16 | **0** | 11 | 0 |
| Opus + Haiku | 20 | 19 | **0** | 8 | 0 |
| Sonnet + Sonnet | 20 | 9 | **5, on 4 puzzles** | 12 | **1**: 1985-09-L038, 2 clues |
| Haiku + Haiku | 10 | 5 | **2, on 1 puzzle** | 6 | 0 |

Two notes on the tables:
- The Pencilwise Feature on 1983-11-L050 is left out of these counts. A publication rule drops it.
- Five puzzles have no second Opus reading, so the Opus pair covers 15. Four are 1985 puzzles and one is a 25x25.

## What went wrong, by model

**No reader wrote a wrong grid letter** in 105 readings. One Sonnet reading marked a circle (lower case) on a square of
"Circles in the Squares" that has none. The pair differed there, so it waited.

**Opus**:
- a dropped comma;
- a mis-encoded "Señoritas" (UTF-8 written through a cp1252 path);
- the Pencilwise Feature.

Each was in one reading only, so the pair differed and the value waited.

**Sonnet** smooths the page into what it expects:
- **Spelling fixed silently.** "Pharoah's" was written "Pharaoh's" in both readings. "Lave Me" was written "Leave Me",
  and "Polychromatism" was written "Polychromaticism".
- **Typography lost.** The superscript in "OH⁻" was dropped (both readings), and so was the hyphen in "___-Jima".
- **Headers.** On "Formidable Interlock" it swapped Title and Feature. It named the second clue set `^Easier`. It
  dropped one Feature.

These are the errors a same-model pair cannot catch. They are also not misreadings the adjudicator can fix: the page
says one thing, and both readers wrote another.

**Haiku** slips on form:
- `. . .` written for `...`;
- "Sl." read as "SI." (both readings of a pair);
- a dropped "Easy: ★" difficulty;
- `^Easier` for "Easy Clues";
- a joint clue "95 & 96" copied into both slots;
- a proposed correction ("Gagwriter" → "Ghostwriter").

Opus reads each of these right, so in a mixed pair each one becomes a difference: a wait, not an accepted error.

**Haiku needed a nudge once.** On the 21x21 "Drop Me a Letter" it stopped halfway and reported what was left. Sent
on, it finished. The 1986 drive would see this as a reading with no out.xd, and list it again.

## Why the others were not chosen

- **Opus + Sonnet** is safe, with no wrong value accepted in 20 puzzles. But it saves only 8% ($0.94 against $1.03).
- **Sonnet + Sonnet** would have shipped a wrong clue. That is not a grid error, which is what the brief's rule
  disqualifies, but the cause is the same: both readings make the same mistake, so no one sees it.
- **Haiku + Haiku** accepted two wrong values on "Centerpiece". It shipped no error here only because two other values
  differed.
- **Opus at low effort** was not run. The readers now run as Agent subagents (blitz#168), and the drive's task list
  names only the model. Whether effort is worth a lever is a separate test.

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
- **Readers:** the first ones ran headless (`claude -p`). After the owner ruled that out, the rest ran as Agent
  subagents of this session, at most 3 at a time. The prompt was `blitz drive`'s, with the model each task names.
- **Cost:** measured from each subagent's own transcript, as the drive measures it.
- **Pairs:** compare, trace (pinned xword-ocr 1.0.1), checks and decide ran on a scratch copy of each puzzle folder.

**The reference** is the shipped `transcription.xd`. One difference is normalized: `^Easier` is written `^Easy`, as
ship writes it. The shipped run's own two Opus readings match it on every value of all 20 puzzles, with two
exceptions:
- "Pencilwise": a publication rule drops this Feature.
- The circles of 1983-12-L058: a person's call added them after the reading.

The harness and every output are in `~/Projects/blitz-work/reader-cost-test/`: `rct.py`, `index.tsv`, `tasks/`,
`scores.json`, `settle.json` and `summary.py`.

**Subagents cost more than headless runs.** A subagent carries Claude Code's own context.
- **Opus:** a mean of $0.60 a reading, against $0.49 headless on the same puzzles.
- **Haiku:** $0.10 against $0.04. Its prompts cross 100K tokens and pay Haiku's long rates.

The saving holds either way; the table uses whichever way each reading ran.

## The code (this PR)

- **`blitz drive --reader-model M [M2]`**: the readers' model, one for both readings or two for a mixed pair. Left
  out, both readings are `claude-opus-5-5`, as before.
- **The ready list** names each reading's model, and so does its `.drive-task.json`. The session starts each subagent
  on that model.
- **The record and the price.**
  - A reading's record names the model its transcript shows.
  - If the subagent ran on a model other than the one listed, the drive stops with an error instead of recording the
    reading.
  - Haiku 5.5 is priced, its long-prompt rates included.
- **A re-read keeps its slot.** A reading made from other pages, read again, takes the place and the model of the
  reading it replaces, so a mixed pair stays one reading from each model.
- **A fix for the drive on main: a subagent still working is left alone.** A reader writes out.xd before its
  self-check. The drive used to collect such a task as finished, and could list it again.
  - Now a task whose transcript has not ended is reported as running: neither collected nor listed.
  - A transcript has ended when its `.meta.json` says finished, or its last line ends the turn.
  - A subagent that stopped without finishing would leave its task running forever. Once its transcript has not grown
    for 30 minutes (`ABANDONED_AFTER`) and no other subagent on the task has finished, the task is listed again with
    an exception. Its usage counts when the task is collected.
- **A task listed again takes this listing's model**, in the ready list and in `.drive-task.json`.
- **`--reader-model` names must have a list price** in the drive.
- **Tests** (tests/test_drive.py):
  - `test_reader_models_are_listed_per_reading_and_recorded_from_the_transcript`;
  - `test_haiku_calls_over_100k_prompt_tokens_are_priced_at_its_long_rates`;
  - `test_a_task_whose_subagent_is_still_working_is_neither_collected_nor_listed_again`;
  - `test_a_subagent_that_stopped_without_finishing_is_abandoned_and_its_task_listed_again`;
  - `test_reader_model_names_must_have_a_price`.

## Several puzzles in one process (not built)

Headless runs are ruled out, and a subagent shares the session's process, so the earlier memory concern is gone:
about 200 MB for each headless `claude -p`, 11 GB with 18 readers beside the 1986 drive.

Reading several puzzles in one subagent would save only the fixed context written again for each puzzle. But every
later turn would re-read the earlier puzzles' images as cache reads, and the readers would no longer start clean.
Not worth building.

## Run log, and what is unmeasured

- **18 readings killed, unmeasured.** The first headless launch ran 12 + 6 readers at once. On the PM's word they
  were cut to 3. Stopping the runners also ended the readers then in progress: up to 18 Opus and Haiku readings.
  `claude -p` reports usage only at the end, so their spend is not recorded anywhere. Their task folders ran again
  later.
- **Failed headless attempts.** When the credit ran out, 3 Opus readings failed partway ($0.13, $1.13 and $0.15
  recorded) and their retries failed at once ($0). They are left out of the means above.
- **One subagent was started by mistake as a fourth at once** and stopped within seconds. It had written nothing.
  Its reading ran again, and the few seconds of spend are counted in that reading.
- **A finding outside the test.** The Opus mis-encoding ("SeÃ±oritas") came from a reader writing UTF-8 text through
  a cp1252 path, likely a Python write on Windows. READ.md could ask for `encoding="utf-8"`.
