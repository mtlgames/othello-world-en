"""ROM block manifest, unpack and repack for Othello World."""
import os
from pathlib import Path

from lz import (lz2_compress, lz2_decompress, rle16_compress, rle16_decompress)

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = Path(__file__).resolve().parent / "compressed_blocks.tsv"
ASSET_EXT = ".raw"


class Block:
    __slots__ = ("id", "bank", "addr", "codec", "clen", "ulen", "offset")

    def __init__(self, id, bank, addr, codec, clen, ulen):
        self.id = id
        self.bank = bank
        self.addr = addr
        self.codec = codec
        self.clen = clen
        self.ulen = ulen
        self.offset = bank * 0x8000 + (addr - 0x8000)

    def __repr__(self):
        return f"Block({self.id!r}, {self.bank:02X}:{self.addr:04X})"


def load_blocks(path=MANIFEST):
    blocks = []
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        if not line.strip() or line.startswith("#"):
            continue
        name, bank, addr, codec, clen, ulen = line.split("\t")
        blocks.append(Block(name, int(bank, 16), int(addr, 16), codec, int(clen), int(ulen)))
    return blocks


BLOCKS = load_blocks()
BY_ID = {b.id: b for b in BLOCKS}


def read_rom(path=None):
    return Path(path if path is not None else ROOT / "rom" / "Othello World (Japan).sfc").read_bytes()


def decode_block(rom, block, strict=True):
    if block.codec == "lz2":
        out, end = lz2_decompress(rom, block.offset, block.ulen)
    elif block.codec == "rle16":
        out, end = rle16_decompress(rom, block.offset, block.ulen)
    else:
        raise ValueError(block.codec)
    if strict and end - block.offset != block.clen:
        raise ValueError(f"{block.id}: compressed end {end - block.offset}, manifest {block.clen}")
    if end - block.offset > block.clen:
        raise ValueError(f"{block.id}: compressed end {end - block.offset}, manifest {block.clen}")
    if len(out) != block.ulen:
        raise ValueError(f"{block.id}: decoded length {len(out)}, manifest {block.ulen}")
    return out


def encode_block(block, raw):
    if len(raw) != block.ulen:
        raise ValueError(f"{block.id}: decoded length {len(raw)}, expected {block.ulen}")
    if block.codec == "lz2":
        return lz2_compress(raw)
    if block.codec == "rle16":
        return rle16_compress(raw)
    raise ValueError(block.codec)


def decode_all(rom):
    return {block.id: decode_block(rom, block) for block in BLOCKS}


def unpack(rom, out_dir):
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    decoded = decode_all(rom)
    for block in BLOCKS:
        (out_dir / (block.id + ASSET_EXT)).write_bytes(decoded[block.id])
    return decoded


def repack(base_rom, unpacked_dir):
    """Rebuild the ROM from the clean base and an unpacked block directory.

    Unchanged blocks keep their original compressed stream (the original game
    encoder's token choices are not replicated by the greedy encoder).  Changed
    blocks are recompressed and must fit in the block's original slot for now.
    """
    unpacked_dir = Path(unpacked_dir)
    rom = bytearray(base_rom)
    for block in BLOCKS:
        path = unpacked_dir / (block.id + ASSET_EXT)
        if not path.is_file():
            raise FileNotFoundError(path)
        raw = path.read_bytes()
        if len(raw) != block.ulen:
            raise ValueError(f"{block.id}: unpacked length {len(raw)}, expected {block.ulen}")
        orig = decode_block(base_rom, block)
        if raw == orig:
            continue
        enc = encode_block(block, raw)
        if len(enc) > block.clen:
            raise ValueError(f"{block.id}: recompressed {len(enc)} bytes > slot {block.clen}")
        start = block.offset
        rom[start:start + len(enc)] = enc
        fill = block.clen - len(enc)
        if fill:
            rom[start + len(enc):start + block.clen] = b"\xFF" * fill
    return bytes(rom)


def build(base_rom, assets_dir=None):
    """Apply edited block assets from assets_dir (sparse; missing = unchanged)."""
    if assets_dir is None:
        assets_dir = ROOT / "assets" / "blocks"
    assets_dir = Path(assets_dir)
    if not assets_dir.is_dir():
        return bytes(base_rom)
    rom = bytearray(base_rom)
    for block in BLOCKS:
        path = assets_dir / (block.id + ASSET_EXT)
        if not path.is_file():
            continue
        raw = path.read_bytes()
        orig = decode_block(base_rom, block)
        if raw == orig:
            continue
        enc = encode_block(block, raw)
        if len(enc) > block.clen:
            raise ValueError(f"{block.id}: recompressed {len(enc)} bytes > slot {block.clen}")
        start = block.offset
        rom[start:start + len(enc)] = enc
        fill = block.clen - len(enc)
        if fill:
            rom[start + len(enc):start + block.clen] = b"\xFF" * fill
    return bytes(rom)
