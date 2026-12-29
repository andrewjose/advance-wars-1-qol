#!/usr/bin/env python3
"""rw_debugload.py : negative control for the rewind tests, on the ORIGINAL game (spec/SPEC-v0.2.md 12 step 2).

Builds a throw-away ROM in TMPDIR in which the map menu's Options entry runs the retail ROM's unused debug loader
(0x0802E0FC), saves, plays a move, loads. The battle comes back, but the per-frame callback list is left empty
and the random number generator differs from the saved one: the two things the rewind has to repair.
Never ship that ROM."""
import os, struct, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rw_lib as L, rw_cmp

d = tempfile.mkdtemp(prefix='rwdbg-')
rom = bytearray(open(L.BASE, 'rb').read())
assert struct.unpack_from('<I', rom, 0x28B73C)[0] != 0x0802E0FD
struct.pack_into('<I', rom, 0x28B73C, 0x0802E0FD)
path = os.path.join(d, 'debugload.gba')
open(path, 'wb').write(rom)

p = L.P(dumps=d)
p.go(5, 7).save_game().go(5, 7).wait(30).dumpall('saved')
p.act(4, 5, 4, 5).go(5, 7).wait(30).dumpall('moved')
p.open_menu().k('DOWN').k('DOWN').k('DOWN').a(120).idle().wait(30).dumpall('loaded')
p.run(path, 'rw_sp')
saved, moved, loaded = (L.load(d, n) for n in ('saved', 'moved', 'loaded'))
ok = True


def check(what, cond):
    global ok
    ok &= bool(cond)
    print(('ok   ' if cond else 'FAIL ') + what)


check('the move changed the battle', rw_cmp.diff(saved, moved))
check('debug load restores the units', L.peek(loaded, 0x02019F34, 4) == L.peek(saved, 0x02019F34, 4)
      and rw_cmp.part(loaded, 0x02019F34, 0xC00) == rw_cmp.part(saved, 0x02019F34, 0xC00))
check('callback list was full before', any(rw_cmp.part(saved, 0x03000000, 0x40)))
check('callback list is EMPTY after the bare load', not any(rw_cmp.part(loaded, 0x03000000, 0x40)))
check('random number state differs after the bare load', L.peek(loaded, 0x03001D30, 4) != L.peek(saved, 0x03001D30, 4))
print('RW DEBUGLOAD ' + ('PASS' if ok else 'FAIL'))
sys.exit(0 if ok else 1)
