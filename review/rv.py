#!/usr/bin/env python3
"""rv.py: reviewer's own harness around tools/gbarun (read-only use of test/states)."""
import subprocess, os, struct, sys, re
R = os.path.dirname(os.path.abspath(__file__)); A = os.path.dirname(R)
G = os.path.join(A, 'tools', 'gbarun'); BASE = os.path.join(A, 'base.gba'); HACK = os.path.join(A, 'out', 'aw1-qol-v0.1-threat-range.gba')
ST = os.path.join(A, 'test', 'states'); TMP = os.path.join(R, 'tmp')
M = 0x020157F8; U = 0x02019F34; ARM = 0x0201AB34; T = 0x0203E000
rom = open(BASE, 'rb').read()
def run(romp, cmds, state=None, tag='x'):
    L = []
    if state: L += ['state_load %s' % (state if '/' in state else '%s/%s.st' % (ST, state)), 'wait 2']
    L += cmds
    p = subprocess.run([G, romp, '-'], input='\n'.join(L) + '\n', text=True, capture_output=True)
    return p.stdout + p.stderr
def dumps(tag): return ['dump 0x02000000 0x40000 %s/%s_e.bin' % (TMP, tag), 'dump 0x03000000 0x8000 %s/%s_i.bin' % (TMP, tag)]
def load(tag): return open('%s/%s_e.bin' % (TMP, tag), 'rb').read(), open('%s/%s_i.bin' % (TMP, tag), 'rb').read()
def shot(name): return 'shot %s/%s.ppm' % (TMP, name)
def png(name, scale=1):
    from PIL import Image
    im = Image.open('%s/%s.ppm' % (TMP, name)).convert('RGB')
    if scale != 1: im = im.resize((im.width * scale, im.height * scale), 0)
    im.save('%s/%s.png' % (TMP, name)); return '%s/%s.png' % (TMP, name)
def unit_pokes(W, a, s, t, x, y, ammo=None, fuel=None, flags=0, hidden=0, hp=100):
    ut = 0x282FCC + t * 0x70
    if ammo is None: ammo = rom[ut + 0xD]
    if fuel is None: fuel = rom[ut + 0x12]
    uid = ((a - 1) << 6) | s; ua = U + uid * 12; c = y * W + x
    o = ['poke8 %#x %d' % (ua, t), 'poke8 %#x %d' % (ua + 1, flags), 'poke8 %#x %d' % (ua + 2, x), 'poke8 %#x %d' % (ua + 3, y),
         'poke16 %#x %d' % (ua + 4, hp | (ammo << 7)), 'poke8 %#x %d' % (ua + 6, fuel), 'poke8 %#x 0' % (ua + 7), 'poke8 %#x 0' % (ua + 8),
         'poke8 %#x %d' % (M + 0x51A + c, uid)]
    if not hidden: o.append('poke8 %#x %d' % (M + 0x12 + c, uid))
    return o
def clear_army(e, armies):
    W, H = struct.unpack_from('<HH', e, M - 0x02000000); L = []
    for i in range(W * H):
        for pl in (0x12, 0x51A):
            v = e[M - 0x02000000 + pl + i]
            if v and (v >> 6) + 1 in armies: L.append('poke8 %#x 0' % (M + pl + i))
    for a in armies:
        for s in range(1, 51): L.append('poke8 %#x 0' % (U + (((a - 1) << 6) | s) * 12))
    return L
def mask(e):
    W, H = struct.unpack_from('<HH', e, M - 0x02000000); o = T - 0x02000000 + 0x14
    return [[e[o + y * W + x] for x in range(W)] for y in range(H)]
def show(m): return '\n'.join(''.join('#' if v else '.' for v in r) for r in m)
