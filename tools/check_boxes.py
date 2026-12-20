"""Export script text to work/qa/boxes_text.tsv, run the skill's boxes.py width gate,
and enforce measured VWF pixel budgets against fonts/vwf_en_widths.tsv.

    python -X utf8 tools/check_boxes.py [--widest N]
"""
import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from skill import SKILL  # noqa: E402

SCRIPT_FILES = (
    "bank1c_match.json",
    "bank1c_intros.json",
    "bank1c_orphans.json",
    "bank00_ui.json",
)
BOXES_TSV = ROOT / "docs" / "boxes.tsv"
WIDTHS_TSV = ROOT / "fonts" / "vwf_en_widths.tsv"
TEXT_TSV = ROOT / "work" / "qa" / "boxes_text.tsv"

TOKEN_RE = re.compile(r"\{[A-Za-z0-9_]+\}")

# Extra positive $C8 letter-spacing applied by Bank $00 callers to match_status strings.
STATUS_EXTRA_PX = {
    "ui_00_8D10": 8,  # WINS!
    "ui_00_8D18": 8,  # DRAW
    "ui_00_8D1F": 8,  # GAME
    "ui_00_8D3C": 2,  # TIMEUP!
    "ui_00_8D46": 0,  # BLACK
    "ui_00_8D4E": 0,  # WHITE
    "ui_00_8D56": 5,  # PASS
}

# Multi-segment strings drawn consecutively on one screen row (with worst-case runtime variables).
COMBINED_ROWS = [
    ("hint_count_row", "match_box", ["ui_00_9452", "10", "ui_00_945B"]),
    ("push_a_row_1", "match_box", ["ui_00_9423", "ui_00_942A", "ui_00_942C"]),
    ("push_a_row_2", "match_box", ["ui_00_9433", "ui_00_943A", "ui_00_943C"]),
    ("setup_footer_row", "setup_menu_line", ["ui_00_C892", "ui_00_C896"]),
    ("two_player_push_row", "two_player_notice", ["ui_00_CFE0", "ui_00_CFE7", "ui_00_CFE9"]),
    ("password_start_row", "password_screen", ["ui_00_FAC6", "ui_00_FACA"]),
    ("world_clear_lvl_row", "world_clear_speech", ["ui_00_FC04", "4", "ui_00_FC0E"]),
]


def load_widths(path=WIDTHS_TSV):
    w = {}
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        ch, sep, val = line.partition("\t")
        if sep and val.strip():
            w[ch] = int(val)
    return w


def load_boxes(path=BOXES_TSV):
    boxes = {}
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        if not line.strip() or line.startswith("#"):
            continue
        cols = line.split("\t")
        boxes[cols[0]] = (cols[1], int(cols[2]), cols[3])
    return boxes


def measure_px(line, widths, extra=0):
    """Measure pixel width of a single decoded line (counting {A} etc. as whole tokens)."""
    total = 0
    i = 0
    big = max(widths.values(), default=8)
    while i < len(line):
        m = TOKEN_RE.match(line, i)
        if m:
            tok = m.group(0)
            total += widths.get(tok, big) + max(0, extra)
            i = m.end()
        else:
            total += widths.get(line[i], big) + max(0, extra)
            i += 1
    return total


def export_text_tsv(lang="en"):
    entries = []
    by_id = {}
    for fname in SCRIPT_FILES:
        doc = json.loads((ROOT / "script" / fname).read_text(encoding="utf-8"))
        for e in doc["entries"]:
            entries.append(e)
            by_id[e["id"]] = e

    TEXT_TSV.parent.mkdir(parents=True, exist_ok=True)
    lines = []
    for e in entries:
        jp = e["jp"].replace("\n", "\\n")
        en = e.get(lang, "").replace("\n", "\\n")
        lines.append(f"{e['id']}\t{e['box']}\t{jp}\t{en}")
    TEXT_TSV.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    return entries, by_id


def check_px_limits(entries, by_id, boxes, widths, lang="en"):
    errors = []
    for e in entries:
        en = e.get(lang, "")
        if not en:
            continue
        group = e["box"]
        if group not in boxes:
            continue
        wrap, lim, _ = boxes[group]
        if wrap != "px":
            continue
        extra = STATUS_EXTRA_PX.get(e["id"], 0)
        for idx, line in enumerate(en.split("\n"), 1):
            px = measure_px(line, widths, extra=extra)
            if px > lim:
                errors.append(f"{e['id']} ({group} L{idx}): {px}px > {lim}px: {line!r}")

    # Check multi-segment combined rows once all their translated segments exist
    for label, group, parts in COMBINED_ROWS:
        if group not in boxes:
            continue
        _, lim, _ = boxes[group]
        segs = []
        any_en = False
        for p in parts:
            if p in by_id:
                txt = by_id[p].get(lang, "")
                if txt:
                    any_en = True
                segs.append(txt)
            else:
                segs.append(p)
        if not any_en or any(p in by_id and not by_id[p].get(lang, "") for p in parts):
            continue
        joined = "".join(segs)
        px = measure_px(joined, widths)
        if px > lim:
            errors.append(f"{label} ({group}): {px}px > {lim}px: {joined!r}")
    return errors


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--lang", default="en")
    ap.add_argument("--widest", type=int, default=0, help="forward --widest N to boxes.py")
    a = ap.parse_args(argv)

    entries, by_id = export_text_tsv(a.lang)
    cmd = [
        sys.executable, "-X", "utf8", str(Path(SKILL) / "scripts" / "boxes.py"),
        str(TEXT_TSV), str(BOXES_TSV), "--root", str(ROOT),
    ]
    if a.widest:
        cmd += ["--widest", str(a.widest), "--widths", str(WIDTHS_TSV)]
        return subprocess.call(cmd, cwd=str(ROOT))

    rc = subprocess.call(cmd, cwd=str(ROOT))
    boxes = load_boxes()
    widths = load_widths()
    px_errs = check_px_limits(entries, by_id, boxes, widths, a.lang)
    for err in px_errs:
        print("px overflow:", err)
    if px_errs:
        print(f"px lint: {len(px_errs)} overflows")
        return 1
    print(f"px lint: 0 overflows ({len(boxes)} measured groups, {len(entries)} entries)")
    return rc


if __name__ == "__main__":
    sys.exit(main())
