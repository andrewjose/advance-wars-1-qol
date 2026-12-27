#!/usr/bin/env python3
"""exits.py: every way out of the threat view; afterwards compare palette shadow, hardware palette, blend registers, BG0 buffer
and the rest of RAM with the unpatched ROM given the same inputs."""
import sys
from rv import *
SEL = ['wait 6']                      # near1: infantry (1,6) already selected, state 1
def cmp(name, cmds, state='near1', pre=[], expect_state=None):
    res = {}
    for tag, romp in (('b', BASE), ('h', HACK)):
        out = run(romp, pre + cmds + ['peek16 0x030035EC', 'peek16 0x04000050', 'peek16 0x04000052', 'peek32 0x0203E004', 'dump 0x05000000 0x400 %s/ex_%s_hw.bin' % (TMP, tag), 'dump 0x06007000 0x800 %s/ex_%s_vr.bin' % (TMP, tag)] + dumps('ex_' + tag) + [shot('ex_' + tag)], state)
        res[tag] = [l.split('] ')[1] for l in out.split('\n') if 'peek' in l]
    eb, ib = load('ex_b'); eh, ih = load('ex_h')
    pal = [x for x in range(0x1EF0, 0x22F0) if ib[x] != ih[x]]
    hw = open(TMP + '/ex_b_hw.bin', 'rb').read() != open(TMP + '/ex_h_hw.bin', 'rb').read()
    vr = open(TMP + '/ex_b_vr.bin', 'rb').read() != open(TMP + '/ex_h_vr.bin', 'rb').read()
    bg0 = eb[0x12B40:0x13340] != eh[0x12B40:0x13340]
    de = [x for x in range(0x3E000) if eb[x] != eh[x]]
    di = [x for x in range(0x8000) if ib[x] != ih[x] and not (0x36C0 <= x < 0x41D4) and x not in range(0x446C, 0x4470) and x not in range(0x4300, 0x4304) and x not in range(0x4224, 0x4228) and x not in range(0x443C, 0x4440) and x < 0x7800 and not (0x600 <= x < 0x650) and not (0x63B0 <= x < 0x63D4)]
    import filecmp
    fr = filecmp.cmp(TMP + '/ex_b.ppm', TMP + '/ex_h.ppm', False)
    okk = not pal and not hw and not vr and not bg0 and res['b'][:3] == res['h'][:3] and fr and not de and not di
    print('%-4s %-34s state/BLDCNT/BLDALPHA base %s hack %s T=%s | palShadow diffs %d, hwPal %s, BG0 %s, VRAM map %s, frame same %s, EWRAM diffs %d %s, IWRAM(other) diffs %d %s' % ('OK' if okk else 'DIFF', name, [r[-4:] for r in res['b'][:3]], [r[-4:] for r in res['h'][:3]], res['h'][3][-8:], len(pal), hw, bg0, vr, fr, len(de), [hex(0x02000000 + x) for x in de[:6]], len(di), [hex(0x03000000 + x) for x in di[:12]]))
    return okk
ON = ['tap R', 'wait 80']
W1 = ['poke8 0x0300433C 1']; W2 = ['poke8 0x0300433C 2']
for wname, wp in (('clear', []), ('weather1', ['wait 4'] + W1 + ['tap B', 'wait 40', 'tap A', 'wait 40']), ('weather2', ['wait 4'] + W2 + ['tap B', 'wait 40', 'tap A', 'wait 40'])):
    cmp(wname + ' R on, R off (still selected)', SEL + ON + ['tap R', 'wait 40'], pre=wp)
    cmp(wname + ' R on, B', SEL + ON + ['tap B', 'wait 60'], pre=wp)
    cmp(wname + ' R on, move, Wait', SEL + ON + ['tap UP', 'wait 20', 'tap UP', 'wait 20', 'tap A', 'wait 60', 'tap A', 'wait 80'], pre=wp)
    cmp(wname + ' R on, move, menu shown', SEL + ON + ['tap UP', 'wait 20', 'tap UP', 'wait 20', 'tap A', 'wait 60'], pre=wp)
    cmp(wname + ' R on, move, menu, B, B', SEL + ON + ['tap UP', 'wait 20', 'tap UP', 'wait 20', 'tap A', 'wait 60', 'tap B', 'wait 80', 'tap B', 'wait 60'], pre=wp)
cmp('R then B next frame (mid-compute)', SEL + ['hold R 1', 'hold B 4', 'wait 60'])
cmp('R+B same frame', SEL + ['hold R+B 4', 'wait 60'])
cmp('R+A same frame', SEL + ['hold R+A 4', 'wait 60', 'tap B', 'wait 60', 'tap B', 'wait 60'])
cmp('R on, START SELECT L in state 1, B', SEL + ON + ['tap START', 'wait 30', 'tap SELECT', 'wait 30', 'tap L', 'wait 30', 'tap B', 'wait 60'])
cmp('R on, R x5 fast, B', SEL + ['tap R'] * 5 + ['tap B', 'wait 60'])
cmp('R on, B, Intel screen, back', SEL + ON + ['tap B', 'wait 60', 'tap R', 'wait 120', 'tap B', 'wait 120'])
cmp('R on, B, menu Intel/Options, back', SEL + ON + ['tap B', 'wait 60', 'tap SELECT', 'wait 40', 'tap DOWN', 'wait 20', 'tap A', 'wait 120', 'tap B', 'wait 120', 'tap B', 'wait 60'])
cmp('fog: R on, B', SEL + ['tap UP', 'wait 20', 'tap UP', 'wait 20', 'tap RIGHT', 'wait 30', 'tap A', 'wait 40'] + ON + ['tap B', 'wait 60'], state='bat_fog')
cmp('fog: R on, move, Wait', SEL + ['tap UP', 'wait 20', 'tap UP', 'wait 20', 'tap RIGHT', 'wait 30', 'tap A', 'wait 40'] + ON + ['tap UP', 'wait 20', 'tap UP', 'wait 20', 'tap A', 'wait 60', 'tap A', 'wait 80'], state='bat_fog')
cmp('21x18: R on, scroll, B', SEL + ON + ['tap DOWN', 'wait 10'] * 8 + ['tap RIGHT', 'wait 10'] * 8 + ['tap B', 'wait 80'], state='pyr_scn')
cmp('30x20: R on, scroll far, B', SEL + ON + ['hold DOWN 120', 'hold RIGHT 160', 'wait 20', 'tap B', 'wait 80'], state='big_sel')
