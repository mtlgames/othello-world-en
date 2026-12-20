# Fonts

Every font or glyph sheet the build reads ends up inside the released patch, so its licence must allow that. One row
per file; a font with no known licence doesn't go into a release.

| File | Source (URL, version) | Licence | Redistributable in a patch | Used for | Changes made |
|---|---|---|---|---|---|
| `tools/fontbuild.py` (`fonts/vwf_en_sheet.png`) | Drawn for this project | MIT (same as repo) | yes | Proportional 16×16 sprite VWF font (8 px cap height + 1 px dark outline) for all dialogue, opponent intros, menus, prompts, and UI strings | Native 4bpp multi-color icons (`{A}`, `{B}`, `{tear}`, `♪`, `♥`, `{X}`) copied verbatim from original Bank `$0E` |
