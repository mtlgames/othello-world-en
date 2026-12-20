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
    rc = rc or run([sys.executable, '-X', 'utf8', 'tools/batches.py', 'check'])
sys.exit(rc)
