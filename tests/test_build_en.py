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
import insert  # noqa: E402
import rombuild  # noqa: E402
from skill import SKILL  # noqa: E402

ROM_PATH = ROOT / "rom" / "Othello World (Japan).sfc"
ROMDIFF_PATH = ROOT / "tools" / "romdiff.py"
ALLOWED_PATH = ROOT / "tools" / "allowed_ranges.txt"

# Valid non-JP English byte codes in tbl/en.tbl (rejects 3B..50, 75, 76, 79, 7A, 7E, 7F, 81..E5, E9..F8, FA..FF).
VALID_EN_BYTES = (
    set(range(0x01, 0x3B))
    | set(range(0x51, 0x75))
    | {0x77, 0x78, 0x7B, 0x7C, 0x7D, 0x80, 0xE6, 0xE7, 0xE8, 0xF9}
)


def _parse_single_byte_tbl(path):
    mapping = {}
    for line in Path(path).read_text(encoding="utf-8-sig").splitlines():
        if "=" not in line or line.startswith(("#", ";", "/", "*")):
            continue
        hx, ch = line.split("=", 1)
        mapping[int(hx.strip(), 16)] = ch
    return mapping


def write_audit_tbl(path):
    """Combined audit table: VALID_EN_BYTES keep en.tbl non-JP values; remaining bytes retain jp.tbl JP glyphs."""
    en_map = _parse_single_byte_tbl(ROOT / "tbl" / "en.tbl")
    jp_map = _parse_single_byte_tbl(ROOT / "tbl" / "jp.tbl")
    lines = ["00={end}"]
    for b in range(1, 0x100):
        if b in VALID_EN_BYTES:
            assert b in en_map, f"VALID_EN_BYTES code 0x{b:02X} missing from tbl/en.tbl"
            lines.append(f"{b:02X}={en_map[b]}")
        elif b in jp_map:
            lines.append(f"{b:02X}={jp_map[b]}")
    Path(path).write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")


def collect_and_validate_live_lines(orig, rom, mode="translate"):
    """Walk every live NUL-terminated line from built ROM pointers & continuations; assert valid non-JP EN bytes."""
    docs = insert.load_scripts()
    slots = []

    def check_line(label, start_fo, end_fo):
        raw = rom[start_fo:end_fo]
        bad = [b for b in raw if b not in VALID_EN_BYTES]
        assert not bad, f"{label} @ 0x{start_fo:06X}: invalid/JP byte(s) {[f'{b:02X}' for b in bad]}"

    # 1. All 6 worlds of match dialogue (both NUL-terminated lines of every live slot)
    opp_counts = {0: 1, 1: 5, 2: 5, 3: 5, 4: 5, 5: 1}
    unique_match_targets = set()
    for w in range(6):
        off = insert.fo(0x1C, 0x8000 + w * 3)
        addr = rom[off] | (rom[off + 1] << 8)
        bank = rom[off + 2]
        assert bank == insert.WORLD_BANKS[w] and addr == 0x8000
        for o in range(opp_counts[w]):
            for c in range(12):
                l2_off = insert.fo(bank, addr + o * 24 + c * 2)
                cat_addr = rom[l2_off] | (rom[l2_off + 1] << 8)
                assert 0x8000 <= cat_addr <= 0xFFFF
                cat_fo = insert.fo(bank, cat_addr)
                cnt = rom[cat_fo]
                assert cnt > 0
                for v in range(cnt):
                    vslot = cat_fo + 1 + v * 2
                    target = rom[vslot] | (rom[vslot + 1] << 8)
                    assert 0x8000 <= target <= 0xFFFF
                    unique_match_targets.add((bank, target))
                    l1_fo = insert.fo(bank, target)
                    nul1 = rom.index(0, l1_fo)
                    check_line(f"match w{w}o{o}c{c}v{v} L1", l1_fo, nul1)
                    slots.append(f"{vslot:X} {l1_fo:X}")
                    l2_fo = nul1 + 1
                    nul2 = rom.index(0, l2_fo)
                    check_line(f"match w{w}o{o}c{c}v{v} L2", l2_fo, nul2)
                    slots.append(f"{vslot:X} {l2_fo:X}")
    assert len(unique_match_targets) == len(docs["bank1c_match.json"]["entries"])

    # 2. All 20 opponent intros (every NUL-terminated line up to \0\0)
    intros = sorted(docs["bank1c_intros.json"]["entries"], key=lambda e: e["intro"])
    intro_lines = 0
    for i, entry in enumerate(intros):
        soff = insert.fo(0, 0xC476 + i * 3)
        target = rom[soff] | (rom[soff + 1] << 8)
        bank = rom[soff + 2]
        assert bank == insert.INTRO_BANK and 0x8000 <= target <= 0xFFFF
        pos = insert.fo(bank, target)
        n_lines = 0
        while rom[pos] != 0x00:
            nul = rom.index(0, pos)
            check_line(f"intro {i} L{n_lines + 1}", pos, nul)
            slots.append(f"{soff:X} {pos:X}")
            pos = nul + 1
            n_lines += 1
        exp_lines = entry["lines"] if mode == "marker" else len(entry["en"].split("\n"))
        assert n_lines == exp_lines, f"intro {i}: read {n_lines} lines != {exp_lines}"
        intro_lines += n_lines
    exp_total = sum(e["lines"] if mode == "marker" else len(e["en"].split("\n")) for e in intros)
    assert intro_lines == exp_total

    # 3. Default player name in-place at $00:828E
    name_fo = insert.fo(0, 0x828E)
    name_nul = rom.index(0, name_fo, name_fo + 4)
    assert name_nul > name_fo
    check_line("ui_00_828E", name_fo, name_nul)
    slots.append(f"{name_fo:X} {name_fo:X}")

    # 4. All 100 Bank $28 UI strings (31 direct sites + 16 table entries + 53 sequential continuations)
    for bank_pc, _, _ in insert.UI_TABLE_BANKS:
        boff = insert.fo(0, bank_pc)
        assert rom[boff:boff + 4] == bytes([0xA9, insert.UI_BANK, 0x85, 0xC7])

    roots = {}  # orig 16-bit ptr -> (slot_fo, built_target_addr)
    for pc, orig_ptr in insert.UI_DIRECT_SITES:
        off = insert.fo(0, pc)
        assert rom[off + 8] == 0xA9 and rom[off + 9] == insert.UI_BANK
        target = rom[off + 1] | (rom[off + 5] << 8)
        assert 0x8000 <= target <= 0xFFFF
        roots[orig_ptr] = (off, target)
    for tbl_addr, cnt in ((0xFB08, 5), (0xFB4D, 5), (0xDE83, 6)):
        for i in range(cnt):
            soff = insert.fo(0, tbl_addr + i * 2)
            orig_ptr = orig[soff] | (orig[soff + 1] << 8)
            target = rom[soff] | (rom[soff + 1] << 8)
            assert 0x8000 <= target <= 0xFFFF
            roots[orig_ptr] = (soff, target)
    # 2P White name pointer at $00:97CB -> Bank $28 ui_00_97CB
    aoff = insert.fo(0, 0x97CB)
    atarget = rom[aoff] | (rom[aoff + 1] << 8)
    assert 0x8000 <= atarget <= 0xFFFF
    roots[0x97CB] = (aoff, atarget)

    ui_entries = [e for e in docs["bank00_ui.json"]["entries"] if e["id"] != "ui_00_828E"]
    assert len(ui_entries) == 101
    cursor = 0x8000
    last_slot = None
    bank28_base = insert.fo(insert.UI_BANK, 0x8000)
    for e in ui_entries:
        _, orig_ptr = insert.parse_addr(e["ptr"])
        if orig_ptr in roots:
            last_slot, target = roots[orig_ptr]
            assert target == cursor, f"{e['id']}: pointer 28:{target:04X} != sequential cursor 28:{cursor:04X}"
        else:
            assert last_slot is not None, f"{e['id']}: sequential UI string has no preceding root"
            target = cursor
        skip = 2 if e["kind"] == "xy_cstr" else 0
        text_fo = insert.fo(insert.UI_BANK, target + skip)
        nul = rom.index(0, text_fo)
        check_line(e["id"], text_fo, nul)
        slots.append(f"{last_slot:X} {text_fo:X}")
        cursor = 0x8000 + (nul + 1 - bank28_base)

    return slots


@pytest.fixture(scope="module")
def built_en(tmp_path_factory):
    """Build a fresh translated EN ROM into a temp dir (never relies on stale build/ or gfx/out/*.bin)."""
    d = tmp_path_factory.mktemp("en_build")
    orig = ROM_PATH.read_bytes()
    writes = d / "writes.txt"
    gfx_dir = d / "gfx"
    rom, mode = insert.apply_patch(orig, mode="translate", lang="en", writes_path=writes, gfx_out_dir=gfx_dir)
    out = d / "othello_world_en.sfc"
    out.write_bytes(rom)
    return orig, rom, out, writes, mode, gfx_dir


def _derive_asm_ranges(tmp_path):
    """Assemble asm/vwf.asm onto all-00 and all-FF 2 MiB images in tmp_path to find every byte ASM touches."""
    font_dir = tmp_path / "font"
    insert.write_font_bins(ROM_PATH.read_bytes(), font_dir)

    touched = bytearray(insert.EXP_SIZE)
    for fill in (0x00, 0xFF):
        img = tmp_path / f"fill_{fill:02x}.sfc"
        base = bytes([fill]) * insert.EXP_SIZE
        img.write_bytes(base)
        r = subprocess.run(
            [
                str(insert.ASAR_PATH), "--fix-checksum=off", "--no-title-check",
                f"-I{font_dir}", str(insert.ASM_PATH), str(img),
            ],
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
    orig, rom, out, writes, mode, _ = built_en
    assert mode == "translate"
    assert len(rom) == insert.EXP_SIZE
    assert rom[0x7FD7] == 0x0B

    # 1. Exact write-log check: every changed byte has an expected original, no overlaps/overwrites
    r1 = subprocess.run(
        [
            sys.executable, "-X", "utf8", str(ROMDIFF_PATH),
            str(ROM_PATH), str(out), "--writes", str(writes),
        ],
        capture_output=True, text=True, cwd=str(ROOT),
    )
    assert r1.returncode == 0, f"romdiff --writes failed:\n{r1.stdout}\n{r1.stderr}"

    # 2. Strict allowed-ranges check (without --writes): only allowed_ranges.txt + ASM 00/FF spans changed
    allowed = _load_allowed_ranges() + _derive_asm_ranges(tmp_path)
    r2 = subprocess.run(
        [
            sys.executable, "-X", "utf8", str(ROMDIFF_PATH),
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
        ("hook_8979", 0x8979, 0x897C),
        ("hook_8F80", 0x8F80, 0x8F8C),
        ("hook_95B9", 0x95B9, 0x95C3),
        ("hook_B96F", 0xB96F, 0xB982),
        ("hook_B9CB", 0xB9CB, 0xB9E9),
        ("hook_B9EA", 0xB9EA, 0xB9F7),
        ("hook_B9F8", 0xB9F8, 0xBA3C),
        ("hook_D941", 0xD941, 0xD973),
        ("hook_DA8A", 0xDA8A, 0xDA8B),
        ("hook_DBC2", 0xDBC2, 0xDBC7),
        ("stream3_E416", 0xE416, 0xE41B),
        ("hook_EAD3", 0xEAD3, 0xEAD7),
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
        (0x8950, 0x89C0),  # HUD player name draw surrounding 8979
        (0x8F60, 0x8FC0),  # Match WIN name draw surrounding 8F80
        (0x9580, 0x9600),  # 2P match setup surrounding 95B9
        (0xB85A, 0xBAC0),  # text engine & nameplate loader surrounding B96F, B9CB, B9EA, B9F8
        (0xD896, 0xD9DC),  # name/password setup & prompt surrounding D941
        (0xDA70, 0xDB20),  # keyboard SELECT/A/B loop surrounding DA8A
        (0xDB39, 0xDC2F),  # keyboard init & lookup surrounding DBC2
        (0xE3FE, 0xE630),  # rabbit setup menu loaders & loops surrounding E416
        (0xEA90, 0xEB20),  # password reveal player name draw surrounding EAC9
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
    _, rom, _, _, _, _ = built_en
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
    """All 7 redrawn LC_LZ2 blocks decompress to freshly built tiles.bin; all other 86 blocks untouched."""
    orig, rom, _, _, _, gfx_dir = built_en
    redrawn = {bid: grp for grp, bid in insert.GFX_LZ2_BLOCKS}
    assert len(redrawn) == 7

    for blk in rombuild.BLOCKS:
        if blk.id in redrawn:
            grp = redrawn[blk.id]
            want = (gfx_dir / grp / "tiles.bin").read_bytes()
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
        want = (gfx_dir / grp / "map.bin").read_bytes()
        assert len(want) == exp_len
        assert rom[off:off + exp_len] == want

    # Verify all 5 rabbit menu streams (4 in-place + stream 3 relocated to Bank $29 + loader patched)
    rm_dir = gfx_dir / "rabbit_menus"
    for n, off, exp_len in insert.RABBIT_INPLACE_STREAMS:
        want = (rm_dir / f"stream_{n}.bin").read_bytes()
        assert rom[off:off + exp_len] == want
    s3_want = (rm_dir / "stream_3.bin").read_bytes()
    s3_off = insert.fo(insert.GFX_BANK, insert.RABBIT_STREAM3_NEW_ADDR)
    assert rom[s3_off:s3_off + len(s3_want)] == s3_want
    ldr = insert.fo(0, insert.RABBIT_STREAM3_LOADER_PC)
    assert rom[ldr:ldr + 6] == bytes([0xA2, 0x00, 0xA0, 0x80, 0xA9, insert.GFX_BANK])

    # Verify all 24 raw 4bpp nameplates written & untouched cols 12..15 remain identical to original
    plates_dir = gfx_dir / "plates"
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
    """Keyboard defaults to page 2 ($D7=2), every live line holds valid non-JP EN bytes, and jp_left finds 0 hits."""
    orig, rom, out, _, _, _ = built_en
    # Keyboard page default hook at $00:DBC2 -> LDA #$02; STA $D7; NOP; NOP
    assert rom[insert.fo(0, 0xDBC2):insert.fo(0, 0xDBC8)] == bytes([0xA9, 0x02, 0x85, 0xD7, 0xEA, 0xEA])
    # Keyboard SELECT bypass hook at $00:DA8A -> BRA $DA9F (locks to English Page 2, D12)
    assert rom[insert.fo(0, 0xDA8A):insert.fo(0, 0xDA8C)] == bytes([0x80, 0x13])
    # All non-zero character codes ($01..$FF) have nonzero advance widths in Bank $20 !FONT_WIDTHS ($20:A040)
    widths_off = insert.fo(0x20, 0xA040)
    assert all(rom[widths_off + c] > 0 for c in range(1, 256)), "zero advance width in !FONT_WIDTHS"

    slots = collect_and_validate_live_lines(orig, rom, mode="translate")
    audit_tbl = tmp_path / "audit_jp_en.tbl"
    write_audit_tbl(audit_tbl)
    slots_file = tmp_path / "en_slots.txt"
    slots_file.write_text("\n".join(slots) + "\n", encoding="utf-8", newline="\n")
    r = subprocess.run(
        [
            sys.executable, "-X", "utf8", str(Path(SKILL) / "scripts" / "jp_left.py"),
            str(out), "--tbl", str(audit_tbl),
            "--slots", str(slots_file), "--min", "1", "--kanji-runs",
        ],
        capture_output=True, text=True, cwd=str(ROOT),
    )
    assert r.returncode == 0, f"jp_left found Japanese in translated EN ROM:\n{r.stdout}\n{r.stderr}"

    # Non-vacuous check: injecting a single katakana byte (0x81 = 'ア') into a live line must make jp_left fail
    poison = bytearray(rom)
    poison[insert.fo(0, 0x828E)] = 0x81
    poison_rom = tmp_path / "poison_jp.sfc"
    poison_rom.write_bytes(poison)
    r_bad = subprocess.run(
        [
            sys.executable, "-X", "utf8", str(Path(SKILL) / "scripts" / "jp_left.py"),
            str(poison_rom), "--tbl", str(audit_tbl),
            "--slots", str(slots_file), "--min", "1", "--kanji-runs",
        ],
        capture_output=True, text=True, cwd=str(ROOT),
    )
    assert r_bad.returncode == 1, "audit jp_left check failed to catch an injected Japanese byte!"


def test_entry_text_rejects_empty_translation_in_translate_mode():
    with pytest.raises(ValueError, match="missing 'en' translation"):
        insert.entry_text({"id": "test_empty", "jp": "あ", "en": "", "box": "match_status"}, mode="translate")
