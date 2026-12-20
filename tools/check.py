"""One-command check: ROM hash, every test, and the batch lint once batches exist. Exit 0 only if all pass."""
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def run(cmd):
    print('>', ' '.join(cmd), flush=True)
    return subprocess.call(cmd, cwd=ROOT)


rc = run([sys.executable, '-X', 'utf8', 'tools/check_rom.py'])
if os.path.exists(os.path.join(ROOT, 'tools', 'check_boxes.py')):
    rc = rc or run([sys.executable, '-X', 'utf8', 'tools/check_boxes.py'])
if os.path.isdir(os.path.join(ROOT, 'tests')):
    r = run([sys.executable, '-X', 'utf8', '-m', 'pytest', '-q', 'tests'])
    rc = rc or (0 if r == 5 else r)  # 5 = no tests collected
if os.path.exists(os.path.join(ROOT, 'tools', 'batches.py')) and os.path.isdir(os.path.join(ROOT, 'work', 'tl')):
    rc = rc or run([sys.executable, '-X', 'utf8', 'tools/batches.py', 'lint'])
if os.path.exists(os.path.join(ROOT, 'tools', 'gfx.py')):
    rc = rc or run([sys.executable, '-X', 'utf8', 'tools/gfx.py', 'check'])
# story-pass chapters must match script/: a script edit needs chapters + qa_gate init + a re-review
CHAPTERS = os.path.join(ROOT, 'work', 'qa', 'story', 'chapters')
if not rc and os.path.isdir(CHAPTERS):
    import filecmp
    import tempfile
    with tempfile.TemporaryDirectory() as tmp:
        rc = run([sys.executable, '-X', 'utf8', 'tools/batches.py', 'chapters', '--out', tmp])
        names = sorted(set(os.listdir(tmp)) | set(os.listdir(CHAPTERS)))
        stale = filecmp.cmpfiles(tmp, CHAPTERS, names, shallow=False)
        stale = stale[1] + stale[2]
        if stale:
            print('story chapters stale vs script/ (run batches.py chapters, qa_gate.py init, re-review):', stale)
            rc = 1
sys.exit(rc)
