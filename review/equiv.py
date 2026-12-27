#!/usr/bin/env python3
"""equiv.py: base ROM vs patched ROM under identical inputs. Variants: never (R never pressed), used_off (view used on several
selections, switched off before End), left_on (view left on through the CPU turn). Compares all EWRAM below 0x0203E000, all IWRAM,
the saved-game file written from the map menu after the CPU turn, and the last frame."""
import sys, filecmp
from rv import *
def script(variant):
    R = (variant != 'never')
    L = ['wait 6', 'tap UP', 'wait 20', 'tap UP', 'wait 20', 'tap RIGHT', 'wait 30', 'tap A', 'wait 40']            # select infantry (1,6)
    if R: L += ['tap R', 'wait 100', 'tap R', 'wait 30', 'tap R', 'wait 60']                                       # on, off, on
    L += ['tap UP', 'wait 20', 'tap A', 'wait 60', 'tap B', 'wait 60']                                             # dest, menu, cancel back to range (H3 again)
    if R: L += ['wait 60']
    L += ['tap A', 'wait 60', 'tap A', 'wait 60']                                                                  # dest again, Wait
    L += ['tap DOWN', 'wait 20', 'tap DOWN', 'wait 20', 'tap A', 'wait 60']                                        # select mech (1,7)
    if R: L += ['wait 60']
    L += ['tap RIGHT', 'wait 20', 'tap RIGHT', 'wait 20', 'tap A', 'wait 60', 'tap A', 'wait 60']                  # move + wait
    L += ['tap UP', 'wait 20', 'tap A', 'wait 60']                                                                 # something at (3,6): mech
    if variant == 'used_off': L += ['tap R', 'wait 30']                                                            # view off again
    L += ['tap B', 'wait 40', 'tap SELECT', 'wait 40', 'tap UP', 'wait 20', 'tap A', 'wait 60', 'tap A', 'wait 1500']   # End turn, CPU plays
    L += ['peek16 0x030036AC', 'peek32 0x0203E004']
    return L
def after(tag):
    return dumps(tag) + [shot(tag), 'tap SELECT', 'wait 40', 'tap DOWN', 'wait 20', 'tap DOWN', 'wait 20', 'tap A', 'wait 60', shot(tag + '_s1'), 'tap A', 'wait 400', shot(tag + '_s2'),
                         'sav_out %s/%s.sav' % (TMP, tag)] + dumps(tag + '2')
state = sys.argv[1] if len(sys.argv) > 1 else 'bat_nofog'
for variant in ('never', 'used_off', 'left_on'):
    for name, romp in (('base', BASE), ('hack', HACK)):
        out = run(romp, script(variant) + after('eq_' + name), state)
        print(variant, name, [l for l in out.split('\n') if 'peek' in l or 'sav' in l])
    for t in ('eq_%s', 'eq_%s2'):
        eb, ib = load(t % 'base'); eh, ih = load(t % 'hack')
        de = [x for x in range(0x3E000) if eb[x] != eh[x]]; di = [x for x in range(0x8000) if ib[x] != ih[x]]
        print(' ', variant, t, 'EWRAM diffs', len(de), [hex(0x02000000 + x) for x in de[:12]], 'IWRAM diffs', len(di), [hex(0x03000000 + x) for x in di[:24]])
    sb = open(TMP + '/eq_base.sav', 'rb').read(); sh = open(TMP + '/eq_hack.sav', 'rb').read()
    print(' ', variant, 'save file identical:', sb == sh, len(sb), 'nonFF bytes', sum(1 for b in sb if b != 0xFF), 'frame identical:', filecmp.cmp(TMP + '/eq_base.ppm', TMP + '/eq_hack.ppm', False), filecmp.cmp(TMP + '/eq_base_s2.ppm', TMP + '/eq_hack_s2.ppm', False))
