# Squares to settle

The owner's decision (2026-12-14): an answer-key square where the print and the crossing words disagree is settled
in three ways: "yes go ahead with the three-part solution for conflicts". Of his own review he said "i'll need a
tool to get through these quickly". This page is that tool.

## Where it fits

Agents read a doubted key square blind from its crop (xword-ocr 0.x `key-reads`, blitz #222/#224): two readers, each
a letter and `how`. When both read the same letter in the square itself, the read is recorded in the packet
(`supplied['cell:..']`, proof-packet.md). Most reads settle the doubt: the key reader misread an E as a B, and the
crossings agree with the read. The rest are **true conflicts**: the readers agree on the print, and the AI review
(from the crossing words), the AI proof review's edit, gxd's near answer, the letter our xd had, or what shipped
says another letter. Only a person can say which. Collegian run2, 2026-12-14: 62 squares in 38 puzzles. Among them:
the 7 published squares the shipped-reads table found; one more published square where only gxd differs
(1979-09-07 r1c12, GMEN against gxd's TMEN); 1979-04-24's six (the print N, N, N, C, C, P against the proof
reviewer's W, W, W, O, O, T); the K-for-H kind in 1979-04-10; and the "print against gxd" holds (BISK/OMSK,
ENTI/ENTO, RANP/RAMP).

Splits and "?" reads go to a third reader first (xword-ocr #117). Two of three in the square settle the print, and
such a read is listed like two. A square no two read alike is recorded as **illegible**, and comes here in two
cases:
- **one reader**: one reader read a letter in the square that the crossing words don't give. This is a
  contradiction for a person, not an inference (e.g. Collegian 1979-10-17 r9c12 and 1979-12-04 r10c4: N in the
  square, two "?", the words give W). The person says what the print has, and whether it is a misprint.
- **illegible**: the words give no one letter. The puzzle is held, and "can't tell" is an answer.

An illegible square the words settle, with no reader against them, ships inferred and noted (blitz #228) and is not
listed. A read inferred from the word (`how: "word"`) is not listed either. Before #117's reads are in the
packets, none of these show; the list reads them from the packet once recorded.

## The page (`/review/settle/`, src/blitz/settle.html)

One square at a time, a list of all of them beside it with a thumbnail of each crop. Per square:

- the crop the readers saw, drawn three times larger, the square outlined (`box` and `square` as the read records
  them);
- one button per candidate letter: its source lines (blind readers, key reader, AI review with the answer it
  suggested and why, the xd's letter before the read, the published edition), and the answers through the square
  as that letter would make them (`ALFREDHITCHCOCK` / `MED` against `ALFRECHITCHCOCK` / `MEC`). The read letter's
  button is "the print is right"; each other letter's is "the print is a misprint: correct to X and note it";
- a field for another letter (recorded as typed), "can't tell: leave held", "take my answer back", a note;
- the answers and clues through the square, in our xd now;
- who has answered (on the site, and in the ledger), the owner marked;
- a link into the proof page at the square.

One click or key per square (`1`-`9` a letter, `T` another, `C` can't tell, `U` take back, `J`/`K` next and back),
and the page moves on at once and saves behind, so a run of keys lands one per square.

**Views never compute.** The page draws `settle-squares.json` and the answers; which squares are conflicts, which
letter each source says and which answers it makes are worked out by `blitz settle-squares build`, the stage that
records them, from what the packets and the publication repo record (formats/settle-squares.md). The page shows
"not recorded" where the list has nothing.

**Who may answer.** Anyone signed in, as on the proof page; everyone sees the answers. Whose settles a square is
decided at take-in by the signed-in account, as the edition button decides (edition.counts_as_owners): the owner's
only from one of the ship rule's `owner_ids`, never by the name typed on the page, which any signed-in guest can
type (#227 review). A helper's answer is a proposal the owner sees beside the square. Take-in also takes only an
answer the page offers (the square's buttons, or its typed field), never `#`: the site table takes any row from any
signed-in account, so take-in is the check.

## Run it

```
uv run blitz settle-squares build collegian --packets <run>/proof/run2 --batch collegian-1976-81
uv run blitz settle-squares serve --list <run>/proof/run2/settle-squares.json --packets <run>/proof/run2   # local, no site
uv run --extra site blitz settle-squares publish --list <list> --packets <run>/proof/run2 --write              # the list on R2
uv run --extra site blitz settle-squares take-in collegian --list <list> [--write]                             # answers -> ledger
```

The site needs site/schema-12-square-calls.sql run once (a live-site change: the owner's OK), then `blitz
site-build` for docs/review/settle/. The page is at `/review/settle/?pub=collegian&batch=collegian-1976-81`.

## Next slice: applying a settled square (described, not built)

Take-in leaves the ledger holding the owner's answer per square; nothing reads it to change a puzzle yet. The next
slice makes each answer act at its stage, and re-ships:

- **the print is right**: the read's letter stays, and the doubt it answers is settled. Triage (xword-ocr 0.x
  `settle_key_reads`, or blitz ship's own reading of the triage row) counts an owner's `print` on the current read
  as settling the key doubts through that square (the AI review's `key-misread` findings and gxd's near misses on
  its answers), as a blind read settles a doubt it agrees with. The answer is noted on the puzzle: the print kept
  against the crossings, by whom.
- **the print is a misprint: correct to X**: the owner's rule for key letters (design/ship.md, the record of every
  edit, case 3): corrected in `xd/` and noted under `Answer key corrected:`, with the printed letter, the
  correction, who and the square's crop. It reaches the packet as a `cell:` correction whose record is the
  `square:` record (not a typed letter with no source), so `check-format`'s cell rows still hold.
- **the print reads X** (a `one reader` or `illegible` square): X goes in the xd as read by a person from the crop,
  recorded like a blind read (who, the crop), replacing the inferred letter; with `misprint`, X is the printed letter
  and the correction is case 3 as above.
- **can't tell**: the puzzle stays held, with a reason naming the square and the owner's answer, so it is not
  asked again until the square is read again.
- **published puzzles** (7 in Collegian): an owner's `misprint` changes a published edition: the puzzle is re-shipped
  and its edition remade, listed in the edition's change log; `print` changes nothing published.

Whichever stage reads the answer checks it is on the square's current read (`square.read_at`), as take-in does;
an answer on an earlier read settles nothing.

## Not in this slice

- the batch page's link to this page (a count of squares to settle on the batch's card);
- the third reader for splits (the Collegian lane);
- running schema-12 on the live site, publishing the list, taking real answers in (owner's OK; the PM's run).
