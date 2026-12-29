#!/usr/bin/env python3
"""luck.py ROM [rewind] : the same attack with the target screen left open 0..11 frames longer (after a rewind if given).
Prints the random state before and after the wait and the attacker's HP afterwards. Run it on the base ROM and on the hack:
the results are the same line by line. Needs the states of test/rw_states.py."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'test'))
import rw_lib as L, rw_scen
UNITS = 0x02019F34
for k in range(12):
    s = rw_scen.SCEN['sp']
    p = s.new()
    if len(sys.argv) > 2:
        p.act(4, 5, 4, 5).go(*s.home).rewind(sys.argv[1])
    p.move(8, 5, 9, 4).a(40).x('peek32 0x03001D30').wait(k).x('peek32 0x03001D30').a(60).idle()
    a, b, hp = L.peeks(p.x('peek16 %#x' % (UNITS + 2 * 12 + 4)).run(sys.argv[1], s.state))
    print('%2d frames  %08x -> %08x  attacker HP %d' % (k, a, b, hp & 127))
