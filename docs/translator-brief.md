# Translator brief - Othello World (SNES, Tsukuda Original, 1992)

You translate part of the Japanese script of Othello World into English for a fan patch. It is a children's Othello
game: the player travels through four fairy-tale worlds (fairy tales, the sea, the sky, Shakespeare) beating storybook
characters at Othello, then faces Tamenori, messenger of the gods. Opponents chat in a small box during the match.
Work only on the batches named in your dispatch, one at a time in the order given, each to a passing check before the next. Do all translation yourself; do not dispatch subagents.
Read files over ~4 KB in parts (Read with offset/limit); a whole read of a big file may come back cut.

## Read first
1. `docs/style-reference.md` - character voices and approved example pairs. Match this voice.
2. `build/terms_<batch>.txt` - binding glossary rows for this batch (full table in `glossary.md` if you need more).
3. `docs/synopsis.md` - who is who.

## Input: `work/tl/<batch>.tsv`
`id<TAB>speaker<TAB>form<TAB>limit<TAB>Japanese`. Literal `\n` in the Japanese separates lines. The form column names
the box, the speaker's name and, for match lines, the situation (`cat0`..`cat11`, inferred, a hint not a fact):
0 player losing badly, 1 chat during the player's move, 2 chat/tip, 3 player doing well, 4 player winning big or a
strong move, 5 opponent has one move left, 6 opponent passes, 7 opponent thinking, 8 player has only one move,
9 player passes, 10 player thinking a long time, 11 player tried an illegal square. Variants of one situation are
alternatives picked at random, not a sequence. limit is the line width in PIXELS of the game's proportional font.

Box rules (the check enforces them):
- `match_dialogue`: exactly 2 lines, i.e. exactly one `\n`. The second line may be empty (`Go! Go!\n`). Each line
  <= 140 px (about 24-28 characters). The JP indents line 2 with spaces; don't copy that indent.
- `opponent_intro`: the opponent introduces themself, shown 3 lines per page in a narrow box; each line <= 82 px
  (about 13-15 characters). Use as many lines as you need (the line count is free), break between words, and never
  leave a line empty (an empty line ends the intro). Make each page of 3 lines read well.
- UI rows (ids `ui_00_*`, b001 only): one line each. Some rows are drawn on one screen row with their neighbour, so
  translate them as one phrase: `ui_00_9452` + a number + `ui_00_945B` ("Hints left:" "3" " more"), `ui_00_C892`
  `{A}` + `ui_00_C896` ("{A}" " to confirm"), `ui_00_FAC6` `{A}` + `ui_00_FACA`, `ui_00_FC04` + level number +
  `ui_00_FC0E` ("Here is the Level" "2" " password" style; `ui_00_FC0E` must start with a space). Consecutive
  rows of one box (tutorial lines 9483..94DD, prompts DDEC..DE60, world-clear FBF8..FC19) are lines of one message.
  Passwords (`password_check`, and the displayed ones in quotes) are fixed in the glossary: copy them exactly.
  Menu option rows have tiny limits (Black/White, No/Yes, Yes/No): check each with `fit --id`.
  `ui_00_828E` is the player's default name: max 3 letters ("YOU").
- `{A}` `{tear}` are icons: copy `{A}`; `{tear}` (a teardrop) may move or go, but keep the mood.

## Output: `work/tl/<batch>.out.tsv`, written with your file-write tool (not a shell heredoc)
`id<TAB>English`, every input id once, same order. Plain ASCII plus ♥ ♪ …: straight quotes, `...`, `--`.
Write line breaks as the two characters `\n`.

## Validate
Run `python -X utf8 tools/batches.py check <batch>` from the repo root and fix every reported id until it prints OK.
Dry-run a line: `python -X utf8 tools/batches.py fit "text\nmore" --box match_dialogue` (or `--box opponent_intro`,
or `--id <id>` for every check on that entry).

## Style
- Faithful: keep the information and order of ideas; adapt idiom, not meaning; add nothing, skip nothing. Adapt
  wordplay so the joke still lands (no translator notes).
- Keep the speaker audible. JP register markers carry voice and must turn into English devices, not vanish:
  old men's じゃ/のう/わし ("eh?", "my boy", "back in my day"), rough men's ぜ/ねぇ/っス ("ain't", "ya", "dammit",
  clipped grammar), feminine かしら/わよ/のね ("I wonder...", "you know", "dear"), whines and drawls (〜ぅ/なぁ:
  "but Mooom", stretched words). A line any speaker could have said is a mistake.
- Kid-friendly, natural English a child can read; lively, not stiff. Lines are short: punchy beats wordy.
- Use names and terms exactly as in the glossary. Never abbreviate to fit; rephrase. If a line can't fit the limit
  without losing meaning, keep the meaning and report it as `LONG: id`.
- Honorifics kept (-san, -sama), Western name order. Punctuation: 「」 -> "...", ・・・/… -> `...`, ！？ -> `?!`.
- Othello terms: discs (コマ), corner (かど), edge, pass, move. "Othello" always capitalised.

## Consistency
Never edit `glossary.md`. For a recurring name or term not in it, pick a form, use it consistently, and report it.

## Report (reply with only this)
Files written and entry count; then any lines: `NEW TERM: jp -> en`, `UNSURE: id - note`, `LONG: id - note`.
