"""Phase 8 QA tour runner for Othello World (SNES).

Drives cold-boot Mesen runs via $SKILL/scripts/pool.py + emu.py + tools/debug/{warp,viewer}.lua,
logs text coverage via textcover.lua into work/qa/cover/, runs the matching JP reference tour
into work/qa/tour_jp/, and composes readable contact sheets + zoomed dialogue crops into
work/qa/tour/ for qa_gate.py + vqa.py visual QA.

Usage:
    python -X utf8 tools/tour.py [--jobs 4] [--en-only | --jp-only] [--only NAME ...]
"""
import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from skill import SKILL  # noqa: E402

sys.path.append(str(Path(SKILL) / "scripts"))
import pool  # noqa: E402
import sheet  # noqa: E402

EN_ROM = ROOT / "build" / "othello_world_en.sfc"
JP_ROM = ROOT / "rom" / "Othello World (Japan).sfc"
EMU_PY = Path(SKILL) / "scripts" / "emu.py"
TEXTCOVER_LUA = Path(SKILL) / "scripts" / "lua" / "probes" / "textcover.lua"
WARP_LUA = ROOT / "tools" / "debug" / "warp.lua"
VIEWER_LUA = ROOT / "tools" / "debug" / "viewer.lua"
STRINGS_TSV = ROOT / "build" / "strings.tsv"

COVER_RANGES = "00828E-008291,218000-28FFFF"
MATCH_COUNT = 1207
MATCH_BLOCK = 152  # 8 blocks cover 0..1206

# Crop rectangles on 256x239 SNES frames: (x, y, w, h)
INTRO_BOX_CROP = (144, 140, 104, 72)
MATCH_BOX_CROP = (8, 184, 160, 40)
OPP_PLATE_CROP = (180, 16, 68, 28)   # top-right opponent nameplate + disc icon
P1_PLATE_CROP = (180, 16, 68, 28)
P2_PLATE_CROP = (180, 44, 68, 28)


def sha1_file(path):
    h = hashlib.sha1()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()[:16]


def load_scenes_tsv():
    out = {}
    for ln in (ROOT / "tools" / "debug" / "scenes.tsv").read_text(encoding="utf-8").splitlines():
        s = ln.strip()
        if not s or s.startswith("#"):
            continue
        parts = s.split("\t")
        out[parts[0]] = int(parts[2]) if len(parts) > 2 else 600
    return out


# Extra jobs beyond scenes.tsv (world map all 5 realms, all 22 opponents, all 5 passwords,
# white pass, full scrolls, stress cases, keyboard select lock).
def build_jobs(scenes_frames):
    """Return list of job dicts: {name, kind, scene, frames, vars, shot_every, jp, cost}."""
    jobs = []

    def add_scene(name, scene=None, frames=None, vars_=None, shot_every=None, jp=True, cost=1):
        sc = scene or name
        fr = frames if frames is not None else scenes_frames.get(sc, 600)
        jobs.append({
            "name": name,
            "kind": "warp",
            "scene": sc,
            "frames": fr,
            "vars": dict(vars_ or {}),
            "shot_every": shot_every,
            "jp": jp,
            "cost": cost,
        })

    # 1. Boot & title
    add_scene("boot_logo")
    add_scene("title")
    add_scene("title_menu")

    # 2. Scrolling crawls & credits (full scrolls)
    add_scene("opening_crawl_full", scene="opening_crawl", frames=3400, shot_every=340, cost=6)
    add_scene("sanctuary_crawl_full", scene="sanctuary_crawl", frames=3600, shot_every=360, cost=6)
    add_scene("ending_crawl_full", scene="ending_crawl", frames=2800, shot_every=280, cost=5)
    add_scene("ending_credits_full", scene="ending_credits", frames=5400, shot_every=320, cost=9)

    # 3. Rabbit intro & setup menus (all 5 BG2 streams)
    for sc in (
        "intro_spiral", "rabbit_intro_q1", "rabbit_intro_color",
        "rabbit_intro_timelimit", "rabbit_intro_limit_min", "rabbit_intro_help",
    ):
        add_scene(sc)

    # 4. Keyboard & prompts
    for sc in ("name_entry_prompt", "name_entry", "password_entry_prompt", "password_entry", "password_wrong"):
        add_scene(sc)
    add_scene("keyboard_select_check", frames=360, jp=False)

    # 5. World map: all 5 realms (Graphics row 5)
    for w in range(1, 6):
        add_scene(f"world_map_w{w}", scene="world_map", frames=400, vars_={"WORLD_OVERRIDE": w})

    # Opponent select & pre-match menus
    for sc in (
        "opp_select_w1", "opp_select_w2", "opp_select_w3", "opp_select_w4",
        "opp_intro", "opp_confirm", "opp_color", "opp_timelimit", "opp_timelimit_min", "opp_timelimit_w4",
    ):
        add_scene(sc)

    # 6. Matches across ALL 22 opponents + 2-player (all 24 redrawn nameplates!)
    add_scene("match_w0_o0", scene="match_rabbit", frames=320)
    for w in range(1, 5):
        for o in range(5):
            add_scene(f"match_w{w}_o{o}", scene=f"match_w{w}", frames=320, vars_={"OPP_OVERRIDE": o})
    add_scene("match_w5_o0", scene="match_tamenori", frames=320)
    add_scene("two_player_notice")
    add_scene("two_player_match")

    # 7. Match flow events
    for sc in (
        "match_hint", "match_no_hints", "match_pass", "match_pass_white",
        "match_win", "match_lose", "match_draw", "match_timeup",
        "match_rabbit_tutorial", "match_rabbit_win", "match_rabbit_lose",
        "sanctuary_orb_choice",
    ):
        fr = 500 if sc == "match_pass_white" else None
        add_scene(sc, frames=fr, cost=2)

    # 8. World clear, all 5 password reveals & transitions
    add_scene("world_clear_rabbit")
    for lvl in range(5):
        add_scene(f"password_reveal_{lvl}", frames=500)
    for sc in ("trans_w1_w2", "trans_w2_w3", "trans_w3_w4", "sanctuary_password_4"):
        add_scene(sc, cost=3)

    # 9. Stress cases (EN only: widest name WWWW, 1-char name A, hints=1, hints=9)
    add_scene("stress_wwww_match", scene="match_w4", frames=320,
              vars_={"OPP_OVERRIDE": 4, "PLAYER_NAME": "WWWW"}, jp=False)
    add_scene("stress_wwww_pw", scene="password_reveal_3", frames=500,
              vars_={"PLAYER_NAME": "WWWW"}, jp=False)
    add_scene("stress_wwww_win", scene="match_win", frames=950,
              vars_={"PLAYER_NAME": "WWWW"}, jp=False, cost=2)
    add_scene("stress_a_match", scene="match_w1", frames=320,
              vars_={"OPP_OVERRIDE": 0, "PLAYER_NAME": "A"}, jp=False)
    add_scene("stress_a_pw", scene="password_reveal_0", frames=500,
              vars_={"PLAYER_NAME": "A"}, jp=False)
    add_scene("stress_a_win", scene="match_win", frames=950,
              vars_={"PLAYER_NAME": "A"}, jp=False, cost=2)
    add_scene("stress_hint_1", scene="match_hint", frames=550,
              vars_={"HINT_COUNT": 1}, jp=False)
    add_scene("stress_hint_9", scene="match_hint", frames=550,
              vars_={"HINT_COUNT": 9}, jp=False)
    add_scene("match_rabbit_tutorial_full", frames=1500, jp=False, cost=3)
    add_scene("match_rabbit_win_full", frames=1500, jp=False, cost=3)
    add_scene("stress_pw_all", frames=2200, jp=False, cost=3)

    # 10. String viewer: all 20 opponent intros (EN only, logs TEXT for textcover.py)
    jobs.append({
        "name": "viewer_intros",
        "kind": "viewer",
        "mode": "intro",
        "start": 0,
        "end": 19,
        "frames": 5000,
        "jp": False,
        "cost": 8,
    })

    # 11. String viewer: all 1,206 match dialogue variants in 8 blocks (EN only)
    for b in range(0, MATCH_COUNT, MATCH_BLOCK):
        e = min(b + MATCH_BLOCK - 1, MATCH_COUNT - 1)
        jobs.append({
            "name": f"viewer_match_{b:04d}_{e:04d}",
            "kind": "viewer",
            "mode": "match",
            "start": b,
            "end": e,
            "frames": 5000,
            "jp": False,
            "cost": 7,
        })

    return jobs


def format_var(k, v):
    if isinstance(v, str):
        return f"{k}='{v}'"
    return f"{k}={v}"


def run_job(job, rom_path, run_root, is_en):
    out_dir = run_root / job["name"]
    out_dir.mkdir(parents=True, exist_ok=True)
    # Remove stale PNGs so sheet assembly only sees fresh frames
    for p in out_dir.glob("*.png"):
        p.unlink()

    cmd = [
        sys.executable, "-X", "utf8", str(EMU_PY), str(rom_path),
        "--out", str(out_dir),
        "--frames", str(job["frames"]),
    ]
    if job["kind"] == "warp":
        cmd += ["--script", str(WARP_LUA), "--var", f"SCENE='{job['scene']}'"]
        for k, v in job["vars"].items():
            cmd += ["--var", format_var(k, v)]
        if is_en:
            cmd += ["--script", str(TEXTCOVER_LUA), "--var", f"RANGES='{COVER_RANGES}'"]
        if job["shot_every"]:
            cmd += ["--shot-every", str(job["shot_every"])]
    elif job["kind"] == "viewer":
        cmd += [
            "--script", str(VIEWER_LUA),
            "--var", f"MODE='{job['mode']}'",
            "--var", f"START_ID={job['start']}",
            "--var", f"END_ID={job['end']}",
        ]
    else:
        raise ValueError(job["kind"])

    log_file = out_dir / "emu_stdout.log"
    timeout = max(120, int(job["frames"] * 0.08) + 90)
    rc = pool.run_cmd(cmd, log_file, timeout=timeout)
    if rc == 0 and is_en and STRINGS_TSV.exists():
        shutil.copy2(STRINGS_TSV, out_dir / "strings.tsv")
    return rc


def shot_of(run_root, name):
    p = run_root / name / "final.png"
    assert p.exists(), f"missing {p}"
    return p


def is_mostly_black(path):
    im = Image.open(path).convert("RGB")
    px = list(im.getdata())
    lit = sum(1 for r, g, b in px[::16] if r > 12 or g > 12 or b > 12)
    return lit < 40


def scroll_frames(run_root, name):
    """Collect deduplicated non-black frames from a scroll run (f*.png + final.png)."""
    d = run_root / name
    files = sorted(d.glob("f*.png"))
    fin = d / "final.png"
    if fin.exists():
        files.append(fin)
    out = []
    last_h = None
    for f in files:
        if is_mostly_black(f):
            continue
        h = hashlib.sha1(f.read_bytes()).hexdigest()
        if h != last_h:
            out.append(f)
            last_h = h
    return out or ([fin] if fin.exists() else [])


def make_grid(images_with_labels, out_path, cols=3, zoom=1, crop=None, pad=4, bg=(24, 24, 28)):
    """Build a crisp nearest-neighbor contact sheet from [(path_or_Image, label), ...]."""
    tiles = []
    for src, label in images_with_labels:
        im = Image.open(src).convert("RGB") if not isinstance(src, Image.Image) else src.convert("RGB")
        if crop is not None:
            x, y, w, h = crop
            im = im.crop((x, y, x + w, y + h))
        if zoom > 1:
            im = im.resize((im.width * zoom, im.height * zoom), Image.NEAREST)
        tiles.append((im, label))
    assert tiles, f"empty grid for {out_path}"
    tw = max(im.width for im, _ in tiles)
    th = max(im.height for im, _ in tiles)
    rows = (len(tiles) + cols - 1) // cols
    W = cols * tw + (cols + 1) * pad
    H = rows * th + (rows + 1) * pad
    canvas = Image.new("RGB", (W, H), bg)
    for idx, (im, _) in enumerate(tiles):
        r, c = divmod(idx, cols)
        canvas.paste(im, (pad + c * (tw + pad), pad + r * (th + pad)))
    out_path.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(out_path)


def make_paged_grids(items, out_dir, prefix, per_sheet=4, cols=2, zoom=2, crop=None):
    """Split items into crisp readable sheets of at most per_sheet tiles (zoom=2, cols=2 by default)."""
    if len(items) <= per_sheet:
        make_grid(items, out_dir / f"{prefix}.png", cols=cols, zoom=zoom, crop=crop)
        return
    for idx in range(0, len(items), per_sheet):
        n = idx // per_sheet + 1
        make_grid(items[idx:idx + per_sheet], out_dir / f"{prefix}_{n:02d}.png", cols=cols, zoom=zoom, crop=crop)


def compose_common_sheets(run_root, out_dir):
    """Build all scene, graphics, nameplate, flow and scroll sheets shared by EN and JP tours.
    Every full-screen sheet uses zoom=2, cols=2 (max 4 frames/sheet) so small SNES 8px text stays
    100% readable letter-by-letter when paired EN|JP by vqa.py."""
    out_dir.mkdir(parents=True, exist_ok=True)

    # 01: Boot & Title (3 tiles, zoom=2, cols=2)
    make_paged_grids([(shot_of(run_root, n), n) for n in ("boot_logo", "title", "title_menu")],
                     out_dir, "01_boot_title", per_sheet=4, cols=2, zoom=2)

    # 02: Title screen zoomed 2x (Graphics row 1: subtitle cleanly removed)
    make_grid([(shot_of(run_root, "title"), "title")],
              out_dir / "02_gfx_title_zoom.png", cols=1, zoom=2)

    # 03-06: Full scroll sheets for Opening, Sanctuary, Ending crawls and Staff Credits (Rows 2, 7, 8, 9)
    make_paged_grids([(f, f.stem) for f in scroll_frames(run_root, "opening_crawl_full")],
                     out_dir, "03_gfx_crawl_opening", per_sheet=4, cols=2, zoom=2)
    make_paged_grids([(f, f.stem) for f in scroll_frames(run_root, "sanctuary_crawl_full")],
                     out_dir, "04_gfx_crawl_sanctuary", per_sheet=4, cols=2, zoom=2)
    make_paged_grids([(f, f.stem) for f in scroll_frames(run_root, "ending_crawl_full")],
                     out_dir, "05_gfx_crawl_ending", per_sheet=4, cols=2, zoom=2)
    make_paged_grids([(f, f.stem) for f in scroll_frames(run_root, "ending_credits_full")],
                     out_dir, "06_gfx_credits", per_sheet=4, cols=2, zoom=2)

    # 07: Rabbit intro & all 5 setup menus (Graphics row 3)
    make_paged_grids([(shot_of(run_root, n), n) for n in (
        "intro_spiral", "rabbit_intro_q1", "rabbit_intro_color",
        "rabbit_intro_timelimit", "rabbit_intro_limit_min", "rabbit_intro_help",
    )], out_dir, "07_gfx_rabbit_menus", per_sheet=3, cols=2, zoom=2)

    # 08: Keyboard & prompts (Graphics row 4)
    kb_names = ["name_entry_prompt", "name_entry", "password_entry_prompt", "password_entry", "password_wrong"]
    if (run_root / "keyboard_select_check" / "final.png").exists():
        kb_names.append("keyboard_select_check")
    make_paged_grids([(shot_of(run_root, n), n) for n in kb_names],
                     out_dir, "08_gfx_keyboard", per_sheet=3, cols=2, zoom=2)

    # 09: World map all 5 realm labels (Graphics row 5)
    make_paged_grids([(shot_of(run_root, f"world_map_w{w}"), f"w{w}") for w in range(1, 6)],
                     out_dir, "09_gfx_realm_labels", per_sheet=3, cols=2, zoom=2)

    # 10: Opponent select screens (Worlds 1-4)
    make_paged_grids([(shot_of(run_root, f"opp_select_w{w}"), f"w{w}") for w in range(1, 5)],
                     out_dir, "10_opp_select_worlds", per_sheet=4, cols=2, zoom=2)

    # 11: Pre-match submenus
    make_paged_grids([(shot_of(run_root, n), n) for n in (
        "opp_intro", "opp_confirm", "opp_color", "opp_timelimit", "opp_timelimit_min", "opp_timelimit_w4",
    )], out_dir, "11_prematch_menus", per_sheet=3, cols=2, zoom=2)

    # 12-16: Full match screens across worlds + 2P (zoom=2, cols=2; 16b zooms all 24 plates at 3x!)
    make_paged_grids([(shot_of(run_root, n), n) for n in (
        "match_w0_o0", "match_w1_o0", "match_w2_o0", "match_w3_o0", "match_w4_o0", "match_w5_o0",
    )], out_dir, "12_matches_worlds", per_sheet=3, cols=2, zoom=2)
    make_paged_grids([(shot_of(run_root, n), n) for n in ("two_player_notice", "two_player_match")],
                     out_dir, "16_two_player", per_sheet=2, cols=2, zoom=2)

    # 16b: Zoomed 3x crop sheet of ALL 24 redrawn nameplates (22 opponents at y=174..200 + 2P P1/P2 plates!)
    all_opp = (
        ["match_w0_o0"]
        + [f"match_w{w}_o{o}" for w in range(1, 5) for o in range(5)]
        + ["match_w5_o0"]
    )
    plate_imgs = [
        (Image.open(shot_of(run_root, m)).crop((178, 174, 250, 200)), m) for m in all_opp
    ] + [
        (Image.open(shot_of(run_root, "two_player_match")).crop((178, 40, 250, 66)), "2p_black_humpty"),
        (Image.open(shot_of(run_root, "two_player_match")).crop((178, 174, 250, 200)), "2p_white_alice"),
    ]
    make_grid(plate_imgs, out_dir / "16b_gfx_plates_zoom.png", cols=4, zoom=3)

    # 17-18: Match flow events (zoom=2, cols=2)
    make_paged_grids([(shot_of(run_root, n), n) for n in (
        "match_hint", "match_no_hints", "match_pass", "match_pass_white", "match_timeup", "match_draw",
    )], out_dir, "17_match_flows", per_sheet=3, cols=2, zoom=2)
    make_paged_grids([(shot_of(run_root, n), n) for n in (
        "match_win", "match_lose", "match_rabbit_tutorial", "match_rabbit_win", "match_rabbit_lose", "sanctuary_orb_choice",
    )], out_dir, "18_match_flows", per_sheet=3, cols=2, zoom=2)

    # 19-20: World clear, all 5 password reveals & realm transitions (zoom=2, cols=2)
    make_paged_grids([(shot_of(run_root, n), n) for n in (
        "world_clear_rabbit", "password_reveal_0", "password_reveal_1",
        "password_reveal_2", "password_reveal_3", "password_reveal_4",
    )], out_dir, "19_password_reveals", per_sheet=3, cols=2, zoom=2)
    make_paged_grids([(shot_of(run_root, n), n) for n in (
        "trans_w1_w2", "trans_w2_w3", "trans_w3_w4", "sanctuary_password_4",
    )], out_dir, "20_transitions_sanctuary", per_sheet=4, cols=2, zoom=2)


def compose_en_only_sheets(run_root, out_dir):
    """Build EN-only stress sheets and zoomed (--zoom 2) dialogue crop sheets."""
    # 21: Stress names full frames (WWWW and A on match HUD, password reveal, WIN screen)
    make_paged_grids([(shot_of(run_root, n), n) for n in (
        "stress_wwww_match", "stress_wwww_pw", "stress_wwww_win",
        "stress_a_match", "stress_a_pw", "stress_a_win",
    )], out_dir, "21_stress_names", per_sheet=3, cols=2, zoom=2)

    # 22: Stress edge cases zoomed 2x crops (WWWW HUD, WWWW pw, WWWW win, A pw, hint 1, hint 9, no hints)
    crops_22 = [
        (Image.open(shot_of(run_root, "stress_wwww_match")).crop((172, 12, 252, 68)), "wwww_hud"),
        (Image.open(shot_of(run_root, "stress_wwww_pw")).crop((64, 48, 184, 176)), "wwww_pw"),
        (Image.open(shot_of(run_root, "stress_wwww_win")).crop((24, 56, 152, 144)), "wwww_win"),
        (Image.open(shot_of(run_root, "stress_a_pw")).crop((64, 48, 184, 176)), "a_pw"),
        (Image.open(shot_of(run_root, "stress_hint_1")).crop((8, 184, 168, 224)), "hint_1"),
        (Image.open(shot_of(run_root, "stress_hint_9")).crop((8, 184, 168, 224)), "hint_9"),
    ]
    make_grid(crops_22, out_dir / "22_stress_zoom.png", cols=3, zoom=2)

    # 22b: Rabbit hint tutorial & Rabbit win multi-page speeches cropped at --zoom 2!
    rab_shots = sorted((run_root / "match_rabbit_tutorial_full").glob("tut_p*.png")) + \
                sorted((run_root / "match_rabbit_win_full").glob("win_p*.png"))
    if rab_shots:
        make_grid([(f, f.stem) for f in rab_shots],
                  out_dir / "22b_rabbit_speeches.png", cols=3, zoom=2, crop=MATCH_BOX_CROP)

    # 23-29: ALL 20 opponent intros, EVERY single page cropped at --zoom 2!
    intro_dir = run_root / "viewer_intros"
    intro_shots = sorted(intro_dir.glob("i*_p*.png"))
    assert intro_shots, f"no intro viewer shots in {intro_dir}"
    per_sheet = 15  # 3 cols x 5 rows at zoom 2 -> ~640x740 -> crisp!
    for idx in range(0, len(intro_shots), per_sheet):
        chunk = intro_shots[idx:idx + per_sheet]
        n = idx // per_sheet + 1
        make_grid([(f, f.stem) for f in chunk],
                  out_dir / f"23_intros_{n:02d}.png", cols=3, zoom=2, crop=INTRO_BOX_CROP)

    # 30+: Match dialogue box crops at --zoom 2: widest + diverse categories for all 22 opponents!
    # Map match viewer index (0..1205) to (world, opp, cat, var, px_width)
    sys.path.insert(0, str(ROOT / "tools"))
    import fontbuild  # noqa: E402
    widths = fontbuild.build_font_assets()["char_widths"]
    doc = json.loads((ROOT / "script" / "bank1c_match.json").read_text(encoding="utf-8"))
    by_slot = {}
    for e in doc["entries"]:
        for ref in e["refs"]:
            by_slot[(ref["world"], ref["opp"], ref["cat"], ref["var"])] = e

    def line_px(s):
        # Simple token-aware pixel width
        tot, i = 0, 0
        while i < len(s):
            if s[i] == "{":
                j = s.index("}", i)
                tok = s[i:j + 1]
                tot += widths.get(tok, 8)
                i = j + 1
            else:
                tot += widths.get(s[i], 6)
                i += 1
        return tot

    opp_counts = {0: 1, 1: 5, 2: 5, 3: 5, 4: 5, 5: 1}
    # Build exact same ordering as viewer.lua load_match_table()
    items = []
    for w in range(6):
        for o in range(opp_counts[w]):
            for c in range(12):
                v = 0
                while (w, o, c, v) in by_slot:
                    e = by_slot[(w, o, c, v)]
                    maxw = max(line_px(ln) for ln in e["en"].split("\n"))
                    items.append((len(items), w, o, c, v, maxw, e["id"]))
                    v += 1

    # Find shot path for each viewer index
    shot_map = {}
    for b in range(0, MATCH_COUNT, MATCH_BLOCK):
        e = min(b + MATCH_BLOCK - 1, MATCH_COUNT - 1)
        d = run_root / f"viewer_match_{b:04d}_{e:04d}"
        for p in d.glob("m*.png"):
            shot_map[int(p.stem[1:])] = p

    # Pick 10 boxes per opponent (top 5 widest + 5 diverse categories/special glyphs), deduplicated
    picked = []
    seen_eids = set()
    by_opp = {}
    for it in items:
        by_opp.setdefault((it[1], it[2]), []).append(it)
    for (w, o), grp in sorted(by_opp.items()):
        # Top 5 widest lines for this opponent
        chosen = []
        for it in sorted(grp, key=lambda x: (-x[5], x[0])):
            if it[6] not in seen_eids and it[0] in shot_map:
                chosen.append(it)
                seen_eids.add(it[6])
                if len(chosen) >= 5:
                    break
        # Plus up to 5 more from uncovered categories
        have_cats = {it[3] for it in chosen}
        for it in grp:
            if it[3] not in have_cats and it[6] not in seen_eids and it[0] in shot_map:
                chosen.append(it)
                have_cats.add(it[3])
                seen_eids.add(it[6])
                if len(chosen) >= 10:
                    break
        picked.extend(chosen)

    per_match_sheet = 16  # 2 cols x 8 rows at zoom 2 -> 652x676 (auto-zoomed >= 900 by vqa)
    for idx in range(0, len(picked), per_match_sheet):
        chunk = picked[idx:idx + per_match_sheet]
        n = idx // per_match_sheet + 1
        make_grid([(shot_map[it[0]], f"m{it[0]:04d}") for it in chunk],
                  out_dir / f"30_match_dlg_{n:02d}.png", cols=2, zoom=2, crop=MATCH_BOX_CROP)

    # Automated pixel check across ALL 1,206 rendered match boxes: verify non-empty and zero right-edge ink spill
    checked, empty, spilled = 0, [], []
    for idx in range(MATCH_COUNT):
        p = shot_map.get(idx)
        if not p:
            empty.append((idx, "missing"))
            continue
        im = Image.open(p).convert("RGB")
        # Inner box is X=16..159, Y=190..221; text ink is bright white (R>220,G>220,B>220)
        ink_in = 0
        for y in range(190, 222):
            for x in range(16, 160):
                r, g, b = im.getpixel((x, y))
                if r > 220 and g > 220 and b > 220:
                    ink_in += 1
        # Check right border strip X=161..174, Y=192..218 (outside inner border, where spilled sprite text would appear)
        ink_out = 0
        for y in range(192, 218):
            for x in range(161, 174):
                r, g, b = im.getpixel((x, y))
                if r > 220 and g > 220 and b > 220:
                    ink_out += 1
        checked += 1
        if ink_in < 10:
            empty.append((idx, f"ink_in={ink_in}"))
        if ink_out > 4:
            spilled.append((idx, f"ink_out={ink_out}"))
    print(f"match viewer pixel audit: {checked}/{MATCH_COUNT} checked, {len(empty)} empty, {len(spilled)} right-spill")
    if empty:
        print("  EMPTY:", empty[:10])
    if spilled:
        print("  SPILL:", spilled[:10])
    return len(empty) == 0 and len(spilled) == 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--jobs", type=int, default=4, help="parallel Mesen workers (default 4)")
    ap.add_argument("--en-only", action="store_true")
    ap.add_argument("--jp-only", action="store_true")
    ap.add_argument("--only", nargs="*", help="run only named jobs")
    ap.add_argument("--compose-only", action="store_true", help="skip emulator runs, only compose sheets")
    a = ap.parse_args(argv)

    scenes_frames = load_scenes_tsv()
    jobs = build_jobs(scenes_frames)
    by_name = {j["name"]: j for j in jobs}
    if a.only:
        unknown = [n for n in a.only if n not in by_name]
        if unknown:
            sys.exit(f"unknown job(s): {unknown}")
        jobs = [by_name[n] for n in a.only]

    warp_hash = sha1_file(WARP_LUA)
    viewer_hash = sha1_file(VIEWER_LUA)

    cover_dir = ROOT / "work" / "qa" / "cover"
    jp_raw_dir = ROOT / "work" / "qa" / "cover_jp"
    tour_dir = ROOT / "work" / "qa" / "tour"
    tour_jp_dir = ROOT / "work" / "qa" / "tour_jp"

    if not a.jp_only and not a.compose_only:
        assert EN_ROM.exists(), f"missing {EN_ROM}; run build.py first"
        en_hash = sha1_file(EN_ROM)
        en_names = [j["name"] for j in jobs]
        print(f"Running {len(en_names)} EN tour/viewer jobs (workers={a.jobs})...", flush=True)
        res = pool.run_pool(
            en_names,
            lambda n: run_job(by_name[n], EN_ROM, cover_dir, is_en=True),
            workers=a.jobs,
            key=lambda n: f"{en_hash}:{warp_hash if by_name[n]['kind']=='warp' else viewer_hash}:{by_name[n]['frames']}",
            marker=lambda n: cover_dir / n / "done.key",
            cost=lambda n: by_name[n]["cost"],
        )
        fails = {k: v for k, v in res.items() if v.startswith("FAIL")}
        print(f"EN jobs done: {sum(v=='ok' for v in res.values())} ran, "
              f"{sum(v=='skipped' for v in res.values())} skipped, {len(fails)} failed", flush=True)
        if fails:
            print("EN FAILURES:", fails)
            return 1

    if not a.en_only and not a.compose_only:
        assert JP_ROM.exists(), f"missing {JP_ROM}"
        jp_hash = sha1_file(JP_ROM)
        jp_names = [j["name"] for j in jobs if j["jp"]]
        print(f"Running {len(jp_names)} JP reference tour jobs (workers={a.jobs})...", flush=True)
        res = pool.run_pool(
            jp_names,
            lambda n: run_job(by_name[n], JP_ROM, jp_raw_dir, is_en=False),
            workers=a.jobs,
            key=lambda n: f"{jp_hash}:{warp_hash}:{by_name[n]['frames']}",
            marker=lambda n: jp_raw_dir / n / "done.key",
            cost=lambda n: by_name[n]["cost"],
        )
        fails = {k: v for k, v in res.items() if v.startswith("FAIL")}
        print(f"JP jobs done: {sum(v=='ok' for v in res.values())} ran, "
              f"{sum(v=='skipped' for v in res.values())} skipped, {len(fails)} failed", flush=True)
        if fails:
            print("JP FAILURES:", fails)
            return 1

    if not a.jp_only and not a.only:
        # Clear stale sheets before composing fresh set
        if tour_dir.exists():
            for p in tour_dir.glob("*.png"):
                p.unlink()
        compose_common_sheets(cover_dir, tour_dir)
        ok_px = compose_en_only_sheets(cover_dir, tour_dir)
        print(f"Composed {len(list(tour_dir.glob('*.png')))} EN sheets in {tour_dir}")
        if not ok_px:
            return 1

    if not a.en_only and not a.only:
        if tour_jp_dir.exists():
            for p in tour_jp_dir.glob("*.png"):
                p.unlink()
        compose_common_sheets(jp_raw_dir, tour_jp_dir)
        print(f"Composed {len(list(tour_jp_dir.glob('*.png')))} JP reference sheets in {tour_jp_dir}")

    return 0


if __name__ == "__main__":
    sys.exit(main())
