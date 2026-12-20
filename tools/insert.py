"""Insert English (or Phase 5 marker) text, VWF engine, and redrawn graphics into Othello World (SNES).

Bank layout (2 MiB expanded LoROM, header $7FD7 = $0B):
  $00      : Original code + VWF & keyboard hooks (B96F, B9CB, B9EA, B9F8, D941, DBC2, E416) +
             updated UI pointer immediates & pointer tables (C476, DE83, FB08, FB4D) + 828E default name
  $01/$03/$0C/$12/$13/$14/$18 : Recompressed LC_LZ2 redrawn graphics blocks (in original slots)
  $0C/$16/$17/$1B             : Raw redrawn BG tilemaps & in-place $B6B8 rabbit menu streams
  $0F:9040..$BFBF             : 24 raw 4bpp redrawn opponent/player match nameplates
  $1C:8000 : Updated 6 x 3-byte Level-1 world pointers -> Banks $21..$26
  $20      : VWF 2-plane English font, width table, native 4bpp icons, and VWF 65816 code
  $21..$26 : Relocated in-match dialogue tables + strings (one 32 KB bank per world 0..5)
  $27      : Relocated opponent intro blocks (20 intros, pointed to by $00:C476..$00:C4B1)
  $28      : Relocated Bank $00 UI strings + password strings (100 entries)
  $29      : Relocated widened rabbit menu stream 3 ($B6B8, 132 B, loader at $00:E416)

Every write goes through put() so build/writes.txt logs expected original bytes, new bytes,
and owner label for romdiff.py --writes verification.
"""
import json
import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from tbl import Table  # noqa: E402
import fontbuild  # noqa: E402
import gfx  # noqa: E402
import lz  # noqa: E402
import rombuild  # noqa: E402

SCRIPT_DIR = ROOT / "script"
GFX_BUILD_DIR = ROOT / "build" / "gfx"
ASM_PATH = ROOT / "asm" / "vwf.asm"
ASAR_PATH = ROOT / "tools" / "asar" / "asar.exe"
EXP_SIZE = 0x200000  # 2 MiB (64 LoROM banks $00..$3F)

WORLD_BANKS = [0x21, 0x22, 0x23, 0x24, 0x25, 0x26]
INTRO_BANK = 0x27
UI_BANK = 0x28
GFX_BANK = 0x29

# Redrawn LC_LZ2 graphics blocks (all fit cleanly inside their original compressed slots).
GFX_LZ2_BLOCKS = [
    ("title_subtitle", "0C_A2E9_call_D6D9"),
    ("crawl_opening", "14_A780_call_D20B"),
    ("rabbit_menus", "18_8CCA_call_E3DA"),
    ("realm_labels", "03_D7BC_call_BCFD"),
    ("crawl_sanctuary", "13_8000_call_F62E"),
    ("crawl_ending", "12_EDA6_call_D327"),
    ("credits", "01_ADB8_call_D404"),
]

# Redrawn raw BG tilemaps: (group, rom_file_offset, expected_byte_len)
GFX_RAW_MAPS = [
    ("crawl_opening", 0x0B0000, 5120),    # $16:8000 (80 x 32 words)
    ("crawl_sanctuary", 0x0D9E00, 5632),  # $1B:9E00 (88 x 32 words)
    ("crawl_ending", 0x06593F, 4096),     # $0C:D93F (64 x 32 words)
    ("credits", 0x0DB600, 8448),          # $1B:B600 (132 x 32 words)
]

# Rabbit intro $B6B8 rect streams (streams 0, 1, 2, 4 in-place; stream 3 widened 4 -> 8 cells & relocated to Bank $29).
RABBIT_INPLACE_STREAMS = [
    (0, 0x0B8800, 292),  # $17:8800
    (1, 0x0B8924, 224),  # $17:8924
    (2, 0x0B8A04, 264),  # $17:8A04
    (4, 0x0B8B50, 340),  # $17:8B50
]
RABBIT_STREAM3_ORIG_OFF = 0x0B8B0C  # $17:8B0C (orig 68 B -> widened 132 B)
RABBIT_STREAM3_LOADER_PC = 0xE416   # LDX #$0C; LDY #$8B; LDA #$17
RABBIT_STREAM3_NEW_ADDR = 0x8000    # $29:8000

PLATES_AT = 0x079040  # $0F:9040: 24 x 48x16 raw 4bpp opponent/player match nameplates
PLATE_COUNT = 24

# Fixed Bank $00 hook site byte assertions (fail at build time on wrong ROM revision).
HOOK_ORIGINALS = [
    (0x007FD7, bytes([0x0A]), "header_rom_size"),
    (0x00396F, bytes.fromhex("85BC202CB9"), "hook_B96F"),
    (0x0039CB, bytes.fromhex("A000B7C5F0"), "hook_B9CB"),
    (0x0039EA, bytes.fromhex("A000B7C585"), "hook_B9EA"),
    (0x0039F8, bytes.fromhex("A200BD940A"), "hook_B9F8"),
    (0x005941, bytes.fromhex("64D1A5D10A"), "hook_D941"),
    (0x005A8A, bytes.fromhex("F013"), "hook_DA8A"),
    (0x005BC2, bytes.fromhex("64D720C8DB60"), "hook_DBC2"),
    (0x0047F1, bytes([0x04]), "delay_C7F1"),
    (0x006A8C, bytes([0x08]), "delay_EA8C"),
    (0x000979, bytes.fromhex("A9C685C3"), "hook_8979"),
    (0x000F80, bytes.fromhex("BD3F0BF003"), "hook_8F80"),
    (0x0015B9, bytes.fromhex("A203BDCB97"), "hook_95B9"),
    (0x006AE8, bytes.fromhex("4F716C6964"), "name_x_EAE8"),
]

# All 31 Bank $00 direct 3-byte ($C5/$C6/$C7) immediate load sites:
#   A9 <lo> 85 C5  A9 <hi> 85 C6  A9 00 85 C7
# Verified by scanning 100% of STA $C7 instructions in Bank $00.
UI_DIRECT_SITES = [
    (0x89D3, 0x9475), (0x89EA, 0x9483), (0x89FD, 0x94E7), (0x8A21, 0x94F2),
    (0x8A31, 0x951A), (0x8C53, 0x9433), (0x8C66, 0x9423), (0x8E4B, 0x9443),
    (0x8E9B, 0x9452), (0x8EB4, 0x9461), (0x8FA7, 0x8D10), (0x8FE0, 0x8D3C),
    (0x8FF6, 0x8D46), (0x9004, 0x8D4E), (0x9017, 0x8D56), (0x97B1, 0x8D18),
    (0xBD4F, 0xC886), (0xC266, 0xC89A), (0xC522, 0xC86B), (0xC5A0, 0xC7FE),
    (0xC61E, 0xC816), (0xC6B9, 0xC847), (0xC6C7, 0xC830), (0xCF82, 0xCFB7),
    (0xD982, 0xDDEC), (0xD99E, 0xDE44), (0xD9BA, 0xDE19), (0xEAAA, 0xEABA),
    (0xEAED, 0xEAFD), (0xEB19, 0xFAC6), (0xF9ED, 0xFBF8),
]

# Bank $00 pointer tables whose entries relocate to UI_BANK ($28), plus their bank-load immediate PC
UI_TABLE_BANKS = [
    (0xEAA2, 0xFB08, 5),  # Level-clear labels: A9 00 85 C7 at $EAA2
    (0xEB11, 0xFB4D, 5),  # Displayed passwords: A9 00 85 C7 at $EB11
]
PW_CHECK_TABLE = (0xDE83, 6)  # Read from Bank $28 by asm/vwf.asm hook at $00:D941


def fo(bank, addr):
    if not (0x8000 <= addr <= 0xFFFF):
        raise ValueError(f"bad LoROM addr {bank:02X}:{addr:04X}")
    return bank * 0x8000 + (addr - 0x8000)


def parse_addr(s):
    b, a = s.split(":")
    return int(b, 16), int(a, 16)


class Writer:
    """Routes every ROM write through one checked logger (for romdiff.py --writes)."""

    def __init__(self, orig_rom, rom):
        self.orig = orig_rom
        self.rom = rom
        self.log = []

    def put(self, off, data, by):
        data = bytes(data)
        n = len(data)
        if off < 0 or off + n > len(self.rom):
            raise ValueError(f"write out of bounds: {off:#x}+{n} ({by})")
        if off < len(self.orig):
            end_orig = min(len(self.orig), off + n)
            exp = self.orig[off:end_orig] + b"\xFF" * (off + n - end_orig)
        else:
            exp = b"\xFF" * n
        self.log.append(f"{off:X} {exp.hex()} {data.hex()} {by}")
        self.rom[off:off + n] = data


def load_scripts(script_dir=SCRIPT_DIR):
    script_dir = Path(script_dir)
    docs = {}
    for name in ("bank1c_match.json", "bank1c_intros.json", "bank1c_orphans.json", "bank00_ui.json"):
        docs[name] = json.loads((script_dir / name).read_text(encoding="utf-8"))
    return docs


def has_translations(docs, lang="en"):
    for name in ("bank1c_match.json", "bank1c_intros.json", "bank00_ui.json"):
        for e in docs[name]["entries"]:
            if e.get(lang, "").strip():
                return True
    return False


def make_marker_text(entry):
    """Generate a concise, width-informative Phase 5 marker string showing entry id."""
    eid = entry["id"]
    box = entry["box"]
    tag = eid.split("_")[-1]  # 4-hex original address, unique per file/bank
    jp = entry["jp"]

    # Keep literal button icon segments intact so palette-4 {A} renders properly
    if jp == "{A}":
        return "{A}"
    if box == "player_name":
        return "YOU"
    if box == "password_check":
        return f"PW{tag}"
    if box == "match_status":
        return f"[{tag}]"
    if box == "match_dialogue":
        return f"[{tag}] Quick brown fox\nL2 jumps over lazy dog!"
    if box == "opponent_intro":
        n = entry["lines"]
        lines = [f"[{tag}] Intro p1"]
        for i in range(1, n):
            p = i // 3 + 1
            r = i % 3 + 1
            lines.append(f"p{p}L{r} quick fox")
        return "\n".join(lines)
    if box == "setup_menu_line":
        return f"[{tag}] Menu text"
    if box == "setup_menu_2opt_l":
        return f"{tag[:2]}"
    if box == "setup_menu_2opt_r":
        return f"[{tag}]"
    if box == "setup_menu_4opt_l":
        return f"{tag[2:]}"
    if box == "setup_menu_4opt_r":
        return f"[{tag}]"
    if box == "password_level_clear":
        return f"[{tag}] Level Clear"
    if box == "password_screen":
        if jp.startswith("「"):
            return f'"PW-{tag}"'
        return f"[{tag}] Pass label"
    if box == "name_entry_prompt" or box == "password_entry_prompt" or box == "password_wrong_prompt":
        return f"[{tag}] Prompt line"
    if box == "two_player_notice":
        return f"[{tag}] 2P Notice"
    if box == "world_clear_speech":
        if jp == "の":
            return " "
        return f"[{tag}] Clear msg"
    if box == "match_box":
        if jp == "PUSH":
            return "PUSH"
        if jp == "BUTTON":
            return "BUTTON"
        if eid == "ui_00_9452":
            return f"[{tag}] Hints: "
        if eid == "ui_00_945B":
            return " left"
        return f"[{tag}] Box message"
    return f"[{tag}] Marker"


def entry_text(entry, mode, lang="en", overrides=None):
    eid = entry["id"]
    if overrides and eid in overrides:
        return overrides[eid]
    if mode == "marker":
        return make_marker_text(entry)
    val = entry.get(lang, "")
    if val:
        return val
    raise ValueError(f"{eid}: missing {lang!r} translation in mode={mode!r}")


def encode_lines(tbl, text, expected_lines=None, eid=""):
    lines = text.split("\n")
    if expected_lines is not None and len(lines) != expected_lines:
        raise ValueError(f"{eid}: expected {expected_lines} lines, got {len(lines)}: {text!r}")
    out = bytearray()
    for ln in lines:
        out += tbl.encode(ln)
        out.append(0x00)
    return bytes(out)


def write_font_bins(orig_rom, font_dir):
    """Build VWF font binary assets into font_dir (passed to asar via -I) and return assets dict."""
    font_dir = Path(font_dir)
    font_dir.mkdir(parents=True, exist_ok=True)
    assets = fontbuild.build_font_assets(orig_rom)
    (font_dir / "vwf_2bpp.bin").write_bytes(assets["vwf_2bpp"])
    (font_dir / "vwf_widths.bin").write_bytes(assets["widths"])
    (font_dir / "vwf_icons.bin").write_bytes(assets["icon_data"])
    (font_dir / "vwf_icon_idx.bin").write_bytes(assets["icon_index"])
    return assets


def assemble_vwf(orig_rom, rom, writer):
    """Build font binaries and assemble asm/vwf.asm in a temp dir, recording all changed spans in writer."""
    for off, exp, label in HOOK_ORIGINALS:
        got = orig_rom[off:off + len(exp)]
        assert got == exp, f"{label} @ 0x{off:06X}: expected {exp.hex()}, got {got.hex()}"

    before = bytes(rom)
    with tempfile.TemporaryDirectory(prefix="ow_asar_") as td:
        td_path = Path(td)
        font_dir = td_path / "font"
        assets = write_font_bins(orig_rom, font_dir)

        tmp = td_path / "asar_tmp.sfc"
        tmp.write_bytes(before)
        r = subprocess.run(
            [str(ASAR_PATH), "--fix-checksum=off", f"-I{font_dir}", str(ASM_PATH), str(tmp)],
            capture_output=True, text=True, cwd=str(ROOT),
        )
        if r.returncode != 0:
            raise RuntimeError(f"asar failed (rc={r.returncode}):\n{r.stdout}\n{r.stderr}")
        after = tmp.read_bytes()

    # Record contiguous changed spans through writer.put()
    i, n = 0, len(after)
    while i < n:
        if after[i] != before[i]:
            j = i + 1
            while j < n and after[j] != before[j]:
                j += 1
            writer.put(i, after[i:j], "asm/vwf.asm")
            i = j
        else:
            i += 1
    return assets


def insert_match_dialogue(orig_rom, docs, tbl, writer, mode, lang, overrides):
    """Relocate all 6 worlds of in-match dialogue to Banks $21..$26."""
    opp_counts = {0: 1, 1: 5, 2: 5, 3: 5, 4: 5, 5: 1}
    # Group variant refs by (world, opp, cat, var) -> entry
    by_slot = {}
    for e in docs["bank1c_match.json"]["entries"]:
        for ref in e["refs"]:
            by_slot[(ref["world"], ref["opp"], ref["cat"], ref["var"])] = e

    # Verify all 6 original 24-bit pointers in $1C:8000..$1C:8011 before overwriting
    orig_l1 = orig_rom[fo(0x1C, 0x8000):fo(0x1C, 0x8000) + 18]
    exp_l1 = bytes([
        0xBF, 0x84, 0x1C,  # World 0 ($1C:84BF)
        0x42, 0x9F, 0x1C,  # World 1 ($1C:9F42)
        0xF7, 0xB9, 0x1C,  # World 2 ($1C:B9F7)
        0xAE, 0xD3, 0x1C,  # World 3 ($1C:D3AE)
        0x00, 0xEE, 0x1C,  # World 4 ($1C:EE00)
        0x89, 0xF3, 0x1C,  # World 5 ($1C:F389)
    ])
    assert orig_l1 == exp_l1, f"unexpected $1C:8000 Level-1 table: {orig_l1.hex()}"

    new_l1 = bytearray()
    written_entries = set()
    str_addrs = {}
    for w in range(6):
        bank = WORLD_BANKS[w]
        n_opp = opp_counts[w]
        # Layout inside `bank` starting at $8000:
        #   [0 .. n_opp*24): Level-2 table (n_opp * 12 x u16 pointers to Level-3 cat tables)
        #   followed by Level-3 category tables (1 byte count + count * u16 pointers)
        #   followed by deduplicated 2-line string blocks for this world
        l2_size = n_opp * 24
        cat_counts = []
        for o in range(n_opp):
            for c in range(12):
                v = 0
                while (w, o, c, v) in by_slot:
                    v += 1
                assert v > 0, f"missing category w={w} o={o} c={c}"
                cat_counts.append((o, c, v))
        l3_total = sum(1 + v * 2 for _, _, v in cat_counts)

        buf = bytearray(l2_size + l3_total)
        str_pos = 0x8000 + l2_size + l3_total
        entry_addr = {}

        # Encode strings in deterministic order (first appearance in this world)
        l3_cursor = l2_size
        for o, c, cnt in cat_counts:
            cat_addr = 0x8000 + l3_cursor
            l2_off = (o * 12 + c) * 2
            buf[l2_off] = cat_addr & 0xFF
            buf[l2_off + 1] = (cat_addr >> 8) & 0xFF
            buf[l3_cursor] = cnt
            l3_cursor += 1
            for v in range(cnt):
                e = by_slot[(w, o, c, v)]
                eid = e["id"]
                if eid not in entry_addr:
                    txt = entry_text(e, mode, lang, overrides)
                    raw = encode_lines(tbl, txt, expected_lines=2, eid=eid)
                    entry_addr[eid] = str_pos
                    str_addrs[eid] = (bank << 16) | str_pos
                    buf += raw
                    str_pos += len(raw)
                    written_entries.add(eid)
                addr = entry_addr[eid]
                buf[l3_cursor] = addr & 0xFF
                buf[l3_cursor + 1] = (addr >> 8) & 0xFF
                l3_cursor += 2

        if len(buf) > 0x8000:
            raise ValueError(f"World {w} dialogue overflowed Bank ${bank:02X}: {len(buf)} > 32768 B")
        writer.put(fo(bank, 0x8000), buf, f"match_w{w}")
        # Level-1 3-byte pointer points to $bank:8000
        new_l1 += bytes([0x00, 0x80, bank])

    assert len(written_entries) == len(docs["bank1c_match.json"]["entries"]), (
        f"match count mismatch: wrote {len(written_entries)} != {len(docs['bank1c_match.json']['entries'])}"
    )
    writer.put(fo(0x1C, 0x8000), new_l1, "match_l1_ptrs")
    return str_addrs


def insert_intros(orig_rom, docs, tbl, writer, mode, lang, overrides):
    """Relocate all 20 opponent intros to Bank $27 and update $00:C476..$00:C4B1."""
    entries = sorted(docs["bank1c_intros.json"]["entries"], key=lambda e: e["intro"])
    assert len(entries) == 20
    buf = bytearray()
    ptrs = bytearray()
    str_addrs = {}
    for e in entries:
        slot = 0xC476 + e["intro"] * 3
        orig_ptr = orig_rom[fo(0, slot)] | (orig_rom[fo(0, slot) + 1] << 8) | (orig_rom[fo(0, slot) + 2] << 16)
        exp_b, exp_a = parse_addr(e["ptr"])
        assert orig_ptr == ((exp_b << 16) | exp_a), f"{e['id']}: slot {slot:04X} orig {orig_ptr:06X} != {e['ptr']}"

        addr = 0x8000 + len(buf)
        str_addrs[e["id"]] = (INTRO_BANK << 16) | addr
        txt = entry_text(e, mode, lang, overrides)
        raw = encode_lines(tbl, txt, expected_lines=None, eid=e["id"]) + b"\x00"
        buf += raw
        ptrs += bytes([addr & 0xFF, (addr >> 8) & 0xFF, INTRO_BANK])

    if len(buf) > 0x8000:
        raise ValueError(f"Opponent intros overflowed Bank ${INTRO_BANK:02X}: {len(buf)} > 32768 B")
    writer.put(fo(INTRO_BANK, 0x8000), buf, "intros_bank27")
    writer.put(fo(0, 0xC476), ptrs, "intro_ptrs")
    return str_addrs


def insert_ui(orig_rom, docs, tbl, writer, mode, lang, overrides):
    """Insert Bank $00 default name in-place ($828E) and relocate all other UI strings to Bank $28."""
    entries = docs["bank00_ui.json"]["entries"]
    buf = bytearray()
    new_addr = {}  # orig 16-bit ptr -> new 16-bit addr in Bank $28
    entry_by_ptr = {}  # orig 16-bit ptr -> script entry
    str_addrs = {}

    for e in entries:
        _, orig_ptr = parse_addr(e["ptr"])
        entry_by_ptr[orig_ptr] = e
        txt = entry_text(e, mode, lang, overrides)
        if e["id"] == "ui_00_828E":
            # Default player name in-place at $00:828E (max 3 chars + NUL = 4 bytes)
            raw = tbl.encode(txt) + b"\x00"
            if len(raw) > 4:
                raise ValueError(f"ui_00_828E default name too long ({len(raw)} > 4 B): {txt!r}")
            raw = raw.ljust(4, b"\x00")
            writer.put(fo(0, 0x828E), raw, "ui_00_828E")
            str_addrs[e["id"]] = 0x00828E
            continue

        addr = 0x8000 + len(buf)
        new_addr[orig_ptr] = addr
        str_addrs[e["id"]] = (UI_BANK << 16) | addr
        if e["kind"] == "xy_cstr":
            xy = e.get("xy_en", e["xy"])
            raw = bytes([xy[0], xy[1]]) + tbl.encode(txt) + b"\x00"
        elif e["kind"] == "cstr":
            raw = tbl.encode(txt) + b"\x00"
        else:
            raise ValueError(f"unexpected UI kind {e['kind']!r} in {e['id']}")
        buf += raw

    if len(buf) > 0x8000:
        raise ValueError(f"UI strings overflowed Bank ${UI_BANK:02X}: {len(buf)} > 32768 B")
    writer.put(fo(UI_BANK, 0x8000), buf, "ui_bank28")

    # Patch all 31 direct immediate $C5/$C6/$C7 load sites in Bank $00
    for pc, orig_ptr in UI_DIRECT_SITES:
        off = fo(0, pc)
        exp = bytes([
            0xA9, orig_ptr & 0xFF, 0x85, 0xC5,
            0xA9, orig_ptr >> 8, 0x85, 0xC6,
            0xA9, 0x00, 0x85, 0xC7,
        ])
        assert orig_rom[off:off + 12] == exp, f"UI load site 00:{pc:04X} bytes mismatch"
        na = new_addr[orig_ptr]
        rep = bytes([
            0xA9, na & 0xFF, 0x85, 0xC5,
            0xA9, na >> 8, 0x85, 0xC6,
            0xA9, UI_BANK, 0x85, 0xC7,
        ])
        writer.put(off, rep, f"ui_site_{pc:04X}")

    # Patch $FB08 (5 level-clear labels) and $FB4D (5 displayed passwords) + their bank loads
    for bank_pc, tbl_addr, count in UI_TABLE_BANKS:
        boff = fo(0, bank_pc)
        assert orig_rom[boff:boff + 4] == bytes([0xA9, 0x00, 0x85, 0xC7]), f"bank load mismatch at 00:{bank_pc:04X}"
        writer.put(boff + 1, bytes([UI_BANK]), f"ui_tbl_bank_{bank_pc:04X}")
        new_tbl = bytearray()
        for i in range(count):
            slot_addr = tbl_addr + i * 2
            soff = fo(0, slot_addr)
            optr = orig_rom[soff] | (orig_rom[soff + 1] << 8)
            slot_str = f"00:{slot_addr:04X}"
            assert optr in entry_by_ptr and slot_str in entry_by_ptr[optr]["slots"], (
                f"UI table slot {slot_str} orig 00:{optr:04X} not claimed in script slots"
            )
            na = new_addr[optr]
            new_tbl += bytes([na & 0xFF, na >> 8])
        writer.put(fo(0, tbl_addr), new_tbl, f"ui_tbl_{tbl_addr:04X}")

    # Patch $DE83 (6 password check pointers; read from Bank $28 by asm/vwf.asm hook)
    tbl_addr, count = PW_CHECK_TABLE
    new_tbl = bytearray()
    for i in range(count):
        slot_addr = tbl_addr + i * 2
        soff = fo(0, slot_addr)
        optr = orig_rom[soff] | (orig_rom[soff + 1] << 8)
        slot_str = f"00:{slot_addr:04X}"
        assert optr in entry_by_ptr and slot_str in entry_by_ptr[optr]["slots"], (
            f"password table slot {slot_str} orig 00:{optr:04X} not claimed in script slots"
        )
        na = new_addr[optr]
        new_tbl += bytes([na & 0xFF, na >> 8])
    writer.put(fo(0, tbl_addr), new_tbl, f"ui_tbl_{tbl_addr:04X}")

    # Patch $00:97CB..$00:97CE: 2-byte Bank $28 pointer to ui_00_97CB ("ALICE\0") + 00 00
    alice_off = fo(0, 0x97CB)
    assert orig_rom[alice_off:alice_off + 4] == bytes.fromhex("81A88D00"), "ui_00_97CB original bytes mismatch"
    na = new_addr[0x97CB]
    writer.put(alice_off, bytes([na & 0xFF, na >> 8, 0x00, 0x00]), "ui_00_97CB_ptr")
    return str_addrs


encode_snes4_tile = gfx.encode_snes4


def plate_tile(n):
    return (n // 2) * 32 + (n % 2) * 6


def insert_graphics(orig_rom, writer, gfx_out_dir=GFX_BUILD_DIR):
    """Import all 8 freshly built redrawn graphics groups from gfx_out_dir into the ROM via writer."""
    gfx_out_dir = Path(gfx_out_dir)

    # 1. Recompress all 7 LC_LZ2 graphics blocks into their original slots
    for group, block_id in GFX_LZ2_BLOCKS:
        blk = rombuild.BY_ID[block_id]
        raw = (gfx_out_dir / group / "tiles.bin").read_bytes()
        if len(raw) > blk.ulen or len(raw) % 32 != 0:
            raise ValueError(f"{group}: tiles.bin length {len(raw)} invalid for {block_id} (ulen={blk.ulen})")
        padded = raw + bytes(blk.ulen - len(raw))
        enc = rombuild.encode_block(blk, padded)
        # Immediate roundtrip verification before writing
        dec, end = lz.lz2_decompress(enc, 0, blk.ulen)
        assert dec == padded and end == len(enc), f"{group}: LZ2 roundtrip failed"
        if len(enc) > blk.clen:
            raise ValueError(f"{group} ({block_id}): recompressed {len(enc)} B > slot {blk.clen} B")
        slot_bytes = enc + b"\xFF" * (blk.clen - len(enc))
        writer.put(blk.offset, slot_bytes, f"gfx_{group}_tiles")

    # 2. Write 4 raw BG tilemaps (opening/sanctuary/ending crawls + ending staff credits)
    for group, off, exp_len in GFX_RAW_MAPS:
        data = (gfx_out_dir / group / "map.bin").read_bytes()
        if len(data) != exp_len:
            raise ValueError(f"{group}: map.bin length {len(data)} != expected {exp_len}")
        writer.put(off, data, f"gfx_{group}_map")

    # 3. Write 5 rabbit menu $B6B8 rect streams (streams 0, 1, 2, 4 in-place; stream 3 relocated to Bank $29)
    rm_dir = gfx_out_dir / "rabbit_menus"
    for n, off, exp_len in RABBIT_INPLACE_STREAMS:
        data = (rm_dir / f"stream_{n}.bin").read_bytes()
        if len(data) != exp_len:
            raise ValueError(f"rabbit_menus stream_{n}: length {len(data)} != expected {exp_len}")
        orig_hdr = orig_rom[off:off + 4]
        if data[:4] != orig_hdr:
            raise ValueError(f"rabbit_menus stream_{n}: header {list(data[:4])} != orig {list(orig_hdr)}")
        writer.put(off, data, f"gfx_rabbit_stream_{n}")

    s3 = (rm_dir / "stream_3.bin").read_bytes()
    orig_s3_hdr = orig_rom[RABBIT_STREAM3_ORIG_OFF:RABBIT_STREAM3_ORIG_OFF + 4]
    assert orig_s3_hdr == bytes([23, 12, 4, 8]), f"unexpected orig stream 3 header {list(orig_s3_hdr)}"
    assert s3[:4] == bytes([23, 12, 8, 8]) and len(s3) == 132, (
        f"unexpected widened stream 3: hdr={list(s3[:4])} len={len(s3)}"
    )
    writer.put(fo(GFX_BANK, RABBIT_STREAM3_NEW_ADDR), s3, "gfx_rabbit_stream_3")

    loader_off = fo(0, RABBIT_STREAM3_LOADER_PC)
    orig_loader = bytes([0xA2, 0x0C, 0xA0, 0x8B, 0xA9, 0x17])
    assert orig_rom[loader_off:loader_off + 6] == orig_loader, (
        f"rabbit stream 3 loader 00:{RABBIT_STREAM3_LOADER_PC:04X} mismatch"
    )
    new_loader = bytes([
        0xA2, RABBIT_STREAM3_NEW_ADDR & 0xFF,
        0xA0, (RABBIT_STREAM3_NEW_ADDR >> 8) & 0xFF,
        0xA9, GFX_BANK,
    ])
    writer.put(loader_off, new_loader, "gfx_rabbit_stream_3_loader")

    # 4. Write 24 raw 4bpp opponent/player match nameplates ($0F:9040..$0F:BFBF, cols 0..11; cols 12..15 untouched)
    plates_dir = gfx_out_dir / "plates"
    for n in range(PLATE_COUNT):
        im = Image.open(plates_dir / f"{n:02d}_en.png")
        if im.mode != "P" or im.size != (48, 16):
            raise ValueError(f"plate {n:02d}: expected 48x16 mode P, got {im.size} {im.mode}")
        px = list(im.getdata())
        t0 = plate_tile(n)
        for tr in range(2):
            row_tiles = bytearray()
            for tc in range(6):
                tile_px = [px[(tr * 8 + y) * 48 + (tc * 8 + x)] for y in range(8) for x in range(8)]
                row_tiles += encode_snes4_tile(tile_px)
            off = PLATES_AT + (t0 + tr * 16) * 32
            writer.put(off, row_tiles, f"gfx_plate_{n:02d}_r{tr}")


def apply_patch(
    orig_rom,
    mode="auto",
    lang="en",
    overrides=None,
    writes_path=None,
    gfx_out_dir=None,
    strings_path=None,
    text_export_path=None,
):
    """Apply VWF engine + script insertion (+ freshly built redrawn graphics in translate mode) to orig_rom."""
    docs = load_scripts()
    if mode == "auto":
        mode = "translate" if has_translations(docs, lang) else "marker"
    tbl = Table.load(ROOT / "tbl" / f"{lang}.tbl")

    rom = bytearray(orig_rom)
    if len(rom) < EXP_SIZE:
        rom += b"\xFF" * (EXP_SIZE - len(rom))
    writer = Writer(orig_rom, rom)

    assemble_vwf(orig_rom, rom, writer)
    str_addrs = {}
    str_addrs.update(insert_match_dialogue(orig_rom, docs, tbl, writer, mode, lang, overrides))
    str_addrs.update(insert_intros(orig_rom, docs, tbl, writer, mode, lang, overrides))
    str_addrs.update(insert_ui(orig_rom, docs, tbl, writer, mode, lang, overrides))
    if mode == "translate":
        if gfx_out_dir is None:
            with tempfile.TemporaryDirectory(prefix="ow_gfx_") as td:
                gfx.build_all(orig_rom, td)
                insert_graphics(orig_rom, writer, td)
        else:
            gfx.build_all(orig_rom, gfx_out_dir)
            insert_graphics(orig_rom, writer, gfx_out_dir)

    if writes_path is not None:
        p = Path(writes_path)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text("\n".join(writer.log) + "\n", encoding="utf-8", newline="\n")
    if strings_path is not None:
        p = Path(strings_path)
        p.parent.mkdir(parents=True, exist_ok=True)
        lines = [f"{eid}\t{addr:06X}" for eid, addr in str_addrs.items()]
        p.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    if text_export_path is not None:
        p = Path(text_export_path)
        p.parent.mkdir(parents=True, exist_ok=True)
        rows = ["id\tgroup\tjp\ten"]
        for fname in ("bank1c_match.json", "bank1c_intros.json", "bank00_ui.json", "bank1c_orphans.json"):
            doc = docs.get(fname)
            if not doc:
                continue
            for e in doc["entries"]:
                jp = e.get("jp", "").replace("\t", " ").replace("\n", "\\n")
                en = e.get(lang, "").replace("\t", " ").replace("\n", "\\n")
                rows.append(f"{e['id']}\t{e.get('box', '')}\t{jp}\t{en}")
        p.write_text("\n".join(rows) + "\n", encoding="utf-8", newline="\n")
    return bytes(rom), mode
