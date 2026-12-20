"""Extract Othello World (SNES) script text to JSON in script/ and verify it.

Text format: JSON, indent=1, ensure_ascii=False, newline=LF.  Each script file holds
{"meta": {...}, "entries": [...]}; an entry has id (original-address based), jp, en,
kind, ptr/addr, lines, len (original record bytes from ptr through final NUL),
slots (pointer-table slot addresses holding ptr), box, speaker, max, status, notes.
`jp` is the Table codec text (tbl/jp.tbl) without its trailing {end}; unknown bytes
stay as [XX] escapes, and NUL-terminated lines inside one record are joined with "\n".

    python -X utf8 tools/extract.py dump [--force] [--outdir script]
    python -X utf8 tools/extract.py check [--outdir script]

dump refuses to overwrite existing files without --force; --force preserves each
existing entry's en (translation) by id.  check verifies the roundtrip through the
table codec (encode(decode(bytes)) == bytes) and that every byte of the original
ROM inside the declared text ranges is accounted for exactly once (extracted string
record or a declared non-string span in script/nontext.json).
"""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from tbl import Table  # noqa: E402

ROM_PATH = ROOT / "rom" / "Othello World (Japan).sfc"
TBL_PATH = ROOT / "tbl" / "jp.tbl"
SCRIPT_DIR = ROOT / "script"
DOC_FILES = ("bank1c_match.json", "bank1c_intros.json", "bank1c_orphans.json", "bank00_ui.json")
NONEXT_FILE = "nontext.json"
END = "{end}"

# Declared text ranges of the original ROM (inclusive CPU addresses), from docs/re/text.md.
TEXT_RANGES = [
    ("1C:8000", "1C:F3A0"),
    ("00:828E", "00:8291"),
    ("00:8D10", "00:8D5C"),
    ("00:9423", "00:952C"),
    ("00:97CB", "00:97CE"),
    ("00:C476", "00:C4B1"),
    ("00:C7FE", "00:C8AB"),
    ("00:CFB7", "00:CFEF"),
    ("00:DDEC", "00:DE6A"),
    ("00:DE83", "00:DEBE"),
    ("00:EABA", "00:EB04"),
    ("00:FAC6", "00:FB56"),
    ("00:FBF8", "00:FC22"),
    ("1D:A657", "1D:A764"),
]

OPP_COUNTS = {0: 1, 1: 5, 2: 5, 3: 5, 4: 5, 5: 1}

# Measured usable line width budgets (px, except password_check in chars), verified in Phase 5
# against docs/boxes.tsv and docs/boxes/*.png.
BOX_MAX = {
    "match_dialogue": 140,
    "match_box": 140,
    "opponent_intro": 82,
    "setup_menu_line": 110,
    "setup_menu_2opt_l": 30,
    "setup_menu_2opt_r": 58,
    "setup_menu_4opt_l": 21,
    "setup_menu_4opt_r": 68,
    "player_name": 48,
    "match_status": 92,
    "two_player_notice": 192,
    "name_entry_prompt": 118,
    "password_entry_prompt": 118,
    "password_wrong_prompt": 118,
    "password_check": 20,
    "password_level_clear": 100,
    "password_screen": 100,
    "world_clear_speech": 118,
}


def fo(bank, addr):
    if not (0x8000 <= addr <= 0xFFFF):
        raise ValueError(f"bad 16-bit address {bank:02X}:{addr:04X}")
    return bank * 0x8000 + (addr - 0x8000)


def fmt(bank, addr):
    return f"{bank:02X}:{addr:04X}"


def parse_addr(s):
    b, a = s.split(":")
    return int(b, 16), int(a, 16)


def read_u16(rom, bank, addr):
    o = fo(bank, addr)
    return rom[o] | (rom[o + 1] << 8)


def read_u24(rom, off):
    return rom[off] | (rom[off + 1] << 8) | (rom[off + 2] << 16)


class Extractor:
    def __init__(self, rom, table):
        self.rom = rom
        self.t = table
        self.docs = {name: [] for name in DOC_FILES}
        self.spans = []
        self._span_ids = set()
        self._nontext()

    # ---- byte/string helpers ----
    def dec(self, bank, addr):
        o = fo(bank, addr)
        text, used = self.t.decode(self.rom, o)
        if not text.endswith(END):
            raise ValueError(f"unterminated string at {fmt(bank, addr)}: {text!r}")
        return text[:-len(END)], used

    def enc(self, text):
        return self.t.encode(text)

    def add_nontext(self, bank, addr, length, kind, reason):
        sid = f"nontext_{bank:02X}{addr:04X}"
        if sid in self._span_ids:
            raise ValueError(f"duplicate nontext span id {sid}")
        self._span_ids.add(sid)
        self.spans.append({
            "id": sid,
            "addr": fmt(bank, addr),
            "len": length,
            "kind": kind,
            "reason": reason,
        })

    def base_entry(self, id_, kind, ptr, addr, lines, length, jp, box, notes, speaker="", slots=None):
        e = {
            "id": id_,
            "kind": kind,
            "ptr": ptr,
            "addr": addr,
            "lines": lines,
            "len": length,
            "slots": list(slots or []),
            "jp": jp,
            "en": "",
            "max": BOX_MAX.get(box),
            "box": box,
            "speaker": speaker,
            "status": "new",
            "notes": notes,
        }
        return e

    def xy_cstr(self, bank, ptr, box, notes="", speaker=""):
        o = fo(bank, ptr)
        xy = [self.rom[o], self.rom[o + 1]]
        text, used = self.dec(bank, ptr + 2)
        e = self.base_entry(
            f"ui_{bank:02X}_{ptr:04X}", "xy_cstr", fmt(bank, ptr), fmt(bank, ptr + 2),
            1, 2 + used, text, box, notes, speaker
        )
        e["xy"] = xy
        return e

    def cstr(self, bank, ptr, box, notes="", speaker=""):
        text, used = self.dec(bank, ptr)
        return self.base_entry(
            f"ui_{bank:02X}_{ptr:04X}", "cstr", fmt(bank, ptr), fmt(bank, ptr),
            1, used, text, box, notes, speaker
        )

    def two_lines(self, bank, addr, box, notes, status="new", slots=None, id_prefix="orphan"):
        t1, n1 = self.dec(bank, addr)
        t2, n2 = self.dec(bank, addr + n1)
        e = self.base_entry(
            f"{id_prefix}_{bank:02X}_{addr:04X}", "lines", fmt(bank, addr), fmt(bank, addr),
            2, n1 + n2, t1 + "\n" + t2, box, notes, slots=slots
        )
        e["status"] = status
        return e

    # ---- fixed non-string spans ----
    def _nontext(self):
        fixed = [
            # Bank 00 text-region internal data and inline code
            (0x00, 0x8D26, 22, "data_table",
             "Two 11-entry status tables indexed by $8D26,x and $8D31,x at $00:8FBA/$8FBC/$8FD6"),
            (0x00, 0x946F, 6, "data_table",
             "World-indexed APU command bytes loaded at $00:8B2C (LDA $946F,x; JSR $CC35 writes $2140)"),
            (0x00, 0xC812, 4, "coord_table",
             "2 x (X,Y) cursor coordinate pairs for 2 options, read via $C7B1"),
            (0x00, 0xC82C, 4, "coord_table",
             "2 x (X,Y) cursor coordinate pairs for 2 options, read via $C7B1"),
            (0x00, 0xC85F, 8, "coord_table",
             "4 x (X,Y) cursor coordinate pairs for 4 options, read via $C7B1"),
            (0x00, 0xC867, 4, "data_table",
             "Time-limit value table (5,10,20,0) indexed at $00:C775 (LDA $C867,x)"),
            (0x00, 0xC882, 4, "coord_table",
             "2 x (X,Y) cursor coordinate pairs for 2 options, read via $C7B1"),
            (0x00, 0xC8AB, 1, "pad",
             "Extra NUL byte after the final setup string; next table starts at $00:C8AC"),
            (0x00, 0xC476, 60, "pointer_table",
             "20 x 3-byte pointers to opponent intro blocks in Bank $1C (slots 00:C476..00:C4B1)"),
            (0x00, 0xDE83, 12, "pointer_table",
             "6 x 16-bit pointers to password check strings (slots 00:DE83..00:DE8D)"),
            (0x00, 0xFB08, 10, "pointer_table",
             "5 x 16-bit pointers to level-clear labels (slots 00:FB08..00:FB11)"),
            (0x00, 0xFB4D, 10, "pointer_table",
             "5 x 16-bit pointers to displayed passwords (slots 00:FB4D..00:FB56)"),
            (0x00, 0xEAC5, 35, "code",
             "Embedded 65816 routine: centers/draws player name from WRAM $0B3F using $EAE8,x and JSR $B9CB"),
            (0x00, 0xEAE8, 5, "data_table",
             "5-byte name X-position lookup table (X = name length 0..4) for routine at $EAC5"),
            (0x00, 0xEAED, 16, "code",
             "Embedded 65816 routine: loads pointer $EAFD and calls JSR $B9EA"),
            # Bank 1C left-over pointer into the orphan block
            (0x1C, 0x9DD3, 2, "orphan_pointer",
             "Unreferenced 16-bit pointer to orphan dialogue 1C:8E6F in the gap after a 4-entry category table"),
            # Text-related table that is glyph layout, not strings
            (0x1D, 0xA657, 270, "keyboard_table",
             "9 x 30 glyph-index table for the tile-drawn name/password keyboard (graphics-text survey row 4); not byte strings"),
        ]
        for bank, addr, ln, kind, reason in fixed:
            self.add_nontext(bank, addr, ln, kind, reason)

    # ---- Bank 1C: in-match dialogue + opponent intros + orphans ----
    def extract_bank1c(self):
        rom = self.rom
        l1_slots = [0x8000 + w * 3 for w in range(6)]
        self.add_nontext(0x1C, 0x8000, 18, "pointer_table",
                         "6 x 3-byte world pointers to per-world Level-2 category tables")
        by_target = {}
        order = []
        for w in range(6):
            l1 = read_u24(rom, fo(0x1C, l1_slots[w]))
            if (l1 >> 16) != 0x1C:
                raise ValueError(f"world {w} level-1 pointer {l1:#08x} not in Bank 1C")
            base = l1 & 0xFFFF
            n_opp = OPP_COUNTS[w]
            self.add_nontext(0x1C, base, n_opp * 24, "pointer_table",
                             f"World {w}: {n_opp} opponent category tables x 12 x 16-bit pointers")
            for o in range(n_opp):
                for c in range(12):
                    slot_addr = (base + o * 24 + c * 2) & 0xFFFF
                    cat_addr = read_u16(rom, 0x1C, slot_addr)
                    cnt = rom[fo(0x1C, cat_addr)]
                    self.add_nontext(0x1C, cat_addr, 1 + cnt * 2, "category_table",
                                     f"World {w} opp {o} cat {c}: count byte + {cnt} x 16-bit variant pointers")
                    for v in range(cnt):
                        vslot = cat_addr + 1 + v * 2
                        target = read_u16(rom, 0x1C, vslot)
                        ref = {"world": w, "opp": o, "cat": c, "var": v, "slot": fmt(0x1C, vslot)}
                        if target not in by_target:
                            by_target[target] = []
                            order.append(target)
                        by_target[target].append(ref)
        for target in order:
            t1, n1 = self.dec(0x1C, target)
            t2, n2 = self.dec(0x1C, target + n1)
            refs = by_target[target]
            e = self.base_entry(
                f"match_1C_{target:04X}", "lines", fmt(0x1C, target), fmt(0x1C, target),
                2, n1 + n2, t1 + "\n" + t2, "match_dialogue",
                "Two NUL-terminated lines: line 1 at X=$12 Y=$C0, line 2 at X=$12 Y=$CD; "
                "clears X=$10..$9F Y=$C0..$DF (144 px box).",
                speaker=f"world{refs[0]['world']}_opp{refs[0]['opp']}",
                slots=[r["slot"] for r in refs],
            )
            e["refs"] = refs
            self.docs["bank1c_match.json"].append(e)

        # Opponent intros: 20 x 3-byte pointers at 00:C476, each block NUL-terminated lines + empty line.
        for i in range(20):
            slot = 0xC476 + i * 3
            ptr = read_u24(rom, fo(0, slot))
            bank, addr = (ptr >> 16) & 0xFF, ptr & 0xFFFF
            if bank != 0x1C:
                raise ValueError(f"intro {i} pointer {ptr:#08x} not in Bank 1C")
            pos = addr
            lines = []
            total = 0
            while True:
                text, used = self.dec(bank, pos)
                total += used
                pos += used
                if text == "":
                    break
                lines.append(text)
                if len(lines) > 200:
                    raise ValueError(f"intro {i} at {fmt(bank, addr)} never terminates")
            w, o = i // 5 + 1, i % 5
            e = self.base_entry(
                f"intro_1C_{addr:04X}", "intro", fmt(bank, addr), fmt(bank, addr),
                len(lines), total, "\n".join(lines), "opponent_intro",
                "Sequence of NUL-terminated lines terminated by an empty line ($00); "
                "3 lines per page at X=$9C Y=$A7/$B3/$BF (+$0C), clears X=$9C..$FF Y=$A7..$FF.",
                speaker=f"world{w}_opp{o}", slots=[fmt(0, slot)],
            )
            e["intro"] = i
            e["world"] = w
            e["opp"] = o
            e["pages"] = (len(lines) + 2) // 3
            self.docs["bank1c_intros.json"].append(e)

        # Unreachable/orphan dialogue blocks in Bank 1C gaps.
        e1 = self.two_lines(0x1C, 0x8E6F, "match_dialogue",
                            "Unreachable from active count bytes (orphan 16-bit pointer at 1C:9DD3); preserved in extraction.",
                            slots=["1C:9DD3"])
        e1["id"] = "orphan_1C_8E6F"
        e1["refs"] = []
        self.docs["bank1c_orphans.json"].append(e1)
        e2 = self.two_lines(0x1C, 0xF143, "match_dialogue",
                            "Unreachable from active count bytes (no pointer found); preserved in extraction.")
        e2["id"] = "orphan_1C_F143"
        e2["refs"] = []
        self.docs["bank1c_orphans.json"].append(e2)

    # ---- Bank 00 UI strings ----
    def _ui_xy(self, bank, ptr, box, notes="", speaker=""):
        e = self.xy_cstr(bank, ptr, box, notes, speaker)
        self.docs["bank00_ui.json"].append(e)
        return e

    def _ui_cstr(self, bank, ptr, box, notes="", speaker=""):
        e = self.cstr(bank, ptr, box, notes, speaker)
        self.docs["bank00_ui.json"].append(e)
        return e

    def extract_ui(self):
        rom = self.rom
        # 00:828E default player name (3 chars + NUL, copied to $0B3F)
        self._ui_cstr(0, 0x828E, "player_name",
                      "Default player name copied to WRAM $0B3F (buffer holds up to 4 chars + NUL).")

        # 00:8D10-8D5C match status overlays
        for ptr, box in [(0x8D10, "match_status"), (0x8D18, "match_status"), (0x8D1F, "match_status"),
                         (0x8D3C, "match_status"), (0x8D46, "match_status"), (0x8D4E, "match_status"),
                         (0x8D56, "match_status")]:
            self._ui_xy(0, ptr, box, "Status overlay label drawn via $B9EA; already English in ROM.")

        # 00:9423-952C match prompts/hints/rabbit tutorial
        segs_9423 = [
            ("xy", 0x9423), ("cstr", 0x942A), ("cstr", 0x942C),
            ("xy", 0x9433), ("cstr", 0x943A), ("cstr", 0x943C),
            ("xy", 0x9443), ("xy", 0x9452), ("cstr", 0x945B), ("xy", 0x9461),
            ("xy", 0x9475),
            ("cstr", 0x9483), ("cstr", 0x948B), ("cstr", 0x9497), ("cstr", 0x94A2),
            ("cstr", 0x94AE), ("cstr", 0x94B7), ("cstr", 0x94C2), ("cstr", 0x94CD),
            ("cstr", 0x94D8), ("cstr", 0x94DD),
            ("xy", 0x94E7),
            ("cstr", 0x94F2), ("cstr", 0x94FD), ("cstr", 0x9509), ("cstr", 0x9511),
            ("cstr", 0x951A), ("cstr", 0x9526),
        ]
        for kind, ptr in segs_9423:
            if kind == "xy":
                self._ui_xy(0, ptr, "match_box", "Bottom match box UI text; drawn via $B9EA.")
            else:
                self._ui_cstr(0, ptr, "match_box", "Bottom match box UI text; plain NUL string drawn via $B9CB.")

        # 00:97CB 2-Player White default name ('アリス' + NUL, copied to $0B3F by $00:95B9)
        self._ui_cstr(0, 0x97CB, "player_name",
                      "2-Player White name copied to WRAM $0B3F by $00:95B9 (originally 3-char 'アリス' + NUL).")

        # 00:C7FE-C8AB setup menus (split into exact geometry sub-groups for width gate)
        segs_c7fe = [
            ("xy", 0xC7FE, "setup_menu_line"), ("xy", 0xC80A, "setup_menu_2opt_l"), ("xy", 0xC80E, "setup_menu_2opt_r"),
            ("xy", 0xC816, "setup_menu_line"), ("xy", 0xC822, "setup_menu_2opt_l"), ("xy", 0xC827, "setup_menu_2opt_r"),
            ("xy", 0xC830, "setup_menu_4opt_l"), ("xy", 0xC834, "setup_menu_4opt_r"),
            ("xy", 0xC839, "setup_menu_4opt_l"), ("xy", 0xC83E, "setup_menu_4opt_r"),
            ("xy", 0xC847, "setup_menu_4opt_l"), ("xy", 0xC84C, "setup_menu_4opt_r"),
            ("xy", 0xC851, "setup_menu_4opt_l"), ("xy", 0xC856, "setup_menu_4opt_r"),
            ("xy", 0xC86B, "setup_menu_line"), ("xy", 0xC877, "setup_menu_2opt_l"), ("xy", 0xC87C, "setup_menu_2opt_r"),
            ("xy", 0xC886, "setup_menu_line"), ("xy", 0xC892, "setup_menu_line"), ("cstr", 0xC896, "setup_menu_line"),
            ("xy", 0xC89A, "setup_menu_line"), ("xy", 0xC8A0, "setup_menu_line"),
        ]
        for kind, ptr, box in segs_c7fe:
            if kind == "xy":
                self._ui_xy(0, ptr, box, "Setup menu text; drawn via $B9EA; cursor coords read via $C7B1.")
            else:
                self._ui_cstr(0, ptr, box, "Continuation of setup footer after {A}; plain NUL string drawn via $B9CB.")

        # 00:CFB7-CFEF 2-player notice
        for ptr in (0xCFB7, 0xCFC3, 0xCFD4, 0xCFE0):
            self._ui_xy(0, ptr, "two_player_notice", "2-player mode notice; drawn via $B9EA.")
        self._ui_cstr(0, 0xCFE7, "two_player_notice", "2-player notice {A} (plain NUL segment, drawn via $B9CB).")
        self._ui_cstr(0, 0xCFE9, "two_player_notice", "2-player notice BUTTON (plain NUL segment, drawn via $B9CB).")

        # 00:DDEC-DE6A 3 blocks of 4 (X,Y)+NUL prompts
        p = 0xDDEC
        idx = 0
        while p <= 0xDE6A:
            if p + 2 > 0xDE6A:
                raise ValueError(f"short DDEC record at {p:#06x}")
            o = fo(0, p)
            x, y = rom[o], rom[o + 1]
            text, used = self.dec(0, p + 2)
            box = ["name_entry_prompt", "password_entry_prompt", "password_wrong_prompt"][idx // 4]
            e = self.base_entry(
                f"ui_00_{p:04X}", "xy_cstr", fmt(0, p), fmt(0, p + 2), 1, 2 + used, text, box,
                "Name/password entry prompt; drawn via $B9EA (block of 4 consecutive (X,Y)+NUL lines)."
            )
            e["xy"] = [x, y]
            self.docs["bank00_ui.json"].append(e)
            p = p + 2 + used
            idx += 1
        if p != 0xDE6B or idx != 12:
            raise ValueError(f"DDEC parse ended at {p:#06x} with {idx} entries")

        # 00:DE83-DEBE password check strings via 6 x 16-bit pointer table
        slot_map = self._slots_for_table(0, 0xDE83, 6)
        for i in range(6):
            slot = 0xDE83 + i * 2
            target = read_u16(rom, 0, slot)
            text, used = self.dec(0, target)
            e = self.base_entry(
                f"ui_00_{target:04X}", "cstr", fmt(0, target), fmt(0, target), 1, used, text,
                "password_check",
                "Password check string pointed to by 16-bit slot 00:%04X; compared to player input." % slot
            )
            e["slots"] = slot_map.get(target, [])
            self.docs["bank00_ui.json"].append(e)

        # 00:EABA-EB04 password-screen labels with inline code/table
        e = self._ui_xy(0, 0xEABA, "password_screen", "Password screen name label; drawn via $B9EA before inline code.")
        e = self._ui_xy(0, 0xEAFD, "password_screen", "Password screen label; drawn via $B9EA by inline routine $EAED.")

        # 00:FAC6-FB56 displayed passwords/level-clear labels with two pointer tables
        self._ui_xy(0, 0xFAC6, "password_screen", "Start prompt {A} segment; drawn via $B9EA.")
        self._ui_cstr(0, 0xFACA, "password_screen", "Start prompt text after {A}; plain NUL string drawn via $B9CB.")
        for ptr in (0xFAD3, 0xFAE0, 0xFAEA, 0xFAF4, 0xFAFE):
            self._ui_xy(0, ptr, "password_level_clear", "Level-clear label; pointed to by slot table 00:FB08; drawn via $B9EA.")
        slot_map_fb08 = self._slots_for_table(0, 0xFB08, 5)
        slot_map_fb4d = self._slots_for_table(0, 0xFB4D, 5)
        combined_slots = {}
        for m in (slot_map_fb08, slot_map_fb4d):
            for k, v in m.items():
                combined_slots.setdefault(k, []).extend(v)
        for ptr in (0xFB12, 0xFB1E, 0xFB2B, 0xFB36, 0xFB41):
            self._ui_xy(0, ptr, "password_screen", "Displayed password; pointed to by slot table 00:FB4D; drawn via $B9EA.")
        for e in self.docs["bank00_ui.json"]:
            if e["id"] == "ui_00_828E":
                continue
            bank, addr = parse_addr(e["ptr"])
            if bank == 0 and addr in combined_slots:
                e["slots"] = combined_slots[addr]

        # 00:FBF8-FC22 world-clear rabbit speech
        for ptr in (0xFBF8, 0xFC04):
            self._ui_xy(0, ptr, "world_clear_speech", "World-clear rabbit speech; drawn via $B9EA.")
        self._ui_cstr(0, 0xFC0E, "world_clear_speech", "World-clear rabbit speech inline particle; plain NUL string drawn via $B9CB.")
        for ptr in (0xFC10, 0xFC19):
            self._ui_xy(0, ptr, "world_clear_speech", "World-clear rabbit speech; drawn via $B9EA.")

    def _slots_for_table(self, bank, table_addr, n):
        out = {}
        for i in range(n):
            slot = table_addr + i * 2
            target = read_u16(self.rom, bank, slot)
            out.setdefault(target, []).append(fmt(bank, slot))
        return out

    # ---- all data ----
    def extract(self):
        self.extract_bank1c()
        self.extract_ui()
        docs = {}
        metas = {
            "bank1c_match.json": {
                "bank": "1C",
                "source_ranges": ["1C:8000-1C:F3A0"],
                "format": "Pointer target holds two consecutive NUL-terminated lines (line 1, line 2).",
                "unique_blocks": len(self.docs["bank1c_match.json"]),
                "pointer_slots": sum(len(e["slots"]) for e in self.docs["bank1c_match.json"]),
            },
            "bank1c_intros.json": {
                "bank": "1C",
                "pointer_table": "00:C476-00:C4B1",
                "format": "NUL-terminated lines terminated by an empty line (extra NUL); 3 lines per page.",
                "blocks": len(self.docs["bank1c_intros.json"]),
                "lines": sum(e["lines"] for e in self.docs["bank1c_intros.json"]),
            },
            "bank1c_orphans.json": {
                "bank": "1C",
                "format": "Two consecutive NUL-terminated lines, unreachable from active count bytes.",
                "blocks": len(self.docs["bank1c_orphans.json"]),
            },
            "bank00_ui.json": {
                "bank": "00",
                "format": "UI/menu/prompt strings; xy_cstr records have a 2-byte (X,Y) prefix consumed by $B9EA.",
                "entries": len(self.docs["bank00_ui.json"]),
            },
        }
        for name in DOC_FILES:
            docs[name] = {"meta": metas[name], "entries": self.docs[name]}
        self.spans.sort(key=lambda s: (parse_addr(s["addr"]), s["len"]))
        nontext = {
            "about": "Non-string byte spans inside the declared text ranges (pointer tables, data tables, embedded code, pad) "
                     "and the text-related tile-keyboard glyph-index table. Coverage check requires every byte of each "
                     "declared range to be covered exactly once by an extracted entry record and/or a span here.",
            "declared_ranges": [{"start": a, "end": b} for a, b in TEXT_RANGES],
            "spans": self.spans,
        }
        return docs, nontext


def extract_all(rom, table):
    return Extractor(rom, table).extract()


def read_inputs():
    rom = ROM_PATH.read_bytes()
    table = Table.load(TBL_PATH)
    return rom, table


def write_json(path, doc):
    path.write_text(json.dumps(doc, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")


def cmd_dump(out_dir, force):
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    rom, table = read_inputs()
    docs, nontext = extract_all(rom, table)
    existing = {}
    targets = list(docs) + [NONEXT_FILE]
    for name in targets:
        p = out_dir / name
        if p.exists():
            if not force:
                sys.exit(f"{p} exists; refusing to overwrite without --force (dump never clobbers English)")
            try:
                old = json.loads(p.read_text(encoding="utf-8"))
                old_entries = old.get("entries", []) if isinstance(old, dict) else old
                existing[name] = {
                    e["id"]: {k: e[k] for k in ("en", "xy_en", "status") if k in e}
                    for e in old_entries if isinstance(e, dict) and "id" in e
                }
            except Exception:
                existing[name] = {}
    for name, doc in docs.items():
        for e in doc["entries"]:
            saved = existing.get(name, {}).get(e["id"])
            if saved:
                if saved.get("en"):
                    e["en"] = saved["en"]
                if "xy_en" in saved:
                    e["xy_en"] = saved["xy_en"]
                if saved.get("status"):
                    e["status"] = saved["status"]
        write_json(out_dir / name, doc)
    write_json(out_dir / NONEXT_FILE, nontext)
    total = sum(len(d["entries"]) for d in docs.values())
    print(f"wrote {len(docs) + 1} files, {total} entries to {out_dir}")


def load_docs(out_dir):
    out_dir = Path(out_dir)
    docs = {}
    for name in DOC_FILES:
        docs[name] = json.loads((out_dir / name).read_text(encoding="utf-8"))
    nontext = json.loads((out_dir / NONEXT_FILE).read_text(encoding="utf-8"))
    return docs, nontext


def _entry_raw(rom, table, e):
    """Return reconstructed original record bytes and text segments for one entry."""
    bank, ptr = parse_addr(e["ptr"])
    kind = e["kind"]
    texts = e["jp"].split("\n")
    if e["lines"] != len(texts):
        raise ValueError(f"{e['id']}: lines={e['lines']} but jp has {len(texts)} lines")
    if kind == "cstr":
        raw = b"".join(table.encode(t) + b"\x00" for t in texts)
        text_start_off = fo(bank, ptr)
    elif kind == "xy_cstr":
        raw = bytes(e["xy"]) + b"".join(table.encode(t) + b"\x00" for t in texts)
        text_start_off = fo(bank, ptr + 2)
    elif kind == "lines":
        raw = b"".join(table.encode(t) + b"\x00" for t in texts)
        text_start_off = fo(bank, ptr)
    elif kind == "intro":
        raw = b"".join(table.encode(t) + b"\x00" for t in texts) + b"\x00"
        text_start_off = fo(bank, ptr)
    else:
        raise ValueError(f"{e['id']}: unknown kind {kind!r}")
    if len(raw) != e["len"]:
        raise ValueError(f"{e['id']}: reconstructed {len(raw)} bytes, JSON len {e['len']}")
    orig = rom[fo(bank, ptr):fo(bank, ptr) + e["len"]]
    if raw != orig:
        raise ValueError(f"{e['id']}: reconstructed bytes differ from original ROM at {e['ptr']}")
    return raw, text_start_off, texts, bank


def verify_roundtrip(rom, table, docs):
    """encode(decode(bytes)) == bytes for every string in every extracted record."""
    count = 0
    for name, doc in docs.items():
        for e in doc["entries"]:
            raw, text_off, texts, bank = _entry_raw(rom, table, e)
            # Walk each NUL-terminated text line through the codec and back.
            pos = text_off
            for text in texts:
                got, used = table.decode(rom, pos)
                if got != text + END:
                    raise ValueError(f"{e['id']}: decode at {fmt(bank, 0x8000 + pos % 0x8000)} gave {got!r}, want {text + END!r}")
                enc = table.encode(got)
                if enc != rom[pos:pos + used]:
                    raise ValueError(f"{e['id']}: encode(decode(bytes)) differs at {text!r}")
                pos += used
                count += 1
            if e["kind"] == "xy_cstr":
                if bytes(e["xy"]) != rom[fo(bank, parse_addr(e["ptr"])[1]):fo(bank, parse_addr(e["ptr"])[1]) + 2]:
                    raise ValueError(f"{e['id']}: xy prefix mismatch")
            if e["kind"] == "intro":
                if rom[pos] != 0:
                    raise ValueError(f"{e['id']}: missing extra NUL terminator")
                pos += 1
            if pos != fo(bank, parse_addr(e["ptr"])[1]) + e["len"]:
                raise ValueError(f"{e['id']}: decoded bytes end at {pos}, record ends later")
    return count


def declared_ranges():
    return [(parse_addr(a), parse_addr(b)) for a, b in TEXT_RANGES]


def verify_coverage(docs, nontext):
    """Every byte of every declared range is covered exactly once (entry record or nontext span)."""
    spans = []
    for name, doc in docs.items():
        for e in doc["entries"]:
            b, a = parse_addr(e["ptr"])
            spans.append((b, a, a + e["len"] - 1, "entry", e["id"]))
    for s in nontext["spans"]:
        b, a = parse_addr(s["addr"])
        spans.append((b, a, a + s["len"] - 1, "nontext", s["id"]))
    problems = []
    total_bytes = 0
    for (bank, start), (bank2, end) in declared_ranges():
        if bank != bank2 or start > end:
            problems.append(f"bad declared range {fmt(bank, start)}-{fmt(bank2, end)}")
            continue
        length = end - start + 1
        total_bytes += length
        cov = [0] * length
        owners = [None] * length
        for b, a, z, typ, sid in spans:
            if b != bank or z < start or a > end:
                continue
            lo, hi = max(a, start), min(z, end)
            for addr in range(lo, hi + 1):
                i = addr - start
                if cov[i] == 0:
                    owners[i] = (typ, sid)
                cov[i] += 1
        gaps = []
        i = 0
        while i < length:
            if cov[i] == 0:
                j = i
                while j < length and cov[j] == 0:
                    j += 1
                gaps.append(f"{fmt(bank, start + i)}-{fmt(bank, start + j - 1)} ({j - i}B)")
                i = j
            else:
                i += 1
        overlaps = []
        i = 0
        while i < length:
            if cov[i] > 1:
                j = i
                while j < length and cov[j] > 1:
                    j += 1
                overlaps.append(f"{fmt(bank, start + i)}-{fmt(bank, start + j - 1)} ({j - i}B x{cov[i]})")
                i = j
            else:
                i += 1
        if gaps:
            problems.append(f"gaps in {fmt(bank, start)}-{fmt(bank2, end)}: " + ", ".join(gaps[:8]))
        if overlaps:
            problems.append(f"overlaps in {fmt(bank, start)}-{fmt(bank2, end)}: " + ", ".join(overlaps[:8]))
    if problems:
        raise ValueError("coverage failed:\n  " + "\n  ".join(problems))
    return total_bytes


def verify_docs(docs, fresh):
    """Checked-in jp/addr/kind/ptr/lines/slots must match fresh extraction (en/max/status/notes/box may evolve)."""
    issues = []
    for name in DOC_FILES:
        old = {e["id"]: e for e in docs[name]["entries"]}
        new = {e["id"]: e for e in fresh[name]["entries"]}
        if set(old) != set(new):
            issues.append(f"{name}: ids differ: only old {sorted(set(old)-set(new))[:5]}, only new {sorted(set(new)-set(old))[:5]}")
        for id_ in sorted(set(old) & set(new)):
            a, b = old[id_], new[id_]
            for k in ("kind", "ptr", "addr", "lines", "len", "jp", "slots"):
                if a.get(k) != b.get(k):
                    issues.append(f"{id_}: {k} differs between script JSON and fresh extraction")
    if issues:
        raise ValueError("script JSON out of sync with ROM:\n  " + "\n  ".join(issues[:20]))


def cmd_check(out_dir):
    out_dir = Path(out_dir)
    rom, table = read_inputs()
    docs = {name: json.loads((out_dir / name).read_text(encoding="utf-8")) for name in DOC_FILES}
    nontext = json.loads((out_dir / NONEXT_FILE).read_text(encoding="utf-8"))
    fresh, fresh_nontext = extract_all(rom, table)
    verify_docs(docs, fresh)
    # nontext spans must match the generated registry too
    gen = [(s["addr"], s["len"], s["kind"]) for s in fresh_nontext["spans"]]
    have = [(s["addr"], s["len"], s["kind"]) for s in nontext["spans"]]
    if gen != have:
        raise ValueError("script/nontext.json spans differ from generated spans")
    nlines = verify_roundtrip(rom, table, docs)
    nbytes = verify_coverage(docs, nontext)
    total_entries = sum(len(d["entries"]) for d in docs.values())
    print(f"ok: {total_entries} entries, {nlines} strings roundtrip, {len(nontext['spans'])} non-string spans, {nbytes} declared range bytes covered")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    d = sub.add_parser("dump")
    d.add_argument("--outdir", default=str(SCRIPT_DIR))
    d.add_argument("--force", action="store_true")
    c = sub.add_parser("check")
    c.add_argument("--outdir", default=str(SCRIPT_DIR))
    a = ap.parse_args(argv)
    try:
        if a.cmd == "dump":
            cmd_dump(a.outdir, a.force)
        else:
            cmd_check(a.outdir)
    except Exception as ex:
        print(f"error: {ex}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
