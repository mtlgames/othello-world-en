"""Phase 4 extract tests: roundtrip through tbl/jp.tbl and full text-range coverage."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import extract  # noqa: E402
from tbl import Table  # noqa: E402

SCRIPT = ROOT / "script"
F_MATCH = "bank1c_match.json"
F_INTROS = "bank1c_intros.json"
F_ORPHANS = "bank1c_orphans.json"
F_UI = "bank00_ui.json"


def inputs():
    rom, table = extract.read_inputs()
    return rom, table


def loaded():
    docs, nontext = extract.load_docs(SCRIPT)
    entries = [e for doc in docs.values() for e in doc["entries"]]
    return docs, entries, nontext


def test_extracted_json_matches_original_rom():
    rom, table = inputs()
    docs, entries, nontext = loaded()
    fresh, fresh_nontext = extract.extract_all(rom, table)
    extract.verify_docs(docs, fresh)
    assert nontext["spans"] == fresh_nontext["spans"]
    assert len(docs[F_MATCH]["entries"]) == 1206
    assert sum(len(e["slots"]) for e in docs[F_MATCH]["entries"]) == 1207
    assert sum(len(e["refs"]) for e in docs[F_MATCH]["entries"]) == 1207
    assert any(len(e["slots"]) == 2 for e in docs[F_MATCH]["entries"])
    assert len(docs[F_INTROS]["entries"]) == 20
    assert sum(len(e["jp"].split("\n")) for e in docs[F_INTROS]["entries"]) == 360
    assert len(docs[F_ORPHANS]["entries"]) == 2
    assert len(docs[F_UI]["entries"]) == 102
    assert len(entries) == 1330


def test_expected_ui_and_orphan_texts():
    docs, entries, nontext = loaded()
    orphans = {e["id"]: e for e in docs[F_ORPHANS]["entries"]}
    assert orphans["orphan_1C_8E6F"]["jp"] == "ハイハイ わかりました\n    おすきにどうぞ"
    assert orphans["orphan_1C_8E6F"]["slots"] == ["1C:9DD3"]
    assert orphans["orphan_1C_F143"]["jp"] == "おまえも もう\n    いちにんまえだ"
    assert orphans["orphan_1C_F143"]["slots"] == []
    ui = {e["id"]: e for e in docs[F_UI]["entries"]}
    assert ui["ui_00_828E"]["jp"] == "あなた"
    assert ui["ui_00_97CB"]["jp"] == "アリス"
    assert ui["ui_00_8D10"]["jp"] == "WINS!"
    assert ui["ui_00_8D10"]["xy"] == [48, 112]
    assert ui["ui_00_9452"]["jp"] == "ヒントはあと"
    assert ui["ui_00_945B"]["jp"] == "回使えます"
    assert ui["ui_00_9475"]["jp"] == "ちょっとまってください"
    assert ui["ui_00_C896"]["jp"] == "で決定"
    assert ui["ui_00_FC0E"]["jp"] == "の"
    assert ui["ui_00_DE8F"]["slots"] == ["00:DE83"]
    assert ui["ui_00_FAD3"]["slots"] == ["00:FB08"]
    assert ui["ui_00_FB12"]["slots"] == ["00:FB55"]
    assert ui["ui_00_FB41"]["slots"] == ["00:FB4D"]
    # Leading spaces on the second orphan line are part of the text.
    assert orphans["orphan_1C_8E6F"]["jp"].split("\n")[1].startswith("    ")


def test_roundtrip_encode_decode_every_string():
    rom, table = inputs()
    docs, entries, nontext = loaded()
    n = extract.verify_roundtrip(rom, table, docs)
    assert n == 2878
    # Also directly decode and re-encode every original string byte sequence.
    for e in entries:
        bank, addr = extract.parse_addr(e["addr"])
        cur = addr
        for line in e["jp"].split("\n"):
            pos = extract.fo(bank, cur)
            text, used = table.decode(rom, pos)
            assert text[:-len("{end}")] == line
            assert table.encode(text) == rom[pos:pos + used]
            cur += used
        if e["kind"] == "intro":
            extra, used = table.decode(rom, extract.fo(bank, cur))
            assert extra == "{end}" and used == 1
    assert extract.NONEXT_FILE == "nontext.json"


def test_text_ranges_fully_covered_no_gaps_or_overlaps():
    rom, table = inputs()
    docs, entries, nontext = loaded()
    total = extract.verify_coverage(docs, nontext)
    assert total == 30963
    # Independently prove each declared byte is owned by exactly one record/span.
    covered = {}
    for e in entries:
        bank, ptr = extract.parse_addr(e["ptr"])
        start = extract.fo(bank, ptr)
        for i in range(start, start + e["len"]):
            assert i not in covered, f"overlap at {i:#x}: {covered[i]} / {e['id']}"
            covered[i] = e["id"]
    for s in nontext["spans"]:
        bank, addr = extract.parse_addr(s["addr"])
        start = extract.fo(bank, addr)
        for i in range(start, start + s["len"]):
            assert i not in covered, f"overlap at {i:#x}: {covered[i]} / {s['id']}"
            covered[i] = s["id"]
    for a, b in extract.TEXT_RANGES:
        b1, s = extract.parse_addr(a)
        b2, e = extract.parse_addr(b)
        assert b1 == b2
        for off in range(extract.fo(b1, s), extract.fo(b2, e) + 1):
            assert off in covered, f"gap at {b1:02X}:{0x8000 + off - b1 * 0x8000:04X}"
    assert len(covered) == total


def test_pointer_slots_point_to_their_entries():
    rom, table = inputs()
    docs, entries, nontext = loaded()
    for e in entries:
        bank, ptr_addr = extract.parse_addr(e["ptr"])
        for slot in e["slots"]:
            sb, sa = extract.parse_addr(slot)
            o = extract.fo(sb, sa)
            if e["kind"] == "intro":
                assert extract.read_u24(rom, o) == (bank << 16) | ptr_addr, (e["id"], slot)
            else:
                value = rom[o] | (rom[o + 1] << 8)
                assert sb == bank and value == ptr_addr, (e["id"], slot)


def test_nontext_registry_is_explicit_and_in_sync():
    rom, table = inputs()
    docs, entries, nontext = loaded()
    fresh, fresh_nontext = extract.extract_all(rom, table)
    assert nontext["spans"] == fresh_nontext["spans"]
    assert nontext["declared_ranges"] == [{"start": a, "end": b} for a, b in extract.TEXT_RANGES]
    by_kind = {}
    for s in nontext["spans"]:
        by_kind[s["kind"]] = by_kind.get(s["kind"], 0) + 1
    assert by_kind["category_table"] == 264
    assert by_kind["keyboard_table"] == 1
    assert by_kind["orphan_pointer"] == 1
    ranges = [(extract.fo(b, s), extract.fo(b, e) + 1) for b, s, e in
              [(int(a.split(":")[0], 16), int(a.split(":")[1], 16), int(b.split(":")[1], 16))
               for a, b in extract.TEXT_RANGES]]
    for s in nontext["spans"]:
        bank, addr = extract.parse_addr(s["addr"])
        o = extract.fo(bank, addr)
        assert s["len"] > 0
        assert any(lo <= o and o + s["len"] <= hi for lo, hi in ranges), s["id"]


def test_dump_refuses_without_force_and_preserves_english(tmp_path):
    out = tmp_path / "script"
    rom, table = inputs()
    assert extract.main(["dump", "--outdir", str(out)]) == 0
    p = out / F_UI
    doc = json.loads(p.read_text(encoding="utf-8"))
    doc["entries"][0]["en"] = "YOU"
    p.write_text(json.dumps(doc, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    # Existing files are refused without --force (SystemExit).
    try:
        extract.cmd_dump(out, False)
    except SystemExit:
        pass
    else:
        raise AssertionError("dump overwrote existing files without --force")
    assert json.loads(p.read_text(encoding="utf-8"))["entries"][0]["en"] == "YOU"
    # Forced refresh preserves en by id.
    extract.cmd_dump(out, True)
    assert json.loads(p.read_text(encoding="utf-8"))["entries"][0]["en"] == "YOU"
    extract.cmd_check(out)
