#!/usr/bin/env python3
"""realsuite.py: runs realgame.py checks over a list of scenes; prints one line per (scene, tile) and a summary."""
import random, sys
from realgame import *
SEA = [(x, y, 7) for x in range(4, 13) for y in range(6, 10)]
SC = [
 ('inf_vs_tank',        dict(S=(1,), S0=(3, 7), E=[(5, 9, 8)])),
 ('inf_vs_tank_noammo', dict(S=(1,), S0=(3, 7), E=[(5, 9, 8, 0)])),
 ('inf_vs_tank_fuel2',  dict(S=(1,), S0=(3, 7), E=[(5, 9, 8, 9, 2)])),
 ('inf_vs_inf',         dict(S=(1,), S0=(3, 7), E=[(1, 8, 4)])),
 ('inf_vs_mech',        dict(S=(1,), S0=(3, 7), E=[(2, 8, 3)])),
 ('inf_vs_recon',       dict(S=(1,), S0=(3, 7), E=[(6, 12, 8)])),
 ('copter_vs_aa',       dict(S=(19,), S0=(3, 7), E=[(14, 9, 8)])),
 ('inf_vs_aa_noammo',   dict(S=(1,), S0=(3, 7), E=[(14, 9, 8, 0)])),
 ('copter_vs_arty',     dict(S=(19,), S0=(3, 7), E=[(10, 8, 8)])),
 ('inf_vs_arty_max',    dict(S=(1,), S0=(3, 7), E=[(10, 8, 8)])),
 ('inf_vs_arty_andy',   dict(S=(1,), S0=(3, 7), E=[(10, 8, 8)], co2=1)),
 ('inf_vs_arty_grit',   dict(S=(1,), S0=(3, 7), E=[(10, 8, 8)], co2=5)),
 ('inf_vs_arty_noammo', dict(S=(1,), S0=(3, 7), E=[(10, 8, 8, 0)])),
 ('inf_vs_rockets',     dict(S=(1,), S0=(3, 7), E=[(11, 8, 4)])),
 ('inf_vs_missiles',    dict(S=(1,), S0=(3, 7), E=[(15, 8, 8)])),
 ('copter_vs_missiles', dict(S=(19,), S0=(3, 7), E=[(15, 8, 4)])),
 ('copter_vs_fighter',  dict(S=(19,), S0=(1, 8), E=[(16, 12, 2)])),
 ('inf_vs_fighter',     dict(S=(1,), S0=(3, 7), E=[(16, 8, 8)])),
 ('inf_vs_bomber',      dict(S=(1,), S0=(1, 8), E=[(17, 12, 2)])),
 ('tank_vs_mech_noammo',dict(S=(5,), S0=(3, 7), E=[(2, 8, 8, 0)])),
 ('mdtank_vs_inf',      dict(S=(3,), S0=(3, 7), E=[(1, 8, 8)])),
 ('inf_vs_apc',         dict(S=(1,), S0=(3, 7), E=[(7, 8, 8)])),
 ('fighter_vs_tank',    dict(S=(16,), S0=(3, 7), E=[(5, 8, 8)])),
 ('fighter_vs_aa',      dict(S=(16,), S0=(3, 7), E=[(14, 8, 8)])),
 ('tcopter_vs_bcopter', dict(S=(20,), S0=(3, 7), E=[(19, 10, 3)])),
 ('bridge_blocked',     dict(S=(1,), S0=(1, 7), E=[(5, 7, 3)], own=[(5, 7, 5)])),
 ('bridge_self_block',  dict(S=(5,), S0=(7, 5), E=[(5, 7, 3)])),
 ('divedsub_vs_cruiser',dict(S=(24, 0x20), S0=(5, 7), E=[(22, 9, 8)], ter=SEA)),
 ('divedsub_vs_sub',    dict(S=(24, 0x20), S0=(5, 7), E=[(24, 9, 8)], ter=SEA)),
 ('divedsub_vs_bship',  dict(S=(24, 0x20), S0=(5, 7), E=[(21, 9, 8)], ter=SEA)),
 ('divedsub_vs_bomber', dict(S=(24, 0x20), S0=(5, 7), E=[(17, 9, 4)], ter=SEA)),
 ('sub_vs_bship',       dict(S=(24,), S0=(5, 7), E=[(21, 9, 8)], ter=SEA)),
 ('sub_vs_bcopter',     dict(S=(24,), S0=(5, 7), E=[(19, 9, 4)], ter=SEA)),
 ('sub_vs_cruiser',     dict(S=(24,), S0=(5, 7), E=[(22, 9, 8)], ter=SEA)),
 ('copter_vs_cruiser',  dict(S=(19,), S0=(5, 7), E=[(22, 9, 8)], ter=SEA)),
 ('lander_vs_cruiser',  dict(S=(23,), S0=(5, 7), E=[(22, 9, 8)], ter=SEA)),
 ('lander_vs_lander',   dict(S=(23,), S0=(5, 7), E=[(23, 9, 8)], ter=SEA)),
 ('bship_vs_sub',       dict(S=(21,), S0=(5, 7), E=[(24, 9, 8)], ter=SEA)),
 ('cruiser_vs_sub_noammo', dict(S=(22,), S0=(5, 7), E=[(24, 9, 8, 0)], ter=SEA)),
]
only = sys.argv[1:] 
run(BASE, ['wait 4'] + dumps('hh'), HH); e0, _ = load('hh')
ok = bad = 0; rnd = random.Random(11)
for name, sc in SC:
    if only and name not in only: continue
    m = hack_mask(sc, e0)
    occ = {(u[1], u[2]) for u in sc['E']} | {(u[1], u[2]) for u in sc.get('own', [])}
    def nb(x, y): return [(x + dx, y + dy) for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)) if 0 <= x + dx < W and 0 <= y + dy < H]
    edge1 = [(x, y) for y in range(H) for x in range(W) if m[y][x] and (x, y) not in occ and any(not m[b][a] for a, b in nb(x, y))]
    edge0 = [(x, y) for y in range(H) for x in range(W) if not m[y][x] and (x, y) not in occ and any(m[b][a] for a, b in nb(x, y))]
    any1 = [(x, y) for y in range(H) for x in range(W) if m[y][x] and (x, y) not in occ]
    any0 = [(x, y) for y in range(H) for x in range(W) if not m[y][x] and (x, y) not in occ]
    picks = rnd.sample(edge1, min(2, len(edge1))) + rnd.sample(edge0, min(2, len(edge0)))
    if not edge1 and any1: picks += rnd.sample(any1, 1)
    if not picks: picks = rnd.sample(any0, 2)
    print('SCENE', name, 'mask tiles', sum(map(sum, m)), flush=True)
    for p in picks:
        hit, tried = real(sc, e0, p)
        _, i = load('rgA'); w = i[0x433C]
        good = (bool(m[p[1]][p[0]]) == hit)
        ok += good; bad += not good
        print('  %-3s p=%s mask=%d real=%s weather@P2=%d %s' % ('OK' if good else 'BAD', p, m[p[1]][p[0]], 'ATTACK' if hit else 'none', w, tried), flush=True)
print('REAL-GAME CONFIRMATIONS: agree %d, disagree %d' % (ok, bad))
