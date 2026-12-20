"""English redraws of the tile-drawn Japanese text (docs/re/graphics.md), one section per group.

    python -X utf8 tools/gfx.py [GROUP ..]   write gfx/out/<group>/<n>_jp.png, <n>_en.png and compare sheets

PNGs are 8-bit indexed (greyscale palette: index i shows as grey i*17) so the build can read the colour indices back
exactly. Translations live in gfx/<group>.tsv (key, jp, en; "|" splits lines). Fonts are drawn here (MIT).
"""
import sys
from pathlib import Path

from PIL import Image

sys.path.append(str(Path(__file__).resolve().parent))

ROOT = Path(__file__).resolve().parents[1]
ROM = ROOT / "rom" / "Othello World (Japan).sfc"
OUT = ROOT / "gfx" / "out"


def decode_snes4(tile32):
    """Decode one 32-byte SNES 4bpp planar tile into 64 palette indices (0..15), row-major."""
    return [
        sum(((tile32[16 * (p // 2) + 2 * y + (p & 1)] >> (7 - x)) & 1) << p for p in range(4))
        for y in range(8)
        for x in range(8)
    ]


def encode_snes4(px64):
    """Encode 64 palette indices (0..15, 8x8 row-major) into a 32-byte SNES 4bpp planar tile."""
    out = bytearray(32)
    for y in range(8):
        p0 = p1 = p2 = p3 = 0
        for x in range(8):
            v = px64[y * 8 + x]
            if v < 0 or v > 15:
                raise ValueError(f"4bpp pixel index out of range: {v}")
            bit = 1 << (7 - x)
            if v & 1:
                p0 |= bit
            if v & 2:
                p1 |= bit
            if v & 4:
                p2 |= bit
            if v & 8:
                p3 |= bit
        out[y * 2] = p0
        out[y * 2 + 1] = p1
        out[16 + y * 2] = p2
        out[16 + y * 2 + 1] = p3
    return bytes(out)

# 6-row caps for 2-line labels (nameplates): '#' ink. Advance = width + 1; an outline goes round the ink.
SMALL = {
    "A": [".##.", "#..#", "#..#", "####", "#..#", "#..#"],
    "B": ["###.", "#..#", "###.", "#..#", "#..#", "###."],
    "C": [".###", "#...", "#...", "#...", "#...", ".###"],
    "D": ["###.", "#..#", "#..#", "#..#", "#..#", "###."],
    "E": ["####", "#...", "###.", "#...", "#...", "####"],
    "F": ["####", "#...", "###.", "#...", "#...", "#..."],
    "G": [".###", "#...", "#.##", "#..#", "#..#", ".###"],
    "H": ["#..#", "#..#", "####", "#..#", "#..#", "#..#"],
    "I": ["#", "#", "#", "#", "#", "#"],
    "J": ["..##", "...#", "...#", "...#", "#..#", ".##."],
    "K": ["#..#", "#.#.", "##..", "#.#.", "#..#", "#..#"],
    "L": ["#..", "#..", "#..", "#..", "#..", "###"],
    "M": ["#...#", "##.##", "#.#.#", "#...#", "#...#", "#...#"],
    "N": ["#...#", "##..#", "#.#.#", "#..##", "#...#", "#...#"],
    "O": [".##.", "#..#", "#..#", "#..#", "#..#", ".##."],
    "P": ["###.", "#..#", "#..#", "###.", "#...", "#..."],
    "Q": [".##.", "#..#", "#..#", "#..#", "#.#.", ".#.#"],
    "R": ["###.", "#..#", "#..#", "###.", "#.#.", "#..#"],
    "S": [".###", "#...", ".##.", "...#", "...#", "###."],
    "T": ["###", ".#.", ".#.", ".#.", ".#.", ".#."],
    "U": ["#..#", "#..#", "#..#", "#..#", "#..#", ".##."],
    "V": ["#..#", "#..#", "#..#", "#..#", ".##.", ".##."],
    "W": ["#...#", "#...#", "#...#", "#.#.#", "##.##", "#...#"],
    "X": ["#..#", "#..#", ".##.", ".##.", "#..#", "#..#"],
    "Y": ["#.#", "#.#", "#.#", ".#.", ".#.", ".#."],
    "Z": ["####", "...#", "..#.", ".#..", "#...", "####"],
    "'": ["#", "#", ".", ".", ".", "."],
    " ": [".", ".", ".", ".", ".", "."],
}


def text_mask(text, font):
    """Ink rows for one line: glyphs side by side, 1 px apart (the outline fills the gap)."""
    h = len(next(iter(font.values())))
    rows = [""] * h
    for i, ch in enumerate(text):
        g = font[ch]
        for y in range(h):
            rows[y] += ("." if i else "") + g[y]
    return rows


def draw(lines, w, h, font, ink, outline, bg=0, gap=1):
    """Index grid w x h: lines centred, ink with an 8-neighbour outline. Raises if a line doesn't fit."""
    masks = [text_mask(t, font) for t in lines]
    total = sum(len(m) for m in masks) + gap * (len(masks) - 1)
    if total + 2 > h:
        raise ValueError(f"{lines}: {total + 2} px tall > {h}")
    grid = [[bg] * w for _ in range(h)]
    y0 = (h - total) // 2
    ink_at = set()
    for m in masks:
        mw = len(m[0])
        if mw + 2 > w:
            raise ValueError(f"{lines}: line {''.join(m[0])!r} {mw + 2} px wide > {w}")
        x0 = (w - mw) // 2
        for dy, row in enumerate(m):
            ink_at |= {(x0 + dx, y0 + dy) for dx, c in enumerate(row) if c == "#"}
        y0 += len(m) + gap
    for x, y in ink_at:
        for ny in range(y - 1, y + 2):
            for nx in range(x - 1, x + 2):
                if 0 <= nx < w and 0 <= ny < h and (nx, ny) not in ink_at:
                    grid[ny][nx] = outline
    for x, y in ink_at:
        grid[y][x] = ink
    return grid


def save(grid, path):
    path.parent.mkdir(parents=True, exist_ok=True)
    img = Image.new("P", (len(grid[0]), len(grid)))
    img.putpalette([v for i in range(256) for v in (min(255, i * 17),) * 3])
    img.putdata([v for row in grid for v in row])
    img.save(path)


def compare(pairs, path, zoom=4):
    """JP above EN for each pair, zoomed, one column: the offline check sheet."""
    w = max(len(g[0]) for p in pairs for g in p) * zoom
    h = sum(len(g) * zoom + 2 for p in pairs for g in p)
    img = Image.new("L", (w, h), 40)
    y = 0
    for p in pairs:
        for g in p:
            tile = Image.new("L", (len(g[0]), len(g)))
            tile.putdata([min(255, v * 17) for row in g for v in row])
            img.paste(tile.resize((len(g[0]) * zoom, len(g) * zoom), Image.NEAREST), (0, y))
            y += len(g) * zoom + 2
    img.save(path)


def read_tsv(group):
    lines = (ROOT / "gfx" / f"{group}.tsv").read_text(encoding="utf-8").splitlines()[1:]
    return [line.split("\t") for line in lines if line.strip()]


def block(name, rom=None):
    """Decompressed block `name` (tools/compressed_blocks.tsv) straight from the original ROM."""
    import rombuild
    return rombuild.decode_block(ROM.read_bytes() if rom is None else rom, rombuild.BY_ID[name])


def tiles_to_grid(data, cols, rows, row_stride):
    """Grid from 4bpp tiles laid out as OBJ VRAM: tile (c, r) at index r*row_stride + c."""
    grid = [[0] * (cols * 8) for _ in range(rows * 8)]
    for r in range(rows):
        for c in range(cols):
            off = (r * row_stride + c) * 32
            px = decode_snes4(data[off:off + 32])
            for y in range(8):
                for x in range(8):
                    grid[r * 8 + y][c * 8 + x] = px[y * 8 + x]
    return grid


# ---- nameplates: 24 x 48x16 OBJ, raw 4bpp at $0F:9040 (file 0x79040), plate n at tile (n//2)*32 + (n%2)*6,
# loaded 6 tiles per row by $00:BA4B (index table $0F:C140). Ink 15 with outline 3, like the Japanese.
PLATES_AT = 0x79040


def plate_tile(n):
    return (n // 2) * 32 + (n % 2) * 6


def plates(rom, out_dir=None, write_images=True):
    out = OUT / "plates" if out_dir is None else Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    pairs = []
    for key, jp, en in read_tsv("plates"):
        n = int(key)
        en_grid = draw(en.split("|"), 48, 16, SMALL, ink=15, outline=3)
        save(en_grid, out / f"{n:02d}_en.png")
        if write_images:
            t = PLATES_AT + plate_tile(n) * 32
            jp_grid = tiles_to_grid(rom[t:t + 32 * 22], 6, 2, 16)
            save(jp_grid, out / f"{n:02d}_jp.png")
            pairs.append((jp_grid, en_grid))
    if write_images:
        compare(pairs, out / "compare.png")
    return len(pairs) if write_images else len(read_tsv("plates"))


def build_all(orig_rom, out_dir, write_images=False):
    """Build all 8 redrawn English graphics groups from source TSVs + orig_rom into out_dir."""
    import gfx_crawls
    import gfx_credits
    import gfx_rabbit_menus
    import gfx_realm_labels
    import gfx_title_subtitle

    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    gfx_title_subtitle.build(orig_rom, out / "title_subtitle", write_images=write_images)
    for g in ("crawl_opening", "crawl_sanctuary", "crawl_ending"):
        gfx_crawls.build(g, orig_rom, out / g, write_images=write_images)
    gfx_rabbit_menus.build(orig_rom, out / "rabbit_menus", write_images=write_images)
    gfx_realm_labels.build(orig_rom, out / "realm_labels", write_images=write_images)
    gfx_credits.build(orig_rom, out / "credits", write_images=write_images)
    plates(orig_rom, out / "plates", write_images=write_images)
    return out


GROUPS = {"plates": plates}

# docs/re/graphics.md survey row -> its redraw group (None: kept, with the reason in docs/decisions.md D10)
SURVEY = {1: "title_subtitle", 2: "crawl_opening", 3: "rabbit_menus", 4: None, 5: "realm_labels", 6: "plates",
          7: "crawl_sanctuary", 8: "crawl_ending", 9: "credits"}


def check():
    """Every survey row has its translations (no empty en) and English images; exit 1 otherwise."""
    bad = []
    for row, g in SURVEY.items():
        if g is None:
            continue
        tsv, out = ROOT / "gfx" / f"{g}.tsv", OUT / g
        if not tsv.exists():
            bad.append(f"row {row} {g}: no {tsv.name}")
            continue
        head, *rows = [r.split("\t") for r in tsv.read_text(encoding="utf-8").splitlines() if r.strip()]
        col = head.index("en")
        bad += [f"row {row} {g}: {r[0]} has no English (write (removed) if meant)" for r in rows
                if len(r) <= col or not r[col].strip()]
        if not list(out.glob("*en*.png")):
            bad.append(f"row {row} {g}: no English image in {out}")
    print("\n".join(bad) or f"gfx: {len(SURVEY)} survey rows ok")
    return 1 if bad else 0


def main(argv):
    if argv == ["check"]:
        sys.exit(check())
    rom = ROM.read_bytes()
    for g in argv or GROUPS:
        print(f"{g}: {GROUPS[g](rom)} images")


if __name__ == "__main__":
    main(sys.argv[1:])
