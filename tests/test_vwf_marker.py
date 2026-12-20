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
ROMDIFF_PATH = ROOT / "tools" / "romdiff.py"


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
            sys.executable, "-X", "utf8", str(ROMDIFF_PATH),
            str(ROM_PATH), str(out), "--writes", str(writes),
        ],
        capture_output=True, text=True, cwd=str(ROOT),
    )
    assert r.returncode == 0, f"romdiff failed:\n{r.stdout}\n{r.stderr}"


def test_relocated_pointers_and_zero_jp_left(built_marker, tmp_path):
    orig, rom, out, _, _ = built_marker
    sys.path.insert(0, str(ROOT / "tests"))
    from test_build_en import collect_and_validate_live_lines, write_audit_tbl

    slots = collect_and_validate_live_lines(orig, rom, mode="marker")
    audit_tbl = tmp_path / "audit_jp_en.tbl"
    write_audit_tbl(audit_tbl)
    slots_file = tmp_path / "slots.txt"
    slots_file.write_text("\n".join(slots) + "\n", encoding="utf-8", newline="\n")
    r = subprocess.run(
        [
            sys.executable, "-X", "utf8", str(Path(SKILL) / "scripts" / "jp_left.py"),
            str(out), "--tbl", str(audit_tbl),
            "--slots", str(slots_file), "--min", "1", "--kanji-runs",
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
