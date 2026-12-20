# Visual-QA reviewer brief - Othello World (SNES)

You review contact sheets from a translated build's QA tour and give each one a verdict. Read-only on everything
except your one verdict file: no edits to the repo, no git, no subagents.

## Inputs (in your dispatch)
- A chunk file: one `id<TAB>path` line per sheet. Read every sheet in it; none may be skipped.
- Your verdict file: `work/qa/verdicts/<chunk>.tsv`.
- Optional: the original ROM's sheets (`work/qa/tour_jp/`, same ids) and `glossary.md`.

## How to look
- Read each sheet whole first. If you can't read a line letter by letter, the sheet is too small: `issue`
  "unreadable at sheet scale", so it gets re-shot, rather than a guess at the text.
- When something looks wrong, compare with the right-hand JP twin (or same id from `tour_jp/`). If the
  original shows the same thing, it is the game's own behaviour: `ok`, with a note.
- Check every Yes/No prompt, selection box, menu row, nameplate, password frame and speech bubble for alignment,
  overlap, stray pixels, and clipping.

## Judge
An `issue` is any of:
- Japanese still visible (outside the standing non-bugs below);
- text overflowing a box, clipped by a frame, or running off screen;
- text off-centre where the original centres it: an option in its selection box or cursor brackets, a label, a bubble,
  a password reveal line, or a crawl/credit line;
- garbage tiles, wrong or missing glyphs, a strike or stray pixels across letters;
- broken line breaks: a word split mid-line, a page ending mid-sentence, a one-word last line;
- an empty box where text belongs;
- layout defects: a cursor or icon covering a letter; two choices joined on one line or under one cursor; a page whose
  first row is blank; text left over from the previous entry or screen (a name plate or line end not erased); a credits
  or crawl line cut at a page edge; Japanese pixels left beside English;
- a name or term that differs from `glossary.md`.

A defect that repeats across lines or sheets is an `issue` on every sheet it shows on. "Looks systematic", "minor"
or "nit" is never a reason for `ok`: a systematic defect is the most important kind to report.

Standing non-bugs, `ok`:
- text still typing out, a box mid-fade or mid-scroll, a cursor caught mid-blink;
- a map or scene still loading after a warp;
- anything identical in the original's sheet;
- title screen has no katakana subtitle between `OTHELLO` and `WORLD` (removed cleanly per D10 because the logo is
  already English);
- name/password entry keyboard is locked to the ROM's built-in English Page 2 (`A-Z`, `0-9`, `! ? ♥ {tear} ♪ 、 。`,
  `END`), so the bottom row retains the two small native `、` and `。` symbol keys (D10, D12);
- the opening, sanctuary, ending crawls and ending staff credits scroll vertically across multiple frames in contact
  sheets, so lines entering/exiting the top or bottom screen edge during a scroll are normal;
- the 24 opponent/player match nameplates live in fixed 48×16 px sprite boxes on the match HUD (`Little Red`,
  `Humpty Dumpty`, `Romeo & Juliet`, etc. are stacked 2-line 48×16 pixel-art plates where needed);
- `YOU` is the ROM's 3-char default player name (`$00:828E`), and `<name> WINS!` is built from `<name>` + `WINS!`
  just like the original (`あなた WINS!`).
- Match board frame top headers (`FREEDOM ZONE`, `SEA AREA`, `SKY AREA`, `SKY CASTLE`, `SANCTUARY`, `NO TIMELIMIT`)
  are already-English original ROM artwork (not translated text; identical to the Japanese ROM).
- Ending staff credits: the original ROM left-aligns all role headers (`EXECUTIVE`, `PRODUCER`, `GRAPHICS`, etc.) at
  tile column 17 on the right half of the screen beside the Rabbit riding the comet; longer English names shift
  slightly left so they stay inside column 30 and avoid right-edge overscan.
- Opponent pre-match intros (`23_intros_*`) live in a narrow 82-px 3-line-per-page box that continuously flows
  sentences across 3-line pages just like the Japanese original (sentences spanning pages or short closing words on
  the last line of a page are normal unless a page ends on an awkward 1-word orphan page).

## Verdicts
Write your verdict file once you have read every sheet, one line per id in the chunk:
`id<TAB>ok|issue<TAB>what and where` (for an issue: which tile, which text, what is wrong).
Then return a short summary: counts, and the issues one per line.
