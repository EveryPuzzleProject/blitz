# Squares to settle: the list, the answers, the ledger record

The answer-key squares across a batch that need a person: two blind readers agree, each in the square itself, on
the printed letter, and something else says another letter. Each is a call between the print and that other
letter: **the print is right**, **the print is a misprint** (corrected to another letter and noted), or **can't
tell** (the puzzle stays held). The owner approved this three-part answer on 2026-12-14 ("yes go ahead with the
three-part solution for conflicts"); the page is `/review/settle/` (src/blitz/settle.html), the code
src/blitz/settle.py, the design and the next slice design/settle-squares.md.

Three files hold it:

1. **The list**, `settle-squares.json` (`blitz settle-squares build`): the squares and every letter said for each,
   with the record it came from. The page draws it and nothing else.
2. **The answers**, rows of the review site's `square_calls` table (site/schema-12-square-calls.sql), or on the
   local server lines of a local file standing in for it. Anyone signed in may answer.
3. **The ledger record**, `square:<pid>:<cell>` in the publication's `fixes/decisions.jsonl`
   (`blitz settle-squares take-in`): each answer, with who, when, the account and the read it was made on.

## 1. The list: `settle-squares.json`, `"format": "settle-squares/1"`

Written by `blitz settle-squares build <pub> --packets <run's proof packets> [--repo <pub repo>] [--batch B]`.
It reads only what is recorded:

- each packet's `review.json`: `supplied['cell:rRcC']`, the square's read (proof-packet.md, "An answer square read
  from the key's crop"), `findings` (the AI review's `key-misread` findings), `xd_fp`, and `cell_changes`;
- each packet's `puzzle.xd`: the answers and clues through the square, as they stand now;
- each packet's `ai_review.json` (the AI proof review's `review.edits`), and the run's triage `gxdcheck.json`;
- the publication repo's `shipped.tsv` (rows `shipped` or `published`, matched to the packet by the `p=` of their
  `proof_url`), the batch's as-shipped file for the packet, and the edition file `shipped.tsv` names, read only when
  its SHA-256 is the one `shipped.tsv` records;
- the publication repo's `fixes/ship-rule.json` (`owner_ids`) and `fixes/decisions.jsonl` (`square:` records).

**Which squares.** Three kinds (`kind` on each square), from the PM, 2026-12-14:

- **`two readers`**: a `supplied` `cell:` read where both readings are the same letter, or two of three
  (`decided: "2 of 3"`, the letter in `text`: xword-ocr #117), each of those with `how: "square"`, and at least one
  of the sources below says another letter.
- **`one reader`**: an illegible square (review.json `illegible["cell:.."]`, xword-ocr #117: three readers, no two
  reading one letter in the square) where the crossing words give one letter (`letter`, or `word_letter` when it was
  not put in: #117 feef361) and a reader read another letter in the square itself (the record's `against`, where
  recorded). A single in-square reading against the words is a contradiction for a person, not
  an inference.
- **`illegible`**: an illegible square whose crossing words give no one letter (`letter: null`; `fits` the letters
  that fit, maybe none). The puzzle is held; "can't tell" is an answer here.

An illegible square whose words give one letter, with no reader reading another in the square, is an inference
that ships noted (blitz #228, `blitz inferred-squares`): not listed, and `left_out` says so. On an illegible square
the readers' letters (each `how: "square"` reading that is a letter, not "?") and the `crossing words` (its `letter`,
and each of `fits`: `review.json illegible.cell:.. letter` / `fits`) are sources too.

The sources, for every kind:

| source | the letter | cites |
|---|---|---|
| `AI review` | the `suggest` of a `key-misread` finding: the finding's own `cells` entry for the square, else its suggested answer, letter by letter, when the finding's `target` runs through the square and is as long | `review.json findings n=<n>` |
| `proof review` | the AI proof review's edit on the square, applied at ship (`ai_review.json` `review.edits["cell:.."]`) | `ai_review.json review.edits` |
| `gxd` | gxd's near answer for an answer through the square (triage's `gxdcheck.json`, `key_near` and `text_key_near`, at `<harvest>/triage/<run>/` beside `<harvest>/proof/<run>/`): its letter at the square, when it is as long as ours | `triage gxdcheck.json key_near` (or `text_key_near`) |
| `before the read` | the read's `was` (the xd's letter before the read), when it is neither the read letter nor the key reader's: someone had changed the square. Who: the `cell_changes` entry that made it, or "not recorded" | `review.json supplied.was` |
| `published` | the letter that shipped: the batch's ship record's last edit on the square (`pipeline/ship/<batch>/as-shipped/<pid>.json`, `edits.packet` then `edits.records`, its `after`: the same rule as the proof page's mark, blitz #225), else the published edition's letter at the square | the as-shipped file, or the edition file |

A read where the readers split, or where either read from the word (`how: "word"`), is not listed here; `left_out`
says so. Squares the readers did not settle (splits, "?") are not in the packet until the third reader's
`record-reads` records them; the list reads them from the packet then, and shows nothing for them before. A published edition that is not the copy `shipped.tsv` records is not cited, and `left_out` says so.
The key reader's letter (`key_read`) alone never lists a square: the read was there to correct it.

Top level:

| field | |
|---|---|
| `format` | `settle-squares/1` |
| `pub`, `batch` | the publication, and the batch (its ship rule; the list's name on R2) |
| `made` | when it was built (UTC) |
| `packets` | the folder it was built from |
| `repo_commit` | the publication repo's HEAD when it was built |
| `owner_ids` | the ship rule's `owner_ids` (the owner's review-site accounts): the page marks an answer "(the owner)" by its signed-in account, never by the name typed |
| `squares` | below, in packet then square order |
| `counts` | `squares`, `puzzles`, `published` (squares in published puzzles) |
| `left_out` | one line per read not listed and why, and per source not cited and why |

Each square:

| field | |
|---|---|
| `pid`, `cell` | the packet and the square (`r5c9`) |
| `xd` | the packet's `xd_fp` when the list was built |
| `title`, `date` | from the packet's xd |
| `kind` | `two readers`, `one reader` or `illegible` (above) |
| `read` | `{letter, at, by, readings, context, kind, decided?}`: the read as `supplied` (or `illegible`) records it (`readings` as written: `{text, by, how}`). `letter` is the letter the readers settled: `""` on a `one reader` or `illegible` square, which none settled; `kind` is `illegible` there |
| `image`, `box`, `square` | the key image, the crop the readers saw on it, and the square's box: `[x0, y0, x1, y1]` in the image's pixels, as the read records them |
| `now` | the square's letter in the packet's xd now |
| `candidates` | `[{letter, words, from}]`: one per letter said; the read letter first. `words`: `{label: answer}`, our xd's answers through the square with that letter in it. `from`: `[{source, short, detail, cites}]`, each source that says this letter (`blind readers`, `key reader`, `AI review`, `proof review`, `gxd`, `before the read`, `published`), `short` the page's line, `detail` the whole of it, `cites` the record |
| `across`, `down` | `{label, answer, clue, i, n}`: the answers through the square in our xd now, the square at index `i` of `n` |
| `published` | whether the puzzle is published (an edition letter was cited) |
| `proof` | the proof page at the square (`?p=<pid>&k=cell:<cell>`) |
| `choices` | the page's buttons, in order: `[{answer, letter, correction?}]`. A `two readers` square: `print` the read letter, then `misprint` of it corrected to each letter another source (not the key reader) gives. Otherwise, for each letter a reader read in the square: `print` it, then `misprint` of it to each letter another source gives; then `print` each letter another source gives (the readers could not make it out). Can't tell, take back, and one typed letter are always there besides: on a `two readers` square the read letter a misprint for another (`misprint`), on the others the print read from the crop as another letter (`print`). Never `#` (a black square) |
| `decisions` | the ledger's answers on the square when the list was built: each account's latest `{answer, correction, note, by, at, kind, current, site_row}`; `kind` is ship.kind_of's, `current` whether it was made on this read |

`blitz settle-squares publish --list <file> --packets <folder> [--write]` puts the list on R2 at
`<pub>/settle/<batch>.json` with the key images its squares crop (`<pub>/<pid>/answers.png`, where site-publish puts
a packet's); the page opens it with `?pub=<pub>&batch=<batch>`.

## 2. The answers: `square_calls`

One row per answer; rows are never changed or deleted. A person's latest row on a square stands.

| column | |
|---|---|
| `id` | the table's own, counting from 1 |
| `pub`, `batch`, `pid`, `cell` | the square |
| `answer` | `print`, `misprint`, `cannot tell`, or `undecided` (an answer taken back) |
| `letter` | `print` and `misprint`: the letter the print has. On a `two readers` square the read letter; otherwise the one the person picked or typed |
| `correction` | `misprint` only: the letter it should be (one of A-Z, 0-9; never `#`, which would make a letter square black) |
| `note`, `who` | what they wrote, and the name they gave on the page |
| `shown` | what the page showed: `{read, read_at, xd, letters}` (the read letter and its `at`, the packet's `xd_fp`, the candidate letters) |
| `user_id`, `at` | set by the database: the signed-in account, and when |

The local server's file (`~/.blitz-local/square_calls.jsonl` unless `--rows` says otherwise) holds the same rows, one
line each, its `user_id` `local:<who>`, its id the line's number.

## 3. The ledger record: `square:<pid>:<cell>`

`blitz settle-squares take-in <pub> --list <file> [--rows <local file> --local-ok] [--write]` appends one record per
row not yet taken (by its source and id), oldest first:

```json
{"id": "square:collegian1979-04-10-L003:r5c9", "answer": "misprint", "letter": "K", "kind": "two readers", "correction": "H", "note": "",
 "by": "oops6498 (review site)", "via": "review site", "at": "2026-12-15T10:00:00Z", "account": "<user_id>",
 "site": {"source": "supabase:<project>", "table": "square_calls", "row": 12},
 "square": {"pid": "collegian1979-04-10-L003", "cell": "r5c9", "xd": "95c4defc7f68", "read": "K",
            "read_at": "2026-12-14T21:06:02Z", "shown": ["K", "E", "H"]}}
```

`letter` is the printed letter: as read on a `two readers` square, as the person says on the others (the row's
`letter`); `kind` is the square's. `correction` only on a misprint. A row is refused, with why, when its square
is not on the list, when it was made on another read (`shown.read` or `shown.read_at` is not the list's), when a
`print` or `misprint` names no printed letter, or on a `two readers` square another than the read one, when a
misprint gives no letter or the printed one, when it gives no name, when its answer is not one of the four, or when a
`print` or `misprint` is not one the page offers: one of the square's `choices`, or the page's typed field (recorded
with `"typed": true`; any other shape is refused). The site lets any signed-in account insert any row, so this
check is take-in's, not the page's. A letter or correction is one of A-Z, 0-9, never `#`.
Rows from the local file are tests: taken only with `--local-ok`, by `<who> (local test)`, `via: "local test"`,
which counts for nobody.

**Whose answer settles a square** (`settle.standing`): the owner's latest answer on the square's current read, its
kind by `settle.whose`: from the review site, the owner's only when its `account` is one of the ship rule's
`owner_ids` (as the edition button counts, `edition.counts_as_owners`), never by the name typed, which anyone signed
in can type; any other account is a helper. Otherwise as `ship.kind_of` (design/ship.md, "Who can give a Ready"). `undecided` settles nothing. Anyone else's answer is shown, on the page and in the list's
`decisions`, and settles nothing. An answer made on an earlier read (the square read again since: another `at` or
letter) no longer settles it.

Nothing reads a `square:` record to change a puzzle yet: `blitz ship` and xword-ocr 0.x pass over it (checked on
the Collegian ledger: every standing the same with 124 of them appended). Applying a settled square is the next
slice (design/settle-squares.md).
