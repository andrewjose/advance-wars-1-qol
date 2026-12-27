#!/usr/bin/env python3
"""fogleak.py N SEED STATE: for random scenes with some enemy units hidden (true plane + record only), compare the hack's whole RAM
block, timing diagnostics, BG0 tilemap and screenshot with a run where the hidden units do not exist at all."""
import sys, random, filecmp
from rv import *
N = int(sys.argv[1]); seed = int(sys.argv[2]); state = sys.argv[3]
run(BASE, ['wait 2'] + dumps('fl0'), state); e0, i0 = load('fl0')
W, H = struct.unpack_from('<HH', e0, M - 0x02000000); sid = i0[0x41F8]
live = {(u >> 6) + 1 for u in range(1, 256) if e0[U - 0x02000000 + u * 12]}
myarmy = (sid >> 6) + 1; myteam = e0[ARM - 0x02000000 + myarmy * 0x68 + 0x26]
enemies = [a for a in live if e0[ARM - 0x02000000 + a * 0x68 + 0x26] != myteam]
types = [1, 2, 3, 5, 6, 7, 10, 11, 14, 15, 16, 17, 19, 20, 21, 22, 24]
bad = 0; nh = 0
for k in range(N):
    rnd = random.Random(seed * 7919 + k)
    base = clear_army(e0, enemies); occ = set()
    for i in range(W * H):
        if e0[M - 0x02000000 + 0x51A + i] and (e0[M - 0x02000000 + 0x51A + i] >> 6) + 1 not in enemies: occ.add((i % W, i // W))
    vis = []; hid = []
    for a in enemies:
        for s in range(1, rnd.randrange(3, 10)):
            while True:
                x, y = rnd.randrange(W), rnd.randrange(H)
                if (x, y) not in occ: break
            occ.add((x, y)); t = rnd.choice(types)
            if rnd.random() < 0.5: hid += unit_pokes(W, a, s, t, x, y, hidden=1); nh += 1
            else: vis += unit_pokes(W, a, s, t, x, y)
    res = []
    for tag, pk in (('A', base + vis + hid), ('B', base + vis)):
        out = run(HACK, ['wait 2'] + pk + ['wait 2', 'maxcycles 0x0802F1BA 0x0802F1BE R 300', 'wait 10', 'dump 0x0203E000 0x4F0 %s/fl_%s.bin' % (TMP, tag), 'dump 0x02012B40 0x800 %s/fl_%s_bg.bin' % (TMP, tag), 'shot %s/fl_%s.ppm' % (TMP, tag)], state)
        res.append(re.search(r'maxcycles n=(\d+) max=(\d+) sum=(\d+)', out).groups())
    a = open(TMP + '/fl_A.bin', 'rb').read(); b = open(TMP + '/fl_B.bin', 'rb').read()
    same = a == b and filecmp.cmp(TMP + '/fl_A_bg.bin', TMP + '/fl_B_bg.bin', False) and filecmp.cmp(TMP + '/fl_A.ppm', TMP + '/fl_B.ppm', False)
    dc = int(res[0][2]) - int(res[1][2]); 
    if not same or a[4:7] != b'\1\1\1': bad += 1; print('LEAK case', k, [hex(j) for j in range(len(a)) if a[j] != b[j]][:10], res)
    if k < 5 or abs(dc) > 2000: print('case', k, 'cycles in tick: with hidden', res[0], 'without', res[1], 'diff', dc, 'frames', a[0x12], b[0x12])
print('fogleak', state, 'cases', N, 'hidden units placed', nh, 'differences', bad)
