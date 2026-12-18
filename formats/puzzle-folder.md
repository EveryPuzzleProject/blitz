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
| `trace_recheck.json` | a newer toolset traced the puzzle again and found the same boxes: trace.json stands as it was | trace |
| `checks.json` | each mechanical check, pass, fail or skipped | checks |
| `calls.jsonl` | every call on a value: by a model adjudicator, or by a person on the call page | adjudicate; take-calls |
| `transcription.xd` | the puzzle as printed, made from the readings and calls by rule | decide |
| `puzzle.json#shipped`, `#ships` | the ship: its xdid, batch, xd, edition, manifest row and tools; earlier ships | ship |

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
- `decision.waits_on`: `[{"value", "why", "kind"}]`, each reason that names a value; `kind` (decide/7) is `differ`,
  `wrong`, `guess`, `correction` (a proposed misprint fix a person confirms) or `nobox`. The puzzle page groups
  the waits by it and by the kind of value (key square, printed label, clue, header, grid).
- `log`: one line per step run, oldest first: `at`, `step`, `tool`, `says`, and `state` when it changed.
- **Written by the harvest** (`blitz harvest count` and `pair`, slice 3; formats/issue-folder.md): `state`
  `counted` (in the issue's count, its clue lists not linked or a link failed its check), `located`, `held`
  (`held`: a list of reasons, `shape` for a diagramless printed with no grid, `pages (solution): ...` when no printed
  key fits; a diagramless printed with a blank grid is located, its `located_by.grid_from` naming the key whose black
  squares are its grid, and the readers are told to take the grid from the key) or
  `out` (`out`: why the kind is out of scope); `kind` as the issue map gave it; `title_printed`. Each page's
  `area` is in the pixels of the cached page image the harvest read (the page's `size` in the issue's
  pages.json; for archive.org the full scan, for a page folder the folder's image); `clues` and `continuation`
  pages also carry `blocks` (the OCR text blocks named, issue-pages/2) and `set` (a printed clue set, "Easier
  Clues"). `located_by` holds `version` (count/1), the hashes of the issue's pages.json and map.json, the
  map's model and rules, `solution_pointer` (the quote), `doubts` (failed link checks), and after pairing
  `pairing` (pair/1, its decision) and `solution_candidates` when the readers choose. A folder already past
  `located`, or made by another step, is left as it is (count.json says `kept`), except who confirmed its clue link
  (`link_confirmed` and its doubt line follow the latest decision) and a pin naming its key (pair). A pin that moves
  the key of a folder already read sends it back to `located`, with `read_again` (the voting readings made on the
  other key) and a hold in `held`, "read on another key: …", which decide reads; collecting re-reads in their place
  (`--supersedes`) lifts both.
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
  `tool`, `xd` and `doubts` (sha256 over LF), `notes` (the reader's notes.md), `supersedes` (a re-read); `usage`,
  `dollars`, `dollars_from` when measured (below).

A model task's cost: `tokens` and, when they were measured (`blitz drive`: from the task's subagent transcript; GAMES 1986: from `claude -p`'s own report), `usage` (tokens by kind: `input`, `output`, `cache_read`, `cache_write`; `tokens` is then their sum), `dollars` (list prices, every attempt counted) and `dollars_from`. Records made from the Agent tool's usage notice (GAMES 1983-85) have no `usage`: their `tokens` is the agent's last context size, not its whole use, so the results page's blend understates them (design/run-driver.md). A task whose transcript was not found has no `usage` and `tokens` null. (GAMES 1986's `claude -p` records may carry `unmeasured_attempts`: attempts that timed out with no report, so their dollars are a floor.) The results page says, per batch, how many model tasks have measured dollars, and marks a batch's dollars as a floor (≥) when any task is unmeasured.

## compare.json

`readings` (the two voting readings), `counts` (`values`, `agreed`, `differ`, `agreement`, `by_kind`), and
`differ`: one entry per differing value:

- `id`: `header:<Name>`, `grid` (the shape), `cell:r<row>c<col>`, `clue:<label>`; `kind` is its prefix;
- `values`: `{"<n>": value or null}` for both readings (null: not written);
- `route`: `{"to": "adjudicate" | "person", "why", "id", "crop"}` (adjudicate);
- `settled`: null, `{"by": "adjudicator", "value", "reading"}` or `{"waits": why}`.

`extra`, when an extra reading exists: its agreement with each voting reading, and how it read the pair's
agreed values and their differences. `adjudication`: the adjudicator's model, tokens, seconds and counts, and its
`usage` and `dollars` when measured (readings/<n>.json above).

## trace.json

`version` (the aligner's version and thresholds), `pages` (which OCR record each page's text came from),
`counts`, `values` (`clue:<label>` and `header:<Name>`: `tightness` `tight`, `loose` or `page`; `boxes`:
`[{"page", "scan", "leaf", "box"}]`; `score`, `margin`, `ocr`: the OCR's text there) and `squares`
(`grid` and `solution`: `tightness`, `page`, `from`, `black_mismatches`, `cells`: `{"r1c1": [x0, y0, x1, y1]}`).
Squares are tight only when the finder's lattice has every black square where the readings do.
A solution page with no area in puzzle.json (the World's keys, located by page) gets the key finder's pattern fit
(trace/4: xword-ocr fit-keys, the readings' black squares fitted onto the whole page), recorded as `squares.solution.fit`
(`found`, `mismatches`, `near_limit`, `squares`, `box`, `pitch`, `record`, `version`; `used`, or `why` not). A fit within
the finder's near-miss limit is the key's `area`, divided evenly into `cells` (loose); beyond it the squares stay
`page` and `why` says so. The puzzle page draws the key from these, or shows the whole solution page.
A clue ships only with a tight or loose box (a clue with no entry has none). Headers are traced when the
OCR has them, but decide asks no box of them (design/rethink.md §2): Difficulty marks have none.

A new toolset (a new stamp, e.g. a repin of xword-ocr) traces again, but trace.json is written again only when what it
records about the page differs (`values`, `squares`, `pages`, `counts`) or what it was made from does (`request`,
`readings`, `grid_settings`, `inputs`). The stamps (`toolset`, `version`, `made`, `seconds`, `tool`, `carried_from`) are
not compared. When the page is the same, trace.json stays byte for byte, so checks and decide stay standing (settled
and shipped puzzles too), and `trace_recheck.json` records the look: `trace` (the text hash of the trace.json it is
of: replaced with it), `made_by` (the toolset that made trace.json), `compared`, and `rechecks` (`toolset`, `version`,
`request`, `at`, `seconds`, `tool`, one per look), with a line in puzzle.json's log. That toolset then counts as having
traced the puzzle (run once).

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
  or `wrong` (settles nothing: the puzzle waits on the value until a later call), or `right` (an audit mark from
  check mode: settles, waits on and changes nothing, and is never the standing call on a value); `site`: `{"source", "id"}`,
  the row it came from (`supabase:<project ref>` or `local:<file>`; a row is taken once, by both); `taken_in`:
  when; `shown`: the value the page showed (`value`, checked at take-in) and the transcription's hash. The latest
  person's call on a value stands, over both readings and any model's settle. `via` (since slice 5): how the page
  asked, `call` (a value opened), `check` (check mode: the audit) or `report` (a bug report). The results page's
  accuracy counts people's `right` and `wrong` marks with `via: check`, the latest per value.
- **A local test's or an agent's call** (rows from the local stand-in, taken only with `--local-ok`): `who.kind`
  `local test` or `agent`, `settles: false`. Kept and shown; it settles nothing.

## transcription.xd

The reader form, made by decide from the agreed values, the settled values, and reading 1's value where a
difference waits; answers are the grid's. After the clues, notes lines `Solved, not read: <ids>` (values a
reader decided by context and rated likely), `Settled by a model, from sight: <ids>`, and for people's calls
`Called by a person: <id> (<name>, <choice>)`, `Typed by hand: <ids>`, `Left unreadable by a person: <ids>` and
`Misprint, as printed: <id> (proposed correction: <text>)`.

## puzzle.json `decision` (decide/5)

`decision` (`ship`, `wait`, `hold`), `grade`, `held`, `waits` (each reason, naming its value id first where
there is one), `solved_not_read`, `settled_by_model`, `called_by_person`, `typed`, `misprints`, `marked_wrong`, `misprints_proposed` (decide/4: a reader's suspected misprint on a value that ships as printed, from a
"misprint?" doubt or a reader saying a space is missing: `{value, printed, meant, by, why, class, applies, unconfirmed}`;
since decide/5 only those that apply on their own: equal after dropping accents, folding quote marks and adding
whitespace (`class` accent, quote mark, space), or differing after those only in letters (`class` letters,
`unconfirmed`: true); ship hands each to the edition as a correction of kind `proposed by a reader`, or
`proposed by a reader, unconfirmed` for letters, whose edition note says no person confirmed it; a person's call on the
value stands instead), `misprints_waiting` (decide/5: the other proposals, same shape, `class` naming what they touch:
a blank, an apostrophe, a hyphen, a period, a comma, a case change, a space removed; the puzzle waits on each value
until a person's misprint or reading call),
`unsettled` (differences no call settles), `doubts` (each reader's doubt with the value id it names: what the
puzzle page badges), `transcription` (its sha256) and `inputs`. The puzzle page draws these as recorded.

## Shipping: `puzzle.json` `shipped` and `ships` (ship/1)

`blitz puzzle ship <folders> [--batch B] [--dry-run] [--no-calls]` (src/blitz/run/ship.py; design/rethink.md
slice 5). First it takes the site's calls in (as take-calls; `--no-calls` skips it): each puzzle with a new call
other than a `right` mark goes back to `waiting` on those values if it had shipped, and decide runs again. Then it
ships each folder that is ready: state `settled`, decision `ship`, the transcription the decision names, and no
input changed since decide. A ship touches only its puzzle:

- `xd/<xdid>.xd` in the publication repo: `transcription.xd` without decide's provenance notes (`Solved, not read`,
  `Settled by a model`, ...: they stay in the folder and `provenance.jsonl`), with the headers the ship adds after its own (`Date`
  from the issue; `Source` and `Solution-Source`, archive.org links to the grid and solution pages), each recorded
  with where it came from;
- a line appended to `provenance.jsonl` (`run: "puzzle folder"`, `folder`, `pid`, `batch`, `xd` fingerprint,
  `shipped {at, made, rule, grade, by, why}`, `corrections` (people's misprint calls, and the readers' proposals), `check`, `sources`,
  `transcription_sha256`, `decision`, `headers_added`, `tools`, `proof_url`, and `replaces`: the old pipeline's
  row when the folder re-ships a puzzle that shipped before it);
- the edition step (`edition.run`, only that xdid): `edition/<xdid>.xd`, its row of `shipped.tsv` and its entry in
  `pipeline/edition.json`. Every other puzzle's row and entry are carried over as they were.

The xdid is, in order: the one it shipped with; an alias in `pipeline/ids.tsv`; the pin in `fixes/xdids.tsv` for
the grid page, or for the same grid in the other scan (`count.json` `twins`); else the date's next free letter,
pinned in `fixes/xdids.tsv`. The batch is the one it shipped in, else `--batch`, the batch file listing it
(`batches/<name>.tsv`), or `puzzle.json` `batches[0]`.

`shipped`: `version`, `at`, `xdid`, `xdid_from`, `batch`, `xd` (its path), `xd_sha256`, `xd_fp`, `transcription`
(sha256), `headers` (`[{header, value, from}]`), `edition` (`status`, `path`, `sha256`, `held`, `kinds`),
`manifest` (`status`, `why`, `updated_at`: its row of shipped.tsv; `held` with `not-published` until the owner
publishes the batch's edition; `blitz edition`, run after the mark, brings `edition` and `manifest`
up to date with what it wrote and logs the change, step `edition`), `tools` (`blitz`, `ship`, `decide`, `trace`, `edition`) and `grade`. A re-ship
moves the earlier `shipped` to the end of `ships` and keeps its xdid and batch. Run once: a folder whose
transcription and xd are the ones it shipped is `unchanged` (a puzzle decided again with nothing new goes back to
`shipped`). State `shipped`; a call or bug report taken in puts it in `waiting`, with `shipped` kept, and its xd,
edition and manifest row stand until it ships again.

