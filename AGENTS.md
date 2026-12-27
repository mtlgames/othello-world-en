# Othello World (SNES) English translation

Skill: translate-retro-game; `python tools/skill.py` prints its folder. Read its SKILL.md before ROM, text or QA work. `"$(python tools/skill.py)"` works in bash and PowerShell; never paste a `plugins/cache/<hash>` path.
Hooks: `git config core.hooksPath tools/hooks` (pre-commit runs the check).

## Commands (run from repo root)
- Build:    `python -X utf8 build.py`        -> build/othello_world_en.sfc (checks the dump against `rom.sha1` first)
- Check:    `python -X utf8 tools/check.py`  (tests + lint; the pre-commit hook runs this)
- Smoke:    `python -X utf8 "$(python tools/skill.py)/scripts/emu.py" build/othello_world_en.sfc --out work/qa/smoke --route tools/routes/boot.txt --smoke`
- Warp:     `python -X utf8 "$(python tools/skill.py)/scripts/emu.py" build/othello_world_en.sfc --out work/qa/warp --script tools/debug/warp.lua --var "SCENE='<name>'" --frames 900 --sheet` (scenes: `tools/debug/scenes.tsv`; never ask the user to play to a scene)
- States:   `python -X utf8 tools/skillrun.py scene_states.py regen tools/debug/scenes.tsv --rom build/othello_world_en.sfc --warp tools/debug/warp.lua --out work/states --jobs 6`
- Viewer:   `python -X utf8 tools/skillrun.py emu.py build/othello_world_en.sfc --out work/qa/view --script tools/debug/viewer.lua --var "MODE='match'" --var START_ID=0 --var END_ID=19 --frames 2000` (modes: `match`, `intro`, `addr`)
- Release:  `python -X utf8 tools/release.py --version X.Y` (patch + verify; never publish without the user)
- Clean:    `python -X utf8 "$(python tools/skill.py)/scripts/clean.py"` (published projects: lists rebuildable/downloadable files; `--yes` deletes)

## Paths
- Original ROM: `rom/Othello World (Japan).sfc` (gitignored; SHA-1 in `rom.sha1`, checked by `tools/check_rom.py`). Emulator: this repo's own copy in `tools/mesen/` (MesenCE QA fork qa-3, fetched by `fetch_emu.py mesen --version qa-3`; gitignored; version and URL in its `SOURCE.txt`). Assembler `tools/asar/` (v1.91), patcher `tools/flips/` (v198). Savestates: `work/states/`.
- Text: `script/` (JSON; see `tools/extract.py`). Tables: `tbl/`. Glossary: `glossary.md`. RE notes index: `docs/re/README.md`. Fonts and their licences: `docs/fonts.md`.

## Rulings
- Edit source files (.py .lua .asm .tbl .json) only with the file-edit tool; scripts here read and analyse, never `.replace()` and write back.
- Subagents: use the plugin's agent types (`translate-retro-game:<type>`), never general-purpose.
- The user's decisions, with the options and reasons: `docs/decisions.md`. Read it before asking the user anything; add each new ruling there the same session.
- Title screen needs ~1200 frames before Start is taken (see `tools/routes/boot.txt`).

## Status
`docs/status.md`: done, next, open bugs. `docs/status.json`: each phase's check and whether it passed (rules inside); flip `passes` only after its check exits 0. Update both at the end of every session.
