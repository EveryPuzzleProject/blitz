# Edition check (`edition-check/1`)

What a mechanical read of every published edition of a publication finds, as one pass. Per-puzzle review
judges one puzzle against its own OCR. This looks at the files themselves and across the set, for what
shows only there: squares still unknown though a key was matched, clue numbers that don't fit the grid,
answers no other puzzle in gxd has, garbled notes, one constructor spelled three ways.

- **Written by** `blitz edition-check <pub> --words <answers file> --write` (`src/blitz/check.py`). It reads
  `shipped.tsv` and the `edition/` files and nothing else: no scan, no packet, no model.
- **Kept in** the publication's repository as `pipeline/edition-check.json`, committed like the ship record.
- **Read by** `blitz ship` (`ship.edition_check`), which puts each finding on its puzzle in the ship record
  (`formats/ship-record.md`: `edcheck` on a puzzle, `edition_check` on the batch) with the proof page row it
  points to. The batch page's **Edition check** list draws the record and works nothing out.

A finding says where to look. It changes no puzzle and holds none back: what to do about it is decided on
the proof page.

It says what was true at one commit. It is made again after editions change; each puzzle carries the
fingerprint of the edition it read, so a reader can tell a finding about an edition since remade.

```json
{
  "format": "edition-check/1",
  "made": "2026-12-03T20:00:00Z",
  "by": "blitz edition-check",
  "pubid": "games",
  "commit": "dfea21b0...",
  "counts": {"published": 100, "checked": 100, "clean": 40, "error": 3, "warning": 57, "skipped": 0},
  "checks": [{"code": "unknown-squares", "level": "error", "looks_for": "squares still unknown in a grid whose answer key was matched", "ran": true, "found": 1}],
  "answers": {"gxd_commit": "90bf62f6...", "made": "2026-12-03T19:40:00Z", "puzzles": 171803, "exclude": "games", "sha256": "..."},
  "skipped": [],
  "policy": [{"code": "author-variant", "says": "“William Lutwiniak” (14) is also spelled “WILLIAM LUTWINIAK” (1)", "xdids": ["games1977-09-01b"]}],
  "puzzles": [
    {"xdid": "games1981-07-01b", "outcome": "warning", "edition_sha256": "...",
     "findings": [{"code": "unseen-answers", "level": "warning",
                   "says": "3 answer(s) of 6 letters or fewer that no puzzle in gxd has: SBAGS (A12), HUSHS (D4), SORDER (D30): letters read wrong, or squares that hold more than a letter",
                   "where": "clue:A12"}]}
  ]
}
```

| Field | Holds |
|---|---|
| `format` | `edition-check/1`. A file with another value is not read: the batch page says the check is not recorded, and why |
| `made`, `by`, `pubid`, `commit` | when it ran (UTC), the command, the publication, and the commit of its repository it read |
| `counts` | `published`: every published edition in the manifest. `checked`: those it read. `skipped`: those in a form it does not check (a sectioned xd), with no file, or whose file is not text. Of the checked: `clean`, `error` (at least one error), `warning` (doubts only) |
| `checks` | every check the command knows: `code`, `level`, `looks_for` (in plain words), `ran` (false when it could not run: `unseen-answers` without an answers file), `found` (how many puzzles) |
| `answers` | the answers file the `unseen-answers` check compared with: gxd's commit, when the file was made, how many puzzles it holds, the shelf left out (the publication's own, which would vouch for itself), the file's sha256. Absent when no file was given |
| `skipped` | the ids of the editions not checked |
| `policy` | what was found across the publication, not in one puzzle: `{code, says, xdids}`. Shown as one line on the list |
| `puzzles` | only the puzzles with a finding. One that reads clean is counted and not listed |

A puzzle: `xdid`, `outcome` (`error` or `warning`: its gravest finding), `edition_sha256` (of the text the run
read, line ends as LF, as the manifest fingerprints an edition) and `findings`, each `{code, level, says, where}`. `where` is a place as in
[gxd-import-findings.md](gxd-import-findings.md): `header:<Name>`, `grid`, `cell:r<row>c<col>`, `clue:<label>`.

## The checks

| Code | Level | Looks for |
|---|---|---|
| `unknown-squares` | error | squares still unknown in a grid whose answer key was matched |
| `not-letters` | warning | squares that are not letters, which no `Rebus` header explains |
| `numbering` | error | clue numbers that don't fit the grid: an answer with no clue, a clue with no answer, a number given twice, a line among the clues that is not a clue |
| `answer-differs` | error | a clue whose answer is not the grid's |
| `short-answers` | warning | answers under three letters |
| `asymmetric` | warning | black squares that are not symmetric |
| `no-clue-text` | warning | clues with no text |
| `odd-clue` | warning | a clue of one or two characters, or with characters a printed clue rarely has (at most five listed) |
| `unseen-answers` | warning | two or more answers of six letters or fewer that no puzzle in gxd has |
| `garbled-notes` | warning | a line of the notes that reads as broken OCR |
| `notes-twice` | warning | a line of the notes that is there twice |
| `clues-in-notes` | warning | a line of the notes that reads as clues run together ("47 Aggregate 48 Boot part 49 German pronouns") |
| `no-title` | error | no Title |
| `title-form` | warning | a Title that ends in marks or carries a byline |
| `no-author` | warning | no Author |
| `author-form` | warning | an Author that is more than a name, initials only, or all in capitals |
| `author-variant` | warning | an Author spelled another way on more of the publication's puzzles (first and last name compared, any case) |
| `byline-form` | warning | a Byline that carries marks, or opens as few of the publication's do (not "by", and not an opening that a tenth of its Bylines and at least five share, such as Judge's "Submitted by") |

How the grid is read: `#` is a black square and `_` a square outside the puzzle's shape (neither is part of an
answer); `.` is a square not known; a lowercase letter is a marked square and counts as its letter; a square the
`Rebus` header names is spelled out before an answer is compared with its clue's line. Each further clue set
(`A4 ^Easier:`) is numbered against the grid on its own.

A check is a doubt, not a verdict. `asymmetric` and `short-answers` are true of a puzzle that breaks the
rules on purpose; `unseen-answers` of a themed puzzle; `odd-clue` of a clue that is a number. They are
listed so a person looks once.

## The answers file (`gxd-answers/1`)

`blitz edition-check <pub> --words <file> --make-words <gxd checkout>` makes it: every answer of three letters
or more in the grids of gxd's puzzles, with how many puzzles have it, leaving out the publication's own
shelf. `{format, made, gxd_commit, exclude, puzzles, answers: {ANSWER: count}}`. It is kept outside the
repositories (it is several megabytes and made from gxd, which is private) and made again when gxd moves.
