#!/usr/bin/env python3
"""drawcheck.py ROM : is the mask actually DRAWN correctly, including after the camera scrolls (hook H2)?
30x20 four-army map (mkstates.py) with tanks and artillery poked all over it. R, then the cursor is walked across the
map; at each stop every on-screen map cell of the range overlay (BG0 buffer 0x02012B40) is compared with mask + move plane:
  reachable+threatened  4 stripe tiles, red palette bank 10
  reachable only        4 stripe tiles, not bank 10
  threatened only       checker (top-left and bottom-right tiles), bank 10
  neither               blank
Then B: palette banks 10 and 11 must be what they were before R was pressed.  Exit 1 on any difference."""
import os, sys, struct, subprocess, tempfile, re
T = os.path.dirname(os.path.abspath(__file__)); G = os.path.join(T, '..', 'tools', 'gbarun')
ROM = sys.argv[1]; D = tempfile.mkdtemp(prefix='draw-')
enemies = []
for army, col, row in ((2, 8, 1), (3, 1, 9), (4, 9, 8)):
    for i, (dx, dy) in enumerate(((0, 0), (6, 3), (12, 0), (18, 4), (3, 9), (15, 8))):
        enemies.append(f'{army},{i+2},{5 if i % 3 else 10},{(col+dx) % 30},{(row+dy) % 20}')
enemies.append('2,20,5,7,3')    # one tank close to the selected infantry, so some reachable tiles are threatened
pokes = subprocess.run([sys.executable, os.path.join(T, 'scn.py'), '30'] + enemies, capture_output=True, text=True).stdout.split('; ')
L = [f'state_load {T}/states/big_sel.st', 'wait 4'] + pokes + ['wait 20', f'dump 0x03001EF0 0x200 {D}/pal0', 'tap R', 'wait 200']
stops = [[], ['RIGHT'] * 22, ['DOWN'] * 14, ['LEFT'] * 24, ['UP'] * 16]
for n, moves in enumerate(stops):
    for k in moves: L += [f'tap {k}', 'wait 10']
    L += ['wait 90', f'dump 0x02000000 0x3F000 {D}/e{n}', f'shot {D}/s{n}.ppm']
L += ['tap B', 'wait 90', f'dump 0x03001EF0 0x200 {D}/pal1']
p = subprocess.run([G, ROM, '-'], input='\n'.join(L) + '\n', text=True, capture_output=True)
if p.returncode: print('gbarun failed', p.returncode, p.stdout[-500:], p.stderr[-500:]); sys.exit(1)
ONLY_IN_RANGE = bool(int(re.search(r'THREAT_ONLY_IN_RANGE\s+(\d)', open(os.path.join(T, '..', 'src', 'config.h')).read()).group(1)))
M, BG, MASK = 0x157F8, 0x12B40, 0x3E014
bad, seen = [], {'reach+threat': 0, 'reach': 0, 'threat': 0, 'blank': 0}
cams = []
for n in range(len(stops)):
    e = open(f'{D}/e{n}', 'rb').read()
    W, H, sx, sy = struct.unpack_from('<HHhh', e, M); cx, cy = struct.unpack_from('<HH', e, M + 0x0C)
    cams.append((sx >> 4, sy >> 4))
    for y in range(sy >> 4, min((sy >> 4) + 10, H)):
        for x in range(sx >> 4, min((sx >> 4) + 15, W)):
            off = BG + 2 * (((x - cx) & 15) * 2 + ((y - cy) & 15) * 64)
            q = [struct.unpack_from('<H', e, off + d)[0] for d in (0, 2, 64, 66)]
            tile = [v & 0x3FF for v in q]; bank = [v >> 12 for v in q]
            reach = e[M + 0x2852 + y * W + x] < 0x80; th = bool(e[MASK + y * W + x])
            stripes = tile == [0x170, 0x171, 0x172, 0x173]
            checker = tile == [0x170, 0x174, 0x174, 0x173] and bank[0] == bank[3] == 10
            if reach and th: kind, ok = 'reach+threat', stripes and bank == [10] * 4
            elif reach: kind, ok = 'reach', stripes and 10 not in bank
            elif th: kind, ok = 'threat', (tile == [0x174] * 4 if ONLY_IN_RANGE else checker)
            else: kind, ok = 'blank', tile == [0x174] * 4
            seen[kind] += 1
            if not ok: bad.append((n, x, y, kind, [hex(v) for v in q]))
a = open(f'{D}/pal0', 'rb').read(); b = open(f'{D}/pal1', 'rb').read()
pal = [k for k in (10, 11) if a[k * 32:k * 32 + 32] != b[k * 32:k * 32 + 32]]
print('camera stops', cams, 'cells checked', seen)
fail = []
if len(set(cams)) < 3: fail.append('camera did not scroll (test is not exercising the scroll path)')
if min(seen.values()) == 0: fail.append('a tile class never appeared on screen: ' + str(seen))
if bad: fail.append(f'{len(bad)} overlay cells drawn wrong, first (stop, x, y, expected, entries): {bad[:3]}')
if pal: fail.append(f'palette bank(s) {pal} not restored after B')
for f in fail: print('FAILSIG: draw: ' + f)
print('DRAWCHECK ' + ('FAILED, screenshots in ' + D if fail else 'OK'))
if not fail:
    import shutil; shutil.rmtree(D)
sys.exit(1 if fail else 0)
