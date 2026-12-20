# Status

Updated at the end of every session. Keep it to what the next session needs; history is in git.

- **Phase:** 2. Debug tool (phase 1 recon done). Last build: identity copy (2026-12-20).
- **Done:**
  - Phase 0: repo wired (hooks, check.py, build.py copy-through), Mesen qa-3 / asar v1.91 / flips v198 in tools/, selfcheck ok, smoke ok, guard canary blocked.
  - Phase 1: full recon documented in `docs/re/` (`rom_map.md`, `compression.md`, `text.md`, `graphics.md`) and verified `tbl/jp.tbl` (2,781 strings roundtrip with 0 unknown escapes). Mapped all 32 LoROM banks, both decompressors (`$00:CC48` LC_LZ2 + `$00:8324` RLE16 — 93/93 blocks unpacked), native sprite VWF text engine (`$00:B9CB`/`$00:B9EA`, Bank `$0E` 16×16 4bpp font, `$0F:C040` width table, 47-sprite pool limit), all 38 Bank `$00` `STA $C7` text sites + Bank `$1C` (1,207 in-match lines + 20 opponent intros), and all 9 tile-drawn Japanese graphics elements (via tour + 375-sheet `tiles.py sweep` + `ocr_jp.py`).
- **Next:** Phase 2 debug tool: build `tools/debug/warp.lua` + `tools/debug/scenes.tsv` reaching every game flow screen (title, opening crawl, rabbit intro/setup, name/password entry, world map, opponent select, all worlds/opponents match, 2P mode, world clear/password reveal, transitions, sanctuary crawl & orb choice, ending crawl, staff credits) plus string viewer, and pass `scene_states.py regen`.
- **Open bugs:** none.
- **Waiting on the user:** nothing.
