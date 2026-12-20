"""credits: the ending staff names (BG2 block 01_ADB8, map $1B:B600 = file 0xDB600, 132 rows x 32).

    python -X utf8 tools/gfx_credits.py     write gfx/out/credits/{tiles.bin,map.bin,jp.png,en.png,compare.png,README.txt}

The role headers are 8 px serif caps, one tile per letter, pitch 8, starting at tile column 17. A name is one such
line: the letter tiles are reused from the headers (same map entries, palette 5), so only the letters the game never
draws (F J W Z, and B Y which exist only outlined in HUCKLEBERRY) cost new tiles. Each Japanese name strip (two tile rows,
Japanese in palette 6) is cleared and the English goes in its top tile row; names longer than 15 tiles start further
left so they end at column 30 (31 is overscan).
"""
import struct
import sys
from pathlib import Path

from PIL import Image

sys.path.append(str(Path(__file__).resolve().parent))
import gfx  # noqa: E402

BLOCK = "01_ADB8_call_D404"
PAL_AT = 0x06573F  # $0C:D73F, 256 colours
MAP_AT = 0x0DB600
ROWS, COLS, NT = 132, 32, 448
OUT = gfx.OUT / "credits"
HEAD_COL = 17
# (tile row, text) of header lines whose letters we reuse
HEADERS = [(0, "EXECUTIVE"), (2, "PRODUCER"), (14, "GRAPHICS"), (26, "PROGRAM"), (28, "DIRECTOR"), (34, "MAIN"),
           (36, "PROGRAMMER"), (58, "MESSAGE"), (64, "SPECIAL"), (66, "THANKS")]
HUCK = (74, 144)  # HUCKLEBERRY: tile row, x of its first outline column; ink y = row*8 + 2

# hand-drawn letters in the header style (ink 7-8 px, values as the originals: f bright, a/b/5 shading)
NEW = {
    "F": ["bffffff.", ".bf..af.", ".bf.a5b.", ".bfce7..", ".bfce7..", ".bf.....", ".bf.....", "bffb...."],
    "J": [".bfffff.", "...bf...", "...bf...", "...bf...", "...bf...", "...bf...", "af.5f...", ".5ffe..."],
    "W": ["f6...6f6", "f..f..f.", "f.bfb.f.", "f.fbf.f.", "fbf6fbf.", "ff6.6ff.", "ff...ff.", "f6...6f."],
    "Z": ["bffffff.", "....5fb.", "...5fb..", "..5fb...", ".5fb....", "afb.....", "fb...5f.", "bffffff."],
}


def hexrows(rows):
    return [int(c, 16) if c != "." else 0 for r in rows for c in r]


def build(rom=None, out_dir=None, write_images=False):
    rom = gfx.ROM.read_bytes() if rom is None else rom
    out = OUT if out_dir is None else Path(out_dir)
    src = gfx.block(BLOCK, rom)
    blk = bytearray(src)
    assert len(blk) == NT * 32
    ents = list(struct.unpack(f"<{ROWS * COLS}H", rom[MAP_AT:MAP_AT + ROWS * COLS * 2]))
    jp_ents = list(ents)
    tl = [gfx.decode_snes4(bytes(blk[i * 32:i * 32 + 32])) for i in range(NT)]

    # letters from the headers: letter -> map entry
    letter = {}
    for r, text in HEADERS:
        for k, ch in enumerate(text):
            e = ents[r * COLS + HEAD_COL + k]
            assert e & 0x3FF and any(tl[e & 0x3FF]), (r, text, k)
            letter.setdefault(ch, e)
    base_attr = letter["E"] & ~0x3FF

    used = {e & 0x3FF for e in ents}
    free = [t for t in range(1, NT) if t not in used]
    names = gfx.read_tsv("credits")
    # JP strips cleared below free their tiles too, but those are only reused if needed
    jp_tiles = set()
    for key, jp, en, *_ in names:
        r = int(key)
        for rr in (r, r + 1):
            for c in range(COLS):
                jp_tiles.add(ents[rr * COLS + c] & 0x3FF)

    def new_tile(px):
        t = free.pop(0)
        blk[t * 32:t * 32 + 32] = gfx.encode_snes4(px)
        tl[t] = list(px)
        return t | base_attr

    # Y and B: ink of HUCKLEBERRY's letters, outline index 3 dropped
    hr, hx = HUCK
    y = hr * 8 + 2
    # the tiles that hold it: read from the decoded map canvas
    def canvas_px(xx, yy):
        e = ents[(yy // 8) * COLS + xx // 8]
        return tl[e & 0x3FF][(yy % 8) * 8 + xx % 8]
    # letter pitch varies (Y sits 2 px further right), so find each letter's ink run instead of assuming 8 px
    ink = [x for x in range(hx, COLS * 8) if any(canvas_px(x, y + yy) not in (0, 3) for yy in range(8))]
    runs = [[ink[0], ink[0]]]
    for x in ink[1:]:
        if x == runs[-1][1] + 1:
            runs[-1][1] = x
        else:
            runs.append([x, x])
    assert len(runs) == len("HUCKLEBERRY"), runs
    for ch in "YB":
        x, x1 = runs["HUCKLEBERRY".index(ch)]
        assert x1 - x < 8, (ch, x, x1)
        px = []
        for yy in range(8):
            for xx in range(8):
                v = canvas_px(x + xx, y + yy) if x + xx <= x1 else 0
                px.append(0 if v == 3 else v)
        letter[ch] = new_tile(px)
    for ch, rows in NEW.items():
        letter[ch] = new_tile(hexrows(rows))

    pairs = []
    for key, jp, en, *_ in names:
        r = int(key)
        n = len(en)
        col = HEAD_COL if n <= COLS - 1 - HEAD_COL else COLS - 1 - n  # keep column 31 (overscan) empty
        assert col >= 8, en
        for rr in (r, r + 1):
            for c in range(COLS):
                if ents[rr * COLS + c] & 0x3FF:
                    ents[rr * COLS + c] = 0
        for k, ch in enumerate(en):
            if ch != " ":
                ents[r * COLS + col + k] = letter[ch]
        pairs.append((r, col, n))

    # the JP name tiles are no longer referenced: blank them (keeps the block tidy), unless still used elsewhere
    still = {e & 0x3FF for e in ents}
    for t in jp_tiles - still - {0}:
        blk[t * 32:t * 32 + 32] = bytes(32)

    out.mkdir(parents=True, exist_ok=True)
    (out / "tiles.bin").write_bytes(bytes(blk))
    (out / "map.bin").write_bytes(struct.pack(f"<{ROWS * COLS}H", *ents))
    if not write_images:
        return len(names), len(free)

    pal = rom[PAL_AT:PAL_AT + 512]
    def col_of(p, i):
        w = pal[2 * (p * 16 + i)] | pal[2 * (p * 16 + i) + 1] << 8
        return ((w & 31) << 3, (w >> 5 & 31) << 3, (w >> 10 & 31) << 3)

    def render(emap, tiles):
        dec = [gfx.decode_snes4(bytes(tiles[i * 32:i * 32 + 32])) for i in range(NT)]
        im = Image.new("RGB", ((COLS - 8) * 8, ROWS * 8), (8, 24, 32))
        for rr in range(ROWS):
            for c in range(8, COLS):
                e = emap[rr * COLS + c]
                t, p = e & 0x3FF, e >> 10 & 7
                if not t:
                    continue
                for i, v in enumerate(dec[t]):
                    if v:
                        im.putpixel(((c - 8) * 8 + i % 8, rr * 8 + i // 8), col_of(p, v))
        return im

    jp_im = render(jp_ents, src)
    en_im = render(ents, bytes(blk))
    jp_im.save(out / "jp.png")
    en_im.save(out / "en.png")
    z = 2
    cmp_ = Image.new("RGB", ((jp_im.width * 2 + 8) * z, jp_im.height * z), (60, 0, 0))
    cmp_.paste(jp_im.resize((jp_im.width * z, jp_im.height * z), Image.NEAREST), (0, 0))
    cmp_.paste(en_im.resize((en_im.width * z, en_im.height * z), Image.NEAREST), ((jp_im.width + 8) * z, 0))
    cmp_.save(out / "compare.png")

    (out / "README.txt").write_text(
        "credits: ending staff credits (BG2).\n"
        "tiles.bin  replaces decompressed block 01_ADB8_call_D404 (14336 B, same length): %d new letter tiles (B Y F J W Z) in tile "
        "slots that nothing referenced, JP name kanji tiles blanked.\n"
        "map.bin    replaces the tilemap at $1B:B600 (file 0x0DB600, 132 rows x 32 words = 8448 B; the brief's 0x0DC600 is 0x1000 too high).\n"
        "Each name = one line of 8 px serif caps, one tile per letter (map entries of the game's own header letters, palette 5),\n"
        "in the top tile row of the Japanese strip; the strip's two tile rows were cleared first. Start column 17 (the headers'),\n"
        "or 31 - length for names over 14 characters (column 31 stays empty). Names: see gfx/credits.tsv (readings marked unsure there).\n"
        "Row, start column, length: %s\n" % (6, pairs),
        encoding="utf-8",
    )
    return len(names), len(free)


def main():
    n_names, n_free = build(write_images=True)
    print(n_names, "names; free tiles left", n_free)


if __name__ == "__main__":
    main()
