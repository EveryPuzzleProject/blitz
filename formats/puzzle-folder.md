# The puzzle folder (puzzle-folder/1)

One puzzle's record in the publication repo: `puzzles/<pid>/`. Design: `design/rethink.md` sections 1-3.
Text only; page images stay in the `-scans` twin and S3, named by scan and leaf. Every step writes its own
file here and adds a line to `puzzle.json`'s log. Written by `blitz puzzle <step>`; checked by
`blitz check-format puzzles/<pid>` (or `puzzles/`, every folder under it).

| File | Holds | Written by |
|---|---|---|
| `puzzle.json` | id, issue, kind, grid size, pages with role and area, state and its log, decision | locate; every step logs |
| `readings/<n>.xd` | one reader's transcription, in the reader rules' form | read (collect) |
| `readings/<n>.doubts.tsv` | that reader's doubts | read (collect) |
| `readings/<n>.json` | who read it and with what: model, rules version, page hashes, tokens, seconds, notes | read (collect) |
| `compare.json` | every value where the two readings differ, where each was sent, how each was settled | compare, adjudicate |
| `trace.json` | a box on the page for every clue and header, and for every square on the grid and solution | trace |
| `checks.json` | each mechanical check, pass, fail or skipped | checks |
| `calls.jsonl` | every call on a value: by a model adjudicator, or by a person on the call page | adjudicate; take-calls |
| `transcription.xd` | the puzzle as printed, made from the readings and calls by rule | decide |

Text files are written with LF line ends, and a recorded hash of a text file (`xd`, `transcription`) is
taken over its LF form, so it holds on Windows and after a git checkout. A step never overwrites a
reading: a re-read is the next number. compare, trace, checks and decide rewrite their own file from what
is on disk, and record its `inputs` (`{file: sha256 over LF}`): compare the readings, trace the voting pair's
xds and `puzzle.json#pages` (the hash of puzzle.json's `pages`, as canonical JSON), checks those, `compare.json`
and `calls.jsonl`, decide those, their doubts, the three step files and `calls.jsonl`. `calls.jsonl` is recorded
as null while it does not exist, and is stale once it appears. decide refuses
to run when an input changed (adjudicate rewrites `compare.json`, so checks runs after it), and
check-format reports it; the one exception is a call taken in: when only `calls.jsonl` changed since checks,
decide re-runs checks first and logs it. `calls.jsonl` is only appended to. `locate` refuses an existing `puzzle.json`
unless `--force`, which keeps its log and adds what it replaced.

## puzzle.json

```json
{"format": "puzzle-folder/1", "id": "games1981-01-01-L030", "publication": "games", "issue": "1981-01-01",
 "kind": "crossword", "grid_size": {"cols": 15, "rows": 15},
 "pages": [{"source": "ia:games-21-1981-january", "scan": "games-21-1981-january", "leaf": 30, "role": "grid",
            "area": [1084, 466, 2035, 1368], "area_from": "the grid finder (extract stage ...)", "how": "..."}],
 "located_by": {...}, "batches": ["rethink-slice1"],
 "state": "settled", "log": [{"at": "...", "step": "locate", "tool": "blitz 0.1.0", "says": "...", "state": "located"}],
 "decision": {"version": "decide/1", "decision": "ship", "grade": "clean", "held": [], "waits": [], ...}}
```

- `pages[].role`: `grid`, `clues`, `continuation` or `solution`. `area`: `[x0, y0, x1, y1]` in full-scan pixels,
  or null (the whole page); `area_from` names the milestone it came from; `how` how the page was found.
- `state`: `counted`, `located`, `read`, `settled`, `shipped`, `waiting`, `held` or `out`. Decide sets `settled`
  (with `decision.decision` = `ship`), `waiting` or `held`; the ship step (slice 5) sets `shipped`.
- `log`: one line per step run, oldest first: `at`, `step`, `tool`, `says`, and `state` when it changed.
- **Written by the harvest** (`blitz harvest count` and `pair`, slice 3; formats/issue-folder.md): `state`
  `counted` (in the issue's count, its clue lists not linked or a link failed its check), `located`, `held`
  (`held`: a list of reasons, `shape` for a diagramless, `pages (solution): ...` when no printed key fits) or
  `out` (`out`: why the kind is out of scope); `kind` as the issue map gave it; `title_printed`. Each page's
  `area` is in the pixels of the cached page image the harvest read (the page's `size` in the issue's
  pages.json; for archive.org the full scan, for a page folder the folder's image); `clues` and `continuation`
  pages also carry `blocks` (the OCR text blocks named, issue-pages/2) and `set` (a printed clue set, "Easier
  Clues"). `located_by` holds `version` (count/1), the hashes of the issue's pages.json and map.json, the
  map's model and rules, `solution_pointer` (the quote), `doubts` (failed link checks), and after pairing
  `pairing` (pair/1, its decision) and `solution_candidates` when the readers choose. A folder already past
  `located`, or made by another step, is left as it is (count.json says `kept`).
- `voting` (optional): the two readings that vote. Absent, they are the first two readings with role
  `reader`; a re-read collected with `--supersedes <n>` takes reading n's place here.

## readings/

- `<n>.xd`: headers (`Title`, `Feature`, `Difficulty`, `Author`, `Byline`), two blank lines, the grid, two blank
  lines, the clues (`A1. text ~ ANSWER`; a second clue set as `A1 ^Easier: text`). The reader rules are
  `src/blitz/run/READ.md` (reader-rules version in `<n>.json`).
- `<n>.doubts.tsv`: a header line, then `where`, `wrote`, `confidence` (`likely`, `guess`), `how` (`sight`,
  `context`), `alternative`, `why`. `where` is a header name, a clue label (`A12`, `A12^Easier`), `cell r3c4`,
  `grid` or `shape`; collect refuses a doubt whose `where` is none of these or names no value of that
  reading, or whose confidence or how is another word, and decide waits on one.
- `<n>.json`: `reading`, `role` (`reader`: one of the two that vote; `extra`: compared and reported, no vote),
  `model`, `rules`, `pages` (sha256 of each full page image the reader was given), `tokens`, `seconds`, `made`,
  `tool`, `xd` and `doubts` (sha256 over LF), `notes` (the reader's notes.md), `supersedes` (a re-read).

## compare.json

`readings` (the two voting readings), `counts` (`values`, `agreed`, `differ`, `agreement`, `by_kind`), and
`differ`: one entry per differing value:

- `id`: `header:<Name>`, `grid` (the shape), `cell:r<row>c<col>`, `clue:<label>`; `kind` is its prefix;
- `values`: `{"<n>": value or null}` for both readings (null: not written);
- `route`: `{"to": "adjudicate" | "person", "why", "id", "crop"}` (adjudicate);
- `settled`: null, `{"by": "adjudicator", "value", "reading"}` or `{"waits": why}`.

`extra`, when an extra reading exists: its agreement with each voting reading, and how it read the pair's
agreed values and their differences. `adjudication`: the adjudicator's model, tokens, seconds and counts.

## trace.json

`version` (the aligner's version and thresholds), `pages` (which OCR record each page's text came from),
`counts`, `values` (`clue:<label>` and `header:<Name>`: `tightness` `tight`, `loose` or `page`; `boxes`:
`[{"page", "scan", "leaf", "box"}]`; `score`, `margin`, `ocr`: the OCR's text there) and `squares`
(`grid` and `solution`: `tightness`, `page`, `from`, `black_mismatches`, `cells`: `{"r1c1": [x0, y0, x1, y1]}`).
Squares are tight only when the finder's lattice has every black square where the readings do.
A clue ships only with a tight or loose box (a clue with no entry has none). Headers are traced when the
OCR has them, but decide asks no box of them (design/rethink.md §2): Difficulty marks have none.

## checks.json

`of` (what was checked), `passed`, `failed`, `skipped`, `checks` (`code`, `ok` true / false / null for
skipped, `says`) and `readings_fail` (the checks each reading fails on its own). `answers-fit` is taken on
each voting reading (the merge's answers are its grid's letters, so there it could not fail).

## calls.jsonl

One JSON object a line, only appended to: `at`, `value` (a value id), `readings` (the voting pair's values),
`choice`, `picked_reading`, `chosen`, `seen`, `who`, `how` (`sight` or `context`), `crop` (`tightness` of what
was shown, and the crop's `sha256` for a model), `why`, `settles` (true when the call settles the value) and
`waits` (why not).

- **A model's call** (adjudicate): `who` `{"kind": "model", "model", "rules"}`; `choice` `1`, `2`, `cannot tell`
  or `neither`. Its settle in `compare.json` counts only with this line (same value, same chosen value).
- **A person's call** (the call page, `/review/puzzle/?p=<pid>&v=<value id>`; taken in by `blitz puzzle
  take-calls`): `who` `{"kind": "person", "name", "account"}`; `choice` one of `reading` (`picked_reading`),
  `typed` (`"typed": true`), `cannot tell` (a clue or header becomes `[unreadable]`, a square `?`), `misprint`
  (the value as printed, from a reading or typed, and `correction`, the proposed correction for the edition step)
  or `wrong` (settles nothing: the puzzle waits on the value until a later call); `site`: `{"source", "id"}`,
  the row it came from (`supabase:<project ref>` or `local:<file>`; a row is taken once, by both); `taken_in`:
  when; `shown`: the value the page showed (`value`, checked at take-in) and the transcription's hash. The latest
  person's call on a value stands, over both readings and any model's settle.
- **A local test's or an agent's call** (rows from the local stand-in, taken only with `--local-ok`): `who.kind`
  `local test` or `agent`, `settles: false`. Kept and shown; it settles nothing.

## transcription.xd

The reader form, made by decide from the agreed values, the settled values, and reading 1's value where a
difference waits; answers are the grid's. After the clues, notes lines `Solved, not read: <ids>` (values a
reader decided by context and rated likely), `Settled by a model, from sight: <ids>`, and for people's calls
`Called by a person: <id> (<name>, <choice>)`, `Typed by hand: <ids>`, `Left unreadable by a person: <ids>` and
`Misprint, as printed: <id> (proposed correction: <text>)`.

## puzzle.json `decision` (decide/3)

`decision` (`ship`, `wait`, `hold`), `grade`, `held`, `waits` (each reason, naming its value id first where
there is one), `solved_not_read`, `settled_by_model`, `called_by_person`, `typed`, `misprints`, `marked_wrong`,
`unsettled` (differences no call settles), `doubts` (each reader's doubt with the value id it names: what the
puzzle page badges), `transcription` (its sha256) and `inputs`. The puzzle page draws these as recorded.
