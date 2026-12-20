"""Phase 5 engine spike, font, marker build, romdiff, and boxes width-gate tests."""
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import check_boxes  # noqa: E402
import fontbuild  # noqa: E402
import insert  # noqa: E402
from skill import SKILL  # noqa: E402
from tbl import Table  # noqa: E402

ROM_PATH = ROOT / "rom" / "Othello World (Japan).sfc"


@pytest.fixture(scope="module")
def built_marker(tmp_path_factory):
    """Build a fresh Phase 5 marker ROM into a temp dir (never relies on build/)."""
    d = tmp_path_factory.mktemp("marker")
    orig = ROM_PATH.read_bytes()
    writes = d / "writes.txt"
    rom, mode = insert.apply_patch(orig, mode="marker", writes_path=writes)
    out = d / "marker.sfc"
    out.write_bytes(rom)
    return orig, rom, out, writes, mode


def test_en_table_and_font_ascii_complete():
    tbl = Table.load(ROOT / "tbl" / "en.tbl")
    assets = fontbuild.build_font_assets(ROM_PATH.read_bytes())

    # Every printable ASCII char (0x20..0x7E) plus typographic extras & native icons roundtrip
    torture = "".join(chr(c) for c in range(0x20, 0x7F)) + "—…→{A}{B}{tear}♪♥{X}"
    enc = tbl.encode(torture)
    dec, used = tbl.decode(enc, 0, length=len(enc))
    assert used == len(enc)
    assert dec == torture

    # Checked-in fonts/vwf_en_widths.tsv stays in exact sync with fontbuild.py
    checked_in = check_boxes.load_widths()
    assert checked_in == assets["char_widths"]


def test_marker_rom_and_romdiff(built_marker):
    orig, rom, out, writes, mode = built_marker
    assert mode == "marker"
    assert len(rom) == 0x200000
    assert rom[0x7FD7] == 0x0B  # 2 MiB LoROM header

    # romdiff --writes proves every changed byte is logged, expected, and non-overlapping
    r = subprocess.run(
        [
            sys.executable, "-X", "utf8", str(Path(SKILL) / "scripts" / "romdiff.py"),
            str(ROM_PATH), str(out), "--writes", str(writes),
        ],
        capture_output=True, text=True, cwd=str(ROOT),
    )
    assert r.returncode == 0, f"romdiff failed:\n{r.stdout}\n{r.stderr}"


def test_relocated_pointers_and_zero_jp_left(built_marker, tmp_path):
    _, rom, out, _, _ = built_marker
    # Verify all 6 Level-1 match world pointers point to Banks $21..$26
    slots = []
    opp_counts = {0: 1, 1: 5, 2: 5, 3: 5, 4: 5, 5: 1}
    for w in range(6):
        off = insert.fo(0x1C, 0x8000 + w * 3)
        addr = rom[off] | (rom[off + 1] << 8)
        bank = rom[off + 2]
        assert bank == insert.WORLD_BANKS[w]
        assert addr == 0x8000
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

    # Verify all 20 opponent intro pointers point to Bank $27
    for i in range(20):
        soff = insert.fo(0, 0xC476 + i * 3)
        target = rom[soff] | (rom[soff + 1] << 8)
        bank = rom[soff + 2]
        assert bank == insert.INTRO_BANK
        slots.append(f"{soff:X} {insert.fo(bank, target):X}")

    # Verify Bank $00 UI tables ($FB08, $FB4D, $DE83) point into Bank $28
    for tbl_addr, cnt in ((0xFB08, 5), (0xFB4D, 5), (0xDE83, 6)):
        for i in range(cnt):
            soff = insert.fo(0, tbl_addr + i * 2)
            target = rom[soff] | (rom[soff + 1] << 8)
            assert 0x8000 <= target <= 0xFFFF
            # xy_cstr entries skip 2-byte XY prefix for jp_left scan
            skip = 2 if tbl_addr in (0xFB08, 0xFB4D) else 0
            slots.append(f"{soff:X} {insert.fo(insert.UI_BANK, target + skip):X}")

    # Run jp_left.py over every live pointer slot with tbl/en.tbl -> must find 0 Japanese runs
    slots_file = tmp_path / "slots.txt"
    slots_file.write_text("\n".join(slots) + "\n", encoding="utf-8", newline="\n")
    r = subprocess.run(
        [
            sys.executable, "-X", "utf8", str(Path(SKILL) / "scripts" / "jp_left.py"),
            str(out), "--tbl", str(ROOT / "tbl" / "en.tbl"),
            "--slots", str(slots_file), "--min", "2", "--kanji-runs",
        ],
        capture_output=True, text=True, cwd=str(ROOT),
    )
    assert r.returncode == 0, f"jp_left found Japanese in marker ROM:\n{r.stdout}\n{r.stderr}"


def test_boxes_width_gate():
    r = subprocess.run(
        [sys.executable, "-X", "utf8", str(ROOT / "tools" / "check_boxes.py")],
        capture_output=True, text=True, cwd=str(ROOT),
    )
    assert r.returncode == 0, f"check_boxes failed:\n{r.stdout}\n{r.stderr}"
