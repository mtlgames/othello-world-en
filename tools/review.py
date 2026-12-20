"""One read-only review by the harness's review agent (antigravity:gemini-4-neon-high), which the skill's
review_agent.py doesn't know. The reviewer reads the files itself (agy plan mode, repo as workspace), so the prompt
stays short (Windows caps a command line at 32k chars).

    python -X utf8 tools/review.py --out work/review/b001.report.md "Read docs/reviewer-brief.md and follow it for ..."
"""
import argparse
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MODEL = "gemini-4-neon-high"  # docs/decisions.md D8


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("prompt")
    ap.add_argument("--out", required=True)
    ap.add_argument("--timeout", type=int, default=1800)
    a = ap.parse_args()
    out = Path(a.out)
    out.unlink(missing_ok=True)  # a failed run never leaves the last run's report behind
    agy = shutil.which("agy") or str(Path.home() / "AppData/Local/agy/bin/agy.exe")
    r = subprocess.run([agy, "--mode", "plan", "--model", MODEL, "--print-timeout", f"{a.timeout}s", f"-p={a.prompt}"],
                       cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode or not r.stdout.strip():
        sys.exit(f"review failed (rc={r.returncode}): {r.stderr[-2000:]}")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(r.stdout, encoding="utf-8", newline="\n")
    print(f"{out}: {len(r.stdout)} chars")


if __name__ == "__main__":
    main()
