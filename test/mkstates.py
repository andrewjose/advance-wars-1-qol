#!/usr/bin/env python3
"""mkstates.py : second half of state building (run after make_states.sh; about 10 s). From c_modemenu, on base.gba:
  unl_menu   Select Mode with every mode unlocked (poke 0x02012289=3, leave the menu and re-enter)
  dsn_saved  a 30x20 four-army map made in the game's own Design Maps editor and saved, back at Select Mode
  big_nofog / big_fog   Vs battle on it (fog off / on), cursor on the orange HQ (2,2)
  big_sel / big_fog_sel same with the orange infantry at (3,2) selected (cursor state 1)
The map is produced by the game itself, so all its structures are consistent."""
import os, subprocess, sys, struct, tempfile
T = os.path.dirname(os.path.abspath(__file__))

def t(k, after=60): return [f'tap {k}', f'wait {after}']

def design_editor(c):
    """drive unl_menu -> editor -> plains -> 4 HQs + 4 infantry -> save -> End.  c needs add(list) and check(label)."""
    c.add(t('DOWN'), t('DOWN'), t('DOWN'), t('A', 200))
    for _ in range(14): c.add(t('A', 120))
    c.add(t('B')); c.check('Design Maps editor')
    c.add(t('SELECT'), t('DOWN', 10), t('DOWN', 10), t('DOWN', 30), t('A', 80), t('DOWN', 30), t('A', 150), t('LEFT', 30), t('A', 300), t('B'), t('B'))
    c.check('map filled with plains')
    cur = [7, 4]
    def goto(x, y):
        for d, neg, pos, i in ((x - cur[0], 'LEFT', 'RIGHT', 0), (y - cur[1], 'UP', 'DOWN', 1)):
            for _ in range(abs(d)): c.add(t(pos if d > 0 else neg, 6))
        cur[:] = [x, y]
    HQ = [(2, 2), (27, 2), (2, 17), (27, 17)]; UNIT = [(3, 2), (26, 2), (3, 17), (26, 17)]
    for army in range(4):
        c.add(t('R', 40), t('RIGHT' if army == 0 else 'UP', 30), t('A', 40)); goto(*HQ[army]); c.add(t('A', 30))
        c.add(t('L', 40))
        if army: c.add(t('UP', 30))
        c.add(t('A', 40)); goto(*UNIT[army]); c.add(t('A', 30))
    c.check('4 HQs and 4 units placed ("Play OK!")')
    c.add(t('SELECT'), t('A'), t('DOWN', 20), t('A', 80), t('A', 80), t('LEFT', 30), t('A', 250), t('A'))
    c.check('map saved')
    c.add(t('B'), t('B'), t('SELECT'), t('DOWN', 10), t('DOWN', 10), t('DOWN', 10), t('DOWN', 20), t('A', 80), t('LEFT', 20), t('A', 250))
    c.check('back at Select Mode')

# from dsn_saved (Select Mode, cursor on Design Maps) to the Rules screen of the design map
BIG_SELECT = '; '.join(t('UP') + t('UP') + t('A', 200) + t('A', 200) + t('R') * 4 + t('A', 150) + t('A', 200) + t('A', 200))

class _C:
    def __init__(s): s.L = []
    def add(s, *a):
        for x in a: s.L += x if isinstance(x, list) else [x]
    def check(s, label): pass

def go(i, o, cmds):
    r = subprocess.run([sys.executable, os.path.join(T, 'go.py'), i, o, '; '.join(cmds) if isinstance(cmds, list) else cmds], capture_output=True, text=True)
    if r.returncode or f'{o}.st ok' not in r.stdout: sys.exit(f'mkstates: building {o} failed\n{r.stdout[-2000:]}{r.stderr[-2000:]}')
    print('state', o, 'ok'); return r.stdout

def main():
    go('c_modemenu', 'unl_menu', ['wait 5', 'poke8 0x02012289 3', 'poke8 0x02012280 1', 'tap B', 'wait 120', 'tap START', 'wait 100',
                                  'tap A', 'wait 150', 'tap A', 'wait 150'])
    c = _C(); c.add('wait 5'); design_editor(c); go('unl_menu', 'dsn_saved', c.L)
    go('dsn_saved', 'big_rules', 'wait 10; ' + BIG_SELECT)
    go('big_rules', 'big_nofog', 'wait 10; tap DOWN; wait 30; tap A; wait 700')
    go('big_rules', 'big_fog', 'wait 10; tap A; wait 700')
    d = tempfile.mkdtemp()
    for name, base in (('big_sel', 'big_nofog'), ('big_fog_sel', 'big_fog')):
        go(base, name, f'wait 10; tap RIGHT; wait 30; tap A; wait 60; dump 0x020157F8 0x2000 {d}/m.bin; dump 0x030035EC 2 {d}/s.bin')
        m = open(f'{d}/m.bin', 'rb').read(); s = open(f'{d}/s.bin', 'rb').read()
        W, H = struct.unpack_from('<HH', m)
        units = sorted(v for v in m[0x51A:0x51A + W * H] if v)
        if (W, H) != (30, 20) or units != [1, 0x41, 0x81, 0xC1] or s[0] != 1:
            sys.exit(f'mkstates: {name} is not the expected 30x20 four-army battle: {W}x{H} units={units} cursor state={s[0]}')
    print('mkstates OK: 30x20 map with 4 armies')
if __name__ == '__main__':
    main()
