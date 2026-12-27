#!/usr/bin/env python3
"""fuzz_rv.py N SEED [state] : random scenes, hack mask vs reviewer's model."""
import sys, random
from rv import *
import mymodel
N = int(sys.argv[1]); seed = int(sys.argv[2]); state = sys.argv[3] if len(sys.argv) > 3 else 'near1'
out = run(BASE, ['wait 2'] + dumps('fz0'), state); e0, i0 = load('fz0')
W, H = struct.unpack_from('<HH', e0, M - 0x02000000)
sid = i0[0x41F8]; S0 = e0[U - 0x02000000 + sid * 12:][:12]
live = {(u >> 6) + 1 for u in range(1, 256) if e0[U - 0x02000000 + u * 12]}
myarmy = (sid >> 6) + 1; myteam = e0[ARM - 0x02000000 + myarmy * 0x68 + 0x26]
enemies = [a for a in range(1, 5) if e0[ARM - 0x02000000 + a * 0x68 + 0x26] != myteam and a in live]
allies = [a for a in range(1, 5) if a != myarmy and a not in enemies and a in live]
types = [1, 2, 3, 5, 6, 7, 10, 11, 14, 15, 16, 17, 19, 20, 21, 22, 23, 24]
ter0 = [b & 31 for b in e0[M - 0x02000000 + 0x1432:][:W * H]]
bad = 0
for k in range(N):
    rnd = random.Random(seed * 100000 + k)
    L = clear_army(e0, enemies + allies)
    occ = {(S0[2], S0[3])}
    for i in range(W * H):
        v = e0[M - 0x02000000 + 0x12 + i]
        if v and (v >> 6) + 1 == myarmy: occ.add((i % W, i // W))
    st = rnd.choice(types); sflags = S0[1] | (0x20 if st == 24 and rnd.random() < 0.5 else 0)
    L += ['poke8 %#x %d' % (U + sid * 12, st), 'poke8 %#x %d' % (U + sid * 12 + 1, sflags)]
    # terrain: sprinkle sea / reef / shoal / port so ships can move
    if rnd.random() < 0.5:
        x0 = rnd.randrange(W - 5); y0 = rnd.randrange(H - 4)
        for y in range(y0, y0 + 4):
            for x in range(x0, x0 + 5):
                L.append('poke8 %#x %d' % (M + 0x1432 + y * W + x, (e0[M - 0x02000000 + 0x1432 + y * W + x] & 0xE0) | rnd.choice([7, 7, 7, 7, 19, 13, 11])))
    L.append('poke8 %#x %d' % (0x03004310 + 0x2C, rnd.randrange(3)))
    for a in enemies + allies:
        L.append('poke8 %#x %d' % (ARM + a * 0x68 + 0x1D, rnd.randrange(1, 12)))
        L.append('poke8 %#x %d' % (ARM + a * 0x68 + 0x1E, rnd.randrange(2)))
        for s in range(1, rnd.randrange(2, 9)):
            while True:
                x, y = rnd.randrange(W), rnd.randrange(H)
                if (x, y) not in occ: break
            occ.add((x, y)); t = rnd.choice(types); ut = 0x282FCC + t * 0x70
            ammo = rnd.choice([0, 1, rom[ut + 0xD]]) if rom[ut + 0xD] else 0
            fuel = rnd.choice([0, 1, 2, 5, rom[ut + 0x12]])
            hidden = 1 if rnd.random() < 0.15 else 0
            L += unit_pokes(W, a, s, t, x, y, ammo, fuel, 0, hidden)
    # final-check extras: properties under units, APCs next to units, day, base weather, weather rule, dived enemy subs
    placed = [(int(p.split()[1], 16), int(p.split()[2])) for p in L if p.startswith('poke8') and M + 0x51A <= int(p.split()[1], 16) < M + 0x51A + W * H and int(p.split()[2])]
    for adr, uid in placed:
        c = adr - (M + 0x51A)
        if rnd.random() < 0.45:
            L.append('poke8 %#x %d' % (M + 0x1432 + c, (rnd.choice(sorted(live)) << 5) | rnd.choice([6, 8, 14, 10, 11])))
        if rnd.random() < 0.3:
            x, y = c % W + rnd.choice([-1, 1, 0, 0]), c // W
            if x == c % W: y += rnd.choice([-1, 1])
            if 0 <= x < W and 0 <= y < H and (x, y) not in occ:
                occ.add((x, y)); a2 = rnd.choice(enemies + allies) if enemies + allies else (uid >> 6) + 1
                L += unit_pokes(W, a2, 30 + len([1 for q in L if 'APCMARK' in q]) % 15 + rnd.randrange(5), 7, x, y, hidden=1 if rnd.random() < 0.2 else 0)
    L += ['poke16 0x03004420 %d' % rnd.choice([1, 1, 2, 7]), 'poke8 0x0300433F %d' % rnd.randrange(3), 'poke8 0x0300433D %d' % rnd.randrange(3)]
    L += ['wait 2', 'tap R', 'wait 300'] + dumps('fz')
    run(HACK, L, state); e, i = load('fz')
    hdr = e[T - 0x02000000 + 4:T - 0x02000000 + 8]
    got = mask(e); want = mymodel.threat(e, i, sid)
    sens_r = globals().get('sens_r', 0) + (want != mymodel.threat(e, i, sid, resupply=False)); sens_o = globals().get('sens_o', 0) + (want != mymodel.threat(e, i, sid, olaf=False))
    if hdr[:3] != b'\x01\x01\x01' or got != want:
        bad += 1
        print('CASE', k, 'hdr', hdr.hex(), 'S type', st, 'flags', hex(sflags))
        for y in range(H): print(''.join('#' if g else '.' for g in got[y]), ''.join('#' if g else '.' for g in want[y]), ''.join('X' if g != w else ' ' for g, w in zip(got[y], want[y])))
        for uid in range(1, 256):
            u = e[U - 0x02000000 + uid * 12:][:12]
            if u[0]: print('  unit', uid, 'army', (uid >> 6) + 1, list(u), 'vis' if e[M - 0x02000000 + 0x12 + u[3] * W + u[2]] == uid else 'HIDDEN')
        print('  weather', i[0x433C], [(a, e[ARM - 0x02000000 + a * 0x68 + 0x1D], e[ARM - 0x02000000 + a * 0x68 + 0x1E]) for a in range(1, 5)])
        if bad >= 4: break
print('fuzz_rv', state, 'cases', k + 1, 'mismatches', bad, '| cases where the resupply rule matters:', sens_r, ' where the Olaf rule matters:', sens_o)
