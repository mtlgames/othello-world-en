# Status

Updated at the end of every session. Keep it to what the next session needs; history is in git.

- **Phase:** 3. Identity build done. Last build: identity copy (2026-12-20).
- **Done:**
  - Phase 0: repo wired (hooks, check.py, build.py copy-through), Mesen qa-3 / asar v1.91 / flips v198 in tools/, selfcheck ok, smoke ok, guard canary blocked.
  - Phase 1: full recon documented in `docs/re/` (`rom_map.md`, `compression.md`, `text.md`, `graphics.md`) and verified `tbl/jp.tbl` (2,781 strings roundtrip with 0 unknown escapes). Mapped all 32 LoROM banks, both decompressors (`$00:CC48` LC_LZ2 + `$00:8324` RLE16 — 93/93 blocks unpacked), native sprite VWF text engine (`$00:B9CB`/`$00:B9EA`, Bank `$0E` 16×16 4bpp font, `$0F:C040` width table, 47-sprite pool limit), all 38 Bank `$00` `STA $C7` text sites + Bank `$1C` (1,207 in-match lines + 20 opponent intros), and all 9 tile-drawn Japanese graphics elements.
  - Phase 2: debug tool complete — `tools/debug/warp.lua` + `tools/debug/scenes.tsv` (55 scenes covering boot, title/menu, opening crawl, intro spiral, all 5 rabbit setup BG2 menus, name/password prompts & keyboards incl. English page, world map, all 4 world opponent selects + intro/confirm/color/time-limit submenus, all 6 world matches, hints/no-hints/pass/win/lose/draw/timeup/rabbit tutorial/win/lose, 2P notice & match, world clear rabbit, all 5 password reveal screens & transitions, Sanctuary crawl/orb choice/Level 4 password, ending crawl, and staff credits; no SRAM in this ROM so no save editor needed) passed `scene_states.py regen` 55/55 from cold boot in 33 s with every proof shot visually verified. Also built and verified `tools/debug/viewer.lua` (string viewer for all 1,207 Bank `$1C` in-match variants, all 20 opponent intros, and arbitrary 24-bit addresses, logging `TEXT <addr>` for `textcover.py`).
  - Phase 3: identity build complete — `tools/lz.py` (LC_LZ2/LZ5 + RLE16 codecs), `tools/compressed_blocks.tsv` (all 93 compressed blocks) and `tools/rombuild.py` (unpack/repack). `tests/test_identity.py` proves all blocks roundtrip decode(encode(x)) == x and a no-edit unpack/repack is byte-identical to `rom/Othello World (Japan).sfc`; edited-block repack is tested via the encoder. `tools/check.py` green.
- **Next:** Phase 4 extract to repo text format (roundtrip test and complete text-range coverage).
- **Open bugs:** none.
- **Waiting on the user:** nothing.
