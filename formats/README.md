# Formats: what each part of the project hands to the next

The project's parts meet at files. Each handoff has one document here that says what the files
hold, and a check that reads them (`blitz check-format`). The design this belongs to is
`design/v3-agent-forward.md`, "The handoffs, written down".

| Handoff | From, to | Document | Check |
|---|---|---|---|
| Page folder: `pages.tsv` and images | fetch to xword-ocr | xword-ocr `docs/sources.md` | not yet |
| **Assembly record**: one issue's parts linked into puzzles, with what it was made from and how long it took | xword-ocr's assembly to every step after it | [assembly-record.md](assembly-record.md) | `blitz check-format` |
| Issue census: every grid, key and clue list with its fate | xword-ocr to blitz | xword-ocr `docs/census.md` (branch 0.x) | not yet |
| **Puzzle folder**: one puzzle's record (`puzzles/<pid>/`): its pages, readings, comparison, boxes, checks, calls and transcription | the run's steps (`blitz puzzle`) to each other and to the puzzle and results pages | [puzzle-folder.md](puzzle-folder.md); the design is `design/rethink.md` | `blitz check-format` |
| **Batch and the run's results**: `batches/<name>.tsv`, its `.cost.tsv`, and `results/<pub>.json` | people and `blitz puzzle results` to the results page (local and R2) | [batch.md](batch.md) | not yet (read by `blitz puzzle results` and the page) |
| **Proof packet**: one puzzle's folder | xword-ocr (and `blitz hand-packets`) to the proof page, review, ship | [proof-packet.md](proof-packet.md) | `blitz check-format` |
| **Squares to settle**: the key squares where two blind readers agree on the print and something else says another letter; the answers; the ledger's `square:` record | `blitz settle-squares build` to /review/settle/; the page's answers (`square_calls`) through `take-in` to the ledger | [settle-squares.md](settle-squares.md); the design is `design/settle-squares.md` | the tests (tests/test_settle.py); take-in refuses a row made on another read |
| Triage record, decisions ledger | inside blitz | `design/ship.md`; xword-ocr `docs/ship-gate.md` (branch 0.x) | not yet |
| **Ship record**: every puzzle of a batch with its status, its queue and its grade | blitz ship to the batch page and any reader | [ship-record.md](ship-record.md) for the grades, the digest and the stubs; `design/ship.md` for the rest | `blitz check-format` (the grade fields) |
| **Annotated xd**: the shipped transcription and its edition | blitz to any reader | [annotated-xd.md](annotated-xd.md); the design is `design/xd-fields.md` | `blitz check-format` |
| **gxd import findings**: what gxd's downloader says of a publication's editions | gxd's downloader to blitz ship and the batch page | [gxd-import-findings.md](gxd-import-findings.md) | none yet (`ship.gxd_import` reads it; a file in another format is shown as not recorded) |
| **Scan audit**: what a model said after comparing the grids of a sample of the published editions with their scans (the plan, a verdict per puzzle, the collected file) | `blitz scan-audit` and its auditors to blitz ship and the batch page | [scan-audit.md](scan-audit.md) | `audit.read_verdict` refuses a verdict that isn't in the format, is about an edition since remade, or points outside the grid; `ship.scan_audit` shows a file in another format as not recorded |
| **Header review**: what a model said after reading the headers of every published edition as one table (the table, the reviewer's findings, the collected file) | `blitz header-review` and its reviewer to blitz ship and the batch page | [header-review.md](header-review.md) | `headers.read_findings` refuses a file that isn't in the format, is about a table since made again, or names a header or a puzzle the table does not have; `ship.header_review` shows a file in another format as not recorded |
| **Edition check**: what a mechanical read of every published edition finds | `blitz edition-check` to blitz ship and the batch page | [edition-check.md](edition-check.md) | none yet (`ship.edition_check` reads it; a file in another format is shown as not recorded) |
| Provenance row (`provenance.jsonl`) | blitz to any reader | `design/ship.md`, "What it writes"; a folder's ship: [puzzle-folder.md](puzzle-folder.md), "Shipping"; its `grade` in [ship-record.md](ship-record.md) | `blitz check-format` (its `grade`) |
| Edition and `shipped.tsv` | blitz to any reader | `design/ship.md`, "The edition" | not yet |

## Rules for a format

- **Version 1 is what was on disk when the document was written.** Nothing is rebuilt to fit a
  document; the document is written to fit the files.
- **The version is a field in the file**, `"format": "<name>/<n>"`. A file without one is
  version 1.
- **A new version is a new section of the same document**, saying what changed and from which
  commit of which writer. A reader says which versions it reads.
- **A change that only adds an optional field needs no new version.** A change to what a field
  means, a field removed, or a field newly required does.
- **The check reads files and nothing else**: no scan, no model, no stage code. It says
  "problem" where a reader would break or be misled, and "note" where a file is a valid older
  form.
- **Field names and coordinates are part of the format.** A view or a tool reads them as
  documented and never works out its own.
