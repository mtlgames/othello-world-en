# Phase 5 VWF Engine, Font, and Expanded Bank Layout

All findings and hooks below are **verified** by disassembly, `romdiff.py --writes`, 95-char ASCII + 6-icon glyph torture test, 18-group measured `boxes.py` width gate, and 55/55 cold-boot `scene_states.py regen`.

## Why a Sprite-Strip VWF Engine?

The original text renderer (`$00:B96F`) places **1 character per 16×16 OAM sprite** (2 tiles wide), hitting both the SNES hardware 34-tile/scanline limit at 17 characters and the game's 47-sprite pool on multi-line screens (`opp_confirm` draws both the setup menu and 3-line opponent intro simultaneously).

`asm/vwf.asm` replaces the renderer with a **16×16 proportional sprite-strip VWF**:
- Composites 3-color (`0` transparent, `3` dark outline, `15` bright foreground) glyphs pixel-by-pixel into a 16×16 4bpp WRAM tile buffer (`$7E:E800` top / `$7E:EA00` bot — exact `+$0200` stride for unmodified NMI DMA channel 2 at `$00:8573`).
- Because `3 | 15 == 15` (`0011 | 1111 == 1111`), simple bitwise `ORA` merges adjacent glyphs' 1-px dark outlines without overwriting foreground strokes.
- Each sprite pool slot `X` (`0..$2E`) maps 1-to-1 to VRAM 16×16 slot `X` (`$7000+`), removing refcount/eviction bugs while preserving `$00:B9F8` (`clear_rect`) and `$00:BA3D` (`clear_all`).
- Native 4bpp multi-color icons (`{A}`, `{B}`, `{tear}`, `♪`, `♥`, `{X}`) flush any active VWF tile and DMA directly from Bank `$20` with full 16-color shading.
- Instant draws (`$CD/$CE == $B9CA`) batch DMA per completed 16 px tile + string end; typewriter draws (`$9266`, `$C7F0`, `$EA8B`) DMA per character. Negative `$C8` (`-1`/`-2`, meant for wide kana) is ignored for proportional English while positive `$C8` (`+2/+5/+8` status banners) is preserved.

## Hook List (`asm/vwf.asm`)

| `org` | Label / Byte(s) | Purpose |
|---|---|---|
| `$00:FFD7` | `$0B` | Expand LoROM header size byte from 1 MiB (`$0A`) to 2 MiB (`$0B`) |
| `$00:B96F` | `JSL vwf_draw_char; RTS` + trampolines `call_9a66` (`$B974`), `call_cb_cd` (`$B978`) | Proportional char draw + Bank `$00` trampolines to `$00:9A66` and `($00CD,x)` |
| `$00:B9CB` | `JSL vwf_draw_str; RTS` | NUL-terminated string draw with instant-mode batching + end flush |
| `$00:B9EA` | `JSL vwf_draw_xystr; RTS` | `(X, Y)` + NUL-terminated string draw |
| `$00:B9F8` | `JSL vwf_clear_rect; RTS` | Rect sprite clear (resets `!VWF_ACTIVE`/`!VWF_DIRTY`) |
| `$00:D941` | `JSL vwf_check_password; RTS` | Compare `$0B44` against 6 password strings in Bank `$28` via `$00:DE83` pointers |
| `$00:C7F1` | `$02` (was `$04`) | Halve setup menu typewriter delay for English |
| `$00:EA8C` | `$04` (was `$08`) | Halve password reveal & world-clear rabbit typewriter delay for English |
| `$00:EAE8` | `$7C,$79,$75,$72,$6E` | Re-center 0..4-char English player name inside password frame (center `X=124`) |
| `$00:DBC2` | `LDA #$02; STA $D7; NOP; NOP` | Default name/password entry keyboard to English page 2 (falls through into `$00:DBC8`, D10) |
| `$00:E416` | `LDX #$00; LDY #$80; LDA #$29` | Relocated widened rabbit menu stream 3 (`$29:8000`, 132 B, patched by `tools/insert.py`, D11) |

## WRAM Usage (verified free)

- `$0A1A`–`$0A35` (28 B inside replaced `$0A1A..$0A93` glyph cache, zeroed by `$00:B85A`): VWF state variables.
- `$7E:E800`–`$7E:EB3F` (verified 0 writes on original ROM via `watch.lua` + Bank `$00` scan): `CUR_TOP` (`$E800`), `SPILL_TOP` (`$E900`), `CUR_BOT` (`$EA00`), `SPILL_BOT` (`$EB00`).

## Expanded 2 MiB Bank Map (`$20`–`$29`)

| Bank | Contents |
|---|---|
| `$20` | `$8000`–`$A03F` 2-plane English VWF glyphs (129 × 64 B); `$A040`–`$A13F` advance widths (256 B); `$A140`–`$A23F` icon index (256 B); `$A240`–`$A5BF` 6 native 4bpp icons (`+$0200` stride); `$A600`+ VWF 65816 code |
| `$21`–`$26` | Relocated in-match dialogue tables & 2-line strings (one 32 KB bank per world `0..5`; pointed to by `$1C:8000`) |
| `$27` | Relocated opponent pre-match intros (20 intros; pointed to by `$00:C476`) |
| `$28` | Relocated Bank `$00` UI strings & password strings (31 direct `$C5/$C6/$C7` sites + `$DE83`, `$FB08`, `$FB4D`; default name `ui_00_828E` stays in-place at `$00:828E`, max 3 chars + NUL) |
| `$29` | `$8000`–`$8083` relocated widened rabbit menu stream 3 (`$B6B8`, 132 B, loader `$00:E416`, D11) |
