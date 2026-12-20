"""Build build/othello_world_en.sfc from the clean dump (checked against rom.sha1 first).

Usage:
    python -X utf8 build.py                      # auto (marker in Phase 5, translated once en exists)
    python -X utf8 build.py --marker             # force Phase 5 marker build
    python -X utf8 build.py --identity           # identity copy-through (Phase 3)
    python -X utf8 build.py --override ID=text   # override specific entry (repeatable; \\n = newline)
"""
import argparse
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(ROOT, "rom", "Othello World (Japan).sfc")
OUT = os.path.join(ROOT, "build", "othello_world_en.sfc")
WRITES = os.path.join(ROOT, "build", "writes.txt")
STRINGS = os.path.join(ROOT, "build", "strings.tsv")
TEXT_EXPORT = os.path.join(ROOT, "build", "text.tsv")
sys.path.insert(0, os.path.join(ROOT, "tools"))


def parse_overrides(items):
    out = {}
    for item in items or []:
        eid, sep, text = item.partition("=")
        if not sep:
            sys.exit(f"bad --override {item!r}, want ID=text")
        out[eid] = text.replace("\\n", "\n")
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--marker", action="store_true", help="build Phase 5 marker ROM")
    ap.add_argument("--identity", action="store_true", help="build identity copy-through ROM (no patch)")
    ap.add_argument("--lang", default="en", help="target language code (default: en)")
    ap.add_argument("--override", action="append", help="override single entry: ID=text (\\n for newline)")
    ap.add_argument("--out", default=OUT, help="output ROM path")
    a = ap.parse_args(argv)

    if subprocess.call([sys.executable, "-X", "utf8", os.path.join(ROOT, "tools", "check_rom.py")], cwd=ROOT):
        sys.exit("rom check failed")

    # Delete stale output first so a failed build can never leave an old ROM behind.
    if os.path.exists(a.out):
        os.remove(a.out)

    import rombuild

    orig = open(SRC, "rb").read()
    rom = rombuild.build(orig)
    if a.identity:
        mode = "identity"
    else:
        import insert

        mode_req = "marker" if a.marker else "auto"
        rom, mode = insert.apply_patch(
            rom,
            mode=mode_req,
            lang=a.lang,
            overrides=parse_overrides(a.override),
            writes_path=WRITES,
            gfx_out_dir=os.path.join(ROOT, "build", "gfx"),
            strings_path=STRINGS,
            text_export_path=TEXT_EXPORT,
        )

    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    open(a.out, "wb").write(rom)
    print(f"built {a.out} (mode={mode}, {len(rom):,} bytes)")


if __name__ == "__main__":
    main()
