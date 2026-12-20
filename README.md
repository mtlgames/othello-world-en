# Othello World English translation

Unofficial English fan translation of **Othello World** (Super Famicom, Tsukuda Original, 1992): the source text and
tools that build the patch.

**Just want to play?** Download the patch from [Releases](../../releases) and follow its README. This repository holds
no game data you can play; you need your own dump of the Japanese game.

**Found a bug?** [Report it](../../issues/new/choose): untranslated text, typos, overflow, crashes. Attaching a savestate
helps most.

## Translation status

| Part | Status |
|---|---|
| Story, opponent intros, match dialogue | Translated |
| Menus and system messages | Translated |
| Title screen and graphics with text | Translated (one element kept Japanese, see `docs/decisions.md`) |
| Password / name entry | English keyboard by default |

Known issues: none known (see [Issues](../../issues)).

## What's here

| Path | What it is |
|---|---|
| `script/` | Every text block: original Japanese and English. Translation fixes go here. |
| `glossary.md` | Binding names, terms and style rules. |
| `tools/` | Python build chain: extract, insert, lint, release. |
| `asm/`, `fonts/`, `tbl/`, `gfx/` | Engine patch, English font, character tables, redrawn graphics. |
| `tests/` | pytest suite (ROM-dependent tests skip when the ROM is absent). |
| `docs/re/` | Reverse-engineering notes. |
| `docs/decisions.md`, `docs/status.md`, `docs/status.json` | Rulings with their reasons; current progress and open bugs; each phase's check and whether it passed. |
| `docs/fonts.md` | Fonts used and their licences. |
| `AGENTS.md` | Instructions for coding agents (`CLAUDE.md` points to it). |

## Build your own patched ROM

Needs Python 3.12+, asar 1.91 in `tools/asar/` and your own dump of the Japanese game.

```sh
git clone https://github.com/mtlgames/othello-world-en
cd othello-world-en
# copy your dump to: rom/Othello World (Japan).sfc
#   (1,048,576 bytes, SHA-1 238f54922a4856c95c68d8a79e427114ba079624; the build refuses any other dump, see rom.sha1)
python -X utf8 build.py                                # -> build/othello_world_en.sfc
python -X utf8 tools/check.py                          # tests + text lint
```

## Support

If you enjoy this translation, you can support my work on Ko-fi:

[![Support me on Ko-fi](https://ko-fi.com/img/githubbutton_sm.svg)](https://ko-fi.com/minhnhattonthat)

## Licence

Tools and English translation: MIT. The original Japanese text in `script/` is Tsukuda Original's and is included only
so the translation can be checked against it. Othello World is (c) Tsukuda Original; this project is not affiliated
with them. Do not share patched ROMs.

The translation was made with extensive AI assistance (Claude by Anthropic). Corrections are very welcome.
