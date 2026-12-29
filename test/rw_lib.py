"""rw_lib.py: a small scripted player on top of tools/gbarun for the turn-rewind tests (spec/SPEC-v0.2.md section 11).

A P object collects gbarun commands; run() executes them in one emulator process. Nothing here writes outside
TMPDIR except save states asked for with save=. The cursor is always moved with `goto` (reads its position back),
never by counting taps."""
import os, re, struct, subprocess, sys, tempfile

T = os.path.dirname(os.path.abspath(__file__))
G = os.path.join(T, '..', 'tools', 'gbarun')
BASE = os.path.join(T, '..', 'base.gba')
STATES = os.path.join(T, 'states')
CONFIG = os.path.join(T, '..', 'src', 'config.h')
MAP = 0x020157F8
ARMY = lambda a: 0x0201AB34 + a * 0x68          # funds u32 at +0, controller +0x1B, CO meter u32 at +0x20
RW = 0x0203EA80                                 # struct Rewind (src/link.ld, src/rewind.c)
RW_VALID, RW_RESTORING, RW_ARMY, RW_REWINDS, RW_DAY, RW_USES, RW_SNAPS, RW_LABEL = (RW + o for o in (4, 5, 6, 7, 8, 12, 16, 20))
TABLE_LITERAL = 0x0802E620                      # literal that points at the map menu table
BASE_TABLE = 0x0828B6A8
NO_WRAP_DOWN_LIMIT = 2                          # entries 0..2 are reached with DOWN, later ones with UP from the top


def config(name, default=None):
    """value of an integer #define in src/config.h (the settings the ROM under test was built with)"""
    try:
        m = re.search(r'^#define\s+%s\s+(\d+)' % name, open(CONFIG).read(), re.M)
    except OSError:
        m = None
    if not m:
        if default is None:
            sys.exit('rw_lib: %s not found in %s' % (name, CONFIG))
        return default
    return int(m.group(1))


def menu_entry(rom_path):
    """(index of the rewind entry in the ROM's map menu table, number of entries), or (None, 6) without one"""
    rom = open(rom_path, 'rb').read()
    tab = struct.unpack_from('<I', rom, TABLE_LITERAL - 0x08000000)[0] - 0x08000000
    n, pos = 0, None
    while struct.unpack_from('<I', rom, tab + n * 32)[0] != 0xFF:
        if struct.unpack_from('<I', rom, tab + n * 32 + 28)[0] == RW_LABEL:
            pos = n
        n += 1
        if n > 16:
            sys.exit('rw_lib: map menu table has no end entry')
    return pos, n


def scn(width, *specs):
    """poke commands that create units (test/scn.py)"""
    r = subprocess.run([sys.executable, os.path.join(T, 'scn.py'), str(width)] + list(specs),
                       capture_output=True, text=True, check=True)
    return [c for c in r.stdout.split('; ') if c.strip()]


class Fail(Exception):
    pass


class P:
    def __init__(s, idle='waitidle', dumps=None):
        s.L, s.idle_cmd = ['wait 5'], idle
        s.dumps = dumps or tempfile.mkdtemp(prefix='rw-')

    # ---- raw input
    def x(s, *c):
        for i in c:
            s.L += i if isinstance(i, list) else [i]
        return s

    def wait(s, n):
        return s.x('wait %d' % n)

    def k(s, key, w=12):
        return s.x('tap ' + key, 'wait %d' % w)

    def a(s, w=40):
        return s.k('A', w)

    def b(s, w=40):
        return s.k('B', w)

    def go(s, x, y):
        return s.x('goto %d %d' % (x, y))

    def idle(s, mx=9000):
        return s.x('%s %d' % (s.idle_cmd, mx))

    # ---- game actions
    def move(s, fx, fy, tx, ty):
        """select the unit at f, move it to t: leaves the action menu open (cursor on its first entry)"""
        return s.go(fx, fy).a(40).go(tx, ty).a(60)

    def act(s, fx, fy, tx, ty, fire=False):
        """move and take the first action offered (Wait, Capture, Load); fire=True also picks the first target"""
        s.move(fx, fy, tx, ty).a(40)
        if fire:
            s.a(60)
        return s.idle()

    def open_menu(s, w=30):
        """map menu on the current (empty) tile"""
        return s.a(w)

    def end_turn(s, wait=200):
        return s.open_menu().k('UP').a(wait).idle(12000)

    def build(s, x, y, downs=0):
        s.go(x, y).a(60)
        for _ in range(downs):
            s.k('DOWN')
        return s.a(60).idle()

    def save_game(s):
        """map menu > Save (no Power entry shown), answer yes to both questions"""
        s.open_menu()
        s.k('DOWN').k('DOWN').a(40).a(40).k('LEFT').a(300)
        return s.idle()

    def to_entry(s, rom):
        """with the map menu just opened: move onto the rewind entry"""
        pos, n = menu_entry(rom)
        if pos is None:
            raise Fail('ROM has no rewind menu entry')
        if pos <= NO_WRAP_DOWN_LIMIT:
            for _ in range(pos):
                s.k('DOWN')
        else:
            for _ in range(n - pos):
                s.k('UP')
        return s

    def choose_rewind(s, rom):
        """open the menu and pick the entry: the confirm menu is then open (REWIND_CONFIRM 1)"""
        s.open_menu().to_entry(rom)
        return s.a(30)

    def rewind(s, rom, settle=30):
        s.choose_rewind(rom)
        if config('REWIND_CONFIRM', 1):
            s.k('DOWN', 10).a(10)
        return s.idle().wait(settle)

    def dumpall(s, name):
        return s.x('dump 0x02000000 0x40000 %s/%s.ew' % (s.dumps, name), 'dump 0x03000000 0x8000 %s/%s.iw' % (s.dumps, name))

    def shot(s, name):
        return s.x('shot %s/%s.ppm' % (s.dumps, name))

    # ---- run
    def run(s, rom, state=None, save=None, check=True):
        L = (['state_load %s/%s.st' % (STATES, state), 'wait 2'] if state else []) + s.L
        if save:
            L.append('state_save %s/%s.st' % (STATES, save))
        r = subprocess.run([G, rom, '-'], input='\n'.join(L) + '\n', text=True, capture_output=True)
        if r.returncode:
            raise Fail('gbarun failed (%d): %s %s' % (r.returncode, r.stdout[-600:], r.stderr[-600:]))
        bad = [l for l in r.stdout.splitlines() if 'TIMEOUT' in l or 'FAILED' in l]
        if check and bad:
            raise Fail('script did not get where it wanted: ' + ' / '.join(bad[:3]))
        return r.stdout


def load(dumps, name):
    return (open('%s/%s.ew' % (dumps, name), 'rb').read(), open('%s/%s.iw' % (dumps, name), 'rb').read())


def peek(dump, addr, size=1):
    ew, iw = dump
    buf, off = (ew, addr - 0x02000000) if addr < 0x03000000 else (iw, addr - 0x03000000)
    return int.from_bytes(buf[off:off + size], 'little')


def peeks(out):
    """values of all peek lines in a run's output, in order"""
    return [int(v, 16) for v in re.findall(r'peek\d+ [0-9a-f]{8} = ([0-9a-f]+)', out)]
