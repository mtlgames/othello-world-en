"""title_subtitle: blank the katakana sub-title tiles in OBJ block 0C_A2E9 (the English logo already says it).

    python -X utf8 tools/gfx_title_subtitle.py     write gfx/out/title_subtitle/{tiles.bin,jp.png,en.png,compare.png,README.txt}

Tiles in rows 0-10 of the 16-wide OBJ sheet that are neither empty nor 0xFF padding are the katakana, except rows 5-8
of cols 12-15 (the "2 PLAY" sprites: tiles 92, 94, 124 in name table 0). Everything else stays byte-identical.
"""
import sys
from pathlib import Path

from PIL import Image

sys.path.append(str(Path(__file__).resolve().parent))
import gfx  # noqa: E402

SRC = "0C_A2E9_call_D6D9"
OUT = gfx.OUT / "title_subtitle"
KEEP = {(r, c) for r in range(5, 9) for c in range(12, 16)}


def build(rom=None, out_dir=None, write_images=False):
    out = OUT if out_dir is None else Path(out_dir)
    src = gfx.block(SRC, rom)
    data = bytearray(src)
    blanked = []
    for r in range(11):
        for c in range(16):
            off = (r * 16 + c) * 32
            t = bytes(data[off:off + 32])
            if (r, c) in KEEP or not any(t) or t == b"\xff" * 32:
                continue
            data[off:off + 32] = bytes(32)
            blanked.append(r * 16 + c)
    # Row 11 col 0 (tile 176) holds a 1-pixel diagonal stroke tip (pixel (0,0)=0xE) from the katakana subtitle;
    # cols 1..12 are "© 1992 Tsukuda Original" and cols 13..15 are 0xFF padding.
    off_176 = 176 * 32
    if any(data[off_176:off_176 + 32]):
        data[off_176:off_176 + 32] = bytes(32)
        blanked.append(176)
    out.mkdir(parents=True, exist_ok=True)
    (out / "tiles.bin").write_bytes(data)
    if write_images:
        jp = gfx.tiles_to_grid(src, 16, 12, 16)
        en = gfx.tiles_to_grid(bytes(data), 16, 12, 16)
        gfx.save(jp, out / "jp.png")
        gfx.save(en, out / "en.png")
        # jp beside en, zoom 3
        z = 3
        sheet = Image.new("L", ((len(jp[0]) * 2 + 4) * z, len(jp) * z), 40)
        for i, g in enumerate((jp, en)):
            im = Image.new("L", (len(g[0]), len(g)))
            im.putdata([min(255, v * 17) for row in g for v in row])
            sheet.paste(im.resize((im.width * z, im.height * z), Image.NEAREST), (i * (len(g[0]) + 4) * z, 0))
        sheet.save(out / "compare.png")
        (out / "README.txt").write_text(
            "title_subtitle: tiles.bin replaces the decompressed block 0C_A2E9_call_D6D9 (16384 B, same length).\n"
            f"Katakana tiles set to index 0 (transparent): {len(blanked)} tiles, indices {blanked}.\n"
            "Kept: 0xFF padding tiles, '2 PLAY' tiles (rows 5-8, cols 12-15 of the 16-wide sheet), rows 11+ (copyright, PUSH START).\n"
            "No OAM change needed: the sprites show nothing.\n",
            encoding="utf-8",
        )
    return len(blanked)


def main():
    print(build(write_images=True), "tiles blanked")


if __name__ == "__main__":
    main()
