"""Compression codecs used by Othello World.

The game decompresses graphics with two routines in Bank $00:
  * $00:CC48 - an LC_LZ2/LZ5-style stream (commands 0x00..0xE0, terminated by 0xFF)
  * $00:8324 - a 16-bit word RLE stream that fills $7F:0000 up to 0x8000 bytes

The decompressors here are byte-for-byte reproductions of both routines.
The encoders are greedy encoders used for edited assets.  The original game
streams were not produced by a longest-match encoder (they contain deliberate
looking suboptimal splits such as a 128-byte literal zero run), so the build
keeps an original stream whenever its decoded bytes are unchanged and only
re-encodes changed blocks.  The identity test proves decode(encode(x)) == x for
every block and that a no-edit rebuild is byte-identical to the original ROM.
"""

REV = bytes(int(f"{i:08b}"[::-1], 2) for i in range(256))

# LC_LZ2 command bits (header bits 7..5)
OP_LIT = 0x00
OP_BYTE = 0x20
OP_WORD = 0x40
OP_INC = 0x60
OP_COPY = 0x80
OP_BITREV = 0xA0
OP_RCOPY = 0xC0


def lz2_decompress(data, pos=0, max_out=None):
    """Decode one LC_LZ2/LZ5 stream at data[pos].  Returns (bytes, end_pos)."""
    out = bytearray()
    p = pos
    n = len(data)
    while True:
        if p >= n:
            raise ValueError("truncated LC_LZ2 stream: missing end byte")
        cmd = data[p]
        p += 1
        if cmd == 0xFF:
            break
        if (cmd & 0xE0) == 0xE0:
            op = (cmd << 3) & 0xE0
            if p >= n:
                raise ValueError("truncated extended LC_LZ2 command")
            count = (((cmd & 0x03) << 8) | data[p]) + 1
            p += 1
        else:
            op = cmd & 0xE0
            count = (cmd & 0x1F) + 1
        if op == OP_LIT:
            if p + count > n:
                raise ValueError("truncated literal")
            out += data[p:p + count]
            p += count
        elif op == OP_BYTE:
            if p >= n:
                raise ValueError("truncated byte fill")
            v = data[p]
            p += 1
            out += bytes((v,)) * count
        elif op == OP_WORD:
            if p + 2 > n:
                raise ValueError("truncated word fill")
            w = bytes((data[p], data[p + 1]))
            p += 2
            out += w * count
        elif op == OP_INC:
            if p >= n:
                raise ValueError("truncated increment fill")
            v = data[p]
            p += 1
            out += bytes((v + i) & 0xFF for i in range(count))
        elif op in (OP_COPY, OP_BITREV, OP_RCOPY):
            if p + 2 > n:
                raise ValueError("truncated back reference")
            src = (data[p] << 8) | data[p + 1]
            p += 2
            if op == OP_COPY:
                for i in range(count):
                    idx = src + i
                    if idx >= len(out):
                        raise ValueError("forward reference before output exists")
                    out.append(out[idx])
            elif op == OP_BITREV:
                for i in range(count):
                    idx = src + i
                    if idx >= len(out):
                        raise ValueError("bit-reversed reference before output exists")
                    out.append(REV[out[idx]])
            else:
                if src < count - 1:
                    raise ValueError("reverse reference before start of output")
                for i in range(count):
                    out.append(out[src - i])
        else:
            raise ValueError("unknown LC_LZ2 command 0x%02X" % op)
        if max_out is not None and len(out) > max_out:
            raise ValueError("LC_LZ2 output exceeds limit")
    return bytes(out), p


def _lz_header(op, count):
    """Encode a short (<=32) or extended (<=1024) LC_LZ2 header."""
    if not 1 <= count <= 1024:
        raise ValueError("LC_LZ2 count out of range: %d" % count)
    if count <= 32:
        return bytes((op | (count - 1),))
    c = count - 1
    return bytes((0xE0 | ((op >> 5) << 2) | (c >> 8), c & 0xFF))


def _lz_cost(op, count):
    hdr = 1 if count <= 32 else 2
    if op in (OP_LIT,):
        return hdr + count
    if op in (OP_BYTE, OP_INC):
        return hdr + 1
    return hdr + 2


def lz2_compress(data):
    """Greedy LC_LZ2/LZ5 encoder.  Decoding the result yields data exactly."""
    data = bytes(data)
    n = len(data)
    out = bytearray()
    lit = bytearray()
    rev_data = data.translate(REV)

    copy_tab = {}
    bitrev_tab = {}
    rcopy_tab = {}
    added = 0

    def flush_lit():
        if not lit:
            return
        i = 0
        while i < len(lit):
            chunk = lit[i:i + 1024]
            op = OP_LIT
            out.extend(_lz_header(op, len(chunk)))
            out.extend(chunk)
            i += len(chunk)
        lit.clear()

    def emit(op, count, arg=b""):
        flush_lit()
        out.extend(_lz_header(op, count))
        out.extend(arg)

    def consider(best, kind, out_len, count, arg):
        cost = _lz_cost({OP_BYTE: OP_BYTE, OP_WORD: OP_WORD, OP_INC: OP_INC,
                         OP_COPY: OP_COPY, OP_BITREV: OP_BITREV,
                         OP_RCOPY: OP_RCOPY}[kind], count)
        # Prefer longer coverage, then cheaper token, then earlier kind in this list.
        order = (OP_BYTE, OP_WORD, OP_INC, OP_COPY, OP_BITREV, OP_RCOPY).index(kind)
        key = (out_len, -cost, -order)
        if best is None or key > best[0]:
            return (key, kind, count, arg, out_len)
        return best

    p = 0
    while p < n:
        while added < p:
            s = added
            if s + 4 <= n:
                k = data[s:s + 4]
                copy_tab.setdefault(k, []).append(s)
                k = rev_data[s:s + 4]
                bitrev_tab.setdefault(k, []).append(s)
            if s >= 3:
                k = bytes((data[s], data[s - 1], data[s - 2], data[s - 3]))
                rcopy_tab.setdefault(k, []).append(s)
            added += 1

        max_len = min(1024, n - p)
        best = None

        # Run-length style candidates.
        b = data[p]
        l = 1
        while l < max_len and data[p + l] == b:
            l += 1
        if l >= 3:
            best = consider(best, OP_BYTE, l, l, bytes((b,)))

        if max_len >= 4:
            w0, w1 = data[p], data[p + 1]
            cnt = 1
            while 2 * (cnt + 1) <= max_len and data[p + 2 * cnt] == w0 and data[p + 2 * cnt + 1] == w1:
                cnt += 1
            if cnt >= 2:
                best = consider(best, OP_WORD, 2 * cnt, cnt, bytes((w0, w1)))

        l = 1
        while l < max_len and data[p + l] == ((b + l) & 0xFF):
            l += 1
        if l >= 3:
            best = consider(best, OP_INC, l, l, bytes((b,)))

        # Back references: a match must start with 4 matching bytes.
        if p + 4 <= n:
            key = data[p:p + 4]
            cand = copy_tab.get(key)
            if cand:
                for s in reversed(cand[-96:]):
                    l = 4
                    if l > max_len:
                        break
                    while l < max_len and data[s + l] == data[p + l]:
                        l += 1
                    if l >= 4:
                        best = consider(best, OP_COPY, l, l, bytes(((s >> 8) & 0xFF, s & 0xFF)))

            key = data[p:p + 4]
            cand = bitrev_tab.get(key)
            if cand:
                for s in reversed(cand[-96:]):
                    l = 4
                    if l > max_len:
                        break
                    while l < max_len and rev_data[s + l] == data[p + l]:
                        l += 1
                    if l >= 4:
                        best = consider(best, OP_BITREV, l, l, bytes(((s >> 8) & 0xFF, s & 0xFF)))

            cand = rcopy_tab.get(key)
            if cand:
                for s in reversed(cand[-96:]):
                    l = 4
                    if l > max_len:
                        break
                    while l < max_len and s - l >= 0 and data[s - l] == data[p + l]:
                        l += 1
                    if l >= 4:
                        best = consider(best, OP_RCOPY, l, l, bytes(((s >> 8) & 0xFF, s & 0xFF)))

        if best is not None:
            _, kind, count, arg, out_len = best
            emit(kind, count, arg)
            p += out_len
        else:
            lit.append(data[p])
            p += 1
            if len(lit) >= 1024:
                flush_lit()

    flush_lit()
    out.append(0xFF)
    return bytes(out)


def rle16_decompress(data, pos=0, out_len=0x8000):
    """Decode one 16-bit RLE stream at data[pos].  Returns (bytes, end_pos)."""
    out = bytearray()
    p = pos
    prev = 0
    n = len(data)
    while len(out) < out_len:
        if p + 2 > n:
            raise ValueError("truncated RLE16 stream")
        w = data[p] | (data[p + 1] << 8)
        p += 2
        if (w & 0xFF00) == 0xFF00:
            cnt = w & 0x00FF
            if cnt == 0:
                if p + 2 > n:
                    raise ValueError("truncated RLE16 escape")
                w = data[p] | (data[p + 1] << 8)
                p += 2
                prev = w
                out += bytes((w & 0xFF, w >> 8))
            else:
                out += bytes((prev & 0xFF, prev >> 8)) * cnt
        else:
            prev = w
            out += bytes((w & 0xFF, w >> 8))
    if len(out) > out_len:
        raise ValueError("RLE16 output exceeds %d bytes" % out_len)
    return bytes(out), p


def rle16_compress(data):
    """Encode bytes as a 16-bit RLE16 stream (length must be even)."""
    if len(data) % 2:
        raise ValueError("RLE16 input length must be even")
    words = [data[i] | (data[i + 1] << 8) for i in range(0, len(data), 2)]
    out = bytearray()

    def put(w):
        out.append(w & 0xFF)
        out.append(w >> 8)

    i = 0
    while i < len(words):
        w = words[i]
        j = i + 1
        while j < len(words) and words[j] == w:
            j += 1
        run = j - i
        if (w & 0xFF00) == 0xFF00:
            put(0xFF00)       # escape: next word is literal, sets prev
            put(w)
        else:
            put(w)            # literal word, sets prev
        run -= 1
        while run > 0:
            c = min(run, 255)
            put(0xFF00 | c)   # repeat prev c times
            run -= c
        i = j
    return bytes(out)
