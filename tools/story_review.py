"""Story pass: review chapters with codex in parallel and write their qa_gate verdicts.

    python -X utf8 tools/story_review.py [chapter-name ...]     no names: every chapter

Run after `tools/batches.py chapters` and `qa_gate.py init work/qa/story/manifest.tsv ...`. Minor findings stay in the reports.
"""
import subprocess, sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from skill import SCRIPTS

ROOT = Path(__file__).resolve().parents[1]
STORY = ROOT / "work/qa/story"


def review(chapter):
    report = STORY / "reports" / f"{chapter.stem}.md"
    prompt = ((ROOT / "docs/story-reviewer-brief.md").read_text(encoding="utf-8")
              + "\nThe chapter file is inlined below. Also read docs/synopsis.md, docs/style-reference.md, glossary.md.\n\n"
              + chapter.read_text(encoding="utf-8"))
    py = [sys.executable, "-X", "utf8"]
    subprocess.run(py + [f"{SCRIPTS}/review_agent.py", "codex", "--out", str(report)], cwd=ROOT,
                   input=prompt.encode("utf-8"), capture_output=True, check=True)
    out = subprocess.run(py + [f"{SCRIPTS}/qa_gate.py", "verdict", str(report),
                               str(STORY / "verdicts" / f"{chapter.stem}.tsv")], cwd=ROOT, capture_output=True, text=True)
    return f"{chapter.stem}: {out.stdout.strip()} {out.stderr.strip()}"


if __name__ == "__main__":
    want = sys.argv[1:]
    files = [p for p in sorted((STORY / "chapters").glob("*.txt")) if not want or p.stem in want]
    with ThreadPoolExecutor(7) as pool:
        print("\n".join(pool.map(review, files)))
