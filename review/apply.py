#!/usr/bin/env python3
# Independent IPS / BPS appliers written from the public format descriptions.
import sys, zlib, hashlib
def ips(src, p):
    assert p[:5] == b'PATCH'
    d = bytearray(src); o = 5
    while True:
        if p[o:o+3] == b'EOF' and o + 3 >= len(p) - 3: break
        off = int.from_bytes(p[o:o+3], 'big'); ln = int.from_bytes(p[o+3:o+5], 'big'); o += 5
        if ln == 0:
            rl = int.from_bytes(p[o:o+2], 'big'); b = p[o+2]; o += 3
            data = bytes([b]) * rl
        else:
            data = p[o:o+ln]; o += ln
        if off + len(data) > len(d): d.extend(b'\0' * (off + len(data) - len(d)))
        d[off:off+len(data)] = data
    rest = p[o+3:]
    if len(rest) == 3: d = d[:int.from_bytes(rest, 'big')]
    return bytes(d)
def bps(src, p):
    assert p[:4] == b'BPS1'
    assert zlib.crc32(p[:-4]) == int.from_bytes(p[-4:], 'little'), 'patch crc'
    assert zlib.crc32(src) == int.from_bytes(p[-12:-8], 'little'), 'source crc'
    o = 4
    def num():
        nonlocal o
        data = 0; shift = 1
        while True:
            x = p[o]; o += 1
            data += (x & 0x7f) * shift
            if x & 0x80: return data
            shift <<= 7; data += shift
    ss = num(); ts = num(); ms = num(); o += ms
    assert ss == len(src)
    out = bytearray(); srel = 0; trel = 0
    while o < len(p) - 12:
        v = num(); cmd = v & 3; ln = (v >> 2) + 1
        if cmd == 0: out += src[len(out):len(out)+ln]
        elif cmd == 1: out += p[o:o+ln]; o += ln
        elif cmd == 2:
            v = num(); srel += (-1 if v & 1 else 1) * (v >> 1); out += src[srel:srel+ln]; srel += ln
        else:
            v = num(); trel += (-1 if v & 1 else 1) * (v >> 1)
            for _ in range(ln): out.append(out[trel]); trel += 1
    assert len(out) == ts and zlib.crc32(bytes(out)) == int.from_bytes(p[-8:-4], 'little'), 'target crc'
    return bytes(out)
src = open(sys.argv[1], 'rb').read(); p = open(sys.argv[2], 'rb').read()
out = (bps if p[:4] == b'BPS1' else ips)(src, p)
print(sys.argv[2], hashlib.sha1(out).hexdigest(), len(out))
