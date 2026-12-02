# gxd import findings (`gxd-import-findings/1`)

What gxd's downloader says of a publication's published editions when it tries to take them: which it
can take, which it holds back or refuses, and why. gxd is one downstream reader of an edition
(`design/publishing-editions.md`); this file is how its answer comes back to the people who can fix the
puzzle, on the batch page, beside the scan.

- **Written by** gxd's downloader, on a dry run that fetches and converts the editions and writes nothing
  to gxd or its store: `gxd-downloader epp --pubid <pubid> --dry-run --findings <path>`
  (century-arcade/gxd-downloader).
- **Kept in** the publication's repository as `pipeline/gxd-import.json`, committed like the ship record.
- **Read by** `blitz ship` (`ship.gxd_import`), which puts each finding on its puzzle in the ship record
  (`formats/ship-record.md`: `gxd` on a puzzle, `gxd_import` on the batch) with the proof page row it
  points to. The batch page's **gxd import** list draws the record and works nothing out.

It says what was true at one commit of the publication. It is made again after the edition changes; a
record made from an older file says so by its `made` and `commit`.

```json
{
  "format": "gxd-import-findings/1",
  "made": "2026-12-02T10:00:00Z",
  "by": "gxd-downloader epp --dry-run",
  "pubid": "games",
  "repo": "EveryPuzzleProject/games",
  "commit": "22a625e38b202acc2eb41623ed97af61f9c6aac4",
  "counts": {"published": 110, "due": 110, "converted": 104, "held": 6, "error": 0},
  "policy": [{"code": "GX008", "says": "letter suffix out of order", "xdids": ["games1977-09-01e"]}],
  "puzzles": [
    {"xdid": "games1977-09-01g", "outcome": "held",
     "findings": [{"code": "no-title", "level": "held",
                   "says": "no Title: the paper printed none, and gxd's files need one",
                   "where": "header:Title"}]}
  ]
}
```

| Field | Holds |
|---|---|
| `format` | `gxd-import-findings/1`. A file with another value is not read: the batch page says the import is not recorded, and why |
| `made`, `by` | when the dry run ran (UTC), and the command |
| `pubid`, `repo`, `commit` | the publication as gxd knows it, its repository, and the commit its manifest was read at |
| `counts` | `published`: every published edition of the publication at that commit. `due`: the editions this dry run tried (a run against a store skips the ones already fetched). Of those, how many it `converted`, `held` back, or failed on (`error`): the three add up to `due`. A file made before `due` existed gives only the ones it tried, as `published`; the batch page then says how many were tried and no total |
| `lint` | `{tool, version}`: the lint whose errors and warnings are among the findings, when the dry run ran one |
| `policy` | findings about ids or the series as a whole, not one puzzle to look at: `{code, says, xdids}`. Shown as one line on the list, not on each puzzle |
| `puzzles` | only the puzzles with a finding a person should look at. One that converts clean is counted and not listed |

A puzzle: `xdid` (the publication's, as in `shipped.tsv`), `outcome` (`converted`, `held`, `error`: the
dry run's own word), `edition_sha256` (the `edition_sha256` of the puzzle's row in the `shipped.tsv` the
run read: which edition the findings are about, so a reader can tell when it has been remade since),
`gxd_xdid` when the downloader knows it (the id gxd's import would file the puzzle
under: gxd letters a date's puzzles as they arrive, so it need not be the publication's; gxd's receipts
map one to the other) and `findings`, each:

| Field | Holds |
|---|---|
| `code` | a short stable name of the downloader's (`no-title`, `no-key`), or the lint rule's id (`XD002`) |
| `level` | `held` (gxd won't take the file until it is mended), `error` (it would fail gxd's checks), `warning` (taken, with a doubt). Lint's info level is left out. Any other value is read as `warning` |
| `says` | the reason in plain words, as the downloader prints it. The batch page shows it as it is |
| `where` | the place in the puzzle, when known: `header:<Name>`, `grid`, `cell:r<row>c<col>` (a square, 1-based), `key`, `clue:<label>` (`clue:A12`, `clue:D3^Easier`), or `""` for the puzzle as a whole |

`blitz ship` adds `row` to each finding: the proof page row for its `where` (`header:Title` is
`ev:title`, `header:Notes` is `notes`; `grid` and `key` are `grid`; a square and a clue are their own
rows; anything else has none, and the link opens the page at its top).

**Nothing in the file is trusted for its type or size.** `blitz ship` keeps text as text (cut at 500
characters for `says`), counts only when they are whole numbers under the five names above, `lint`'s
`tool` and `version` only, at most 50 findings a puzzle; an entry that isn't in the form is left out.
A file that isn't JSON or isn't this format is a `problem`: the batch page says the import is not
recorded, and why. A UTF-8 byte-order mark is read past.
