#!/usr/bin/env python3
"""realgame.py: confirm the hack's mask against what the unmodified game lets the enemy do.
Human-vs-human Vs battle (state tmp/states/hh_nofog.st, Andy P1 vs Max P2, Brace Range 15x10).
For a scene and a tile p: (1) patched ROM, P1 turn: select S at its start cell, press R, read mask[p];
(2) UNPATCHED ROM: S placed on p, P1 ends the turn, P2 selects E, moves next to S (every reachable free neighbour, or stays put
for indirect units), picks the first menu entry and confirms a target. 'attacked' = S lost HP / died or E spent ammo or the game
entered target selection and E ended with the acted flag while S or E changed."""
import sys
from rv import *
HH = TMP + '/states/hh_nofog.st'; W = 15; H = 10
def moves(c, t):
    L = []
    dx = t[0] - c[0]; dy = t[1] - c[1]
    L += ['tap %s' % ('RIGHT' if dx > 0 else 'LEFT'), 'wait 4'] * abs(dx)
    L += ['tap %s' % ('DOWN' if dy > 0 else 'UP'), 'wait 4'] * abs(dy)
    return L
def U8(e, a): return e[a - 0x02000000]
def setup(e0, sc, spos):
    L = clear_army(e0, [2])
    for uid in range(2, 51): L.append('poke8 %#x 0' % (U + uid * 12))
    for i in range(W * H):
        for pl in (0x12, 0x51A):
            v = e0[M - 0x02000000 + pl + i]
            if v and (v >> 6) == 0: L.append('poke8 %#x 0' % (M + pl + i))
    st = sc['S']
    L += unit_pokes(W, 1, 1, st[0], spos[0], spos[1], flags=st[1] if len(st) > 1 else 0)
    for n, u in enumerate(sc['E']):   # (type,x,y[,ammo[,fuel]]) army 2 slots 1..
        L += unit_pokes(W, 2, n + 1, u[0], u[1], u[2], u[3] if len(u) > 3 else None, u[4] if len(u) > 4 else None)
    for n, u in enumerate(sc.get('own', [])):   # extra P1 units (blockers)
        L += unit_pokes(W, 1, n + 2, u[0], u[1], u[2])
    for (x, y, t) in sc.get('ter', []): L.append('poke8 %#x %d' % (M + 0x1432 + y * W + x, t))
    if 'co2' in sc: L.append('poke8 %#x %d' % (ARM + 2 * 0x68 + 0x1D, sc['co2']))
    return L
def hack_mask(sc, e0):
    L = ['wait 4'] + setup(e0, sc, sc['S0']) + ['wait 2'] + moves((0, 8), sc['S0']) + ['tap A', 'wait 40', 'peek16 0x030035EC', 'tap R', 'wait 200'] + dumps('rgm') + [shot('rgm')]
    out = run(HACK, L, HH); e, i = load('rgm')
    assert e[T - 0x02000000 + 4:T - 0x02000000 + 7] == b'\1\1\1', (out, e[T - 0x02000000:T - 0x02000000 + 8].hex())
    return mask(e)
def real(sc, e0, p, verbose=False):
    """returns (attacked, tried) for S standing on p."""
    L = ['wait 4'] + setup(e0, sc, p) + ['wait 2', 'tap SELECT', 'wait 40', 'tap UP', 'wait 20', 'tap A', 'wait 60', 'tap A', 'wait 300', 'peek16 0x030036AC', 'peek16 0x030035EC'] + dumps('rgA') + ['state_save %s/rgA.st' % TMP]
    out = run(BASE, L, HH); e, i = load('rgA')
    assert 'peek16 030036ac = 0002' in out and 'peek16 030035ec = 0000' in out, out
    cur = struct.unpack_from('<hh', i, 0x36A4)
    Eid = 65; E = e[U - 0x02000000 + Eid * 12:][:12]
    if E[0] == 0: return (False, ['E gone at day start'])
    L = ['wait 4'] + moves(cur, (E[2], E[3])) + ['tap A', 'wait 40', 'peek16 0x030035EC', 'peek32 0x030036A4'] + dumps('rgB') + ['state_save %s/rgB.st' % TMP]
    out = run(BASE, L, TMP + '/rgA.st'); e, i = load('rgB')
    if 'peek16 030035ec = 0001' not in out: return (False, ['E not selectable: ' + out[-200:]])
    mv = e[M - 0x02000000 + 0x2852:][:W * H]; vis = e[M - 0x02000000 + 0x12:][:W * H]
    S = e[U - 0x02000000 + 12:][:12]
    indirect = rom[0x282FCC + E[0] * 0x70 + 0x11] > 1
    cands = [(E[2], E[3])] if indirect else [(p[0] + dx, p[1] + dy) for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1))]
    tried = []; hit = False
    for n in cands:
        if not (0 <= n[0] < W and 0 <= n[1] < H): continue
        c = n[1] * W + n[0]
        if mv[c] >= 0x80 or (vis[c] and vis[c] != Eid): tried.append((n, 'unreachable')); continue
        L = ['wait 4'] + moves((E[2], E[3]), n) + ['tap A', 'wait 50', shot('rg_menu'), 'tap A', 'wait 40', 'peek16 0x030035EC', shot('rg_tgt'), 'tap A', 'wait 2200', 'tap A', 'wait 600'] + dumps('rgC') + [shot('rg_end')]
        out = run(BASE, L, TMP + '/rgB.st'); e2, i2 = load('rgC')
        S2 = e2[U - 0x02000000 + 12:][:12]; E2 = e2[U - 0x02000000 + Eid * 12:][:12]
        st = re.search(r'peek16 030035ec = (\w+)', out).group(1)
        changed = (S2[0] == 0) or (S2[4] & 0x7F) < (S[4] & 0x7F) or (E2[0] and (struct.unpack_from('<H', E2, 4)[0] >> 7) < (struct.unpack_from('<H', E, 4)[0] >> 7)) or (E2[4] & 0x7F) < (E[4] & 0x7F) or E2[0] == 0
        tried.append((n, 'state=' + st, 'S hp %d->%s' % (S[4] & 0x7F, (S2[4] & 0x7F) if S2[0] else 'dead'), 'ATTACK' if changed else 'no attack'))
        if changed: hit = True; break
    return (hit, tried)
if __name__ == '__main__':
    run(BASE, ['wait 4'] + dumps('hh'), HH); e0, _ = load('hh')
    sc = dict(S=(1,), S0=(3, 7), E=[(5, 9, 8)])   # infantry vs tank
    m = hack_mask(sc, e0); print(show(m))
    for p in [(7, 8), (3, 7)]:
        print(p, 'mask', m[p[1]][p[0]], real(sc, e0, p, True))
