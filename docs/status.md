# Status

Updated at the end of every session. Keep it to what the next session needs; history is in git.

- **Phase:** 7. Insert, fit, check (next). Last build: marker ROM (Phase 5); Phase 7 must build the translated ROM and import the redraws.
- **Done:**
  - Phase 0: repo wired (hooks, check.py, build.py), Mesen qa-3 / asar v1.91 / flips v198 in tools/, selfcheck ok, smoke ok, guard canary blocked.
  - Phase 1: full recon documented in `docs/re/` (`rom_map.md`, `compression.md`, `text.md`, `graphics.md`) and verified `tbl/jp.tbl`. Mapped all 32 LoROM banks, both decompressors (`$00:CC48` LC_LZ2 + `$00:8324` RLE16 — 93/93 blocks unpacked), native sprite VWF text engine, all 38 Bank `$00` `STA $C7` text sites + Bank `$1C`, and all 9 tile-drawn Japanese graphics elements.
  - Phase 2: debug tool complete — `tools/debug/warp.lua`, `tools/debug/scenes.tsv` (55 scenes, updated to stable Bank/table flags in Phase 5; passes 55/55 cold-boot `scene_states.py regen` on the Phase 5 marker ROM), and `tools/debug/viewer.lua`.
  - Phase 3: identity build complete — `tools/lz.py`, `tools/compressed_blocks.tsv`, `tools/rombuild.py`; `tests/test_identity.py` proves byte-identical no-edit repack and roundtrip on all 93 blocks.
  - Phase 4: extraction complete — `tools/tbl.py`, `tools/extract.py`, `script/*.json` (1,329 entries / 2,877 lines roundtrip, 288 non-string spans, 30,959 declared range bytes covered exactly once).
  - Phase 5: engine spike & marker build complete — expanded LoROM 1 → 2 MiB (`$7FD7 = $0B`), designed custom MIT proportional 16×16 sprite-strip VWF pixel font (`tools/fontbuild.py`, `fonts/vwf_en_widths.tsv`, `fonts/vwf_en_sheet.png`, `docs/fonts.md`, `tbl/en.tbl` preserving native `A–Z`/`0–9`/icon codes), implemented `asm/vwf.asm` (Bank `$20` VWF renderer + 6 native 4bpp icons + `$00:D941` password check + halved English typewriter delays + centered password name X table; verified in `docs/re/vwf.md`), and `tools/insert.py` relocating all scripts to Banks `$21`–`$28` with `romdiff.py --writes` logging. Verified full 95-char ASCII + 6-icon glyph torture test, `jp_left.py` 0 hits across all live pointer slots, 55/55 `scene_states.py regen`, smoke ok, and all 18 box groups measured to the exact pixel with zoomed proof shots in `docs/boxes/*.png` (`docs/boxes.tsv`, `tools/check_boxes.py` -> `boxes: 0 problems, px lint: 0 overflows`). `tools/check.py` green (15 tests).
  - Phase 6: all 1,329 entries translated (`batches.py check` 0 problems), 12 Gemini batch reviews with every Important fixed (Minor in `docs/polish.md`), story pass 7/7 chapters ok, graphics: 8 survey rows redrawn into `gfx/out/<group>/` (tiles.bin/map.bin + en.png/compare.png, scripts `tools/gfx*.py`), row 4 kept per D10; `tools/gfx.py check` green.
- **Next:** Phase 7: insert the script (`tools/insert.py`), import the `gfx/out/*` redraws into the ROM (recompress LC_LZ2 tiles; title subtitle blanked; rabbit menus 5 `$B6B8` streams; credits; crawls; realm labels; plates), default keyboard to English page (`$D7=2`, D10), build, fit/box checks, smoke. Polish backlog: `docs/polish.md` open Minor items.
- **Open bugs:** none.
- **Waiting on the user:** nothing.
