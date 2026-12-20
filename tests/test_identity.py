import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import lz  # noqa: E402
import rombuild  # noqa: E402


def test_manifest_covers_compressed_blocks():
    assert len(rombuild.BLOCKS) == 93
    by_codec = {}
    for b in rombuild.BLOCKS:
        by_codec[b.codec] = by_codec.get(b.codec, 0) + 1
    assert by_codec == {"lz2": 92, "rle16": 1}


def test_identity_rebuild_is_byte_identical(tmp_path):
    orig = rombuild.read_rom()
    rombuild.unpack(orig, tmp_path)
    rebuilt = rombuild.repack(orig, tmp_path)
    assert rebuilt == orig


def test_unpack_and_repack_roundtrip_all_blocks(tmp_path):
    orig = rombuild.read_rom()
    rombuild.unpack(orig, tmp_path)
    for b in rombuild.BLOCKS:
        raw = (tmp_path / (b.id + rombuild.ASSET_EXT)).read_bytes()
        assert len(raw) == b.ulen
        enc = rombuild.encode_block(b, raw)
        if b.codec == "lz2":
            dec, end = lz.lz2_decompress(enc)
            assert end == len(enc)
        else:
            dec, end = lz.rle16_decompress(enc, 0, b.ulen)
        assert dec == raw, b.id


def test_repack_uses_encoder_for_changed_block(tmp_path):
    orig = rombuild.read_rom()
    rombuild.unpack(orig, tmp_path)
    block = rombuild.BY_ID["04_B8B3_call_BBAA"]
    path = tmp_path / (block.id + rombuild.ASSET_EXT)
    changed = bytearray(path.read_bytes())
    changed[0] ^= 0xFF
    path.write_bytes(bytes(changed))
    rebuilt = rombuild.repack(orig, tmp_path)
    assert rebuilt != orig
    assert rombuild.decode_block(rebuilt, block, strict=False) == bytes(changed)
    # Other bytes outside this block's slot are untouched.
    assert rebuilt[:block.offset] == orig[:block.offset]
    assert rebuilt[block.offset + block.clen:] == orig[block.offset + block.clen:]
