"""Phase 7 translated build verification: romdiff (allowed ranges + --writes), ASM hook safety,
compressed & raw graphics roundtrip, Bank $00 stale-reader audit, and zero leftover Japanese.
"""
import subprocess
import sys
from pathlib import Path

import pytest
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import fontbuild  # noqa: E402
import insert  # noqa: E402
import rombuild  # noqa: E402
from skill import SKILL  # noqa: E402

ROM_PATH = ROOT / "rom" / "Othello World (Japan).sfc"
ALLOWED_PATH = ROOT / "tools" / "allowed_ranges.txt"


@pytest.fixture(scope="module")
def built_en(tmp_path_factory):
    """Build a fresh translated EN ROM into a temp dir (never relies on stale build/)."""
    d = tmp_path_factory.mktemp("en_build")
    orig = ROM_PATH.read_bytes()
    writes = d / "writes.txt"
    rom, mode = insert.apply_patch(orig, mode="translate", lang="en", writes_path=writes)
    out = d / "othello_world_en.sfc"
    out.write_bytes(rom)
    return orig, rom, out, writes, mode


def _derive_asm_ranges(tmp_path):
    """Assemble asm/vwf.asm onto all-00 and all-FF 2 MiB images to find every byte ASM touches."""
    font_dir = ROOT / "build" / "font"
    font_dir.mkdir(parents=True, exist_ok=True)
    assets = fontbuild.build_font_assets(ROM_PATH.read_bytes())
    (font_dir / "vwf_2bpp.bin").write_bytes(assets["vwf_2bpp"])
    (font_dir / "vwf_widths.bin").write_bytes(assets["widths"])
    (font_dir / "vwf_icons.bin").write_bytes(assets["icon_data"])
    (font_dir / "vwf_icon_idx.bin").write_bytes(assets["icon_index"])

    touched = bytearray(insert.EXP_SIZE)
    for fill in (0x00, 0xFF):
        img = tmp_path / f"fill_{fill:02x}.sfc"
        base = bytes([fill]) * insert.EXP_SIZE
        img.write_bytes(base)
        r = subprocess.run(
            [str(insert.ASAR_PATH), "--fix-checksum=off", "--no-title-check", str(insert.ASM_PATH), str(img)],
            capture_output=True, text=True, cwd=str(ROOT),
        )
        assert r.returncode == 0, f"asar failed on {fill:02x} image:\n{r.stdout}\n{r.stderr}"
        after = img.read_bytes()
        for i, (a, b) in enumerate(zip(base, after)):
            if a != b:
                touched[i] = 1

    ranges = []
    i, n = 0, len(touched)
    while i < n:
        if touched[i]:
            j = i + 1
            while j < n and touched[j]:
                j += 1
            ranges.append(f"{i:06X}-{j - 1:06X}" if j - 1 > i else f"{i:06X}")
            i = j
        else:
            i += 1
    return ranges


def _load_allowed_ranges():
    ranges = []
    for line in ALLOWED_PATH.read_text(encoding="utf-8").splitlines():
        tok = line.split("#", 1)[0].strip()
        if tok:
            ranges.append(tok)
    return ranges


def test_romdiff_writes_and_allowed_ranges(built_en, tmp_path):
    orig, rom, out, writes, mode = built_en
    assert mode == "translate"
    assert len(rom) == insert.EXP_SIZE
    assert rom[0x7FD7] == 0x0B

    # 1. Exact write-log check: every changed byte has an expected original, no overlaps/overwrites
    r1 = subprocess.run(
        [
            sys.executable, "-X", "utf8", str(Path(SKILL) / "scripts" / "romdiff.py"),
            str(ROM_PATH), str(out), "--writes", str(writes),
        ],
        capture_output=True, text=True, cwd=str(ROOT),
    )
    assert r1.returncode == 0, f"romdiff --writes failed:\n{r1.stdout}\n{r1.stderr}"

    # 2. Strict allowed-ranges check (without --writes): only allowed_ranges.txt + ASM 00/FF spans changed
    allowed = _load_allowed_ranges() + _derive_asm_ranges(tmp_path)
    r2 = subprocess.run(
        [
            sys.executable, "-X", "utf8", str(Path(SKILL) / "scripts" / "romdiff.py"),
            str(ROM_PATH), str(out), *allowed,
        ],
        capture_output=True, text=True, cwd=str(ROOT),
    )
    assert r2.returncode == 0, f"romdiff allowed-ranges failed:\n{r2.stdout}\n{r2.stderr}"


def test_bank00_hooks_do_not_swallow_branch_targets():
    """Disassemble Bank $00 around every overwritten code span and fail if any branch/call lands inside."""
    sys.path.append(str(Path(SKILL) / "scripts"))
    import dis65816  # noqa: E402

    # Multi-byte Bank $00 code hooks (inclusive SNES PC spans):
    hook_spans = [
        ("hook_B96F", 0xB96F, 0xB982),
        ("hook_B9CB", 0xB9CB, 0xB9E9),
        ("hook_B9EA", 0xB9EA, 0xB9F7),
        ("hook_B9F8", 0xB9F8, 0xBA3C),
        ("hook_D941", 0xD941, 0xD973),
        ("hook_DBC2", 0xDBC2, 0xDBC7),
        ("stream3_E416", 0xE416, 0xE41B),
    ]
    orig_rom = ROM_PATH.read_bytes()
    orig = orig_rom[:0x8000]
    all_replaced = {pc for _, lo, hi in hook_spans for pc in range(lo, hi + 1)}

    # 1. Whole Bank $00 check for absolute JSR ($20) / JMP ($4C) targeting strictly inside any hook
    for name, lo, hi in hook_spans:
        interior = set(range(lo + 1, hi + 1))
        for off in range(0, len(orig) - 2):
            op = orig[off]
            if op in (0x20, 0x4C):
                target = orig[off + 1] | (orig[off + 2] << 8)
                pc = 0x8000 + off
                if pc in all_replaced:
                    continue
                if target in interior:
                    raise AssertionError(f"{name}: {op:02X} at 00:{pc:04X} jumps strictly inside hook -> 00:{target:04X}")

    # 2. Disassemble actual code regions surrounding each hook (tracking M/X width via dis65816)
    #    and verify no branch/jump/call instruction lands strictly inside any hook span.
    code_windows = [
        (0xB85A, 0xBAC0),  # text engine & nameplate loader surrounding B96F, B9CB, B9EA, B9F8
        (0xD896, 0xD9DC),  # name/password setup & prompt surrounding D941
        (0xDB39, 0xDC2F),  # keyboard init & lookup surrounding DBC2
        (0xE3FE, 0xE630),  # rabbit setup menu loaders & loops surrounding E416
    ]
    branch_ops = {"BPL", "BMI", "BVC", "BVS", "BRA", "BRL", "BCC", "BCS", "BNE", "BEQ", "JMP", "JSR"}
    for start_pc, end_pc in code_windows:
        for line in dis65816.disasm(orig_rom, start_pc, 600, mapping="lorom", m8=True, x8=True):
            pc = int(line[3:7], 16)
            if pc >= end_pc:
                break
            if pc in all_replaced:
                continue
            asm_part = line[28:].split(";")[0].strip()
            parts = asm_part.split()
            if len(parts) >= 2 and parts[0] in branch_ops and parts[1].startswith("$"):
                target = int(parts[1][1:], 16)
                for name, lo, hi in hook_spans:
                    if lo < target <= hi:
                        raise AssertionError(f"{name}: {asm_part} at 00:{pc:04X} lands strictly inside hook!")


def test_no_stale_sta_c7_text_readers_left_in_bank00(built_en):
    """Every STA $C7 (85 C7) in Bank $00 must be a known, handled text-bank write."""
    _, rom, _, _, _ = built_en
    bank00 = rom[:0x8000]
    found = []
    for off in range(len(bank00) - 1):
        if bank00[off] == 0x85 and bank00[off + 1] == 0xC7:
            found.append(0x8000 + off)
    # 31 direct UI sites (STA $C7 at pc+10) + 2 UI table bank loads (EAA4, EB13)
    # + 5 non-UI/dynamic sites verified in Phase 1 (8993/8F9B/EAE2 WRAM name, 9242 match, C4CC intro)
    expected = (
        {pc + 10 for pc, _ in insert.UI_DIRECT_SITES}
        | {bank_pc + 2 for bank_pc, _, _ in insert.UI_TABLE_BANKS}
        | {0x8993, 0x8F9B, 0x9242, 0xC4CC, 0xEAE2}
    )
    assert set(found) == expected, f"unexpected STA $C7 sites: {sorted(set(found) ^ expected)}"
    # Confirm every relocated UI direct site now loads UI_BANK ($28)
    for pc, _ in insert.UI_DIRECT_SITES:
        off = insert.fo(0, pc)
        assert rom[off + 8] == 0xA9 and rom[off + 9] == insert.UI_BANK


def test_all_93_compressed_blocks_valid_and_graphics_imported(built_en):
    """All 7 redrawn LC_LZ2 blocks decompress to exact gfx/out/*/tiles.bin; all other 86 blocks untouched."""
    orig, rom, _, _, _ = built_en
    redrawn = {bid: grp for grp, bid in insert.GFX_LZ2_BLOCKS}
    assert len(redrawn) == 7

    for blk in rombuild.BLOCKS:
        if blk.id in redrawn:
            grp = redrawn[blk.id]
            want = (ROOT / "gfx" / "out" / grp / "tiles.bin").read_bytes()
            want_padded = want + bytes(blk.ulen - len(want))
            got = rombuild.decode_block(rom, blk, strict=False)
            assert got == want_padded, f"{grp} ({blk.id}): decompressed block mismatch"
        else:
            # Untouched compressed blocks must be byte-identical to original ROM
            assert rom[blk.offset:blk.offset + blk.clen] == orig[blk.offset:blk.offset + blk.clen], (
                f"untouched compressed block {blk.id} was modified!"
            )

    # Verify all 4 raw BG tilemaps
    for grp, off, exp_len in insert.GFX_RAW_MAPS:
        want = (ROOT / "gfx" / "out" / grp / "map.bin").read_bytes()
        assert len(want) == exp_len
        assert rom[off:off + exp_len] == want

    # Verify all 5 rabbit menu streams (4 in-place + stream 3 relocated to Bank $29 + loader patched)
    rm_dir = ROOT / "gfx" / "out" / "rabbit_menus"
    for n, off, exp_len in insert.RABBIT_INPLACE_STREAMS:
        want = (rm_dir / f"stream_{n}.bin").read_bytes()
        assert rom[off:off + exp_len] == want
    s3_want = (rm_dir / "stream_3.bin").read_bytes()
    s3_off = insert.fo(insert.GFX_BANK, insert.RABBIT_STREAM3_NEW_ADDR)
    assert rom[s3_off:s3_off + len(s3_want)] == s3_want
    ldr = insert.fo(0, insert.RABBIT_STREAM3_LOADER_PC)
    assert rom[ldr:ldr + 6] == bytes([0xA2, 0x00, 0xA0, 0x80, 0xA9, insert.GFX_BANK])

    # Verify all 24 raw 4bpp nameplates written & untouched cols 12..15 remain identical to original
    plates_dir = ROOT / "gfx" / "out" / "plates"
    for n in range(insert.PLATE_COUNT):
        im = Image.open(plates_dir / f"{n:02d}_en.png")
        px = list(im.getdata())
        t0 = insert.plate_tile(n)
        for tr in range(2):
            off = insert.PLATES_AT + (t0 + tr * 16) * 32
            for tc in range(6):
                tile_px = [px[(tr * 8 + y) * 48 + (tc * 8 + x)] for y in range(8) for x in range(8)]
                assert rom[off + tc * 32:off + (tc + 1) * 32] == insert.encode_snes4_tile(tile_px)
    for pair in range(12):
        for tr in range(2):
            off = insert.PLATES_AT + (pair * 32 + tr * 16 + 12) * 32
            assert rom[off:off + 4 * 32] == orig[off:off + 4 * 32]


def test_keyboard_default_english_and_zero_jp_left_in_translated_rom(built_en, tmp_path):
    """Keyboard defaults to page 2 ($D7=2) and jp_left.py finds 0 Japanese across all live pointer slots."""
    _, rom, out, _, _ = built_en
    # Keyboard page default hook at $00:DBC2 -> LDA #$02; STA $D7; NOP; NOP
    assert rom[insert.fo(0, 0xDBC2):insert.fo(0, 0xDBC8)] == bytes([0xA9, 0x02, 0x85, 0xD7, 0xEA, 0xEA])

    slots = []
    opp_counts = {0: 1, 1: 5, 2: 5, 3: 5, 4: 5, 5: 1}
    for w in range(6):
        off = insert.fo(0x1C, 0x8000 + w * 3)
        addr = rom[off] | (rom[off + 1] << 8)
        bank = rom[off + 2]
        assert bank == insert.WORLD_BANKS[w] and addr == 0x8000
        for o in range(opp_counts[w]):
            for c in range(12):
                l2_off = insert.fo(bank, addr + o * 24 + c * 2)
                cat_addr = rom[l2_off] | (rom[l2_off + 1] << 8)
                cat_fo = insert.fo(bank, cat_addr)
                cnt = rom[cat_fo]
                for v in range(cnt):
                    vslot = cat_fo + 1 + v * 2
                    target = rom[vslot] | (rom[vslot + 1] << 8)
                    slots.append(f"{vslot:X} {insert.fo(bank, target):X}")

    for i in range(20):
        soff = insert.fo(0, 0xC476 + i * 3)
        target = rom[soff] | (rom[soff + 1] << 8)
        bank = rom[soff + 2]
        assert bank == insert.INTRO_BANK
        slots.append(f"{soff:X} {insert.fo(bank, target):X}")

    for tbl_addr, cnt in ((0xFB08, 5), (0xFB4D, 5), (0xDE83, 6)):
        for i in range(cnt):
            soff = insert.fo(0, tbl_addr + i * 2)
            target = rom[soff] | (rom[soff + 1] << 8)
            skip = 2 if tbl_addr in (0xFB08, 0xFB4D) else 0
            slots.append(f"{soff:X} {insert.fo(insert.UI_BANK, target + skip):X}")

    # Also include all 31 direct UI load sites in Bank $00
    docs = insert.load_scripts()
    ui_by_orig_ptr = {insert.parse_addr(e["ptr"])[1]: e for e in docs["bank00_ui.json"]["entries"]}
    for pc, orig_ptr in insert.UI_DIRECT_SITES:
        off = insert.fo(0, pc)
        target = rom[off + 1] | (rom[off + 5] << 8)
        skip = 2 if ui_by_orig_ptr[orig_ptr]["kind"] == "xy_cstr" else 0
        slots.append(f"{off:X} {insert.fo(insert.UI_BANK, target + skip):X}")

    slots_file = tmp_path / "en_slots.txt"
    slots_file.write_text("\n".join(slots) + "\n", encoding="utf-8", newline="\n")
    r = subprocess.run(
        [
            sys.executable, "-X", "utf8", str(Path(SKILL) / "scripts" / "jp_left.py"),
            str(out), "--tbl", str(ROOT / "tbl" / "en.tbl"),
            "--slots", str(slots_file), "--min", "2", "--kanji-runs",
        ],
        capture_output=True, text=True, cwd=str(ROOT),
    )
    assert r.returncode == 0, f"jp_left found Japanese in translated EN ROM:\n{r.stdout}\n{r.stderr}"
