# Text Engine, Font, Encoding, and Pointer Tables

All findings below are **verified** by disassembly of Bank `$00`, PPU/DMA logging in Mesen (`work/recon/continue_dump/`), rendering Bank `$0E`, checking every kanji in Bank `$1C` script context, and auditing 100% of all 38 `STA $C7` sites in Bank `$00` plus Bank `$1C` byte coverage.

## 1. Text Rendering Engine (Native Sprite-Based VWF!)

*Othello World* **already uses a proportional (VWF) sprite-based text engine** for all dialogue and UI strings!

- **Font graphics:** Bank `$0E` (`$0E:8000`–`$0E:FFFF`, file `0x070000`–`0x077FFF`, 32 KB). Raw SNES 4bpp sprites, arranged as a 16-tile-wide (128 px) × 64-tile-tall sheet = **256 glyphs of 16×16 px** (each glyph is 2×2 8×8 tiles: top half 64 bytes at `addr`, bottom half 64 bytes at `addr + $0200`).
- **Character width table:** `$0F:C040`–`$0F:C13E` (file `0x07C040`, 255 bytes), indexed by `glyph_code - 1` (`$01`–`$FF`). Used directly at `$00:B97A`: `X += width[code - 1] + $C8` (`$C8` is a signed/unsigned per-call extra letter-spacing byte, typically `$00`, `$FF` = `-1`, `$FE` = `-2`, `$02`, `$05`, or `$08`).
- **Dynamic VRAM glyph cache (`$00:B882`, `$00:B914`):**
  - On-demand DMA via NMI channel 2 (`$00:8573`–`$00:85C2`) loads each unique active glyph from Bank `$0E` into sprite VRAM `$7000`–`$77FF`.
  - Cache capacity: **`$3D` (61) unique glyph codes** (`$0A1A`–`$0A56` glyph code, `$0A57`–`$0A93` reference count).
- **Active on-screen glyph sprite pool (`$00:B92C`, `$00:B9F8`, `$00:BA3D`):**
  - Each character drawn by `$00:B96F` allocates an OAM sprite slot (`1`..`$2F`) via `$00:9A66`.
  - Pool capacity: **`$2F` (47) active glyph sprites on screen simultaneously** (`$0A94`–`$0AC2` char code, `$0AC3`–`$0AF1` X px, `$0AF2`–`$0B20` Y px).
  - **IMPORTANT ENGINE CONSTRAINT FOR PHASE 5:** Because `$00:B96F` calls `$00:B92C` even for space (`$80`), spaces consume one of the 47 sprite slots! For English (which uses more characters per box than Japanese), Phase 5 should skip sprite allocation on `$80` (space) and/or widen the glyph pool or add compact 8×16 / double-glyph or BG rendering if multi-line boxes exceed 47 non-space characters.
- **String drawing routines:**
  - **`$00:B9CB`:** Draws NUL-terminated string at 24-bit pointer `[$C5]` starting at current `($C3=X, $C4=Y)`. Calls per-char callback `JSR ($00CD,x)` (default RTS at `$00:B9CA`, or typewriter delay at `$00:9266` / `$00:EA8B`). On `$00`, advances 16-bit `$C5/$C6` past the NUL byte (does **not** increment `$C7` bank byte).
  - **`$00:B9EA`:** Reads byte 0 → `$C3` (X px), byte 1 → `$C4` (Y px), then falls into `$00:B9CB`. Callers frequently invoke `JSR $B9EA` multiple times consecutively to draw multi-line blocks!
  - **`$00:B983`:** Draws decimal number in `A` (0–99) using digit lookup table `$00:B9B2` (`6B..74`).
  - **`$00:B9F8`:** Clears all glyph sprites inside rectangle `($C9..$CA, $CB..$CC)`. **`$00:BA3D`:** Clears all glyph sprites on screen.
- **Text orientation:** Horizontal left-to-right everywhere.

## 2. Encoding & Control Codes (`tbl/jp.tbl`, verified)

- **1-byte fixed-width encoding:** `$01`–`$F9` are literal glyph indices (matching Bank `$0E` slot `code - 1`); **`$00` is `{end}` (NUL terminator)**.
- **No inline control codes** inside `$B9CB`/`$B9EA` strings. Newlines, paging, and positioning are handled by callers (either consecutive NUL-terminated strings, `(X, Y)` 2-byte prefixes for `$B9EA`, or loop-based line advance in `$00:C4D2`).
- Character map summary (full table in [tbl/jp.tbl](../../tbl/jp.tbl)):
  - `$01`–`$50`: Hiragana (basic, dakuten/handakuten, small)
  - `$51`–`$6A`: Uppercase Latin `A`–`Z` (already in ROM font! No lowercase `a`–`z` yet — Phase 5 can replace unused kana/kanji slots or expand font for lowercase + punctuation)
  - `$6B`–`$74`: Digits `0`–`9`
  - `$75`–`$80`: `、 。 ! ? 「 」 {A} {B} → ー ・ \s` (`$80` = space, width 6 px)
  - `$81`–`$D0`: Katakana (identical offset `+0x80` from hiragana)
  - `$D1`–`$F9`: 36 kanji + `{tear}` (`$E6`), `♪` (`$E7`), `♥` (`$E8`), `{X}` (`$F9`). (`$FA`–`$FF` are blank.)

## 3. Complete Inventory of Pointer Tables and Text Ranges

Every single `STA $C7` (38 total, all in Bank `$00`) has been audited.

### A. Bank `$1C` — In-Match Dialogue & Opponent Intros (`0x0E0000`–`0x0E73A0`, 29,601 bytes)

1. **In-match dialogue (`$00:91F9`–`$00:92B5`, 3-level pointer hierarchy):**
   - **Level 1 (`$1C:8000`–`$1C:8011`):** 6 × 3-byte pointers indexed by `$2C * 3` (World 0 = Rabbit, Worlds 1–4 = 5 opponents each, World 5 = Tamenori):
     - World 0: `$1C:84BF` (1 opp, 55 variants)
     - World 1: `$1C:9F42` (5 opps, 55/54/53/55/55 variants)
     - World 2: `$1C:B9F7` (5 opps, 55 each)
     - World 3: `$1C:D3AE` (5 opps, 55 each)
     - World 4: `$1C:EE00` (5 opps, 55 each)
     - World 5: `$1C:F389` (1 opp, 55 variants)
   - **Level 2:** Per opponent, 12 × 16-bit pointers (`24` bytes, indexed by `$2D * 24 + $2E * 2`) in the same bank (`$D1` = `$1C`) for 12 match situations/categories (`$2E = 0..11`).
   - **Level 3:** At each category pointer: 1-byte `count`, followed by `count` × 16-bit pointers (bank `$D1`). Each variant is **two consecutive NUL-terminated strings**:
     - Line 1 drawn at `X=$12, Y=$C0`; Line 2 drawn at `X=$12, Y=$CD` (`$C8=0`).
     - Cleared rect: `X=$10..$9F`, `Y=$C0..$DF` (144 px wide box below the Othello board; max usable width ~140 px, to be measured in Phase 5).
   - **Total:** **1,207** 2-line dialogue pointer slots across all 22 characters, resolving to **1,206** unique 2-line blocks (one block at `$1C:EE78` is shared by World 5 categories 0 and 4).
   - **Unused gaps in Bank `$1C`:** `$1C:8E6F`–`$1C:8E86` (`ハイハイ わかりました / おすきにどうぞ`, orphan pointer `$8E6F` at `$1C:9DD3`) and `$1C:F143`–`$1C:F156` (`おまえも もう / いちにんまえだ`). Neither is reachable from the active count bytes; preserve or document in extractor.

2. **Opponent pre-match introductions (`$00:C476`–`$00:C4F9`):**
   - **Pointer table:** `$00:C476`–`$00:C4B1` — 20 × 3-byte pointers (`($2C - 1) * 5 + $2D`), all pointing into Bank `$1C` (`$1C:84D7` through `$1C:E6D5`).
   - **Format:** Sequence of NUL-terminated lines terminated by an extra `$00` (empty string).
   - **Layout:** Drawn at `X=$9C` (156 px), `Y=$A7, $B3, $BF` (+12 px/line, `$C8=$FF` = `-1` spacing), paging every 3 lines (`Y >= $CB` waits for A and clears `X=$9C..$FF, Y=$A7..$FF`, ~100 px wide).
   - **Total:** **20** opponent intros (**360** lines).

### B. Bank `$00` — UI, Menus, Hints, Tutorials, 2P, Name/Password Entry

| Bank `$00` Range | File Offset | Caller(s) | Format | Contents |
|---|---|---|---|---|
| `$00:828E`–`$00:8291` | `0x00028E` | `$00:825F` | Raw NUL string (max 4 chars+NUL) | Default player name (`あなた`) copied to `$0B3F` |
| `$00:8D10`–`$00:8D5C` | `0x000D10` | `$00:8FB1`–`$9021`, `$97BB` | `(X,Y)` + NUL (`$B9EA`) | `WINS!`, `DRAW`, `GAME`, `TIMEUP!`, `BLACK`, `WHITE`, `PASS` (already English; `$8D26`–`$8D3B` is X-centering table) |
| `$00:9423`–`$00:952C` | `0x001423` | `$00:89DD`–`$8A3B`, `$8C5D`–`$8EBE` | Mixed `(X,Y)`+NUL and plain NUL | `PUSH {A} BUTTON`, Hint messages (`ヒントをかんがえています`, `ヒントはあと[N]回使えます`, `ヒントはもう使えません`), Rabbit tutorial (`ちょっとまってください`, `このゲームには...`, `私にかちましたね...`, `もういちどちょうせんしてください`) |
| `$00:C7FE`–`$00:C8AB` | `0x0047FE` | `$00:BD59`, `$C270`, `$C52C`–`$C6D1` | `(X,Y)`+NUL (`$B9EA`) + cursor coord tables | World/opponent/match setup menus: `どちらにしますか?`, `黒`/`白`, `タイムリミットは?`, `なし`/`あり`, `5/10/20/CANCEL`, `10/20/40/CANCEL`, `この人にしますか?`, `はい`/`いいえ`, `どこへ行きますか?`, `{A}決定`, `だれと たたかいますか?` |
| `$00:CFB7`–`$00:CFEF` | `0x004FB7` | `$00:CF8C` | 4 consecutive `(X,Y)`+NUL + `{A}` + `BUTTON` | 2-Player mode notice (`コントローラ1は黒`, `コントローラ2は白となります`, `じかんはむせいげん`, `PUSH {A} BUTTON`) |
| `$00:DDEC`–`$00:DE6A` | `0x005DEC` | `$00:D98C`, `$D9A8`, `$D9C4` | 3 blocks of 4 consecutive `(X,Y)`+NUL | Name/password entry prompts (`あなたのなまえをおしえてください / SELECTでもじがきりかわります`, `パスワードを入力してください...`, `パスワードがまちがっています / もういちど入力してください`) |
| `$00:DE83`–`$00:DEBE` | `0x005E83` | Password check | 6 × 16-bit ptrs (`$DE83`) → NUL strings | 6 password match strings: `オセロワールド`, `にじのかなた`, `バベルのとう`, `いなづまのかなた`, `ひかりのかなた`, `マルクスバンザイ` |
| `$00:EABA`–`$00:EB04` | `0x006ABA` | `$00:EAB4`, `$EAF7` | `(X,Y)`+NUL (`$B9EA`) | Password screen labels: `あなたのなまえは`, `パスワード` (inline between code!) |
| `$00:FAC6`–`$00:FB56` | `0x007AC6` | `$00:EAA4`, `$EB13`, `$EB23` | `(X,Y)`+NUL + ptr tables `$FB08` (5), `$FB4D` (5) | `{A}ボタンでスタート`, `ビギナーレベルクリア`, `レベル1-4クリア`, 5 displayed passwords (`「オセロワールド」` .. `「ひかりのかなた」`) |
| `$00:FBF8`–`$00:FC22` | `0x007BF8` | `$00:F9F7` | Consecutive `(X,Y)`+NUL + inline `の` | World-clear rabbit speech (`なかなかやりますね`, `それではレベル[N]の`, `パスワードを`, `おしえましょう`) |

*(Note: `$00:8993`, `$00:8F9B`, `$00:EAE2` point to `$00:0B3F`, the live WRAM player name buffer.)*

### C. Name / Password Entry Keyboard Table (`$1D:A657`–`$1D:A764`, verified)

- Read at `$00:DC04` (`LDA $1DA657,x`), 9 rows × 30 columns (3 pages of 9×10 cycled by SELECT; horizontal BG3 scroll offsets in `$00:DDE2`: `-80, +80, +240`).
  - Page 0: Hiragana
  - Page 1: Katakana
  - Page 2: **English `A`–`Z`, `0`–`9`, `! ? ♥ {tear} ♪ 、 。`** (already built in!).
- Because Page 2 already supports English input, Phase 5/6 can default `$D7 = 2` (English page first) and translate both the displayed passwords (`$00:FB12`–`$00:FB4C`) and checked passwords (`$00:DE8F`–`$00:DEBD`) into English (and optionally keep/support uppercase entry).

### D. Phase 4 extracted script format (`script/`, verified)

- `tools/extract.py` decodes every string through `tools/tbl.py` + `tbl/jp.tbl` and writes JSON (`indent=1`, `ensure_ascii=False`, LF):
  - `script/bank1c_match.json` — 1,206 unique 2-line dialogue blocks carrying all 1,207 pointer slots (`refs` has world/opp/cat/var/slot; `slot_size=2`); lines joined by `\n` in `jp`, no `{end}` stored.
  - `script/bank1c_intros.json` — 20 opponent intros, 360 lines total (`kind: intro`, slot table `$00:C476–$00:C4B1`, 3-byte slots, `pages` computed, trailing empty string included in the ROM record).
  - `script/bank1c_orphans.json` — the two unreachable gaps: `orphan_1C_8E6F` (2 lines, orphan pointer `$1C:9DD3`) and `orphan_1C_F143` (2 lines, no pointer); `status: orphan`.
  - `script/bank00_ui.json` — 101 UI/menu/hint/tutorial/password strings; `xy_cstr` entries carry `xy` (`$B9EA` prefix) and `ptr` (prefix address), plain `cstr` entries have `ptr == addr`.
  - `script/nontext.json` — 288 explicit non-string spans covering every non-string byte inside the declared ranges and the tile-drawn keyboard glyph-index table (`1D:A657–1D:A764`): 264 category tables + 11 pointer tables (Bank 1C Level 1 + 6 world tables, Bank 00 `$C476`, `$DE83`, `$FB08`, `$FB4D`), 4 data tables (`$8D26` status arrays, `$946F` APU command bytes, `$C867` time values, `$EAE8` name X positions), 4 cursor coord tables (`$C812`, `$C82C`, `$C85F`, `$C882`), 2 inline code ranges (`$EAC5–$EAE7`, `$EAED–$EAFC`), 1 NUL pad (`$C8AB`), 1 orphan pointer (`$1C:9DD3`), 1 keyboard table.
- Each script entry has: `id` (stable address-based; e.g. `match_1C_8012`, `intro_1C_8012`, `ui_00_828E`), `bank`, `addr` (first text byte), `ptr`, `kind` (`cstr` | `xy_cstr` | `lines` | `intro`), `lines`, `len` (ROM bytes ptr..final NUL), `slots` (pointer-slot addresses holding `ptr`), `jp`, `en`, `max` (null until Phase 5), `box`, `speaker`, `status`, `notes`.
- Dump never clobbers English: `python -X utf8 tools/extract.py dump` refuses existing files without `--force`; `--force` preserves each existing `en` by `id`.
- `python -X utf8 tools/extract.py check` and `tests/test_extract.py` verify all 2,877 decoded lines roundtrip (`tools/tbl.py`: `encode(decode(bytes)) == bytes`), all pointer slots resolve to their `ptr`, and all 30,959 declared range bytes are covered exactly once (no gaps or overlaps). `tools/check.py` runs the test suite.
