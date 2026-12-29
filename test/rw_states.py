#!/usr/bin/env python3
"""rw_states.py : build the turn-rewind scenario states on base.gba (run after make_states.sh and mkstates.py).

  rw_sp, rw_fog   Vs, Spann Island (fog off / on), staged units for both armies, day 1, human turn
  rw_wr           War Room, at CO select (the battle is started by the test, so that day 1 gets a snapshot)
  rw_cp           Campaign mission 1, day 1, after the opening dialogue
  rw_big          Vs on the 30x20 design map, four armies, armies 1 and 2 human, a capture half done
  tall_sel  32x39 stock map, four armies, an infantry selected
  rw_ft           Field Training lesson 1, at Select Mode confirm (the test plays the lesson itself)

Staging recipe for consistent battles: poke units, use the game's own Save, then let the game load it again
(cold boot, Continue)."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rw_lib as L

SP_UNITS = ['1,1,1,4,5', '1,2,5,8,5', '1,3,2,8,3', '1,4,7,3,6', '1,5,1,4,6',
            '2,1,1,9,5', '2,2,1,8,2', '2,3,5,12,5']


def continue_game(p):
    """soft reboot (the save stays in the cartridge), then Vs > Continue"""
    return p.x('reset', 'wait 300', 'tap START', 'wait 200', 'tap START', 'wait 200', 'tap A', 'wait 200',
               'tap A', 'wait 500').idle()


def build():
    base = L.BASE

    def step(name, src, p):
        out = p.run(base, src, save=name)
        if 'state_save %s/%s.st ok' % (L.STATES, name) not in out:
            sys.exit('rw_states: could not save %s\n%s' % (name, out[-1000:]))
        print('state', name, 'ok', flush=True)

    # Spann Island is the first War Room map in the Vs map list
    p = L.P()
    p.wait(10).k('L', 60).a(150).a(150)
    step('rw_sp_rules', 'c_mapsel', p)
    for name, keys in (('rw_sp', True), ('rw_fog', False)):
        p = L.P()
        if keys:
            p.wait(10).k('DOWN', 30)      # Fog: OFF
        p.a(800).idle()
        p.x(L.scn(15, *SP_UNITS))
        p.x('poke16 %#x 484' % (0x02019F34 + 3 * 12 + 4))        # own mech: 3 ammo
        p.x('poke16 %#x %d' % (0x02019F34 + 0x42 * 12 + 4, 10 | (9 << 7)))   # an enemy at 1 HP
        p.x('poke32 %#x 50000' % L.ARMY(1))
        p.go(5, 7).save_game()
        continue_game(p).go(5, 7)
        step(name, 'rw_sp_rules', p)

    # War Room: cursor to War Room, map Spann Island, stop on CO select
    p = L.P()
    p.wait(10).k('UP', 30).k('UP', 30).a(200).a(250)
    step('rw_wr', 'unl_menu', p)

    # Campaign mission 1: New, then A through the briefing and the opening dialogue
    p = L.P('idleb')
    p.wait(10).k('UP', 30).a(250).a(250)
    for _ in range(56):
        p.a(100)
    p.idle()
    step('rw_cp', 'unl_menu', p)

    # 30x20 design map: infantry next to a neutral city, army 2 human
    p = L.P()
    p.x(L.scn(30, '1,2,5,6,4', '2,2,1,7,4', '2,3,5,20,4', '3,2,1,6,6', '4,2,5,24,15'))
    c = 2 * 30 + 4
    p.x('poke16 %#x 0x1c2' % (L.MAP + 0xA22 + 2 * c), 'poke8 %#x 6' % (L.MAP + 0x1432 + c),
        'poke8 %#x 2' % (L.MAP + 0x193A + c))
    p.x('poke8 %#x 1' % (L.ARMY(2) + 0x1B))
    p.go(2, 5).save_game()
    continue_game(p).go(2, 5)
    step('rw_big', 'big_nofog', p)

    # South Cape, 32x39: an own infantry selected, for the threat view tests (fuzz_diff.py, stress.py)
    p = L.P()
    p.x('poke8 0x03004312 94').a(900).idle(12000).x(L.scn(32, '1,1,1,9,30', '2,1,1,9,34', '3,1,1,9,20', '4,1,1,13,33'))
    p.go(9, 31).go(9, 30).a(60)
    step('tall_sel', 'rw_wr', p)

    # Field Training: Select Mode opens on it; stop before confirming
    p = L.P()
    p.wait(10)
    step('rw_ft', 'c_modemenu', p)


if __name__ == '__main__':
    try:
        build()
    except L.Fail as e:
        sys.exit('rw_states: %s' % e)
    print('rw_states OK')
