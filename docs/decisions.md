# Decisions

The user's rulings on scope, style and trade-offs, newest last. Read before asking the user anything; if a later
decision replaces one, mark the old one "replaced by D<n>" instead of deleting it. Binding term spellings live in
`glossary.md`; this file holds the why.

| # | Date | Question | Options offered | Decision and reason |
|---|---|---|---|---|
| D1 | 2026-12-20 | Honorifics and name order | keep (-san), drop; JP or Western order | Keep honorifics; Western order (given name first). Owner's standing answer for one-shot runs. |
| D2 | 2026-12-20 | Romanization source for names | official art, earlier patch, Hepburn | Official English names where they exist, else an earlier fan patch, else Hepburn without macrons. |
| D3 | 2026-12-20 | Credits | stay Japanese, translate | English. |
| D4 | 2026-12-20 | Abbreviations | engine work first (default), abbreviate | Engine work first (skill default; run is pre-approved). |
| D5 | 2026-12-20 | Graphics text left in Japanese | none (default), list | Translate all (titles, menus, banners, cards); keep the original Japanese logo only if it has no official English version. |
| D6 | 2026-12-20 | Specs and plans | need approval, pre-approved | Pre-approved: keep going through every checkpoint. |
| D7 | 2026-12-20 | Existing saves / savestates | user provides, none | None; build the debug tool as usual. |
| D8 | 2026-12-20 | Review agent | this agent, other | antigravity:gemini-4-neon-high (harness setting), via `review_agent.py`. |
| D9 | 2026-12-20 | Passwords in English (controller default, pre-approved run) | keep kana, English words | English A-Z words that fit the 100 px password frame and are typed on the keyboard's English page: OTHELLOWORLD, BEYONDRAINBOW, BABELTOWER, BEYONDTHUNDER, BEYONDLIGHT, secret LONGLIVEMARX (glossary.md). D8 runs through `tools/review.py` (agy CLI), since `review_agent.py` knows only claude/codex/opencode. |
| D10 | 2026-12-20 | Graphics rows without a redraw (controller default, pre-approved run) | redraw, keep | Survey row 4 (name/password keyboard): the ROM already has an English page (A-Z 0-9 END); Phase 7 makes it the default page ($D7=2); the hiragana/katakana pages stay as optional input sets (not text to read) (optional input sets clause replaced by D12). Row 1 (title katakana subtitle under the English OTHELLO WORLD logo): removed (blank tiles), since the logo is already English (D5). |
| D11 | 2026-12-20 | Rabbit setup menus: abbreviations and the two-line caps options (Phase 6 review, controller default) | widen streams, reword, abbreviate | Per D4, no abbreviations, one font: time options read "5/10/20 minutes" with `$B6B8` stream 3 widened 4 -> 8 cells (relocated by the build, loader immediates at `$00:E417/E419/E41B`). Colour menu reworded to "Black or White? / Black goes first." with options "Black" / "White" (all VWF), since "White (second)" does not fit right of the cursor sprite (X 160) even with a wider stream. |
| D12 | 2026-12-21 | Name/password keyboard SELECT page switching (Phase 7 review fix) | lock to English Page 2, restore kana VWF support | Lock keyboard to English Page 2 (`$D7=2`, bypass SELECT cycle at `$00:DA8A` -> `BRA $DA9F`) and update entry prompts to `"Pick END or press / START to finish."` VWF font has no kana glyphs (Page 0 Hiragana emitted reassigned lowercase/punctuation codes, Page 1 Katakana emitted 0-width `#` fallbacks); locking to Page 2 keeps every key matching the rendered font (replaces the "optional input sets" clause of D10). |
