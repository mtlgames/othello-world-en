"""rabbit_menus: Rabbit's intro questions (BG2 text, block 18_8CCA, five $B6B8 rect streams at $17:8800.. ).

    python -X utf8 tools/gfx_rabbit_menus.py    write gfx/out/rabbit_menus/*

Stream format ($00:B6B8): byte x, byte y (tilemap cell), byte W, byte H, then H rows of W little-endian tilemap
words (tile number in bits 0-9, 0 = blank). Each stream is a stack of 16 px text strips (2 tile rows) drawn from 8x8
tiles of the 16-wide block sheet. The English strips are painted on a W*8 x H*8 canvas, cut into tiles, de-duplicated,
and numbered from 1 (tile 0 stays blank); the streams keep their x, y, H (and W, except WIDEN), so every option stays
on the screen row its cursor sprite (X 160, table $00:E654) points at. Ink 15 / outline 3 like the Japanese.
Font: the project's VWF glyphs (tools/fontbuild.py GLYPHS) for every line.
"""
import struct
import sys
from pathlib import Path

from PIL import Image

sys.path.append(str(Path(__file__).resolve().parent))
import gfx  # noqa: E402
import fontbuild  # noqa: E402

BLOCK = "18_8CCA_call_E3DA"
OUT = gfx.OUT / "rabbit_menus"
STREAMS = [0x8800, 0x8924, 0x8A04, 0x8B0C, 0x8B50]  # file offset = 0x17 * 0x8000 + addr - 0x8000
NTILES = 352
# stream -> new W. Stream 3 (x 23) widens 4 -> 8 cells (cols 23..30, black on screen) for "10 minutes"; it no longer
# fits at $17:8B0C, so the build must place it elsewhere and patch its pointer immediates in $00:E416
# (LDX #lo at $E417, LDY #hi at $E419, LDA #bank at $E41B; the five streams' loaders are $E3FE + 8n).
WIDEN = {3: 8}

# key -> (stream, ink-left x, strip top y, space advance)
LAYOUT = {
    "q1.1": (0, 2, 0, 4), "q1.2": (0, 2, 16, 4), "q1.3": (0, 2, 32, 4),
    "q1.yes": (0, 34, 56, 4), "q1.please": (0, 34, 80, 4),
    "col.1": (1, 2, 0, 4), "col.2": (1, 2, 16, 4),
    "col.black": (1, 34, 40, 4), "col.white": (1, 34, 64, 4),
    "lim.1": (2, 2, 0, 4), "lim.2": (2, 2, 16, 4),
    "lim.yes": (2, 34, 40, 4), "lim.no": (2, 34, 64, 4), "lim.help": (2, 34, 88, 4),
    "min.5": (3, 1, 0, 3), "min.10": (3, 1, 24, 3), "min.20": (3, 1, 48, 3),
    **{f"help.{i}": (4, 2, 16 * (i - 1), 4) for i in range(1, 8)},
}


def vwf_ink(text, x, y, space):
    """Ink pixel set of one VWF line, ink-left at x, cap top at y + 3."""
    ink, pen = set(), x - 1
    for ch in text:
        if ch == " ":
            pen += space
            continue
        top, rows = fontbuild.GLYPHS[ch]
        for dy, row in enumerate(rows):
            ink |= {(pen + 1 + dx, y + top + dy) for dx, c in enumerate(row) if c == "#"}
        pen += fontbuild.ADVANCE_OVERRIDE.get(ch, len(rows[0]) + 1)
    return ink



def paint(grid, ink):
    h, w = len(grid), len(grid[0])
    for x, y in ink:
        for ny in range(y - 1, y + 2):
            for nx in range(x - 1, x + 2):
                if (nx, ny) not in ink:
                    assert 0 <= nx < w and 0 <= ny < h, f"outline at {(nx, ny)} outside {w}x{h}"
                    grid[ny][nx] = 3
    for x, y in ink:
        assert 0 <= x < w and 0 <= y < h, f"ink at {(x, y)} outside {w}x{h}"
        grid[y][x] = 15


def build(rom=None, out_dir=None, write_images=False):
    rom = gfx.ROM.read_bytes() if rom is None else rom
    out = OUT if out_dir is None else Path(out_dir)
    block = gfx.block(BLOCK, rom)
    assert len(block) == NTILES * 32
    tl = [gfx.decode_snes4(block[i * 32:i * 32 + 32]) for i in range(NTILES)] if write_images else None
    rows = {k: (jp, en) for k, jp, en, *_ in gfx.read_tsv("rabbit_menus")}
    assert set(rows) == set(LAYOUT), set(rows) ^ set(LAYOUT)

    jp_c, en_c, heads, cells = [], [], [], []
    for n, a in enumerate(STREAMS):
        o = 0x17 * 0x8000 + a - 0x8000
        x, y, w, h = rom[o:o + 4]
        if write_images:
            ents = struct.unpack(f"<{w * h}H", rom[o + 4:o + 4 + 2 * w * h])
            jp = [[0] * (w * 8) for _ in range(h * 8)]
            for i, e in enumerate(ents):
                t, (r, c) = e & 0x3FF, divmod(i, w)
                if t < NTILES:
                    for yy in range(8):
                        for xx in range(8):
                            jp[r * 8 + yy][c * 8 + xx] = tl[t][yy * 8 + xx]
            jp_c.append(jp)
        w = WIDEN.get(n, w)
        en = [[0] * (w * 8) for _ in range(h * 8)]
        ink = set()
        for k, (s, ix, iy, sp) in LAYOUT.items():
            if s != n or rows[k][1] in ("", "(removed)"):
                continue
            en_txt = rows[k][1]
            ink |= vwf_ink(en_txt, ix, iy, sp)
        paint(en, ink)
        en_c.append(en)
        heads.append(bytes([x, y, w, h]))
        cells.append((w, h, 4 + 2 * w * h))

    # cut into tiles, de-duplicate, number from 1
    index, new_tiles, streams = {}, [], []
    for en, head, (w, h, ln) in zip(en_c, heads, cells):
        stream_out = bytearray(head)
        for r in range(h):
            for c in range(w):
                px = tuple(en[r * 8 + yy][c * 8 + xx] for yy in range(8) for xx in range(8))
                if not any(px):
                    stream_out += struct.pack("<H", 0)
                    continue
                if px not in index:
                    index[px] = len(new_tiles) + 1
                    new_tiles.append(px)
                stream_out += struct.pack("<H", index[px])
        assert len(stream_out) == ln
        streams.append(bytes(stream_out))
    assert len(new_tiles) + 1 <= NTILES, f"{len(new_tiles) + 1} tiles > {NTILES}"
    tiles_bin = bytes(32) + b"".join(gfx.encode_snes4(p) for p in new_tiles)
    tiles_bin += bytes(NTILES * 32 - len(tiles_bin))

    out.mkdir(parents=True, exist_ok=True)
    (out / "tiles.bin").write_bytes(tiles_bin)
    for n, s in enumerate(streams):
        (out / f"stream_{n}.bin").write_bytes(s)
    if not write_images:
        return len(new_tiles) + 1

    def sheet(canvases, path):
        W = sum(len(c[0]) for c in canvases) + 8 * (len(canvases) - 1)
        H = max(len(c) for c in canvases)
        grid = [[0] * W for _ in range(H)]
        x0 = 0
        for c in canvases:
            for y, row in enumerate(c):
                grid[y][x0:x0 + len(row)] = row
            x0 += len(c[0]) + 8
        gfx.save(grid, path)
        return grid

    jp_g = sheet(jp_c, out / "jp.png")
    en_g = sheet(en_c, out / "en.png")
    z = 3
    cmp_ = Image.new("L", (max(len(jp_g[0]), len(en_g[0])) * z, (len(jp_g) * 2 + 4) * z), 90)
    for i, g in enumerate((jp_g, en_g)):
        im = Image.new("L", (len(g[0]), len(g)))
        im.putdata([min(255, v * 17) for r in g for v in r])
        cmp_.paste(im.resize((im.width * z, im.height * z), Image.NEAREST), (0, i * (len(g) + 4) * z))
    cmp_.save(out / "compare.png")

    (out / "README.txt").write_text(
        "rabbit_menus (BG2 text of Rabbit's intro questions)\n"
        "tiles.bin   replaces decompressed block 18_8CCA_call_E3DA (11264 B, 352 tiles); tile 0 blank, English tiles 1..%d, rest 0.\n"
        "stream_N.bin replace the $B6B8 rect streams at $17:8800, 8924, 8A04, 8B0C, 8B50 (file 0x0B8800..). Streams 0, 1, 2, 4:\n"
        "  same address, length (292, 224, 264, 340 B) and x,y,W,H header; only the tile numbers changed (tiles are\n"
        "  de-duplicated, so the Japanese numbering no longer applies).\n"
        "  Stream 3 is widened W 4 -> 8 (132 B, was 68): place it in free ROM and patch its loader at $00:E416\n"
        "  (LDX #lo at $E417, LDY #hi at $E419, LDA #bank at $E41B; file 0x006417/19/1B).\n"
        "Stream format ($00:B6B8): x, y, W, H bytes, then H rows x W LE words (tile number, 0 = blank) copied to the BG2 tilemap\n"
        "  at cell (x, y); every option stays on its original cell rows.\n"
        "Streams: 0 'Will you come with me to Othello World?' Yes / Gladly!; 1 'Black or White? Black goes first.' Black / White;\n"
        "  2 time limit question Yes / No / Explain; 3 '5 minutes' '10 minutes' '20 minutes'; 4 the Explain text.\n"
        "Ink 15, outline 3 (as the Japanese). Tile numbers above 351 in the original (stream 4, cell (10,10)) were VRAM junk; now blank.\n"
        % len(new_tiles),
        encoding="utf-8",
    )
    return len(new_tiles) + 1


def main():
    print(build(write_images=True), "of", NTILES, "tiles used")


if __name__ == "__main__":
    main()
