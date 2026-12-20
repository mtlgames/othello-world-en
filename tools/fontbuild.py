"""Build the Othello World (SNES) proportional English VWF sprite font.

Generates:
  - 2-plane (mask + fg) 16x16 VWF glyph data for all proportional text codes
    (codes 0x01..0x80, except native 4bpp icons 0x7B, 0x7C)
  - 4bpp 16x16 native icon copies from Bank $0E for {A} (7B), {B} (7C),
    {tear} (E6), ♪ (E7), ♥ (E8), {X} (F9)
  - 256-byte advance-width table (index = glyph code 0x00..0xFF)
  - Optional widths TSV (char<TAB>px) for boxes.py --widths and text lint
  - Optional visual preview sheet PNG (fonts/vwf_en_sheet.png)

All English glyphs are hand-crafted for this project (MIT licence, same as repo).
Each foreground pixel ('#') uses palette index 15 (white/bright); an automatic
8-neighbor dark outline (palette index 3) is generated around all foreground
pixels so text stays sharp on dark, colored, and patterned backgrounds.

Cell layout (16x16, rows 0..15):
  - Cap height / ascenders: rows 3..10 (8 px fg; outline rows 2..11)
  - Lowercase x-height:     rows 5..10 (6 px fg; outline rows 4..11)
  - Descenders (g j p q y): rows 5..12 (outline rows 4..13)
  - Max total height: 12 px (fits 12 px line spacing in opponent_intro with 1 px gap)
  - Advance width: ink_width + 1 (adjacent 1 px outlines overlap cleanly; because
    color 3 | color 15 == 15, bitwise ORA preserves foreground over outline).
"""
import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from tbl import Table  # noqa: E402

ROM_PATH = ROOT / "rom" / "Othello World (Japan).sfc"
TBL_EN_PATH = ROOT / "tbl" / "en.tbl"

# Native 4bpp multi-color icons preserved verbatim from Bank $0E.
NATIVE_ICONS = (0x7B, 0x7C, 0xE6, 0xE7, 0xE8, 0xF9)

# Each glyph is a tuple (top_row, rows_list) where rows_list is a list of equal-width
# strings using '#' for foreground ink and '.' for transparent.
# top_row is the Y row inside the 16x16 sprite cell (3 for caps/ascenders, 5 for x-height, etc.).
# Left outline is placed at x=0, foreground starts at x=1, right outline at x=1+ink_w.
# Therefore pixel_w = ink_w + 2, and advance = ink_w + 1 (guaranteeing pixel_w <= advance + 1).
GLYPHS = {
    # ---- Uppercase A-Z (top_row=3, height=8, baseline=10) ----
    "A": (3, [
        "..##..",
        ".#..#.",
        "#....#",
        "#....#",
        "######",
        "#....#",
        "#....#",
        "#....#",
    ]),
    "B": (3, [
        "#####.",
        "#....#",
        "#....#",
        "#####.",
        "#....#",
        "#....#",
        "#....#",
        "#####.",
    ]),
    "C": (3, [
        ".####.",
        "#....#",
        "#.....",
        "#.....",
        "#.....",
        "#.....",
        "#....#",
        ".####.",
    ]),
    "D": (3, [
        "####..",
        "#...#.",
        "#....#",
        "#....#",
        "#....#",
        "#....#",
        "#...#.",
        "####..",
    ]),
    "E": (3, [
        "#####",
        "#....",
        "#....",
        "####.",
        "#....",
        "#....",
        "#....",
        "#####",
    ]),
    "F": (3, [
        "#####",
        "#....",
        "#....",
        "####.",
        "#....",
        "#....",
        "#....",
        "#....",
    ]),
    "G": (3, [
        ".####.",
        "#....#",
        "#.....",
        "#..###",
        "#....#",
        "#....#",
        "#....#",
        ".####.",
    ]),
    "H": (3, [
        "#....#",
        "#....#",
        "#....#",
        "######",
        "#....#",
        "#....#",
        "#....#",
        "#....#",
    ]),
    "I": (3, [
        "###",
        ".#.",
        ".#.",
        ".#.",
        ".#.",
        ".#.",
        ".#.",
        "###",
    ]),
    "J": (3, [
        "..###",
        "...#.",
        "...#.",
        "...#.",
        "...#.",
        "#..#.",
        "#..#.",
        ".##..",
    ]),
    "K": (3, [
        "#...#",
        "#..#.",
        "#.#..",
        "##...",
        "#.#..",
        "#..#.",
        "#...#",
        "#...#",
    ]),
    "L": (3, [
        "#....",
        "#....",
        "#....",
        "#....",
        "#....",
        "#....",
        "#....",
        "#####",
    ]),
    "M": (3, [
        "#.....#",
        "##...##",
        "#.#.#.#",
        "#..#..#",
        "#.....#",
        "#.....#",
        "#.....#",
        "#.....#",
    ]),
    "N": (3, [
        "#....#",
        "##...#",
        "#.#..#",
        "#..#.#",
        "#...##",
        "#....#",
        "#....#",
        "#....#",
    ]),
    "O": (3, [
        ".####.",
        "#....#",
        "#....#",
        "#....#",
        "#....#",
        "#....#",
        "#....#",
        ".####.",
    ]),
    "P": (3, [
        "#####.",
        "#....#",
        "#....#",
        "#####.",
        "#.....",
        "#.....",
        "#.....",
        "#.....",
    ]),
    "Q": (3, [
        ".####.",
        "#....#",
        "#....#",
        "#....#",
        "#....#",
        "#..#.#",
        "#...#.",
        ".###.#",
    ]),
    "R": (3, [
        "#####.",
        "#....#",
        "#....#",
        "#####.",
        "#..#..",
        "#...#.",
        "#....#",
        "#....#",
    ]),
    "S": (3, [
        ".####.",
        "#....#",
        "#.....",
        ".####.",
        ".....#",
        ".....#",
        "#....#",
        ".####.",
    ]),
    "T": (3, [
        "#####",
        "..#..",
        "..#..",
        "..#..",
        "..#..",
        "..#..",
        "..#..",
        "..#..",
    ]),
    "U": (3, [
        "#....#",
        "#....#",
        "#....#",
        "#....#",
        "#....#",
        "#....#",
        "#....#",
        ".####.",
    ]),
    "V": (3, [
        "#....#",
        "#....#",
        "#....#",
        "#....#",
        ".#..#.",
        ".#..#.",
        "..##..",
        "..##..",
    ]),
    "W": (3, [
        "#.....#",
        "#.....#",
        "#.....#",
        "#..#..#",
        "#..#..#",
        "#.#.#.#",
        "##...##",
        "#.....#",
    ]),
    "X": (3, [
        "#....#",
        "#....#",
        ".#..#.",
        "..##..",
        "..##..",
        ".#..#.",
        "#....#",
        "#....#",
    ]),
    "Y": (3, [
        "#...#",
        "#...#",
        ".#.#.",
        "..#..",
        "..#..",
        "..#..",
        "..#..",
        "..#..",
    ]),
    "Z": (3, [
        "######",
        ".....#",
        "....#.",
        "...#..",
        "..#...",
        ".#....",
        "#.....",
        "######",
    ]),

    # ---- Lowercase a-z (x-height rows 5..10, ascenders 3..10, descenders 5..12) ----
    "a": (5, [
        ".###.",
        "....#",
        ".####",
        "#...#",
        "#...#",
        ".####",
    ]),
    "b": (3, [
        "#....",
        "#....",
        "####.",
        "#...#",
        "#...#",
        "#...#",
        "#...#",
        "####.",
    ]),
    "c": (5, [
        ".###.",
        "#...#",
        "#....",
        "#....",
        "#...#",
        ".###.",
    ]),
    "d": (3, [
        "....#",
        "....#",
        ".####",
        "#...#",
        "#...#",
        "#...#",
        "#...#",
        ".####",
    ]),
    "e": (5, [
        ".###.",
        "#...#",
        "#####",
        "#....",
        "#...#",
        ".###.",
    ]),
    "f": (3, [
        "..##",
        ".#..",
        "####",
        ".#..",
        ".#..",
        ".#..",
        ".#..",
        ".#..",
    ]),
    "g": (5, [
        ".####",
        "#...#",
        "#...#",
        "#...#",
        ".####",
        "....#",
        "#...#",
        ".###.",
    ]),
    "h": (3, [
        "#....",
        "#....",
        "####.",
        "#...#",
        "#...#",
        "#...#",
        "#...#",
        "#...#",
    ]),
    "i": (3, [
        "#",
        ".",
        "#",
        "#",
        "#",
        "#",
        "#",
        "#",
    ]),
    "j": (3, [
        "..#",
        "...",
        "..#",
        "..#",
        "..#",
        "..#",
        "..#",
        "..#",
        "#.#",
        ".#.",
    ]),
    "k": (3, [
        "#...",
        "#...",
        "#..#",
        "#.#.",
        "##..",
        "#.#.",
        "#..#",
        "#..#",
    ]),
    "l": (3, [
        "#.",
        "#.",
        "#.",
        "#.",
        "#.",
        "#.",
        "#.",
        ".#",
    ]),
    "m": (5, [
        "##.##.",
        "#.#..#",
        "#.#..#",
        "#.#..#",
        "#.#..#",
        "#.#..#",
    ]),
    "n": (5, [
        "####.",
        "#...#",
        "#...#",
        "#...#",
        "#...#",
        "#...#",
    ]),
    "o": (5, [
        ".###.",
        "#...#",
        "#...#",
        "#...#",
        "#...#",
        ".###.",
    ]),
    "p": (5, [
        "####.",
        "#...#",
        "#...#",
        "#...#",
        "####.",
        "#....",
        "#....",
        "#....",
    ]),
    "q": (5, [
        ".####",
        "#...#",
        "#...#",
        "#...#",
        ".####",
        "....#",
        "....#",
        "....#",
    ]),
    "r": (5, [
        "#.##",
        "##..",
        "#...",
        "#...",
        "#...",
        "#...",
    ]),
    "s": (5, [
        ".####",
        "#....",
        ".###.",
        "....#",
        "....#",
        "####.",
    ]),
    "t": (3, [
        ".#..",
        ".#..",
        "####",
        ".#..",
        ".#..",
        ".#..",
        ".#..",
        "..##",
    ]),
    "u": (5, [
        "#...#",
        "#...#",
        "#...#",
        "#...#",
        "#...#",
        ".####",
    ]),
    "v": (5, [
        "#...#",
        "#...#",
        "#...#",
        ".#.#.",
        ".#.#.",
        "..#..",
    ]),
    "w": (5, [
        "#.....#",
        "#.....#",
        "#..#..#",
        "#..#..#",
        "#.#.#.#",
        ".#...#.",
    ]),
    "x": (5, [
        "#...#",
        ".#.#.",
        "..#..",
        "..#..",
        ".#.#.",
        "#...#",
    ]),
    "y": (5, [
        "#...#",
        "#...#",
        "#...#",
        "#...#",
        ".####",
        "....#",
        "#...#",
        ".###.",
    ]),
    "z": (5, [
        "#####",
        "...#.",
        "..#..",
        ".#...",
        "#....",
        "#####",
    ]),

    # ---- Digits 0-9 (top_row=3, height=8) ----
    "0": (3, [
        ".###.",
        "#...#",
        "#..##",
        "#.#.#",
        "##..#",
        "#...#",
        "#...#",
        ".###.",
    ]),
    "1": (3, [
        ".#.",
        "##.",
        ".#.",
        ".#.",
        ".#.",
        ".#.",
        ".#.",
        "###",
    ]),
    "2": (3, [
        ".###.",
        "#...#",
        "....#",
        "...#.",
        "..#..",
        ".#...",
        "#....",
        "#####",
    ]),
    "3": (3, [
        ".###.",
        "#...#",
        "....#",
        "..##.",
        "....#",
        "....#",
        "#...#",
        ".###.",
    ]),
    "4": (3, [
        "...#.",
        "..##.",
        ".#.#.",
        "#..#.",
        "#####",
        "...#.",
        "...#.",
        "...#.",
    ]),
    "5": (3, [
        "#####",
        "#....",
        "####.",
        "....#",
        "....#",
        "....#",
        "#...#",
        ".###.",
    ]),
    "6": (3, [
        ".###.",
        "#....",
        "####.",
        "#...#",
        "#...#",
        "#...#",
        "#...#",
        ".###.",
    ]),
    "7": (3, [
        "#####",
        "....#",
        "...#.",
        "..#..",
        "..#..",
        ".#...",
        ".#...",
        ".#...",
    ]),
    "8": (3, [
        ".###.",
        "#...#",
        "#...#",
        ".###.",
        "#...#",
        "#...#",
        "#...#",
        ".###.",
    ]),
    "9": (3, [
        ".###.",
        "#...#",
        "#...#",
        ".####",
        "....#",
        "....#",
        "#...#",
        ".###.",
    ]),

    # ---- Punctuation & symbols ----
    ".": (9, [
        "##",
        "##",
    ]),
    ",": (9, [
        ".#",
        ".#",
        "#.",
    ]),
    "'": (3, [
        "#",
        "#",
        "#",
    ]),
    '"': (3, [
        "#.#",
        "#.#",
        "#.#",
    ]),
    ":": (5, [
        "##",
        "##",
        "..",
        "..",
        "##",
        "##",
    ]),
    ";": (5, [
        ".#",
        ".#",
        "..",
        "..",
        ".#",
        ".#",
        "#.",
    ]),
    "-": (7, [
        "####",
    ]),
    "—": (7, [
        "#######",
    ]),
    "…": (9, [
        "#.#.#",
        "#.#.#",
    ]),
    "!": (3, [
        "#",
        "#",
        "#",
        "#",
        "#",
        ".",
        "#",
        "#",
    ]),
    "?": (3, [
        ".###.",
        "#...#",
        "....#",
        "...#.",
        "..#..",
        ".....",
        "..#..",
        "..#..",
    ]),
    "(": (3, [
        "..#",
        ".#.",
        "#..",
        "#..",
        "#..",
        "#..",
        ".#.",
        "..#",
    ]),
    ")": (3, [
        "#..",
        ".#.",
        "..#",
        "..#",
        "..#",
        "..#",
        ".#.",
        "#..",
    ]),
    "/": (3, [
        "....#",
        "...#.",
        "...#.",
        "..#..",
        ".#...",
        ".#...",
        "#....",
        "#....",
    ]),
    "&": (3, [
        ".##..",
        "#..#.",
        ".##..",
        ".#.#.",
        "#..#.",
        "#...#",
        "#..#.",
        ".##.#",
    ]),
    "+": (5, [
        "..#..",
        "..#..",
        "#####",
        "..#..",
        "..#..",
    ]),
    "*": (4, [
        "..#..",
        "#.#.#",
        ".###.",
        "#.#.#",
        "..#..",
    ]),
    "#": (4, [
        ".#.#.",
        "#####",
        ".#.#.",
        "#####",
        ".#.#.",
    ]),
    "%": (3, [
        "##..#",
        "##.#.",
        "...#.",
        "..#..",
        ".#...",
        ".#.##",
        "#..##",
    ]),
    "[": (3, [
        "###",
        "#..",
        "#..",
        "#..",
        "#..",
        "#..",
        "#..",
        "###",
    ]),
    "]": (3, [
        "###",
        "..#",
        "..#",
        "..#",
        "..#",
        "..#",
        "..#",
        "###",
    ]),
    "~": (6, [
        ".##..#",
        "#..##.",
    ]),
    "$": (3, [
        "..#..",
        ".####",
        "#.#..",
        ".###.",
        "..#.#",
        "####.",
        "..#..",
    ]),
    "@": (3, [
        ".#####.",
        "#.....#",
        "#.###.#",
        "#.#.#.#",
        "#.####.",
        "#......",
        ".#####.",
    ]),
    "_": (11, [
        "#####",
    ]),
    "^": (3, [
        "..#..",
        ".#.#.",
        "#...#",
    ]),
    "\\": (3, [
        "#....",
        ".#...",
        ".#...",
        "..#..",
        "...#.",
        "...#.",
        "....#",
        "....#",
    ]),
    "<": (4, [
        "...#",
        "..#.",
        ".#..",
        "#...",
        ".#..",
        "..#.",
        "...#",
    ]),
    ">": (4, [
        "#...",
        ".#..",
        "..#.",
        "...#",
        "..#.",
        ".#..",
        "#...",
    ]),
    "{": (3, [
        "..#",
        ".#.",
        ".#.",
        "#..",
        ".#.",
        ".#.",
        ".#.",
        "..#",
    ]),
    "}": (3, [
        "#..",
        ".#.",
        ".#.",
        "..#",
        ".#.",
        ".#.",
        ".#.",
        "#..",
    ]),
    "|": (3, [
        "#",
        "#",
        "#",
        "#",
        "#",
        "#",
        "#",
        "#",
    ]),
    "`": (3, [
        "#.",
        ".#",
    ]),
    "=": (5, [
        "#####",
        ".....",
        ".....",
        "#####",
    ]),
    "→": (5, [
        "...#..",
        "....#.",
        "######",
        "....#.",
        "...#..",
    ]),
    # Native keyboard punctuation fallbacks (Page 2 bottom row has 、 。)
    "、": (9, [
        "#.",
        ".#",
    ]),
    "。": (8, [
        ".#.",
        "#.#",
        ".#.",
    ]),
    "「": (3, [
        "###",
        "#..",
        "#..",
        "#..",
    ]),
    "」": (7, [
        "..#",
        "..#",
        "..#",
        "###",
    ]),
    "ー": (7, [
        "#####",
    ]),
    "・": (6, [
        "##",
        "##",
    ]),
}

# Custom advance overrides where ink_w + 1 is slightly too tight or loose.
ADVANCE_OVERRIDE = {
    " ": 4,
    "i": 3,
    "l": 3,
    "!": 3,
    "'": 3,
    "|": 3,
    ".": 3,
    ",": 3,
}


def render_glyph_16x16(ch):
    """Return (mask_rows[16], fg_rows[16], advance_px, pixel_w).

    Each row is a 16-bit integer where bit 15 is x=0 and bit 0 is x=15.
    """
    if ch == " ":
        return [0] * 16, [0] * 16, ADVANCE_OVERRIDE[" "], 0
    top, rows = GLYPHS[ch]
    ink_w = len(rows[0])
    for r in rows:
        assert len(r) == ink_w, f"uneven row width in glyph {ch!r}"
    assert ink_w <= 14, f"glyph {ch!r} ink_w={ink_w} > 14"
    assert top >= 1 and top + len(rows) <= 15, f"glyph {ch!r} overflows 1..14 vertical band"

    fg = [[0] * 16 for _ in range(16)]
    for dy, row in enumerate(rows):
        for dx, c in enumerate(row):
            if c == "#":
                fg[top + dy][1 + dx] = 1

    # 8-neighbor dark outline around every foreground pixel
    mask = [[0] * 16 for _ in range(16)]
    for y in range(16):
        for x in range(16):
            if fg[y][x]:
                for ny in range(max(0, y - 1), min(16, y + 2)):
                    for nx in range(max(0, x - 1), min(16, x + 2)):
                        mask[ny][nx] = 1

    mask_rows = []
    fg_rows = []
    max_x = -1
    for y in range(16):
        mw = 0
        fw = 0
        for x in range(16):
            if mask[y][x]:
                mw |= 1 << (15 - x)
                if x > max_x:
                    max_x = x
            if fg[y][x]:
                fw |= 1 << (15 - x)
        mask_rows.append(mw)
        fg_rows.append(fw)

    pixel_w = max_x + 1 if max_x >= 0 else 0
    adv = ADVANCE_OVERRIDE.get(ch, ink_w + 1)
    # Critical VWF invariant: pixel_w <= adv + 1 guarantees a glyph can never spill past
    # column 16 without advancing vwf_bitx to >= 16.
    assert pixel_w <= adv + 1, f"glyph {ch!r}: pixel_w={pixel_w} > adv+1={adv+1}"
    return mask_rows, fg_rows, adv, pixel_w


def extract_native_icon_4bpp(rom, code):
    """Extract a 16x16 4bpp native icon from Bank $0E as (top_64B, bot_64B, width)."""
    idx = code - 1
    row, col = idx >> 3, idx & 7
    base = 0x70000 + (row * 32 + col * 2) * 32
    top64 = rom[base:base + 64]
    bot64 = rom[base + 0x200:base + 0x240]
    width = rom[0x7C040 + idx]
    return top64, bot64, width


def build_font_assets(rom_bytes=None):
    """Build all binary tables for Bank $20 and return dict of bytes/metadata."""
    if rom_bytes is None:
        rom_bytes = ROM_PATH.read_bytes()
    tbl = Table.load(TBL_EN_PATH)

    # Map code (1..255) -> character/token string in tbl/en.tbl (both dec and ctrl)
    code_to_char = {}
    for b, s in tbl.dec.items():
        if len(b) == 1 and b[0] != 0:
            code_to_char[b[0]] = s
    for b, (name, argc) in tbl.ctrl.items():
        if len(b) == 1 and b[0] != 0 and argc == 0:
            code_to_char[b[0]] = f"{{{name}}}"

    # 2-plane VWF table: 129 entries (codes 0x00..0x80), 64 bytes each = 8,256 bytes ($2040).
    # Layout per code c at offset c * 64:
    #   for r in 0..15:
    #     u16_le(mask_rows[r]), u16_le(fg_rows[r])
    # Wait: loading u16_le puts bits 15..8 (x=0..7) in A_high and bits 7..0 (x=8..15) in A_low!
    vwf_2bpp = bytearray(129 * 64)
    widths = bytearray(256)
    char_widths = {}  # char -> px width

    # Default unknown non-icon glyph: visible 6x8 debug box so any unextracted byte stands out
    unk_mask, unk_fg, unk_adv, _ = render_glyph_16x16("#")
    for c in range(129, 256):
        widths[c] = unk_adv
    for c in range(1, 129):
        if c in NATIVE_ICONS:
            continue
        ch = code_to_char.get(c)
        if ch is not None and (ch == " " or ch in GLYPHS):
            mrows, frows, adv, _ = render_glyph_16x16(ch)
            widths[c] = adv
            char_widths[ch] = adv
        else:
            mrows, frows, adv = unk_mask, unk_fg, unk_adv
            widths[c] = adv
        off = c * 64
        for r in range(16):
            vwf_2bpp[off + r * 4 + 0] = mrows[r] & 0xFF
            vwf_2bpp[off + r * 4 + 1] = (mrows[r] >> 8) & 0xFF
            vwf_2bpp[off + r * 4 + 2] = frows[r] & 0xFF
            vwf_2bpp[off + r * 4 + 3] = (frows[r] >> 8) & 0xFF

    # Native 4bpp icons table: 6 icons stored with $0200-stride top/bot so unmodified NMI DMA works!
    # Put 6 top halves at offset 0x0000..0x017F (6 * 64 = 384 B) and 6 bot halves at 0x0200..0x037F.
    # Total size: 0x0380 (896 bytes).
    icon_data = bytearray(0x0380)
    icon_index = bytearray(256)  # 0 = not an icon; 1..6 = icon slot (idx-1)
    for slot, code in enumerate(NATIVE_ICONS):
        top64, bot64, w = extract_native_icon_4bpp(rom_bytes, code)
        icon_data[slot * 64:slot * 64 + 64] = top64
        icon_data[0x0200 + slot * 64:0x0200 + slot * 64 + 64] = bot64
        widths[code] = w
        icon_index[code] = slot + 1
        ch = code_to_char.get(code)
        if ch is not None:
            char_widths[ch] = w

    return {
        "vwf_2bpp": bytes(vwf_2bpp),
        "widths": bytes(widths),
        "icon_data": bytes(icon_data),
        "icon_index": bytes(icon_index),
        "char_widths": char_widths,
        "code_to_char": code_to_char,
    }


def write_widths_tsv(path, char_widths):
    """Write char<TAB>px TSV for boxes.py --widths and fit lint."""
    lines = []
    for ch, w in sorted(char_widths.items()):
        lines.append(f"{ch}\t{w}")
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")


def render_preview_png(path, assets):
    """Render a zoomed 2x contact sheet of all English font glyphs for visual inspection."""
    from PIL import Image

    cols = 16
    codes = sorted(assets["code_to_char"].keys())
    rows = (len(codes) + cols - 1) // cols
    cell = 18
    img = Image.new("RGB", (cols * cell, rows * cell), (32, 48, 80))
    px = img.load()
    vwf = assets["vwf_2bpp"]
    for idx, c in enumerate(codes):
        gx, gy = (idx % cols) * cell + 1, (idx // cols) * cell + 1
        if c in NATIVE_ICONS:
            # Mark icon cell lightly
            for y in range(16):
                for x in range(16):
                    px[gx + x, gy + y] = (80, 40, 60)
            continue
        off = c * 64
        adv = assets["widths"][c]
        for y in range(16):
            mw = vwf[off + y * 4] | (vwf[off + y * 4 + 1] << 8)
            fw = vwf[off + y * 4 + 2] | (vwf[off + y * 4 + 3] << 8)
            for x in range(16):
                bit = 1 << (15 - x)
                if fw & bit:
                    px[gx + x, gy + y] = (255, 255, 255)
                elif mw & bit:
                    px[gx + x, gy + y] = (16, 16, 24)
                elif x == adv:
                    px[gx + x, gy + y] = (60, 90, 120)
    img = img.resize((img.width * 2, img.height * 2), Image.NEAREST)
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    img.save(path)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--outdir", default=str(ROOT / "build" / "font"))
    ap.add_argument("--preview", default=str(ROOT / "fonts" / "vwf_en_sheet.png"))
    ap.add_argument("--widths-tsv", default=str(ROOT / "fonts" / "vwf_en_widths.tsv"))
    a = ap.parse_args()
    assets = build_font_assets()
    out = Path(a.outdir)
    out.mkdir(parents=True, exist_ok=True)
    (out / "vwf_2bpp.bin").write_bytes(assets["vwf_2bpp"])
    (out / "vwf_widths.bin").write_bytes(assets["widths"])
    (out / "vwf_icons.bin").write_bytes(assets["icon_data"])
    (out / "vwf_icon_idx.bin").write_bytes(assets["icon_index"])
    if a.widths_tsv:
        write_widths_tsv(a.widths_tsv, assets["char_widths"])
    if a.preview:
        render_preview_png(a.preview, assets)
    print(f"built font: {len(assets['char_widths'])} glyphs -> {out}")


if __name__ == "__main__":
    main()
