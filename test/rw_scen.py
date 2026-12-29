"""rw_scen.py: the turn-rewind scenarios: six from spec/SPEC-v0.2.md 5.3, four added by the review.

Each one:  state    save state built on base.gba (rw_states.py, or make_states.sh)
           start    drives the ROM under test from there to the start of a human turn (the hack snapshots there)
           home     an empty tile: the map menu opens on it
           busy     a turn's worth of actions that gets rewound
           X        the inputs replayed afterwards (direct run vs. rewound run)"""
import rw_lib as L


class Scen:
    def __init__(s, name, state, start, home, busy, X, idle='waitidle'):
        s.name, s.state, s._start, s.home, s.busy, s.X, s.idle = name, state, start, home, busy, X, idle

    def new(s, dumps=None):
        """a fresh player at the start of the scenario's human turn, cursor on home"""
        p = L.P(s.idle, dumps)
        s._start(p, s.home)
        return p.go(*s.home)


def next_turn(p, home):
    p.go(*home).end_turn()


def next_turn_full_meter(p, home):
    p.x('poke32 %#x 0x7530' % (L.ARMY(1) + 0x20))
    next_turn(p, home)


def start_battle(p, home):                 # War Room: CO select -> day 1
    p.a(800).idle()


def big_day2(p, home):
    p.act(3, 2, 4, 2)                      # infantry onto the neutral city: capture started
    p.go(*home).end_turn()                 # army 1
    p.go(27, 5).end_turn()                 # army 2 (human), then the CPU armies
    # day 2, army 1


def sp_busy(p):
    p.act(4, 5, 4, 5)                      # capture
    p.act(8, 5, 9, 4, fire=True)           # tank moves and attacks
    p.act(4, 6, 3, 6)                      # load into the APC
    return p.build(2, 7)                   # build infantry


def sp_x(p):
    p.act(8, 5, 9, 4, fire=True)
    return p.act(4, 5, 4, 5)


def cpow_busy(p):
    p.open_menu().k('DOWN').k('DOWN').a(10).wait(700).idle()     # Power (Andy: Hyper Repair)
    return sp_busy(p)


def damaged_tank(p, home):
    p.x('poke16 %#x %d' % (0x02019F34 + 12 * 2 + 4, 25 | (9 << 7)))
    next_turn(p, home)


def fog_busy(p):
    p.act(4, 6, 6, 6)                      # infantry walks east and reveals
    p.act(8, 5, 9, 4, fire=True)           # damaged tank attacks (and dies to the counter-attack)
    return p.act(4, 5, 4, 5)


def fog_x(p):
    p.act(8, 5, 9, 4, fire=True)
    return p.act(4, 6, 5, 6)


def wr_busy(p):
    p.build(1, 5)                          # infantry
    return p.build(2, 7, downs=1)          # mech


def wr_x(p):
    return p.build(2, 7)


def cp_busy(p):
    p.act(3, 6, 3, 6, fire=True)
    p.act(2, 5, 2, 5, fire=True)
    return p.act(1, 6, 1, 7)


def cp_x(p):
    p.act(2, 5, 2, 5, fire=True)
    return p.act(3, 6, 3, 6, fire=True)


def big_busy(p):
    p.act(4, 2, 4, 2)                      # capture completes
    p.act(6, 4, 6, 4, fire=True)           # tank attacks
    return p.go(25, 18).go(2, 5)           # scroll far away and back


def big_x(p):
    p.act(6, 4, 6, 4, fire=True)
    return p.act(4, 2, 4, 2)


# ---- staged at the turn-start handler (phase 0xA, 0x08035000), before the hack takes its snapshot: any stock map by number
U = 0x02019F34


def staged(map_id, width, *units, poke=()):
    def start(p, home):
        p.x('poke8 0x03004312 %d' % map_id, 'tap A', 'break 0x08035000 NONE 1500 1')
        p.x(L.scn(width, *units)).x('poke32 %#x 20000' % L.ARMY(1), *poke).idle(12000)
    return start


def fire(p, fx, fy, tx, ty):
    """act(fire=True) with fixed luck. While a target is being chosen the game draws a random number every frame, so
    the damage depends on how long that screen is up; one lag frame would make two runs differ."""
    p.move(fx, fy, tx, ty).a(40).x('poke32 0x03001D30 0x12345678').a(60)
    return p.idle()


def tall_busy(p):                          # South Cape, 32x39: more than 20 rows and more than 600 cells
    p.act(9, 30, 10, 30)
    fire(p, 7, 31, 8, 32)
    p.act(5, 31, 5, 30)                    # load into the APC
    return p.build(6, 4)


def tall_x(p):
    fire(p, 7, 31, 8, 32)
    return p.act(9, 30, 10, 30)


def hq_busy(p):                            # army 3's HQ falls: it is out of the game, its properties change hands
    p.act(5, 19, 5, 19).wait(900).idle(12000)
    return p.act(9, 30, 10, 30)


def hq_x(p):
    return p.act(5, 19, 5, 19).wait(900).idle(12000)


def join_busy(p):
    p.move(4, 5, 4, 4).a(60).idle()        # join
    p.act(4, 6, 3, 6)                      # load
    p.move(3, 6, 4, 6)                     # drop
    for _ in range(3):
        p.k('A', 60)
    for _ in range(3):
        p.k('B')
    return p.wait(100).idle()


def join_x(p):
    return p.act(4, 6, 3, 6)


def snow_busy(p):                          # Olaf's power
    p.open_menu().k('DOWN').k('DOWN').a(10).wait(900).idle()
    return fire(p, 8, 5, 9, 4)


def snow_x(p):
    return fire(p, 8, 5, 9, 4)


SCEN = {s.name: s for s in (
    Scen('sp', 'rw_sp', next_turn, (5, 7), sp_busy, sp_x),
    Scen('cpow', 'rw_sp', next_turn_full_meter, (5, 7), cpow_busy, sp_x),
    Scen('fog', 'rw_fog', damaged_tank, (5, 7), fog_busy, fog_x),
    Scen('wr', 'rw_wr', start_battle, (5, 7), wr_busy, wr_x),
    Scen('cp', 'rw_cp', next_turn, (5, 6), cp_busy, cp_x, idle='idleb'),
    Scen('big', 'rw_big', big_day2, (2, 5), big_busy, big_x),
    Scen('tall', 'rw_wr', staged(94, 32, '1,1,1,9,30', '1,2,5,7,31', '1,3,7,5,30', '1,4,1,5,31', '2,1,1,9,32',
                                 '3,1,5,4,26'), (6, 33), tall_busy, tall_x),
    Scen('hq', 'rw_wr', staged(94, 32, '1,1,1,5,19', '1,2,1,9,30', '2,1,1,20,3', '3,1,5,12,26', '4,1,1,13,33',
                               poke=['poke16 %#x %d' % (U + 12 + 4, 100 | (10 << 11))]), (6, 33), hq_busy, hq_x),
    Scen('join', 'rw_wr', staged(96, 15, '1,1,1,4,4', '1,2,1,4,5', '1,3,7,3,6', '1,4,1,4,6', '2,1,1,12,5',
                                 poke=['poke16 %#x 40' % (U + 12 + 4), 'poke16 %#x 30' % (U + 24 + 4)]),
         (5, 7), join_busy, join_x),
    Scen('snow', 'rw_wr', staged(96, 15, '1,1,1,4,5', '1,2,5,8,5', '2,1,1,9,5', '2,2,1,8,2',
                                 poke=['poke32 %#x 0x7530' % (L.ARMY(1) + 0x20), 'poke8 %#x 3' % (L.ARMY(1) + 0x1D)]),
         (5, 7), snow_busy, snow_x),
)}
