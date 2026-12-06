# Header review (`header-review/1`)

A model reads the headers of every published edition of a publication as one table, and says which values are unlike
the rest. Per-puzzle review judges one puzzle against its own OCR, and there an Author of "Mike Shenk Hard Clues" or a
Title with stars in it can pass: it is what the box held. The edition check ([edition-check.md](edition-check.md))
looks only for the forms it was told of. Read as a table, with every other Author a person's name, the odd one is
plain.

It is a diagnosis and nothing else. The reviewer changes no puzzle and types no value: a finding names puzzles and a
header, and the value shown with it is the edition's own, taken from the table when the findings are collected. What
to do about a finding is decided on the proof page.

Three steps, each kept in the publication's repository:

| Step | Command | Writes |
|---|---|---|
| table | `blitz header-review <pub> --table --write` | `pipeline/header-review/table.json` |
| findings | a model, once, by the instructions below | `pipeline/header-review/findings.json` |
| collect | `blitz header-review <pub> --write` | `pipeline/header-review.json` |

`blitz ship` reads the collected file (`ship.header_review`) and puts each finding on its puzzle in the ship record
([ship-record.md](ship-record.md): `hreview` on a puzzle, `header_review` on the batch). The batch page's **Header
review** list draws the record and works nothing out.

## The table (`header-review-table/1`)

```json
{"format": "header-review-table/1", "made": "...", "by": "blitz header-review --table", "pubid": "games", "commit": "...",
 "headers": ["Title", "Author", "Byline", "Feature", "Difficulty", "Number", "Date", "Clue sets"],
 "sha256": "<of the headers and every puzzle's id, edition and values>", "skipped": [],
 "puzzles": [{"xdid": "games1977-09-01f", "pid": "games1977-09-01-L036", "batch": "games-1977-79",
              "edition": "edition/games1977-09-01f.xd", "edition_sha256": "...", "size": "21x21",
              "headers": {"Title": "Murphy's Law", "Author": "J.L.", "Byline": "by J.L.", "Number": "6", "Date": "1977-09-01"}}]}
```

Every published edition in the manifest, in the order of their ids. `headers` (top) are the headers read, of Title,
Author, Editor, Byline, Feature, Difficulty, Number, Date and Clue sets, that at least one edition has; a puzzle's
`headers` has only the ones its edition has, as the file has them. `size` is the grid's width by its height, for
telling one kind of puzzle from another; it is not a header and no finding is about it. A value longer than 300
characters is cut and ends in `…`, so a cut value says it was cut. `skipped` are the editions
not read (in the sectioned form, or with no file). The table's `sha256` is what the reviewer's file answers to.

## The findings (`header-review-findings/1`)

```json
{"format": "header-review-findings/1", "table_sha256": "<the table's sha256>", "by": "claude-opus-5-5", "at": "2026-12-06T18:00:00Z",
 "says": "Read all 99 rows. Authors are people's names but for two; one constructor is written two ways.",
 "findings": [{"code": "not-a-name", "header": "Author", "xdids": ["games1980-03-01c"], "says": "a job title, not a name: every other Author here is a person"},
              {"code": "name-variant", "header": "Author", "xdids": ["games1978-05-01b"], "says": "the same constructor as the Author of 14 other puzzles, written here without the middle initial"}]}
```

| Field | Holds |
|---|---|
| `table_sha256` | the table that was read. Findings about a table since made again are refused: the review is to be done again |
| `by`, `at` | the model that read it, and when (UTC) |
| `says` | one or two sentences, for a person: how many rows were read, and what was found |
| `findings` | `{code, header, xdids, says}`, two hundred at most; an empty list says nothing was found. `header` is one of the table's `headers`; `xdids` are the puzzles the sentence is true of, sixty at most |

| Code | Level | What the reviewer saw |
|---|---|---|
| `not-a-name` | error | an Author or Editor that is not a person's name: a job title, a feature's name, words of the page |
| `wrong-header` | error | a value that belongs under another header: a byline in the Title, a feature's name as the Title |
| `run-on` | error | a value that runs on into other printed text |
| `marks` | warning | a value that carries marks the others do not: stars, stray punctuation, a difficulty's symbols |
| `name-variant` | warning | one person written more than one way |
| `disagrees` | warning | two headers of one puzzle that do not agree: an Author that is not the Byline's |
| `missing` | warning | no value where the publication's other puzzles of its kind have one |
| `outlier` | warning | a value unlike the rest of the publication's in its form |
| `other` | warning | something else about a header that a person should look at |

### For the reviewer

You are given the table and nothing else: no scan, no packet, no edition file.

1. Read every row. Take one header at a time, down the whole column, and learn what the publication's values look
   like: how its authors are written, what its titles are, which features and difficulties it has.
2. Then find the values that are unlike the rest, and say why in a sentence a person can check against the table
   ("the only Author with a comma and a town"). Compare headers within a row too: an Author with its Byline, a Title
   with its Feature.
3. One finding per thing seen. A thing true of several puzzles is one finding that names them all. For a name
   written more than one way, name the puzzles with the rarer form, and say in the sentence which form the others
   have and how many they are.
4. Write the findings file. In `says`, how many rows you read and what you found.

Rules:

- **Diagnose; never transcribe.** You write the findings file and nothing else. Do not say what a value should be
  unless the table itself shows it (the other puzzles' form of a name, the row's own Byline). You have not seen the
  page: a guess at what was printed is not a finding.
- A finding is about a value in the table. `missing` is the one code for a header a puzzle does not have, and only
  where the publication's other puzzles of its kind do.
- What the whole publication does is not a finding: if every Author is initials, initials are its form.
- A Title that is the row's own Feature is not a finding: a puzzle printed with no name of its own takes its
  feature's name, by rule.
- Judge the headers only. The `size` column is there to tell kinds of puzzle apart.
- Name puzzles by their `xdid`, exactly as the table has it. Check each against the table before writing it.
- When you are not sure a value is wrong, it is `outlier` or `other` with what you saw, not an error.
- The findings are checked by a person against the same table. Say only what the table shows.

## The collected file (`header-review/1`)

```json
{"format": "header-review/1", "made": "...", "by": "blitz header-review", "pubid": "games", "commit": "...",
 "state": "reviewed",
 "table": {"made": "...", "commit": "...", "sha256": "...", "headers": ["Title", "Author"], "puzzles": 99, "skipped": 0},
 "reviewer": {"by": "claude-opus-5-5", "at": "...", "says": "..."},
 "codes": [{"code": "not-a-name", "level": "error", "looks_for": "...", "found": 2}],
 "counts": {"read": 99, "findings": 7, "named": 12, "clean": 87, "error": 2, "warning": 10, "remade": 0, "gone": 0, "new": 0},
 "remade": [], "gone": [], "new": [],
 "puzzles": [{"xdid": "games1980-03-01c", "level": "error", "edition_sha256": "...",
              "findings": [{"code": "not-a-name", "level": "error", "header": "Author", "where": "header:Author",
                            "value": "Crossword Editor", "says": "a job title, not a name: every other Author here is a person", "with": []}]}]}
```

In `codes`, `found` is how many puzzles a code was found in, not how many findings. `state` is `reviewed`; `waiting` when the table has no findings file yet; `refused`, with why in `refused`, when the
file is there and does not hold up. Only `reviewed` has `reviewer`.

Collecting trusts nothing in the findings file for its type, its size or its sense. The file is refused, whole, when:

- it is not in the format, or is about a table since made again;
- it has no `says`, or no list of findings;
- it has more than two hundred findings (none is cut);
- a finding has no known code or no sentence, names a header the table does not have, names no puzzle, one twice,
  more than sixty, or one the table does not have;
- a finding other than `missing` is about a header none of its puzzles has a value for;
- a `missing` finding names a puzzle that has the header.

`puzzles` are only the ones a finding names: `level` is the gravest of its findings; each finding has the `value` the
table has for that header in that puzzle (the reviewer never supplies it), `where` as `header:<Name>` (a place as in
[gxd-import-findings.md](gxd-import-findings.md)), and `with`, the other puzzles the same finding names.

| List | Holds |
|---|---|
| `remade` | puzzles of the table whose edition is not the one the table read: make the table again and have it read again |
| `gone` | puzzles of the table that are no longer published. Their findings are kept |
| `new` | editions published since the table was made, which nobody has read |
