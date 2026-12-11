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

<!-- RESULTS -->
