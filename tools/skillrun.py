"""Run a skill script without shell substitution: `python tools/skillrun.py doctor.py ARGS...`.

The harness runs status.json checks through cmd.exe, which leaves "$(python tools/skill.py)" unexpanded.
"""
import os, subprocess, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from skill import SCRIPTS

if len(sys.argv) < 2:
    sys.exit("usage: skillrun.py SCRIPT.py [ARGS...]")
sys.exit(subprocess.call([sys.executable, "-X", "utf8", os.path.join(SCRIPTS, sys.argv[1]), *sys.argv[2:]]))
