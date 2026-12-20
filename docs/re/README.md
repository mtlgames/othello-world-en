# Reverse-engineering notes

One file per subsystem (ROM map, compression, text engine, graphics text). Every finding is marked with how far it is
proven so later sessions never build on a guess:

- **verified** - proven by disassembly, runtime DMA/PPU dump, full decompression, decoded script context, or coverage audit.
- **guess / candidate** - inferred from byte patterns; must be proven before code or build outputs depend on it.

Addresses are for the dump in `rom.sha1` (`Othello World (Japan).sfc`, SHA-1 `238f54922a4856c95c68d8a79e427114ba079624`).

| File | Covers | State |
|---|---|---|
| [rom_map.md](rom_map.md) | Prior work, SNES header, 32-bank map, free-space candidates, main loop & key RAM addresses | verified (free space: candidates) |
| [compression.md](compression.md) | LC_LZ2 (`$00:CC48`), RLE16 (`$00:8324`), 7-byte DMA descriptors, tilemap rect streams (`$00:B6B8`/`$00:B780`) | verified |
| [text.md](text.md) | Sprite VWF text engine (`$00:B9CB`/`$00:B9EA`), Bank `$0E` font, `$0F:C040` width table, encoding, all pointer tables & text ranges | verified |
| [graphics.md](graphics.md) | Complete tile-drawn Japanese survey from emulator tours + 375-sheet static sweep + OCR backstop | verified |
| [vwf.md](vwf.md) | Phase 5 proportional 16×16 sprite-strip VWF engine, Bank `$00` hooks, WRAM buffers, and Banks `$20`–`$28` layout | verified |
