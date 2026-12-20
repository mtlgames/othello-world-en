"""Verify inkbox.py centering across all centred banners, match status overlays, and password reveal frames."""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from skill import SKILL  # noqa: E402

INKBOX = str(Path(SKILL) / "scripts" / "inkbox.py")
COVER = ROOT / "work" / "qa" / "cover"

CASES = [
    # All 5 world map realm labels (banner inner X=156..234, Y=180..207)
    ("world_map_w1", "world_map_w1/final.png", ["156,180,79,28"], ["--ink", "248,248,248", "--diff", "40", "--tol", "2"]),
    ("world_map_w2", "world_map_w2/final.png", ["156,180,79,28"], ["--ink", "248,248,248", "--diff", "40", "--tol", "2"]),
    ("world_map_w3", "world_map_w3/final.png", ["156,180,79,28"], ["--ink", "248,248,248", "--diff", "40", "--tol", "2"]),
    ("world_map_w4", "world_map_w4/final.png", ["156,180,79,28"], ["--ink", "248,248,248", "--diff", "40", "--tol", "2"]),
    ("world_map_w5", "world_map_w5/final.png", ["156,180,79,28"], ["--ink", "248,248,248", "--diff", "40", "--tol", "2"]),
    # Match status overlays (board inner X=40..135, Y=80..127)
    ("match_draw", "match_draw/final.png", ["40,80,96,48"], ["--ink", "248,248,248", "--diff", "60", "--tol", "2"]),
    ("match_timeup", "match_timeup/final.png", ["40,80,96,48"], ["--ink", "248,248,248", "--diff", "60", "--tol", "2"]),
    ("match_pass", "match_pass/final.png", ["40,80,96,48"], ["--ink", "248,248,248", "--diff", "60", "--tol", "2"]),
    ("match_pass_white", "match_pass_white/final.png", ["40,80,96,48"], ["--ink", "248,248,248", "--diff", "60", "--tol", "2"]),
    ("match_win", "match_win/final.png", ["40,80,96,48"], ["--ink", "248,248,248", "--diff", "60", "--tol", "2"]),
    ("stress_wwww_win", "stress_wwww_win/final.png", ["40,80,96,48"], ["--ink", "248,248,248", "--diff", "60", "--tol", "2"]),
    ("stress_a_win", "stress_a_win/final.png", ["40,80,96,48"], ["--ink", "248,248,248", "--diff", "60", "--tol", "2"]),
    # All 5 password reveal screens (gold frame inner X=72..175)
    ("pw_0", "password_reveal_0/final.png",
     ["72,56,104,16", "72,82,104,16", "72,98,104,16", "72,120,104,16", "72,136,104,16", "72,158,104,16"],
     ["--ink", "248,248,248", "--diff", "60", "--tol", "2"]),
    ("pw_1", "password_reveal_1/final.png", ["72,56,104,16", "72,136,104,16"], ["--ink", "248,248,248", "--diff", "60", "--tol", "2"]),
    ("pw_2", "password_reveal_2/final.png", ["72,56,104,16", "72,136,104,16"], ["--ink", "248,248,248", "--diff", "60", "--tol", "2"]),
    ("pw_3", "password_reveal_3/final.png", ["72,56,104,16", "72,136,104,16"], ["--ink", "248,248,248", "--diff", "60", "--tol", "2"]),
    ("pw_4", "password_reveal_4/final.png", ["72,56,104,16", "72,136,104,16"], ["--ink", "248,248,248", "--diff", "60", "--tol", "2"]),
    ("stress_a_pw", "stress_a_pw/final.png", ["72,98,104,16"], ["--ink", "248,248,248", "--diff", "60", "--tol", "2"]),
    ("stress_wwww_pw", "stress_wwww_pw/final.png", ["72,98,104,16"], ["--ink", "248,248,248", "--diff", "60", "--tol", "2"]),
]


def main():
    failed = 0
    for label, rel, rects, extra in CASES:
        png = COVER / rel
        if not png.exists():
            print(f"MISSING {label}: {png}")
            failed += 1
            continue
        r = subprocess.run([sys.executable, "-X", "utf8", INKBOX, str(png), *rects, *extra],
                           capture_output=True, text=True)
        if r.returncode != 0:
            failed += 1
            print(f"FAIL {label}: {(r.stdout + r.stderr).strip()}")
    if failed:
        print(f"inkbox: {failed}/{len(CASES)} failed")
        return 1
    print(f"inkbox: {len(CASES)}/{len(CASES)} centred boxes ok (<= 2 px)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
