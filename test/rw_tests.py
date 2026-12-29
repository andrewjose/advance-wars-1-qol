#!/usr/bin/env python3
"""rw_tests.py ROM CHECK [ARGS] : turn-rewind acceptance checks (spec/SPEC-v0.2.md section 11.3).

  eq SCEN          A  rewind gives back the turn start; same inputs afterwards give the same game, CPU turns included
  veq SCEN|boot    B  with rewind unused the hack and the base ROM stay in step (named regions; rest of RAM: allow list)
  ui               C, D  entry visibility, use counters, snapshot count, hot seat, confirm menu, threat view
  screen SCEN      E  after a rewind the screen is that of the turn start (outside unit and cursor cells)
  training         F  Field Training is untouched and takes no snapshot
  continue         G  Save / reset / Continue with the hack
  garbage          H  power-on garbage in the rewind RAM
  monkey SCEN SEED [INPUTS]   I  random inputs, then rewind
  long             J  ten days against the CPU with a rewind every day
  hold             K  A held while the battle is redrawn
  place               the menu entry works at the configured position (R4)
  timing           M  cost of the H5 hook
SCEN: sp cpow fog wr cp big, for eq also tall hq join snow (test/rw_scen.py). States: make_states.sh, mkstates.py, rw_states.py.
Exit 0 = pass. Works with the settings in ../src/config.h (they must be those the ROM was built with)."""
import os, random, re, struct, subprocess, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rw_lib as L
import rw_cmp
import rw_scen

FAILED = []


def check(what, cond, detail=''):
    print(('ok   ' if cond else 'FAIL ') + what + ('' if cond else '  ' + str(detail)), flush=True)
    if not cond:
        FAILED.append(what)
        print('FAILSIG: %s %s' % (what, str(detail)[:160]))
    return cond


def same(what, a, b, skip=()):
    d = rw_cmp.diff(a, b, skip)
    return check(what, not d, '; '.join(d[:4]))


def same_after_restore(what, t0, r):
    """T0 = R. The threat view's header is only meaningful once a unit has been selected since power-on."""
    skip = () if L.peek(t0, 0x0203E000, 4) else ('threat view header',)
    return same(what, t0, r, skip)


USES = L.config('REWIND_USES')
PER_ARMY = L.config('REWIND_USES_PER_ARMY', 1)


def uses(d, army):
    return L.peek(d, L.RW_USES + (army - 1 if PER_ARMY else 0))


def label(d):
    return bytes(L.peek(d, L.RW_LABEL + i) for i in range(12)).split(b'\0')[0]


def label_for(n):
    """the menu entry's text for n uses left, from the settings in config.h"""
    src = open(L.CONFIG).read()
    text = [re.search(r'^#define\s+%s\s+"([^"]*)"' % k, src, re.M).group(1) for k in ('REWIND_ICON', 'REWIND_LABEL')]
    icon, word = (t.encode().decode('unicode_escape').encode('latin-1') for t in text)
    return b'\t' + icon + word + b'%d' % n


def menu_rows(ppm):
    """number of lines of the menu box on screen: its cream colour ends lower the more entries it has"""
    data = open(ppm, 'rb').read()
    head = data.split(b'\n', 3)
    w, h = map(int, head[1].split())
    pix = head[3]

    def cream(x, y):
        r, g, b = pix[(y * w + x) * 3:(y * w + x) * 3 + 3]
        return r > 230 and g > 190 and b > 140 and r - b > 30

    for x in (163, 11):                     # menu box on the right half, or on the left
        ys = [y for y in range(20, h - 4) if cream(x, y)]
        if len(ys) > 40:
            return int(round((max(ys) - 27) / 15.0))
    return 0


def empty_cell(dump, near):
    """a tile without a unit, closest to `near`: the map menu opens there"""
    W, H = L.peek(dump, L.MAP, 2), L.peek(dump, L.MAP + 2, 2)
    free = [(x, y) for y in range(H) for x in range(W)
            if not L.peek(dump, L.MAP + 0x12 + y * W + x) and not L.peek(dump, L.MAP + 0x51A + y * W + x)]
    return min(free, key=lambda c: (abs(c[0] - near[0]) + abs(c[1] - near[1]), c))


def menu_probe(p, name):
    """open the map menu, take a picture, close it"""
    p.open_menu(40).shot(name).b(40).idle()


# ---------------------------------------------------------------------------------------------------- A

def eq(rom, scen):
    s = rw_scen.SCEN[scen]
    d = tempfile.mkdtemp(prefix='rweq-')
    p = s.new(d)
    p.wait(10).dumpall('T0')
    s.X(p)
    p.go(*s.home).wait(30).dumpall('A1')
    p.end_turn().dumpall('A2')
    p.run(rom, s.state)
    p = s.new(d)
    p.wait(10).dumpall('TB')
    s.busy(p)
    p.go(*s.home).wait(30).dumpall('D')
    p.rewind(rom).dumpall('R0')
    p.go(*s.home).wait(10).dumpall('R')
    s.X(p)
    p.go(*s.home).wait(30).dumpall('B1')
    p.end_turn().dumpall('B2')
    p.run(rom, s.state)
    T0, A1, A2, TB, D, R0, R, B1, B2 = (L.load(d, n) for n in ('T0', 'A1', 'A2', 'TB', 'D', 'R0', 'R', 'B1', 'B2'))
    army = L.peek(T0, 0x030036AC)
    check('a snapshot exists at the turn start', L.peek(T0, L.RW_VALID) == 1)
    same('both runs start alike', T0, TB)
    check('the busy turn changed the battle', len(rw_cmp.diff(T0, D, ('cursor', 'threat view header'))) >= 2)
    check('the rewind happened', L.peek(R0, L.RW_REWINDS) == 1 and uses(R0, army) == uses(T0, army) - 1,
          'rewinds=%d uses=%d' % (L.peek(R0, L.RW_REWINDS), uses(R0, army)))
    check('cursor is back where the turn began', L.peek(R0, 0x030036A4, 4) == L.peek(R0, L.RW + 0x24, 4),
          '%08x vs %08x' % (L.peek(R0, 0x030036A4, 4), L.peek(R0, L.RW + 0x24, 4)))
    check('restore flag consumed', L.peek(R0, L.RW_RESTORING) == 0)
    same_after_restore('T0 = R (turn start = after rewind)', T0, R)
    check('direct inputs changed the battle', rw_cmp.diff(T0, A1, ('cursor', 'threat view header')))
    same('A1 = B1 (same inputs, direct vs rewound)', A1, B1)
    same('A2 = B2 (and after End and the CPU turns)', A2, B2)
    day = lambda x: L.peek(x, 0x03004420, 2)
    if scen == 'big':                   # army 2 is human there: End hands over to it
        check('End passed the turn on', (day(A2), L.peek(A2, 0x030036AC)) != (day(T0), army))
    else:
        check('the CPU turns ran', day(A2) > day(T0))


# ---------------------------------------------------------------------------------------------------- B

ALLOW = [       # where a hack ROM with the rewind unused may differ from the base ROM, and why
    (0x0203E000, 0x0203FFFF, "the hack's own RAM"),
    (0x0202D000, 0x0202DF37, 'suspend blob buffer'),
    (0x02008010, 0x020081DB, 'menu drawing (one more line)'),
    (0x02010F28, 0x02010F2B, 'menu drawing'),
    (0x02011A24, 0x02011A4E, 'menu drawing'),
    (0x03002F90, 0x03002FAB, 'menu drawing'),
    (0x03000E4E, 0x03000E50, 'closed menu left in the proc pool: its line count'),       # not in spec 5.4
    (0x030030BE, 0x030030C6, 'menu text allocation list: one more line'),                # not in spec 5.4
    (0x03004358, 0x0300435B, 'frame counter'),
    (0x030035E0, 0x030035E3, 'unit animation counter'),
    (0x030047E0, 0x030047E3, 'animation counter'),
    (0x030043D4, 0x030043D7, 'animation counter'),
    (0x03000054, 0x03000057, 'animation counter'),
    (0x030021EC, 0x030021EF, 'animation counter'),
    (0x03002100, 0x0300210F, 'palette cycle phase'),
    (0x03005540, 0x0300618F, 'sound buffer'),
    (0x03007000, 0x03007FFF, 'stack'),
]


def outside_allow(a, b):
    out = []
    for base, x, y in ((0x02000000, a[0], b[0]), (0x03000000, a[1], b[1])):
        for i in range(len(x)):
            if x[i] != y[i] and not any(lo <= base + i <= hi for lo, hi, _ in ALLOW):
                out.append(base + i)
    return out


def compare_with_base(dumps, names):
    for n in names:
        a, b = L.load(dumps, n + '_base'), L.load(dumps, n + '_hack')
        same('%s: named regions equal to the base ROM' % n, a, b, ('threat view header',))
        o = outside_allow(a, b)
        check('%s: no other RAM differs outside the allow list' % n, not o,
              '%d bytes: %s' % (len(o), ' '.join('%08X' % v for v in o[:12])))


def veq(rom, scen):
    d = tempfile.mkdtemp(prefix='rwveq-')
    if scen == 'boot':                      # cold boot, menus, battle, a move and a CPU turn
        src = open(os.path.join(L.T, 'scripts', 'build_states.txt')).read().replace('@T@', L.T)
        lines = [l for l in src.splitlines() if not l.startswith('state_save')]
        for r, tag in ((L.BASE, 'base'), (rom, 'hack')):
            p = L.P(dumps=d)
            p.L = lines + ['wait 7']
            p.dumpall('boot_' + tag).run(r, check=False)
        compare_with_base(d, ['boot'])
        return
    s = rw_scen.SCEN[scen]
    for r, tag in ((L.BASE, 'base'), (rom, 'hack')):
        p = s.new(d)
        s.X(p)
        p.wait(7).dumpall('turn0_' + tag)
        for t in (1, 2):
            p.go(*s.home).end_turn().wait(7).dumpall('turn%d_%s' % (t, tag))
        p.run(r, s.state)
    compare_with_base(d, ['turn0', 'turn1', 'turn2'])
    a = L.load(d, 'turn2_base')
    check('two turns passed', L.peek(a, 0x03004420, 2) >= 2)


# ---------------------------------------------------------------------------------------------------- C, D

def ui(rom):
    d = tempfile.mkdtemp(prefix='rwui-')
    confirm = L.config('REWIND_CONFIRM', 1)

    # mid-turn state taken on the base ROM: the RAM block is all zero, so there is no snapshot
    p = L.P(dumps=d)
    p.go(5, 7)
    menu_probe(p, 'none')
    p.dumpall('none')
    p.run(rom, 'rw_sp')
    check('no snapshot, no entry', menu_rows(d + '/none.ppm') == 5 and L.peek(L.load(d, 'none'), L.RW_VALID) == 0,
          'rows=%d' % menu_rows(d + '/none.ppm'))

    # start of day 2: entry there; lists, a fight, a build and Save take no further snapshot
    s = rw_scen.SCEN['sp']
    p = s.new(d)
    p.dumpall('start')
    menu_probe(p, 'start')
    p.open_menu().a(60).b(60).b(30).idle().go(*s.home)                  # Unit list
    p.open_menu().k('DOWN').a(60).a(60).b(60).b(60).b(30).idle().go(*s.home)    # Intel
    p.act(8, 5, 9, 4, fire=True)
    p.build(2, 7)
    p.go(*s.home).save_game().go(*s.home).dumpall('after')
    p.rewind(rom).go(*s.home).dumpall('r1')
    menu_probe(p, 'r1')
    if USES >= 2:
        p.rewind(rom).go(*s.home)                                       # a rewind right after a rewind
    p.dumpall('r2')
    menu_probe(p, 'r2')
    p.act(4, 5, 4, 5).go(*s.home)
    for i in range(3, USES + 1):                                        # use the rest up
        p.rewind(rom).go(*s.home)
    menu_probe(p, 'out')
    p.dumpall('out')
    p.end_turn().go(*s.home).dumpall('next')
    menu_probe(p, 'next')
    p.run(rom, s.state)
    D = {n: L.load(d, n) for n in ('start', 'after', 'r1', 'r2', 'out', 'next')}
    check('entry at the turn start: %r' % label_for(USES),
          menu_rows(d + '/start.ppm') == 6 and label(D['start']) == label_for(USES),
          'rows=%d label=%r' % (menu_rows(d + '/start.ppm'), label(D['start'])))
    check('one snapshot for the turn', L.peek(D['start'], L.RW_SNAPS) == 1, L.peek(D['start'], L.RW_SNAPS))
    check('Unit/Intel lists, a fight, a build and Save take none', L.peek(D['after'], L.RW_SNAPS) == 1,
          L.peek(D['after'], L.RW_SNAPS))
    for n, left in (('r1', USES - 1), ('r2', max(USES - 2, 0))):
        check('%s: %d left, label follows' % (n, max(left, 0)),
              left <= 0 or (uses(D[n], 1) == left and label(D[n]).endswith(b' %d' % left) and menu_rows(d + '/%s.ppm' % n) == 6),
              'uses=%d label=%r' % (uses(D[n], 1), label(D[n])))
    check('entry gone when the uses are spent', uses(D['out'], 1) == 0 and menu_rows(d + '/out.ppm') == 5,
          'uses=%d rows=%d' % (uses(D['out'], 1), menu_rows(d + '/out.ppm')))
    check('restores take no snapshot', L.peek(D['out'], L.RW_SNAPS) == 1, L.peek(D['out'], L.RW_SNAPS))
    check('next turn: new snapshot, no refill after day 1',
          L.peek(D['next'], L.RW_SNAPS) == 2 and uses(D['next'], 1) == 0 and menu_rows(d + '/next.ppm') == 5,
          'snaps=%d uses=%d' % (L.peek(D['next'], L.RW_SNAPS), uses(D['next'], 1)))

    # CO power: using it takes no snapshot; the rewind gives it back
    s = rw_scen.SCEN['cpow']
    p = s.new(d)
    p.dumpall('p0')
    menu_probe(p, 'p7')
    p.open_menu().k('DOWN').k('DOWN').a(10).wait(700).idle().go(*s.home).dumpall('p1')
    p.rewind(rom).go(*s.home).dumpall('p2')
    p.run(rom, s.state)
    p0, p1, p2 = (L.load(d, n) for n in ('p0', 'p1', 'p2'))
    check('seven-line menu with Power', menu_rows(d + '/p7.ppm') == 7, menu_rows(d + '/p7.ppm'))
    check('CO power takes no snapshot', L.peek(p1, L.RW_SNAPS) == 1 and L.peek(p1, L.ARMY(1) + 0x1E) == 1)
    check('rewind takes the power back', L.peek(p2, L.ARMY(1) + 0x1E) == 0
          and L.peek(p2, L.ARMY(1) + 0x20, 4) == L.peek(p0, L.ARMY(1) + 0x20, 4) >= 0x7530)

    # confirm menu
    if confirm and USES >= 2:
        s = rw_scen.SCEN['sp']
        p = s.new(d)
        p.act(4, 5, 4, 5).go(*s.home).wait(30).dumpall('c0')
        p.choose_rewind(rom).shot('confirm').b(40).shot('back').dumpall('cb_open')
        p.b(40).idle().wait(30).dumpall('cb')
        p.choose_rewind(rom).a(40)                                      # "No" is where the cursor starts
        p.a(40).b(40).b(40).idle().wait(30).dumpall('cn')               # A again: cursor still on Rewind
        p.choose_rewind(rom).k('DOWN', 10).b(40).b(40).idle().wait(30).dumpall('cb2')
        p.open_menu().to_entry(rom).a(30).a(40)                         # No
        p.a(30).k('DOWN', 10).a(10).idle().go(*s.home).dumpall('cy')    # the map menu is back on Rewind
        p.run(rom, s.state)
        c0, cbo, cb, cn, cb2, cy = (L.load(d, n) for n in ('c0', 'cb_open', 'cb', 'cn', 'cb2', 'cy'))
        check('B returns to the map menu', menu_rows(d + '/back.ppm') == 6 and L.peek(cbo, 0x030043C8, 2) != 0,
              'rows=%d' % menu_rows(d + '/back.ppm'))
        for n, x in (('B', cb), ('No', cn), ('B with the cursor on Restart', cb2)):
            same('%s: nothing changed, menus all closed' % n, c0, x)
            check('%s: no use spent' % n, uses(x, 1) == USES, uses(x, 1))
        check('after "No" the map menu cursor is on Rewind', L.peek(cy, L.RW_REWINDS) == 1 and uses(cy, 1) == USES - 1,
              'rewinds=%d' % L.peek(cy, L.RW_REWINDS))

    # hot seat: armies 1 and 2 are human
    if USES < 2:
        return ui_rest(rom, d)
    s = rw_scen.SCEN['big']
    p = s.new(d)
    s.busy(p)
    p.go(*s.home).rewind(rom).go(*s.home).dumpall('h1')
    p.end_turn().go(27, 5).dumpall('h2')
    p.act(26, 2, 26, 3).go(27, 5).rewind(rom).go(27, 5).dumpall('h3')
    p.run(rom, s.state)
    h1, h2, h3 = (L.load(d, n) for n in ('h1', 'h2', 'h3'))
    check('army 2 has its own snapshot', L.peek(h2, L.RW_ARMY) == 2 and L.peek(h2, 0x030036AC) == 2
          and L.peek(h2, L.RW_SNAPS) == L.peek(h1, L.RW_SNAPS) + 1)
    if PER_ARMY:
        check('uses are counted per army', (uses(h1, 1), uses(h2, 2), uses(h3, 2), uses(h3, 1))
              == (USES - 1, USES, USES - 1, USES - 1), (uses(h1, 1), uses(h2, 2), uses(h3, 2), uses(h3, 1)))
    else:
        check('one shared counter', (uses(h1, 1), uses(h2, 2), uses(h3, 2)) == (USES - 1, USES - 1, USES - 2),
              (uses(h1, 1), uses(h2, 2), uses(h3, 2)))
    same('army 2 rewinds to its own turn start', h2, h3, ('threat view header',))
    ui_rest(rom, d)


def ui_rest(rom, d):
    """day-1 counting and the threat view"""

    # day 1: a rewind does not give the use back
    s = rw_scen.SCEN['wr']
    p = s.new(d)
    p.dumpall('w0').build(1, 5).go(*s.home)
    menu_probe(p, 'wr')
    p.rewind(rom).go(*s.home).dumpall('w1')
    p.run(rom, s.state)
    w0, w1 = L.load(d, 'w0'), L.load(d, 'w1')
    check('War Room day 1: entry present', menu_rows(d + '/wr.ppm') == 6 and uses(w0, 1) == USES)
    check('a day-1 rewind costs a use', uses(w1, 1) == USES - 1, uses(w1, 1))

    # threat view: same mask after a rewind, preference kept
    s = rw_scen.SCEN['sp']
    p = s.new(d)
    p.go(4, 5).a(40).k('R', 150).dumpall('t0').b(40).go(*s.home).idle()
    p.act(8, 5, 9, 4, fire=True).go(*s.home).rewind(rom).dumpall('t1')
    p.go(4, 5).a(40).wait(150).dumpall('t2').b(40).idle()
    p.run(rom, s.state)
    t0, t1, t2 = (L.load(d, n) for n in ('t0', 't1', 't2'))
    mask = lambda x: x[0][0x3E014:0x3E014 + 150]
    check('the threat view still works after a rewind', any(mask(t0)) and L.peek(t2, 0x0203E005) == 1 and mask(t0) == mask(t2))
    check('rewind drops the stale mask and keeps the preference',
          L.peek(t1, 0x0203E005) == 0 and L.peek(t1, 0x0203E004) == L.peek(t0, 0x0203E004) == 1)


# ---------------------------------------------------------------------------------------------------- E

def screen_mask(dump):
    """pixels that may differ: unit cells (their sprites animate) and the cursor"""
    W = L.peek(dump, L.MAP, 2)
    H = L.peek(dump, L.MAP + 2, 2)
    sx, sy = (((L.peek(dump, L.MAP + o, 2) ^ 0x8000) - 0x8000) for o in (4, 6))
    skip = set()

    def box(x0, y0, x1, y1):
        for y in range(max(y0, 0), min(y1, 160)):
            for x in range(max(x0, 0), min(x1, 240)):
                skip.add(y * 240 + x)

    for c in range(W * H):
        if L.peek(dump, L.MAP + 0x12 + c):
            x, y = (c % W) * 16 - sx, (c // W) * 16 - sy
            box(x - 1, y - 6, x + 18, y + 18)
    cx, cy = L.peek(dump, 0x030036A4, 2) * 16 - sx, L.peek(dump, 0x030036A6, 2) * 16 - sy
    box(cx - 8, cy - 8, cx + 34, cy + 34)
    return skip


def pixels(ppm):
    return open(ppm, 'rb').read().split(b'\n', 3)[3]


def screen(rom, scen, frames=192):
    """Water, smoke and palette cycles each have their own phase, so no single later frame need equal the
    turn-start picture. Instead every pixel outside unit and cursor cells must run through the same set of
    colours before and after (a frozen, missing or wrong animation or palette changes the set)."""
    s = rw_scen.SCEN[scen]
    d = tempfile.mkdtemp(prefix='rwscr-')
    p = s.new(d)

    def film(tag):
        p.go(13, 7).wait(20).go(13, 2).wait(20).go(1, 7).wait(20).go(1, 2).wait(20).go(*s.home).wait(90)   # both panels change sides with the cursor
        p.dumpall(tag)
        for i in range(frames):
            p.shot('%s%03d' % (tag, i)).wait(1)

    film('a')
    s.busy(p)
    p.go(*s.home).rewind(rom)
    film('b')
    p.run(rom, s.state)
    skip = screen_mask(L.load(d, 'a'))
    if scen in ('cpow', 'snow'):
        # The original game draws the terrain panel (bottom right) 4 pixels higher from the first CO power of a
        # session on, also on later turns; that is display state outside the save, so a rewind keeps it.
        skip |= {y * 240 + x for y in range(90, 160) for x in range(200, 240)}
    sets = []
    for tag in 'ab':
        seen = [set() for _ in range(240 * 160)]
        for i in range(frames):
            f = pixels('%s/%s%03d.ppm' % (d, tag, i))
            for q in range(240 * 160):
                seen[q].add(f[q * 3:q * 3 + 3])
        sets.append(seen)
    bad = [q for q in range(240 * 160) if q not in skip and sets[0][q] != sets[1][q]]
    check('after a rewind the screen is that of the turn start (outside unit and cursor cells)', not bad,
          '%d pixels differ, x %s y %s; pictures in %s' % (len(bad), bad and sorted({q % 240 for q in bad})[::8],
                                                          bad and sorted({q // 240 for q in bad})[::8], d))
    check('compared most of the screen', 240 * 160 - len(skip) > 240 * 160 // 2, len(skip))


# ---------------------------------------------------------------------------------------------------- F

def training(rom):
    d = tempfile.mkdtemp(prefix='rwft-')
    r = random.Random(11)
    keys = ['UP', 'DOWN', 'LEFT', 'RIGHT'] * 3 + ['A'] * 8 + ['B'] * 3 + ['L', 'R', 'START', 'SELECT']
    script = [('A', 200)] + [('A', 90)] * 40 + [(r.choice(keys), r.choice([2, 6, 20])) for _ in range(150)] + [('A', 60)] * 20
    marks = (41, 90, 140, 191, len(script))
    for romf, tag in ((L.BASE, 'base'), (rom, 'hack')):
        p = L.P(dumps=d)
        for i, (k, w) in enumerate(script, 1):
            p.k(k, w)
            if i in marks:
                p.wait(5).dumpall('m%d_%s' % (marks.index(i), tag))
        p.run(romf, 'rw_ft')
    battles = 0
    for i in range(len(marks)):
        a, b = L.load(d, 'm%d_base' % i), L.load(d, 'm%d_hack' % i)
        same('checkpoint %d: named regions equal to the base ROM' % i, a, b, ('threat view header',))
        if not L.config('REWIND_IN_TRAINING', 0):
            check('checkpoint %d: no snapshot' % i, L.peek(b, L.RW_VALID) == 0 and L.peek(b, L.RW_SNAPS) == 0)
        battles += L.peek(b, 0x03004311) == 0 and any(L.peek(b, 0x02019F34 + 12 * u) for u in range(1, 256))
    check('the script really was in a Field Training battle', battles >= 2, battles)


# ---------------------------------------------------------------------------------------------------- G

def continue_(rom):
    import rw_states
    d = tempfile.mkdtemp(prefix='rwco-')
    s = rw_scen.SCEN['sp']
    tag = 'rwco%d' % os.getpid()
    state = os.path.join(L.STATES, tag + '.st')
    try:
        # what the original game itself does not give back identically after Continue
        p = s.new(d)
        p.act(4, 5, 4, 5).go(*s.home).save_game().go(*s.home).wait(30).dumpall('bsaved')
        rw_states.continue_game(p).go(*s.home).wait(30).dumpall('bresumed')
        p.run(L.BASE, s.state)
        own = [x.split(':')[0] for x in rw_cmp.diff(L.load(d, 'bsaved'), L.load(d, 'bresumed'))]
        print('the original game changes across Save/Continue: %s' % ', '.join(own))
        p = s.new(d)
        p.act(4, 5, 4, 5).go(*s.home).save_game().go(*s.home).wait(30).dumpall('saved')
        rw_states.continue_game(p).go(*s.home).wait(30).dumpall('resumed')
        menu_probe(p, 'menu')
        p.run(rom, s.state, save=tag)
        saved, res = L.load(d, 'saved'), L.load(d, 'resumed')
        check('after Continue the entry is there', menu_rows(d + '/menu.ppm') == 6 and L.peek(res, L.RW_VALID) == 1)
        check('the original changes little by itself', len(own) <= 5 and 'units' not in own and 'armies' not in own, own)
        same('resumed battle = saved battle, apart from what the original changes too', saved, res,
             tuple(own) + ('threat view header',))
        p = L.P(dumps=d)
        p.go(*s.home).wait(10).dumpall('T0')
        sp_tank = lambda q: q.act(8, 5, 9, 4, fire=True)
        sp_tank(p).go(*s.home).wait(30).dumpall('A1')
        p.run(rom, tag)
        p = L.P(dumps=d)
        p.go(*s.home).wait(10)
        sp_tank(p).build(2, 7).go(*s.home).rewind(rom).go(*s.home).wait(10).dumpall('R')
        sp_tank(p).go(*s.home).wait(30).dumpall('B1')
        p.run(rom, tag)
        T0, A1, R, B1 = (L.load(d, n) for n in ('T0', 'A1', 'R', 'B1'))
        same_after_restore('rewind after Continue returns to the resume point', T0, R)
        same('same inputs after it give the same result', A1, B1)
    finally:
        if os.path.exists(state):
            os.remove(state)


# ---------------------------------------------------------------------------------------------------- H

def garbage(rom):
    d = tempfile.mkdtemp(prefix='rwg-')
    p = L.P(dumps=d)
    p.x('fill %#x 0x1408 0xA5' % L.RW).go(5, 7)
    menu_probe(p, 'bad')
    p.dumpall('bad')
    p.end_turn().go(5, 7).dumpall('next')
    menu_probe(p, 'next')
    p.act(4, 5, 4, 5).go(5, 7).rewind(rom).go(5, 7).dumpall('r')
    p.run(rom, 'rw_sp')
    bad, nxt, r = (L.load(d, n) for n in ('bad', 'next', 'r'))
    check('garbage: no entry', menu_rows(d + '/bad.ppm') == 5, menu_rows(d + '/bad.ppm'))
    check('garbage: the menu opens and closes, game goes on', L.peek(bad, 0x0300357C, 2) == 5)
    check('next turn works from garbage', menu_rows(d + '/next.ppm') == 6 and L.peek(nxt, L.RW_VALID) == 1
          and uses(nxt, 1) == USES and L.peek(nxt, L.RW_SNAPS) == 1 and label(nxt) == label_for(USES),
          'uses=%d label=%r' % (uses(nxt, 1), label(nxt)))
    same_after_restore('and so does the rewind', nxt, r)


# ---------------------------------------------------------------------------------------------------- I

class Session:
    """one gbarun process driven line by line (the random player needs to look before it presses)"""
    MARK = 'peek32 080000ac'

    def __init__(s, rom, state):
        s.p = subprocess.Popen([L.G, rom, '-'], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
        s.log = []
        s.send(['state_load %s/%s.st' % (L.STATES, state), 'wait 2'])

    def send(s, lines):
        s.p.stdin.write('\n'.join(lines) + '\npeek32 0x080000AC\n')
        s.p.stdin.flush()
        out = []
        while True:
            line = s.p.stdout.readline()
            if not line:
                raise L.Fail('gbarun stopped: ' + ' / '.join(out[-3:]))
            if s.MARK in line:
                break
            out.append(line.strip())
        s.log += out
        bad = [l for l in out if 'FAILED' in l or 'FAIL ' in l]
        if bad:
            raise L.Fail(bad[0])
        return out

    def flush(s, p):
        """run what a rw_lib.P has collected"""
        out = s.send(p.L)
        p.L = []
        return out

    def peek(s, addr, size=1):
        return int(s.send(['peek%d %#x' % (size * 8, addr)])[-1].split('=')[1], 16)

    def settle(s, idle_cmd='waitidle'):
        """close whatever is open until the map is idle; False if it never is"""
        for i in range(12):
            out = s.send(['%s 900' % idle_cmd])
            if 'TIMEOUT' not in out[-1] and s.peek(0x030043C8, 2) == 0:
                return True
            # B closes menus; a yes/no question ignores it and wants "No" (the right-hand answer)
            s.send(['tap RIGHT', 'wait 10', 'tap A', 'wait 60'] if i % 4 == 3 else ['tap B', 'wait 40'])
        return False

    def close(s):
        s.p.stdin.close()
        s.p.wait()


def monkey(rom, scen, seed, inputs=150):
    s = rw_scen.SCEN[scen]
    d = tempfile.mkdtemp(prefix='rwm-')
    p = s.new(d)                                    # the direct run: turn start, X
    p.wait(10).dumpall('T0')
    s.X(p)
    p.go(*s.home).wait(30).dumpall('A1')
    p.run(rom, s.state)
    g = Session(rom, s.state)
    try:
        p = s.new(d)
        g.flush(p)
        army, day = g.peek(0x030036AC, 2), g.peek(0x03004420, 2)
        r = random.Random(seed)
        keys = ['UP', 'DOWN', 'LEFT', 'RIGHT'] * 3 + ['A'] * 8 + ['B'] * 3 + ['L', 'R', 'START', 'SELECT']
        sent = undone = 0
        snaps, left = g.peek(L.RW_SNAPS), False
        checkpoint = d + '/checkpoint.st'
        g.send(['state_save ' + checkpoint])
        while sent < inputs:
            g.send(sum((['tap ' + r.choice(keys), 'wait %d' % r.choice([2, 6, 20])] for _ in range(10)), []))
            if g.peek(0x030036AC, 2) != army or g.peek(0x03004420, 2) != day:
                # the random player ended the turn: take those ten inputs back (emulator save state) and go on
                undone += 1
                if undone > 40:
                    print('SKIP: the random player keeps ending the turn (after %d inputs)' % sent)
                    return
                g.send(['state_load ' + checkpoint, 'wait 2'])
                continue
            sent += 10
            left |= g.peek(0x03000000, 4) != 0x0801FA69     # not the battle map's frame callbacks: a menu outside the battle
            g.send(['state_save ' + checkpoint])
        if not g.settle(s.idle):
            # not a free pass: a frozen game would end up here too
            done, pic = g.peek(L.RW_REWINDS), []
            for i in range(60):
                g.send(['shot %s/stuck%d.ppm' % (d, i), 'tap ' + 'A B START DOWN'.split()[i % 4], 'wait 30'])
                pic.append(open('%s/stuck%d.ppm' % (d, i), 'rb').read())
            if check('seed %d: no idle map, but the game still runs' % seed, len(set(pic)) > 1, 'picture frozen; ' + d):
                print('SKIP: no idle map after %d inputs and %d rewinds (battle over, or a screen B does not leave), phase %d'
                      % (sent, done, g.peek(0x0300357C, 2)))
            return
        if g.peek(0x030036AC, 2) != army or g.peek(0x03004420, 2) != day:
            print('SKIP: the turn changed while closing menus')
            return
        if g.peek(L.RW_SNAPS) != snaps:
            if check('seed %d: a second snapshot only because another battle was started' % seed, left):
                print('SKIP: the random player left the map and started another battle')
            return
        if not g.peek(L.RW_VALID) or not g.peek(L.RW_USES + (army - 1 if PER_ARMY else 0)):
            print('SKIP: the random player spent every rewind')
            return
        g.flush(p.dumpall('now'))
        free = empty_cell(L.load(d, 'now'), s.home)
        done = g.peek(L.RW_REWINDS)
        p.go(*free).dumpall('D').rewind(rom)
        g.flush(p)
        if g.peek(L.RW_REWINDS) != (done + 1) & 0xFF:
            check('seed %d: the rewind was performed' % seed, False)
        p.go(*s.home).wait(10).dumpall('R')
        s.X(p)
        p.go(*s.home).wait(30).dumpall('B1')
        if any('TIMEOUT' in l for l in g.flush(p)):
            check('the game stays responsive', False, 'TIMEOUT while replaying the inputs')
    finally:
        g.close()
    T0, A1, D, R, B1 = (L.load(d, n) for n in ('T0', 'A1', 'D', 'R', 'B1'))
    print('the random player changed: %s' % (', '.join(x.split(':')[0] for x in rw_cmp.diff(T0, D)) or 'nothing'))
    # the threat view's own RAM (preference, diagnostics of its last computation) is the hack's, not the battle's
    skip = ('threat view header',)
    if rw_cmp.part(T0, 0x0201226C, 0x1D4) != rw_cmp.part(D, 0x0201226C, 0x1D4):
        # the random player saved: "a suspend save exists" is part of the player's profile, not of the battle
        print('note: the random player saved the game; the profile block is left out')
        skip += ('block 0201226C',)
    same('seed %d: T0 = R' % seed, T0, R, skip)
    same('seed %d: A1 = B1' % seed, A1, B1, skip)


# ---------------------------------------------------------------------------------------------------- J

def long_game(rom, days=10):
    """each day: build, move and attack as the position allows. Run twice: once straight, once with some other
    moves first that a rewind takes back. The uses are refilled by poke (3 per map would end after day 3)."""
    d = tempfile.mkdtemp(prefix='rwl-')

    def units(g, side):
        dump = d + '/u'
        g.send(['dump 0x02019F34 0xC00 %s' % dump])
        u = open(dump, 'rb').read()
        return [(u[i * 12 + 2], u[i * 12 + 3]) for i in range(side * 64, side * 64 + 51) if u[i * 12]]

    def turn(g, rnd, moves):
        for x, y in units(g, 0)[:moves]:
            tx = max(0, min(14, x + rnd.choice([-2, -1, 1, 2, 3])))
            ty = max(0, min(9, y + rnd.choice([-2, -1, 0, 1, 2])))
            p = L.P(dumps=d)
            p.L = []
            g.flush(p.go(x, y).a(40))
            if g.peek(0x030035EC) == 1:             # the unit is selected (it may have acted, or be cargo)
                g.flush(p.go(tx, ty).a(60).a(40).a(60))
            if not g.settle():
                raise L.Fail('no idle map after a move')
        for bx, by in ((2, 7), (3, 7), (1, 5)):
            p = L.P(dumps=d)
            p.L = []
            p.go(bx, by).a(60)
            if rnd.random() < 0.3:
                p.k('DOWN')
            p.a(60)
            g.flush(p)
            if not g.settle():
                raise L.Fail('no idle map after a build')

    final = {}
    for rewinding in (False, True):
        g = Session(rom, 'rw_sp')
        try:
            done = 0
            for day in range(days):
                p = L.P(dumps=d)
                p.L = []
                g.flush(p.dumpall('now'))
                g.flush(p.go(*empty_cell(L.load(d, 'now'), (5, 7))).end_turn())
                if g.peek(0x03004420, 2) != day + 2 or not g.settle():
                    print('note: the battle ended on day %d' % (day + 2))
                    break
                g.flush(p.dumpall('now'))
                free = empty_cell(L.load(d, 'now'), (5, 7))
                g.flush(p.go(*free).dumpall('T0'))
                if rewinding:
                    junk = random.Random(1000 + day)
                    turn(g, junk, junk.randrange(1, 6))
                    g.send(['poke8 %#x %d' % (L.RW_USES, USES)])
                    g.flush(p.dumpall('now'))
                    done_before = g.peek(L.RW_REWINDS)
                    g.flush(p.go(*empty_cell(L.load(d, 'now'), (5, 7))).rewind(rom))
                    check('day %d: the rewind was performed' % (day + 2), g.peek(L.RW_REWINDS) == done_before + 1)
                    g.flush(p.go(*free).dumpall('R'))
                    same_after_restore('day %d: T0 = R' % (day + 2), L.load(d, 'T0'), L.load(d, 'R'))
                turn(g, random.Random(2000 + day), 6)
                g.flush(p.dumpall('now'))
                g.flush(p.go(*empty_cell(L.load(d, 'now'), (5, 7))).wait(30))
                done += 1
                g.flush(p.dumpall('end%d_%d' % (done, rewinding)))
            final[rewinding] = done
        finally:
            g.close()
    check('both games lasted the same', final[False] == final[True], final)
    check('long enough', final[True] >= min(days, 5), final)
    for i in range(1, min(final.values()) + 1):
        a, b = L.load(d, 'end%d_0' % i), L.load(d, 'end%d_1' % i)
        x = rw_cmp.diff(a, b, ('threat view header',))
        if x:
            check('straight and rewound game agree (first difference on turn %d)' % i, False, '; '.join(x[:4]))
            return
    check('straight and rewound game agree on every turn', True)


# ---------------------------------------------------------------------------------------------------- K, M

def hold(rom):
    s = rw_scen.SCEN['sp']
    d = tempfile.mkdtemp(prefix='rwh-')
    p = s.new(d)
    p.wait(10).dumpall('T0')
    s.busy(p)
    p.go(*s.home)
    if L.config('REWIND_CONFIRM', 1):
        p.choose_rewind(rom).k('DOWN', 10)
    else:
        p.open_menu().to_entry(rom)
    p.x('hold A 120').idle().wait(30).dumpall('R0').go(*s.home).wait(10).dumpall('R')
    p.run(rom, s.state)
    T0, R0, R = (L.load(d, n) for n in ('T0', 'R0', 'R'))
    check('exactly one rewind', L.peek(R0, L.RW_REWINDS) == 1)
    check('idle afterwards, no menu', L.peek(R0, 0x030043C8, 2) == 0 and L.peek(R0, 0x030035EC) == 0)
    same_after_restore('T0 = R', T0, R)


def place(rom):
    """the entry can be picked and works wherever REWIND_MENU_POS puts it (no End turn after the snapshot: with
    the entry behind End the other checks' "UP = End" would not hold)"""
    s = rw_scen.SCEN['sp']
    d = tempfile.mkdtemp(prefix='rwp-')
    p = s.new(d)
    p.wait(10).dumpall('T0')
    p.act(4, 5, 4, 5).go(*s.home)
    menu_probe(p, 'menu')
    p.rewind(rom).go(*s.home).wait(10).dumpall('R')
    p.run(rom, s.state)
    T0, R = L.load(d, 'T0'), L.load(d, 'R')
    pos, n = L.menu_entry(rom)
    check('the entry is at table index %d' % L.config('REWIND_MENU_POS'), pos == L.config('REWIND_MENU_POS') and n == 7,
          (pos, n))
    check('six lines on screen', menu_rows(d + '/menu.ppm') == 6, menu_rows(d + '/menu.ppm'))
    check('the rewind was performed', L.peek(R, L.RW_REWINDS) == 1)
    same_after_restore('T0 = R', T0, R)


def timing(rom):
    veneer = struct.unpack_from('<I', open(rom, 'rb').read(), 0x35034)[0]
    worst = 0
    for name in ('sp', 'cpow', 'fog', 'wr', 'cp', 'big'):
        s = rw_scen.SCEN[name]
        p = s.new()
        measure = 'maxcycles %#x %#x' % (veneer, veneer + 6)
        if name == 'wr':
            p.L = ['wait 5', measure + ' A 4', measure + ' NONE 900', 'waitidle 9000']
        else:
            p.go(*s.home).open_menu().k('UP')
            p.x(measure + ' A 4', measure + ' NONE 4000').idle(12000)
        out = p.run(rom, s.state)
        got = [(int(a), int(b)) for a, b in re.findall(r'maxcycles n=(\d+) max=(\d+)', out)]
        n, mx = sum(a for a, _ in got), max(b for _, b in got)
        check('%s: the turn-start hook ran and stayed under 250000 cycles' % name, n >= 1 and 0 < mx < 250000,
              'n=%d max=%d' % (n, mx))
        print('TIMING %s hook calls=%d max=%d cycles (frame = 280896)' % (name, n, mx))
        worst = max(worst, mx)
    print('TIMING worst %d' % worst)


CHECKS = {'eq': eq, 'veq': veq, 'ui': ui, 'screen': screen, 'training': training, 'continue': continue_,
          'garbage': garbage, 'monkey': monkey, 'long': long_game, 'hold': hold, 'place': place, 'timing': timing}


def main():
    if len(sys.argv) < 3 or sys.argv[2] not in CHECKS:
        sys.exit(__doc__)
    rom, name, args = os.path.abspath(sys.argv[1]), sys.argv[2], sys.argv[3:]
    if name == 'monkey':
        args = [args[0]] + [int(a) for a in args[1:]]
    try:
        CHECKS[name](rom, *args)
    except L.Fail as e:
        check('%s ran to the end' % name, False, e)
    tag = ' '.join([name] + [str(a) for a in args])
    print('RW %s %s' % (tag, 'FAIL (%d)' % len(FAILED) if FAILED else 'PASS'))
    sys.exit(1 if FAILED else 0)


if __name__ == '__main__':
    main()
