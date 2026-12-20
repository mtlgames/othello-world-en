"""realm_labels: five 48x16 OBJ labels in block 03_D7BC (tile rows 2n..2n+1, cols 0-5 of the 16-wide sheet).

    python -X utf8 tools/gfx_realm_labels.py     write gfx/out/realm_labels/{tiles.bin,jp.png,en.png,compare.png,README.txt}
Same look as the nameplates: tools/gfx.py SMALL caps, ink 15, outline 3, centred.
"""
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parent))
import gfx  # noqa: E402

SRC = gfx.ROOT / "work" / "recon" / "unpacked" / "03_D7BC_call_BCFD.bin"
OUT = gfx.OUT / "realm_labels"


def put(data, grid, row0, cols=6, stride=16):
    for r in range(len(grid) // 8):
        for c in range(cols):
            px = [grid[r * 8 + y][c * 8 + x] for y in range(8) for x in range(8)]
            off = ((row0 + r) * stride + c) * 32
            data[off:off + 32] = gfx.tiles.encode("snes4", px)


def main():
    src = SRC.read_bytes()
    data = bytearray(src)
    pairs = []
    for key, jp, en, *_ in gfx.read_tsv("realm_labels"):
        n = int(key)
        off = n * 2 * 16 * 32
        jp_grid = gfx.tiles_to_grid(src[off:off + 32 * 32], 6, 2, 16)
        en_grid = gfx.draw(en.split("|"), 48, 16, gfx.SMALL, ink=15, outline=3)
        put(data, en_grid, n * 2)
        gfx.save(jp_grid, OUT / f"{n}_jp.png")
        gfx.save(en_grid, OUT / f"{n}_en.png")
        pairs.append((jp_grid, en_grid))
    assert len(data) == len(src)
    (OUT / "tiles.bin").write_bytes(data)
    # one sheet: all labels stacked, jp above en
    gfx.compare(pairs, OUT / "compare.png", zoom=3)
    # jp.png / en.png: the label area of the sheet before/after
    gfx.save(gfx.tiles_to_grid(src, 6, 10, 16), OUT / "jp.png")
    gfx.save(gfx.tiles_to_grid(bytes(data), 6, 10, 16), OUT / "en.png")
    (OUT / "README.txt").write_text(
        "realm_labels: tiles.bin replaces the decompressed block 03_D7BC_call_BCFD (7168 B, same length).\n"
        "Label n (0 Freedom, 1 Sea, 2 Sky, 3 Castle, 4 Sanctuary) = tiles cols 0-5, rows 2n..2n+1 of the 16-wide OBJ sheet,\n"
        "same tiles as the Japanese; every other tile (rabbit sprites etc.) is untouched. No OAM change.\n",
        encoding="utf-8",
    )
    print(len(pairs), "labels")


if __name__ == "__main__":
    main()
