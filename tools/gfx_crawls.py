"""Story crawls (groups crawl_opening / crawl_sanctuary / crawl_ending): render JP, later draw EN. See work/gfx/crawls.txt."""
import struct, sys
from pathlib import Path
from PIL import Image

sys.path.append(str(Path(__file__).resolve().parent))
from gfx import ROM, ROOT, OUT, block, decode_snes4, encode_snes4  # noqa: E402

G = {
    "crawl_opening": ("14_A780_call_D20B", 0x0B0000, 80, 0x0B1400),
    "crawl_sanctuary": ("13_8000_call_F62E", 0x0D9E00, 88, 0x0D8600),
    "crawl_ending": ("12_EDA6_call_D327", 0x06593F, 64, 0x06573F),
}


BACK = (60, 40, 70)  # index 0 is transparent in game; show a neutral backdrop


def load(g, rom=None):
    name, mo, rows, po = G[g]
    rom = ROM.read_bytes() if rom is None else rom
    tl = block(name, rom)
    mp = rom[mo:mo + rows * 64]
    pal = []
    for i in range(128):
        v = struct.unpack_from("<H", rom, po + i * 2)[0]
        pal.append((((v & 31) * 255 // 31), ((v >> 5 & 31) * 255 // 31), ((v >> 10 & 31) * 255 // 31)))
    return tl, mp, pal


def tile_px(tl, n):
    px = decode_snes4(tl[n * 32:n * 32 + 32])
    return [px[y * 8:y * 8 + 8] for y in range(8)]


def render(tl, mp, pal, rows):
    img = Image.new("RGB", (256, rows * 8))
    for r in range(rows):
        for c in range(32):
            e = struct.unpack_from("<H", mp, (r * 32 + c) * 2)[0]
            n, p, h, v = e & 0x3FF, e >> 10 & 7, e >> 14 & 1, e >> 15 & 1
            if n * 32 + 32 > len(tl):
                continue
            px = tile_px(tl, n)
            for y in range(8):
                for x in range(8):
                    i = px[7 - y if v else y][7 - x if h else x]
                    img.putpixel((c * 8 + x, r * 8 + y), pal[p * 16 + i] if i else BACK)
    return img


# ---- English: lines drawn with fontbuild.GLYPHS (ink 15, 8-neighbour outline 3) on a pixel canvas, then re-tiled with
# dedupe. Each text line is a pair of map rows (8x16 cells). mode "fix": 8 px pitch, tile aligned (few unique tiles);
# "prop": proportional (sanctuary: the rabbit takes the right of the screen, so lines must stay narrow).
import fontbuild  # noqa: E402

GL, ADV = fontbuild.GLYPHS, fontbuild.ADVANCE_OVERRIDE
INK, EDGE = 15, 3
# group: mode, centre x, max line width px, palette row, priority bit, first text tile (tiles below it are kept as they were)
CFG = {
    "crawl_opening": ("prop", 128, 240, 5, 0x0000, 32),
    "crawl_sanctuary": ("prop", 80, 144, 7, 0x2000, 32),
    "crawl_ending": ("prop", 128, 240, 5, 0x2000, 1),
}


def glyph_w(ch):
    return 0 if ch == " " else len(GL[ch][1][0])


def line_width(text, mode):
    if mode == "fix":
        return 8 * len(text)
    return sum(ADV.get(c, glyph_w(c) + 1) for c in text) - 1


def draw_line(canvas, text, row, mode, cx):
    w = line_width(text, mode)
    x = cx - w // 2
    if mode == "fix":
        x = (cx - w // 2) // 8 * 8
    for ch in text:
        if ch != " ":
            top, rows = GL[ch]
            gw = len(rows[0])
            gx = x + ((8 - gw) // 2 if mode == "fix" else 1)
            for dy, r in enumerate(rows):
                for dx, c in enumerate(r):
                    if c == "#":
                        canvas[row * 8 + top + dy][gx + dx] = INK
        x += 8 if mode == "fix" else ADV.get(ch, glyph_w(ch) + 1)


def outline(canvas):
    h, w = len(canvas), len(canvas[0])
    ink = [(x, y) for y in range(h) for x in range(w) if canvas[y][x] == INK]
    for x, y in ink:
        for ny in range(y - 1, y + 2):
            for nx in range(x - 1, x + 2):
                if 0 <= nx < w and 0 <= ny < h and canvas[ny][nx] == 0:
                    canvas[ny][nx] = EDGE


def read_rows(g):
    out = []
    for ln in (ROOT / "gfx" / f"{g}.tsv").read_text(encoding="utf-8").splitlines()[1:]:
        if ln.strip():
            k, jp, en, row = ln.split("\t")
            row, _, cx = row.partition("@")  # "68@88": line centre x override
            out.append((int(k), jp, en, int(row), int(cx) if cx else None))
    return out


def build(g, rom=None, out_dir=None, write_images=False):
    name, mo, rows, po = G[g]
    mode, cx, maxw, pal_no, pri, base = CFG[g]
    tl, mp, pal = load(g, rom)
    canvas = [[0] * 256 for _ in range(rows * 8)]
    for k, jp, en, row, cx_row in read_rows(g):
        for i, text in enumerate(en.split("|")):
            r = row + 2 * i
            assert r + 2 <= rows, (g, text)
            w = line_width(text, mode)
            assert w <= maxw, f"{g}: {text!r} is {w}px > {maxw}"
            if text:
                draw_line(canvas, text, r, mode, cx_row or cx)
    outline(canvas)
    new, seen, entries = [], {}, []
    for r in range(rows):
        for c in range(32):
            px = tuple(canvas[r * 8 + y][c * 8 + x] for y in range(8) for x in range(8))
            if not any(px):
                entries.append(0)
                continue
            if px not in seen:
                seen[px] = base + len(new)
                new.append(px)
            entries.append(pri | (pal_no << 10) | seen[px])
    data = tl[:base * 32] + b"".join(encode_snes4(p) for p in new)
    assert len(data) <= len(tl), f"{g}: {len(data) // 32} tiles > {len(tl) // 32}"
    mapb = b"".join(struct.pack("<H", e) for e in entries)
    out = OUT / g if out_dir is None else Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    (out / "tiles.bin").write_bytes(data)
    (out / "map.bin").write_bytes(mapb)
    if write_images:
        jp = render(tl, mp, pal, rows)
        jp.save(out / "jp.png")
        en_img = render(data, mapb, pal, rows)
        en_img.save(out / "en.png")
        cmp = Image.new("RGB", (512 + 8, rows * 8), (20, 20, 20))
        cmp.paste(jp, (0, 0))
        cmp.paste(en_img, (264, 0))
        cmp = cmp.resize((cmp.width * 2, cmp.height * 2), Image.NEAREST)
        cmp.save(out / "compare.png")
        (out / "README.txt").write_text(
            f"{g}: tiles.bin replaces LC_LZ2 block {name} (unpacked, {len(data)} of {len(tl)} bytes max; "
            f"{base + len(new)} tiles used of {len(tl) // 32}, tiles 0-{base - 1} kept as is);\n"
            f"map.bin replaces the {rows * 64} byte tilemap at ROM file offset 0x{mo:06X} (palette row {pal_no}, no flips).\n"
            f"Palette and scroll untouched. Mode {mode}, centre x {cx}."
            + (" Stray dark tiles of the JP map (rows 19, 21) dropped." if g == "crawl_sanctuary" else "") + "\n",
            encoding="utf-8")
    return base + len(new), len(tl) // 32


def build_en(g):
    return build(g, write_images=True)


if __name__ == "__main__":
    for g in sys.argv[1:]:
        print(g, "tiles used / available:", build(g, write_images=True))
