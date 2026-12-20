# ROM Map, Header, and Top-Level Architecture

## Prior work (verified via web search, 2026-12-20)
- No existing English fan-translation patch, ROM map, or disassembly was found for *Othello World* (SFC, Tsukuda Original / Dice Corporation, 1992).
- Japanese strategy guides document the 5 stage-select passwords (`オセロワールド`, `にじのかなた`, `バベルのとう`, `いなづまのかなた`, `ひかりのかなた`), all verified in ROM at `$00:DE8F`–`$00:DEB5` and `$00:FB12`–`$00:FB4C`, plus a 6th secret password found directly in ROM: `マルクスバンザイ` at `$00:DEB6` (`$00:DE8D` pointer slot).

## SNES Header (`0x007FC0`–`0x007FFF`, verified)
- **File size:** 1,048,576 bytes (`0x100000`, 1 MiB = 32 LoROM banks `$00`–`$1F`, 32 KB each).
- **Mapping mode:** LoROM SlowROM (`$7FD5 = $20`). File offset = `((bank & 0x7F) * 0x8000) + (addr - 0x8000)`.
- **Title:** `OTHELLO WORLD        `
- **Cartridge type:** `$00` (ROM only). **ROM size byte:** `$0A` (1024 KB). **SRAM size:** `$00` (none — uses passwords).
- **Checksum:** Complement `$8835`, Checksum `$77CA` (matches 16-bit byte sum `0x77CA`).
- **Vectors:** Native NMI `$853F`, IRQ `$8623`, COP/BRK/ABORT `$8626`; Emulation RESET `$8000`, NMI `$853F`, IRQ `$8623`.

## 32-Bank ROM Map (verified unless marked candidate)

All 65816 game code resides in **Bank `$00`** (`$00:8000`–`$00:FC22`). No other bank executes 65816 code.

| Bank | File Offset | Contents | State |
|---|---|---|---|
| `$00` | `0x000000` | All 65816 game code, Othello AI (`$9B60`–`$B3A0`), graphics/DMA descriptors, UI/event text, passwords, opponent intro pointer table (`$C476`), header (`$FFC0`). Tail `$FC23`–`$FFBF` (925 B) is uninitialized filler. | verified |
| `$01` | `0x008000` | Compressed (LC_LZ2) graphics: Ending constellation BG1 (`$8000`), Ending staff credits BG2 (`$ADB8`), Ending/clear rabbit sprite (`$CEC6`), Archway frame (`$D6A1`). | verified |
| `$02` | `0x010000` | Compressed (LC_LZ2) match HUD (`$8000`, `NO TIMELIMIT`), 6 world board frames (`$954D`, `$A0BA`, `$B094`, `$BC8D`, `$CDD6`, `$DC8E`), and BG1 tilemap rect streams (`$8FB1`, `$9285`, `$9319`, `$9BE6`, `$F920`). | verified |
| `$03` | `0x018000` | Compressed (LC_LZ2) world-map selection screen graphics (`$8000`, `$A45F`, `$B4A6`), 5 Japanese realm name sprites (`$D7BC`), world-map tilemaps (`$DD45`, `$E109`, `$E4CD`–`$E839`), palettes (`$E8DF`, `$ECDF`), Tsukuda boot tilemap (`$EEDF`). | verified |
| `$04` | `0x020000` | Compressed (LC_LZ2) opponent-select screen graphics (`$8000`, `$8EE1`, `$9C37`, `$AE36`, `$B8B3`) and tilemaps (`$8C3D`, `$9B93`, `$AB08`, `$B791`). | verified |
| `$05` | `0x028000` | World 1 (Land of Freedom): 5 opponent select portraits (`$8000`–`$B28A`, LC_LZ2) + World 1 map (`$C222`, LC_LZ2). | verified |
| `$06` | `0x030000` | World 2 (Land of the Sea): 5 opponent select portraits (`$8000`–`$BDEC`, LC_LZ2) + World 2 map (`$CFCE`, LC_LZ2). | verified |
| `$07` | `0x038000` | World 3 (Land of the Sky): 5 opponent select portraits (`$8000`–`$B1E9`, LC_LZ2) + World 3 map (`$C2D0`, LC_LZ2). | verified |
| `$08` | `0x040000` | World 4 (Castle in the Sky): 5 opponent select portraits (`$8000`–`$B21A`, LC_LZ2) + World 4 map (`$C83D`, LC_LZ2). | verified |
| `$09` | `0x048000` | Match portraits (LC_LZ2, 8bpp): opponents 04–11 (`$8000`–`$EB71`). | verified |
| `$0A` | `0x050000` | Match portraits (LC_LZ2, 8bpp): opponents 12–20 (`$8000`–`$EF43`). | verified |
| `$0B` | `0x058000` | Match portrait (LC_LZ2, 8bpp): opponent 21 (`$8000`–`$9072`), trailing unused filler. | verified |
| `$0C` | `0x060000` | Title screen graphics (LC_LZ2: `$8000` `OTHELLO WORLD` BG1, `$A2E9` `オセロワールド` & menu sprites), title tilemaps (`$BD3F`, `$CD3F`), title palette (`$D53F`), ending palette (`$D73F`), ending story crawl tilemap (`$D93F`, 64 rows). | verified |
| `$0D` | `0x068000` | Name/password entry assets: palette (`$8000`), BG1/BG2 tilemaps (`$8200`, `$8780`, `$8E84`), keyboard BG3 tilemap (`$8F90`, LC_LZ2), keyboard 2bpp tiles (`$97A8`, LC_LZ2, contains S-CG-CAD header at `0x696B8`), rabbit BG1 (`$ACCE`, LC_LZ2). | verified |
| `$0E` | `0x070000` | Raw 4bpp sprite font (`$8000`–`$FFFF`, 32 KB = 256 glyphs of 16×16 px). | verified |
| `$0F` | `0x078000` | Raw 4bpp match sprites (`$8000`–`$903F`: discs, score digits, cursor, heart), 24 raw 4bpp opponent nameplates (`$9040`–`$BFBF`), font width table (`$C040`–`$C13F`, 255 bytes), nameplate index table (`$C140`), Mode 7 angel cloud graphic (`$C186`–`$F2E2`, LC_LZ2). Tail `$F2E3`–`$FFFF` (3,357 B) is `0x00`. | verified |
| `$10` | `0x080000` | Unreferenced 32 KB bank containing only the 31-byte uninitialized EPROM/DRAM filler pattern (`AA/00/FF/AE/...`). | **candidate** |
| `$11` | `0x088000` | Unreferenced 32 KB bank containing only the same 31-byte uninitialized filler pattern. | **candidate** |
| `$12` | `0x090000` | Compressed (LC_LZ2) cutscene graphics: intro forest (`$8000`), world 1->2 transition (`$BA28`), ending story crawl 4bpp tiles (`$EDA6`). | verified |
| `$13` | `0x098000` | Compressed (LC_LZ2) cutscene graphics: Sanctuary pre-Tamenori story crawl 4bpp tiles (`$8000`), Sanctuary pillar/gate BG (`$A8DA`), world-clear rabbit/room (`$D1A8`, `$DF84`, `$F9CC`), world 1->2 sprite (`$FDA6`), ending dots (`$FF15`). | verified |
| `$14` | `0x0A0000` | Compressed (LC_LZ2) cutscene graphics: world 2->3 transition (`$8000`, `$E880`), opening story crawl 4bpp tiles (`$A780`), password screen frame (`$CAE6`). | verified |
| `$15` | `0x0A8000` | Compressed (LC_LZ2) world 2->3 graphics (`$8000`) and raw tilemaps (`$A4F4`, `$ACF4`). | verified |
| `$16` | `0x0B0000` | Opening story crawl tilemap (`$8000`, 80 rows) and palette (`$9400`); Tsukuda logo (`$9600`, `$99FE`, LC_LZ2); intro spiral & rabbit sprites (`$9E3C`, `$BAB7`, LC_LZ2). | verified |
| `$17` | `0x0B8000` | Intro & rabbit-setup tilemaps (`$8000`, `$8800`–`$8B50` 5 choice/help streams, `$8CA4`, `$94A4`, `$A4E4`, `$AB72`, `$AF1A`); Mode 7 castle gate (`$B71A`, LC_LZ2); cutscene data (`$ED70`). | verified |
| `$18` | `0x0C0000` | Rabbit intro/setup Japanese menu 4bpp tiles (`$8CCA`, LC_LZ2); world transition & password tilemaps (`$A464`, `$AC64`, `$DB62`); world 1->2 BG (`$B464`, LC_LZ2). | verified |
| `$19` | `0x0C8000` | Intro Mode 7 rainbow spiral (`$8000`, RLE16); Sanctuary black rabbit sprites (`$BCB0`, LC_LZ2). | verified |
| `$1A` | `0x0D0000` | World 2->3 tilemap (`$8000`); Ending BG3/BG1 tilemaps (`$C000` raw, `$C800` LC_LZ2). | verified |
| `$1B` | `0x0D8000` | Cutscene palettes (`$8600`, etc.); Sanctuary story crawl tilemap (`$9E00`, 88 rows); Ending staff credits tilemap (`$B600`, 132 rows). | verified |
| `$1C` | `0x0E0000` | Main dialogue & intro script bank (`$8000`–`$F3A0`: 29,555 bytes covering 1,207 in-match lines + 20 opponent intros). Tail `$F3A1`–`$FFFF` (3,167 B) is uninitialized filler. | verified |
| `$1D` | `0x0E8000` | Sprite animation/OAM tables (`$95AA`–`$A656`), name/password keyboard character lookup table (`$A657`–`$A764`, 270 bytes), title/cutscene OAM layouts (`$A765`+). | verified |
| `$1E` | `0x0F0000` | SPC700 audio driver & music/SFX data (first 32 KB, copied via `MVN $1E,$7F` at `$00:8132`). | verified |
| `$1F` | `0x0F8000` | SPC700 audio data (`$8000`–`$BFFF`, copied via `MVN $1F,$7F` at `$00:813B`; note `$1F:A995` len `$3000` is ALSO loaded as raw 2P portrait tiles `Humpty Dumpty` / `Alice` by `$00:9595`, with tilemaps at `$1F:D995` and `$1F:DA59`!). | verified |

## Free-Space Candidates (unverified until poison-and-tour; expansion is guaranteed clean)

1. **Guaranteed clean: LoROM 1 MiB → 2 MiB expansion** (`$20`–`$3F`, file offsets `0x100000`–`0x1FFFFF`, 1,024 KB): set header byte `$7FD7` from `$0A` to `$0B` (or `$0C` for 4 MiB). Zero risk of colliding with hidden reads; `romdiff.py` ignores appended `0xFF` bytes.
2. **In-ROM candidates (must be poisoned and toured before any use):**
   - Banks `$10`–`$11` (`0x080000`–`0x08FFFF`, 65,536 bytes): zero references found in Bank `$00`, filled with 31-byte uninitialized EPROM pattern.
   - `$0F:F2E3`–`$0F:FFFF` (`0x07F2E3`–`0x07FFFF`, 3,357 bytes of `0x00`).
   - `$1C:F3A1`–`$1C:FFFF` (`0x0E73A1`–`0x0E7FFF`, 3,167 bytes of uninitialized filler).
   - `$00:FC23`–`$00:FFBF` (`0x007C23`–`0x007FBF`, 925 bytes of uninitialized filler — ideal for Bank `$00` hook stubs once verified unused!).

## Main Game Flow & Key WRAM Variables (verified by disassembly of `$00:8197`–`$00:82BA`)

- **`$00:CFF0`**: Boot / Tsukuda Original logo.
- **`$00:CD85`**: Title screen menu (`START`, `CONTINUE`, `2 PLAY`).
- **`$00:BCAD`**: World-map selection screen (choose among unlocked realms).
- **`$00:C150`**: Opponent selection screen inside a realm.
- **`$00:9029` / `$00:8ACF`**: Othello match setup and loop (returns `$03 != 0` on player win).
- **`$00:F8B3`**: World-clear rabbit congratulations + password reveal screen.
- **`$00:EC80` / `$00:F1B1` / `$00:F2D5` / `$00:F5F1`**: Realm transition cutscenes (1→2, 2→3, 3→4, 4→Sanctuary).
- **`$00:D2E7`**: Ending (`$00:D2EF` ending story crawl → `$00:D3B3` zodiac sky & staff credits).
- **`$00:D970` / `$00:DB39`**: Name & password entry screen.

Key WRAM addresses (useful for Phase 2 debug tool):
- `$2C`: Current world/realm (`0`=Rabbit tutorial, `1`=Land of Freedom, `2`=Land of the Sea, `3`=Land of the Sky, `4`=Castle in the Sky, `5`=Sanctuary / Tamenori).
- `$2D`: Opponent index within current world (`0`–`4`; `0` for Rabbit and Tamenori).
- `$2E`: In-match dialogue category (`0`–`11`).
- `$03`: Match result flag (`0`=loss, nonzero=win).
- `$0C`: Remaining hints for current match (loaded from `$00:82B4,x`: `10, 5, 4, 3, 0, 0` per world).
- `$0B37`: Highest unlocked world (`0`–`5`).
- `$0B23`–`$0B36`: 20-byte array of defeated-opponent flags (5 per world for worlds 1–4; 3 wins in a world unlocks next world).
- `$0B3F`–`$0B43`: Player name buffer (up to 4 chars + NUL; default `あなた` copied from `$00:828E` at `$00:825F`).
- `$0B44`+: Name/password entry input buffer.
- `$A5`: AI difficulty / world level (`$2C - 1` for worlds 1–5).
- `$AA`: Player stone color (`0`=Black, `1`=White).
- `$AD`–`$B2`: Time-limit counters.
