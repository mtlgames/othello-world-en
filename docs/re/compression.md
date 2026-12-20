# Compression and DMA Formats

All formats below are **verified** by disassembly of Bank `$00` and a Python decompressor test that unpacked all **93 of 93** referenced compressed blocks in the ROM with **0 errors**.

## 1. LC_LZ2 (Nintendo S-CG-CAD / HAL LZSS+RLE) — `$00:CC48` (verified)

Decompresses from 24-bit ROM address `(A = bank, X = 16-bit addr)` into WRAM `$7F:0000`.
Called via `$00:83AC` (50 static descriptor sites) and directly at 4 dynamic table sites (`$00:908A` world boards, `$00:90BB` match portraits, `$00:BBF5` world maps, `$00:C3F6` opponent-select portraits).

Stream format (loop until command byte `0xFF`):
1. Read `cmd`. If `cmd == 0xFF`, stop.
2. Decode operation `op` and `count`:
   - If `(cmd & 0xE0) == 0xE0` (extended length):
     - `op = (cmd << 3) & 0xE0`
     - `count = (((cmd & 0x03) << 8) | next_byte) + 1` (1..1024)
   - Else (short length):
     - `op = cmd & 0xE0`
     - `count = (cmd & 0x1F) + 1` (1..32)
3. Execute `op`:
   - `0x00`: **Direct copy** — copy `count` literal bytes from input.
   - `0x20`: **Byte fill** — read 1 byte `v`, emit `v` repeated `count` times.
   - `0x40`: **Word fill** — read 2 bytes `w` (little-endian), emit `w` repeated `count` times (`2 * count` output bytes).
   - `0x60`: **Increment fill** — read 1 byte `v`, emit `v, (v+1)&0xFF, ...` (`count` bytes).
   - `0x80`: **Backreference** — read 2-byte **big-endian** absolute offset `src` in `$7F:0000`; copy `count` bytes forward from `out[src++]`.
   - `0xA0`: **Bit-reversed backreference** — read 2-byte big-endian `src`; copy `count` bytes from `out[src++]` with each byte's 8 bits reversed.
   - `0xC0`: **Reverse backreference** — read 2-byte big-endian `src`; copy `count` bytes backward from `out[src--]`.

## 2. RLE16 — `$00:8324` (verified)

Decompresses from `[$CF]` into `$7F:0000` until 32,768 bytes (`0x8000`) are written.
Called via `$00:836F` at **1 site** (`$00:DF5B`, descriptor `$00:E335`, source `$19:8000` Mode 7 intro rainbow spiral).

Stream format (16-bit little-endian words, maintaining `prev` word in `$D7`):
- Read 16-bit word `w`.
- If `(w & 0xFF00) == 0xFF00`:
  - `cnt = w & 0x00FF`.
  - If `cnt == 0`: read the next 16-bit word `w`, set `prev = w`, emit `w` once (escape for literal `$FFxx` words).
  - Else: emit `prev` repeated `cnt` times (`2 * cnt` bytes).
- Else: set `prev = w`, emit `w` once.

## 3. Seven-Byte VRAM Transfer Descriptors (verified)

Used by `$00:836F` (RLE16 → VRAM), `$00:83AC` (LC_LZ2 → VRAM), and `$00:83E6` (Raw ROM → VRAM). Pointer `($CF)` in Bank `$00`:
- `+0..+2`: 24-bit source address (`lo, hi, bank`) → `$3B..$3D`
- `+3..+4`: 16-bit DMA byte length → `$40..$41`
- `+5..+6`: 16-bit VRAM word destination → `$3E..$3F`

`$00:8416` performs the actual DMA: in forced blank (`$2F == 0`) it DMAs immediately via Channel 0; during active display (`$2F != 0`) it splits into `$0400`-byte chunks queued for NMI (`$42 = 1`).

Palette uploads go through `$00:82F7` (`$3B..$3D` → CGRAM `$00`, `$0200` bytes via DMA Channel 1).

## 4. Tilemap Rectangle Streams — `$00:B6B8` (BG2) and `$00:B780` (BG1) (verified)

Both routines read a rectangle from 24-bit pointer `[$B9]` and blit it into the WRAM tilemap shadow buffer (`$7E:3000` for BG2 via `$B6B8`, `$7E:2000` for BG1 via `$B780`), later DMA'd to VRAM by `$00:B71F` (BG2 → `$0400`) or `$00:B83C` (BG1 → `$0000`).

Format:
- `+0`: `X` tile column (`0..31`)
- `+1`: `Y` tile row (`0..31`)
- `+2`: `W` width in tiles
- `+3`: `H` height in tiles
- `+4..`: `W × H` little-endian 16-bit SNES tilemap entries, row-major (stride `$40` bytes per row in WRAM).
