#!/usr/bin/env python3
"""Advance Wars 2 (USA) map reader. Standard library only, reads the ROM, no build needed.
Tables: map headers 0x5C77A0 (0x5C bytes each, map blobs at +0x2C normal / +0x30 hard, LZ77),
tile->terrain 0x0C1BC4 (0x400 bytes), CO records 0x5D3DD0 (0x104 bytes; movement charts at
+0x38 + power*0x44 + 0x18 + weather*4, each 7 movement types x 32 terrains, signed bytes)."""
import hashlib, struct
SHA1 = '14dd0b22c894865867aff89e8116b2dffae25605'
MOVE = ('foot', 'mech', 'tread', 'tires', 'air', 'ship', 'lander')
SEAM, PIPE, PLAIN = 0x10, 0x0F, 1
def lz77(r, o):
    n = struct.unpack_from('<I', r, o)[0] >> 8; o += 4; b = bytearray()
    while len(b) < n:
        f = r[o]; o += 1
        for i in range(8):
            if len(b) >= n: break
            if f & (128 >> i):
                k = (r[o] >> 4) + 3; d = ((r[o] & 15) << 8 | r[o+1]) + 1; o += 2
                for _ in range(k): b.append(b[-d])
            else: b.append(r[o]); o += 1
    return bytes(b[:n])
def load(path):
    r = open(path, 'rb').read()
    assert hashlib.sha1(r).hexdigest() == SHA1, 'wrong ROM'
    lut = r[0xC1BC4:0xC1FC4]
    maps, seen = [], {}
    for i in range(180):
        for hard in (0, 1):
            p = struct.unpack_from('<I', r, 0x5C77A0 + i*0x5C + 0x2C + 4*hard)[0]
            if not 0x8000000 <= p < 0x8800000: continue
            if p in seen: continue
            b = lz77(r, p - 0x8000000); w, h = b[0], b[1]
            assert len(b) >= 2 + 2*w*h, (i, w, h, len(b))
            t = struct.unpack_from('<%dH' % (w*h), b, 2)
            g = [[lut[v & 0x3FF] & 31 for v in t[y*w:(y+1)*w]] for y in range(h)]
            seen[p] = 1; maps.append(dict(id=i, hard=hard, w=w, h=h, tiles=t, terr=g, extra=len(b)-2-2*w*h))
    charts = {}
    for co in range(19):
        for pw in range(3):
            for we in range(3):
                q = struct.unpack_from('<I', r, 0x5D3DD0 + co*0x104 + 0x38 + pw*0x44 + 0x18 + 4*we)[0]
                charts.setdefault(q, []).append((co, pw, we))
    costs = {q: [struct.unpack_from('32b', r, q - 0x8000000 + 32*m) for m in range(7)] for q in charts}
    return maps, costs, charts
def states(m):
    """start; each pipe seam broken alone; all seams broken (a broken seam becomes plain)."""
    s = [(x, y) for y, r in enumerate(m['terr']) for x, v in enumerate(r) if v == SEAM]
    out = [('start', m['terr'])]
    for grp in [[c] for c in s] + ([s] if len(s) > 1 else []):
        g = [list(r) for r in m['terr']]
        for x, y in grp: g[y][x] = PLAIN
        out.append(('seams %s' % grp if len(grp) == 1 else 'all seams', g))
    return out
if __name__ == '__main__':
    import sys
    from collections import Counter
    maps, costs, charts = load(sys.argv[1])
    print(len(maps), 'distinct maps;', sum(m['hard'] for m in maps), 'hard-mode variants; charts', len(costs))
    print('sizes', Counter((m['w'], m['h']) for m in maps).most_common(12)); print('extra bytes', Counter(m['extra'] for m in maps))
    print('max w', max(m['w'] for m in maps), 'max h', max(m['h'] for m in maps), 'max cells', max(m['w']*m['h'] for m in maps))
    print('terrain', sorted(Counter(v for m in maps for r in m['terr'] for v in r).items()))
    G = '?.~^T=C≈HuAPb,B#%SsRLvv><LKKVFDX'
    for want in sys.argv[2:]:
        m = [m for m in maps if m['id'] == int(want)][0]; print('map', m['id'], m['w'], m['h'])
        for r in m['terr']: print(''.join(G[v] for v in r))
