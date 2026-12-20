"""Build build/othello_world_en.sfc from the clean dump (checked against rom.sha1 first)."""
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(ROOT, 'rom', 'Othello World (Japan).sfc')
OUT = os.path.join(ROOT, 'build', 'othello_world_en.sfc')


def main():
    if subprocess.call([sys.executable, '-X', 'utf8', os.path.join(ROOT, 'tools', 'check_rom.py')], cwd=ROOT):
        sys.exit('rom check failed')
    rom = bytearray(open(SRC, 'rb').read())
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    open(OUT, 'wb').write(rom)
    print('built', OUT)


if __name__ == '__main__':
    main()
