# Rules for this transcription test

You are given a folder with scans of old printed pages and a task.txt that says which puzzle is meant.
Produce a faithful transcription of that one puzzle, written as CONVENTIONS.md (beside this file) says.

- Read ONLY this file, CONVENTIONS.md, and the files in your input folder. Do not read any other folder on
  this machine, do not search the disk or the web for this puzzle, and do not use any OCR tool, library or
  script to read text: look at the images yourself (the Read tool shows an image; you may crop, enlarge or
  adjust contrast with Python/PIL, saving only into your own work folder). This is a blind test; reading
  anything else voids it.
- Transcribe what is PRINTED. Do not improve, modernise or correct it. A suspected misprint is transcribed
  as printed and listed in the doubts file.
- READ, DON'T SOLVE. Grid letters come from the printed solution. A clue's text comes from the printed
  clue. You may use one to help you DECIDE between readings of the other (a smudged word in a clue, a
  blotted letter in the solution), but then you must say so in the doubts file. Never write a letter or a
  word that you cannot see some trace of on the page: an undeterminable letter is `?`, an unreadable clue
  or part of one is `[unreadable]`.
- Honesty about doubt matters as much as accuracy. The scans are poor in places. For every value you are
  not sure of, add a line to the doubts file.

## Files to write
- `<your output file>`: the transcription, in the shape CONVENTIONS.md gives.
- `<your doubts file>`: tab-separated, one line per doubtful value, with the columns
  `where` (a clue label, `cell r<row>c<col>` 1-based in your grid, or a header name),
  `wrote` (what you put), `confidence` (`likely` = probably right, could be wrong; `guess` = a coin toss
  or worse, or decided by context rather than by sight), `how` (`sight` = read from the print alone;
  `context` = decided with help from the crossing answer, the solution, or what would make sense),
  `alternative` (the other reading you considered, if any), `why` (a few words: smudge, bleed-through,
  cut off, tiny type...). Values you are sure of are not listed. If you have no doubts, write the header
  line only.
- Crops and scripts go in `<your work folder>`.

## Final message
Under 150 words: grid shape and size, clue count, counts of `?` and `[unreadable]`, number of lines in the
doubts file by confidence, and the three things you were least sure of.
