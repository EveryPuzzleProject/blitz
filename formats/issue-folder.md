# The issue folder and the harvest (issue-pages/2, issue-map/1, issue-count/1, issue-pairing/1)

The harvest's record of one issue: `issues/<issue>/` in the publication repo (the issue is its date,
`YYYY-MM-DD`). Design: `design/rethink.md` section 2b; built in slice 3 (`design/rethink-slice3.md`). Written by
`blitz harvest <step> <repo>`; text only. Page images stay in xword-ocr's image cache (and S3), named by scan and
leaf; each page's OCR lines and grids are in xword-ocr's page scans in the run folder, and its stage records in
the repo's `pipeline/` (xword-ocr `stages.py`), so nothing here is recomputed to be read.

| Step | Writes | By |
|---|---|---|
| `scan` | `<run>/pages/<scan>.json` (page-scan/1): every page of every scan: size, OCR lines, grids (box, quad, size, black squares, filled), stage records | xword-ocr `pages` (pagescan.py): the image, OCR and layout stages; on a page with a filled grid, or at the layout stage's 12-grid limit, the finder again with no practical limit (`answer-layout`) |
| `pages` | `issues/<issue>/pages.json` | code (tier one) |
| `map-task` | `<run>/map/<issue>/`: page images drawn with grids and text blocks, `task.md`, `MAP.md`, `task.json` | code |
| (an agent) | `<run>/map/<issue>/map.json` | a model (tier two), by `src/blitz/harvest/MAP.md` |
| `map-collect` | `issues/<issue>/map.json` | code: refuses, or checks every link |
| `count` | `issues/<issue>/count.json`, `puzzles/<pid>/puzzle.json` | code |
| `pair` | `issues/<issue>/pairing.json`, each puzzle's solution page | code, with xword-ocr `fit-keys` |
| (the count page) | `issues/<issue>/marks.jsonl` | a person, on `/review/count/` |
| `results` | `harvest/results.json` | a scoring's output, recorded |

Each step reruns only when its inputs changed: `scan` skips a scan whose page scan exists (and the stages under
it reuse their records); `pages` stands while the page scans' hashes are the same; `map-task` while pages.json
and the map rules are; `map-collect` refuses a map made from another pages.json; `count` leaves a folder alone
when it was written from the same pages.json and map.json, and never touches a folder a later step has worked on;
`count` does not write count.json again when it comes out the same (apart from when it was made); `pair` compares
its inputs first and neither fits nor writes when every window issue's count.json and pages.json, the rules and the
pins hash the same as the pairing.json it made before (`inputs`; an issue sharing window issues with one paired
again is paired again too), and leaves a puzzle.json alone (no write, no log line) when its
pairing comes out the same.

## Rules: `rules/harvest.json` (harvest-rules/1)

What holds for the publication as a rule (`src/blitz/harvest/rules.py`):

- `scans`: `{"from": "sources.tsv"}` (every scan of the issue in the repo's sources.tsv, `main` first) or
  `{"from": "folder", "key": "<item key with {issue}>", "folder": "<page folder>"}` (a page folder written by the
  publication's own fetch code, `rules/fetch_pages.py`, read by xword-ocr's folder source).
- `issue_list`: a TSV with a `date` column: every issue in order (for "next issue").
- `pid`: the puzzle id pattern, `{pub}{issue}-L{leaf:03d}` (the grid page's leaf in the main scan); a second
  puzzle on a leaf adds `b`, `c`, ...; a puzzle found only in another scan adds `-s<n>`.
- `keys`: by era (`from`, `to`): `where` (the order candidates are tried in: `same issue`, `next issue`,
  `later issue`), `window` (issues after the puzzle's that may hold its key), `note`.
- `key_pitch`: `[min, max]` square size in page pixels for the key finder's pattern fit.
- `pattern_fit` (optional, default true): where the key finder's pattern fit runs. true: every page in the window
  that holds an answer grid or an answers heading, and the pages the puzzle points to; `"named"`: only the pages the
  puzzle points to (GAMES: its keys are ruled grids the finder finds, but a big key it may split into pieces, and the
  fit over every answer page of every issue in the window costs a few seconds a page and puzzle); `"window"`: every
  main-scan page of every issue in the window, whatever OCR read there (the Collegian 1980-81: keys white on black
  with no heading or pointer OCR reads; about 3.5 s a page and puzzle); false: never, keys
  only from the finder's answer grids.
- `scope`: per kind, `{"in": bool, "why"}`; kinds are `crossword`, `cryptic`, `variety`, `diagramless`, `arrowword`.
- `features` (optional): `[{title, kind, why}]`, a recurring feature's kind by its printed title (normalised), over
  what the map said of each printing (GAMES's Pencil Pointers: an `arrowword`). Count records it as `kind_from` (and
  `map_kind`); an `arrowword` in scope is counted and held for shape (its clues are printed in the squares: no reader
  rule or trace holds it yet) and not paired. A feature's kind is a count input (`inputs["rules features"]`).
- `pointers` (optional): extra pointer phrasings, `[{"kind", "pattern"}]`.
- `map_note`: what the mapping model should know about the publication.
- `count_issues`: the issues a person counts on the count page.
- `ocr` (optional): `{"tiles": n, "why"}`: the page OCR reads each page in n x n tiles as well as whole (small type).
- `grid` (optional): `{"shaded_blocks": true, "why"}`: the publication printed its blocks as shading (the World's FUN,
  1914), so a blank grid's shaded square is a block whatever its shape and an odd shape keeps its outside squares.
  blitz passes it to every pinned xword-ocr call that reads grids (XWORD_SHADED_BLOCKS, `toolset.grid_env`), and a
  drawn grid's entry in drawn.json records it (a change reads it again).
- `rules/pins.tsv` (optional): pairings a person settled (`issue, leaf, key_issue, key_source, key_scan, key_leaf,
  key_box, by, note`; `key_leaf` -1: no key was printed). `pair` keeps them unless `--no-pins` (a blind measure).
  A pin naming a key reaches a folder already worked on too, one count left as it was (`kept`) included: its
  solution page becomes the pinned key and trace runs again. A folder not shipped whose readings were made on other
  pages goes back to `located` and is read again (its readings stay). `blitz drive` runs pair for an issue a pin
  bears on whose pairing was made from another pins.tsv.
  design/rethink.md §2b names a pages.tsv `answers` column for these; they live here instead, because a pin is a
  person's decision (who, why) about a puzzle and its key, which may be in another issue, while pages.tsv describes
  one source's pages, and not every publication has one (archive.org scans).

## pages.json (issue-pages/2): tier one, by code

`scans`: each scan (`n`, 0 = main; `scan`, `role`, `source`, `pages_total`, `pages_read`, `failed`, `folios_from`,
`page_scan`: the hash of the page scan it was built from, `versions`). `pages`, one per page of every scan:

- `id` `s<n>-L<leaf:03d>`, `scan`, `s`, `leaf`, `folio` (printed page number: the source's page map, else folios
  read in the page's top and bottom bands where three pages agree on an offset, else the folder's page column),
  `size` (the cached image's pixels: every box in these files is in them), `records` (the xword-ocr stage records).
- `grids`: `id` `s<n>-L<leaf>-g<k>`, `box`, `quad`, `rows`, `cols`, `cells` (`#` black, `.` white, letters for a
  filled grid), `filled`, `pitch`, `from` (`layout` or `answer-layout`), `same_as` (the main scan's grid this one
  duplicates) and `same_by`: `folio` (same black squares, same folio, or a leaf within 3 where either has no folio,
  filled or not alike), or `align` (issue-pages/5: same black squares on a grid of at least 100 squares with 8 black,
  where the folios disagree or are missing, chosen so the matched pairs keep both scans' page order; a puzzle never
  matches its own key, printed pages later in both. GAMES 1986-01's backup folio map goes wrong mid-issue and 1986-02's
  main has none: before 5, six crosswords were counted twice, once a scan). A blank grid pairs with a filled one by `align` only where the pairs near it share its leaf offset, so the only copy of a puzzle is never taken for its key. A blockless or barred grid (fewer than 8 black) never aligns: two scans of one count twice unless `folio` pairs them.
- `blocks`: the OCR lines outside the grids, grouped into columns: `id` `b<k>` (reading order), `box`, `n` lines,
  `clue_lines` (lines that start with a number), `numbers` (those numbers), `heading` (ACROSS or DOWN), `first`.
- `pointers`: every pointer phrase: `kind` (`answers-at`, `answers-elsewhere`, `answer-heading`, `continued-on`,
  `continued-from`, `continued`, `page-cite`), `quote`, `line`, `box`, `folios` (pages it names), `leaves`.

`duplicates`: `[other scan's grid, main scan's grid]`. `counts`.

## map.json (issue-map/1): tier two, by a model, every link checked by code

The agent's map (rules `src/blitz/harvest/MAP.md`, versioned; the task shows the pages a grid, a pointer or an
empty grid's neighbours make relevant), kept as written, with: `model`, `tokens`, `seconds` (and `usage`, `dollars`,
`dollars_from` when measured: formats/puzzle-folder.md, readings), `rules`, `inputs`
(pages.json's hash), `shown` (each page image's scale and source hash). `grids`: one entry per grid listed (the
other scan's duplicates are not listed); collect **refuses** a map that leaves a listed grid out, lists one twice,
or names a grid that is not listed (the model may not add a grid). Each entry: `grid`, `page`, `kind` (`crossword`,
`cryptic`, `variety`, `answer grid`, `advertisement`, `other`), `same_as` (map rules v2: this grid is a repeat of
another listed grid, the same printed page photographed twice or a fragment of it), `title`, `clues` and `continuation`
(`[{page, blocks, set}]`), `solution` (`{quote, page, where}`), `answers` (an answer grid's printed heading), `notes`,
and `checks`, each `{check, ok, says}`:

- `clues-page`, `clues-blocks`: the page and blocks named exist;
- `clues-text`, `continuation-text`: at least two of the blocks' OCR lines start with a clue number, and a
  quarter of them do or one is an ACROSS/DOWN heading;
- `numbers-fit`: at least 40% of the grid's clue numbers (standard numbering of its black squares) start OCR lines
  in the blocks named (`share_found`), and at least 90% of the numbers read there are start squares of this grid
  (`share_valid`): a lower share is a failed check, so a doubt;
- `solution-quote`: the quote is in the OCR of the grid's page or a clue page (normalised, or 0.8 similar);
- `solution-page`: the page named is a page of the issue.

A `same_as` entry gets these checks instead, and `repeat_ok` (no check false):
- `repeat-pattern`: the smaller grid's black squares fit a window of the larger one's (a fragment inside the whole)
  with at most `max(4, squares/12)` differing (a card laid over part of the page covers a few);
- `repeat-folio`: the folios printed on both pages are the same, where each page has one number alone in its top or
  bottom band (otherwise not read, `ok` null, not checked; pages.json's folio is not used, since it comes from an
  offset and differs leaf to leaf in one scan).
A repeat that fails, or has no `repeat_ok` (a map collected before the check), is counted as its own grid (count
ignores its `same_as`), with a `repeat unchecked` doubt ("map collected before the check" for the second).

A grid's `kind` may be `diagramless` (map rules v4): a diagramless printed with a blank grid (GAMES's 19x19s). Count
locates it like a crossword, without the `numbers-fit` check (a blank grid's numbering is not its own), and pair
takes its key by title (below).

`gridless`: puzzles printed with no grid; only `diagramless` is kept (counted, `held: shape`); any other gridless
puzzle becomes a `doubts` entry. `doubts`: `{page, what, why}`, `what` `grid missed`, `page not given` or `repeat unchecked`: each goes
to a person. `counts`.

## count.json (issue-count/1)

`puzzles`: every puzzle the issue printed, once: `pid`, `kind`, `in_scope`, `scope_why`, `title`, `grid`, `page`,
`twins` (the same grid in the other scan), `size`, `state`, `held`, `doubts` (failed checks; `blank grid` for a crossword
whose printed grid has no black square and whose numbers do not fit it: a diagramless?), `map_kind` and `kind_from`
(a `kind confirmed` decision's kind, over the map's), `solution_pointer`,
`notes`, `kept` (when a folder already existed; a puzzle the map repeats but whose repeat failed its check
has the doubt `repeat unchecked`). `answer_grids` (with their printed heading; a map repeat of a key stays one, with `same_as`, since the finder may find one copy whole and the other in pieces, and pair takes the best fitting copy of each key), `not_puzzles`
(advertisements and other), `doubts` (from the map), `counts` (`printed`, `by_kind`, `in_scope`, `by_state`).

## pairing.json (issue-pairing/1)

Written once every issue in each puzzle's window is counted. `pins`: the hash of rules/pins.tsv, `none` when there
is none, or `not used (--no-pins)`. `inputs`: the hashes of every window issue's count.json and pages.json, the
rules and the pins (run once: an unchanged set is not paired again). Per puzzle: `rule` (the era's `where`), `window`,
`candidates` (each: `issue`, `page`, `scan`, `leaf`, `box`, `by` `grid finder` or `key finder pattern fit`,
`key`, `mismatches`, `relation`, `pointer` (the page the issue's own pointer names, or a key headed with the
puzzle's folio), `title_match`, `rank` = [era, issue distance, pointer, title, mismatches]), `decision`:
`paired` (one candidate ahead on era, distance, pointer and title, or the only exact one among level ones),
`choose` (`level` candidates the readers choose between, recorded; a level key in the issue's other scan headed with the same title as one in the main scan is the same key, and the main scan's copy is kept), `none`, `pinned`
(`pinned_over`: the standing pairing of a folder already worked on that the pin replaced); `carried`: a folder
already worked on, its pairing of before standing (not paired again); `conflict` when one key fit
two puzzles equally. Candidates within `max(8, squares/8)` disagreeing squares (a pattern fit within half that, its
white squares lettered); the puzzle's own empty grid is never one. A diagramless with a blank grid (`diagramless`
true) has no squares to fit: its candidates are answer grids headed with its title at its own size (`by` "the printed
title", `key_size`; a pointer alone is not enough), and a paired one carries `grid_from` "grid from the answer key
(diagramless)". A titled key read at another size is never a candidate: with none at its size the puzzle is held, and
`nearest` names that key (`key_size`, `grid_size`).

## marks.jsonl (the count)

One line per mark, only appended to: `at`, `issue`, `page` (a main-scan page id), `crosswords` (0-20, or null:
not sure), `by`, `source` (the count page; "for every page not yet marked" for the bulk mark), `note`. The latest
mark on a page stands. A crossword counts on the page its grid is printed on (a diagramless on its clues' page);
one spanning two pages counts on the left. On an issue to count, the count page is not sent what the harvest found
(its tags and boxes) until every page is marked, so the count is the person's own; the census tags show.

## decisions.jsonl (confirmations)

Only appended to, each line with `at`, `what`, `by`, `source`:
- `issues/<issue>/decisions.jsonl`, `what` `exclusions confirmed`: a person looked at the issue's outs (puzzles
  the scope rule leaves out) and not-puzzles on the count page, with their crops, kinds and reasons, and agrees;
  `items` `[{id, kind}]`, `count_json` (its hash). An item counts as confirmed only with the kind it has now;
  until then it is a doubt.
- `issues/<issue>/decisions.jsonl`, `what` `repeat confirmed`: a grid that repeats another (`same_as`): the same
  page photographed twice (a grid of this issue), a reprint of an earlier issue's puzzle (`<issue>/<grid>`), or a
  reprint of a puzzle outside the publication (`gxd:<xdid>`, a puzzle in the gxd corpus). A reprint carries its
  check in `reprint`: for an outside one, `shape_differ` (squares in the grid in one, outside it in the other) and
  `black_differ` against the gxd file (`file`, `title`); an xdid the corpus does not hold (a typo) is refused. Count
  leaves it out (the folder goes `out`, saying what it reprints); agree false undoes it. An outside reprint decided
  where the corpus is not (`ok` null, "not checked") stays counted, with a `reprint unchecked` doubt, until the
  decision is made again where it is.
- `issues/<issue>/decisions.jsonl`, `what` `kind confirmed`: a grid count counted is another kind than the map said
  (`grid`, `kind`, `map_kind`, `pid`, `agree`, `note`, `count_json`): a diagramless printed with a blank grid that a map
  made before rules v4 called a crossword. Count takes the kind; the latest decision on a grid stands (agree false
  undoes it). `blitz harvest confirm-kind`.
- `harvest/decisions.jsonl`, `what` `truth correction confirmed`: a person checked a scoring truth correction
  (`pid`, `field`, `value`) on the puzzle's proof page and agrees (`agree` true) or not, on the results page.

## In the puzzle folder

`count` writes `puzzle.json` (formats/puzzle-folder.md) with `state` `counted`, `located`, `held` or `out`;
`pages` with `role` `grid` (area: the grid finder's box), `clues` and `continuation` (area: the union of the
blocks the map named; `blocks`, `set`), and after `pair` `solution` (area: the key's box). Every area is in the
cached page image's pixels (`size` in pages.json), each page names `area_from` and `how`. `located_by`: the
step's version, the hashes of pages.json and map.json, the map's model and rules, the solution pointer, `doubts`,
`held`, `solution_candidates` (when the readers choose), `pairing`, `kind_from` (a kind decision), `grid_from` (a
diagramless paired with its key: `from` "grid from the answer key (diagramless)", the key's `key`, `issue`, `scan`,
`leaf`, `box`, `key_size`, `grid_size`; the grid page's `how` says it too). `kind`, `out` (why, for a kind out of scope),
`title_printed`.
