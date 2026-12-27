#!/usr/bin/env python3
"""ramfill.py [--full] [--jobs N] [--out DIR] [SCENE ...]
Is EWRAM 0x0203E000..0x0203FFFF (where the hack keeps its data) really unused by the game?  Always runs the UNPATCHED base ROM.
Every scene fills the block with a pattern, drives the game into one mode, plays (scripted, then random input) and checks the
block at several checkpoints.  Writes by the game show as "changed".  With --full every scene is run a second time with a
different pattern and the rest of RAM plus the screen are compared: a difference would mean the game READS the block.
Needs states/*.st (make_states.sh and mkstates.py).  Exit 1 if any byte changed.  DIR gets screenshots and one sheet per scene."""
import os, sys, random, subprocess, re, argparse, tempfile, hashlib
from concurrent.futures import ThreadPoolExecutor
T = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, T)
G = os.path.join(T, '..', 'tools', 'gbarun')
BASE = os.path.join(T, '..', 'base.gba')
LO, LEN = 0x0203E000, 0x2000

def st(n): return f'state_load {T}/states/{n}.st'
def w(n): return f'wait {n}'
def tap(k, after=60): return [f'tap {k}', f'wait {after}']

class Scene:
    def __init__(s, pat, out, name, full):
        s.pat, s.out, s.name, s.full = pat, out, name, full
        s.L, s.n, s.labels = [], 0, []
    def add(s, *a):
        for x in a: s.L += x if isinstance(x, list) else [x]
    def fill(s): s.L.append(f'fill {LO:#x} {LEN:#x} {s.pat:#x}')
    def check(s, label):
        s.labels.append(label); s.n += 1
        s.L.append(f'shot {s.out}/{s.name}_{s.n:02d}.ppm')
        s.L.append(f'checkfill {LO:#x} {LEN:#x} {s.pat:#x}')
    def monkey(s, seed, steps, label, endturn=True, every=None):
        """random taps; every ~50 taps try to end the turn through the map menu so that the CPU armies play too"""
        r = random.Random(seed)
        keys = ['UP', 'DOWN', 'LEFT', 'RIGHT'] * 3 + ['A'] * 8 + ['B'] * 3 + ['L', 'R', 'START', 'SELECT']
        every = every or max(steps // 4, 1)
        for i in range(steps):
            s.add(tap(r.choice(keys), r.choice([2, 6, 20])))
            if endturn and i % 50 == 49:
                s.add(tap('B', 30), tap('B', 30), tap('SELECT', 40), tap('UP', 20), tap('A', 60), tap('A', 700))
            if i % every == every - 1: s.check(f'{label} +{i+1} random inputs')

def scene_boot(c):
    """cold boot, name entry, mode menus, Vs setup, battle start, one move, a CPU turn (the original ramfill_test.txt)"""
    src = open(os.path.join(T, 'scripts', 'ramfill_test.txt')).read().replace('@T@', T)
    k = 0
    for l in src.splitlines():
        l = l.split('#')[0].strip()
        if not l or l.startswith('shot'): continue
        if l.startswith('fill'): c.fill()
        elif l.startswith('checkfill'): k += 1; c.check(['intro and name entry', 'battle start', 'player move + CPU turn'][k - 1])
        else: c.add(l)

def scene_animation(c):
    """Vs battle: poked enemy next to our infantry, attack, full-screen battle animation"""
    c.add(st('bat_nofog'), w(5)); c.fill()
    c.add('poke8 0x0201A242 2', 'poke8 0x0201A243 5', 'poke8 0x02015851 0', 'poke8 0x02015D59 0', 'poke8 0x02015857 0x41', 'poke8 0x02015D5F 0x41')
    c.add(tap('UP', 20), tap('UP', 20), tap('RIGHT', 20), tap('RIGHT', 30), tap('A', 40), tap('A', 60), tap('A', 60))
    c.check('target selection'); c.add('tap A', w(150)); c.check('battle animation running'); c.add(w(120)); c.check('battle animation, later')
    c.add(w(600)); c.check('after battle')

def scene_copower(c):
    """CO power: meter poked full (army+0x20), activated from the map menu; then CPU turn with its meter full"""
    c.add(st('bat_nofog'), w(10)); c.fill()
    c.add('poke32 0x0201ABBC 0x000fffff', tap('UP', 20), tap('A'), tap('DOWN', 20), tap('DOWN', 20))
    c.check('map menu with Power'); c.add('tap A', w(60)); c.check('CO speaks'); c.add(w(100)); c.check('power effect')
    c.add(w(600), 'peek8 0x0201ABBA'); c.check('power active (army+0x1E)')
    c.add('poke32 0x0201AC24 0x000fffff', tap('B', 30), tap('B', 30), tap('SELECT', 40), tap('UP', 20), tap('A', 60), tap('A', 200))
    c.check('CPU turn with its meter full'); c.add(w(1500)); c.check('after CPU turn')

def scene_save(c):
    """save from the battle map menu, then (second process, power cycle) cold boot with that save and Continue"""
    sav = f'{c.out}/{c.name}.sav'
    c.add(st('bat_nofog'), w(10)); c.fill()
    c.add(tap('UP', 20), tap('A'), tap('DOWN', 20), tap('DOWN', 20), tap('A'))
    c.check('"Save current data?" prompt'); c.add(tap('A', 60), tap('A', 250)); c.check('after saving'); c.add(f'sav_out {sav}')
    part2 = [f'save {sav}', w(40), f'fill {LO:#x} {LEN:#x} {c.pat:#x}', w(260), 'tap START', w(200), 'tap START', w(200)]
    c.part2 = Scene(c.pat, c.out, c.name + '_reload', c.full)
    p = c.part2; p.add(part2); p.check('mode menu shows Vs. CONTINUE'); p.add(tap('A', 150)); p.check('Vs: New / Continue')
    p.add(tap('A', 400)); p.check('saved battle reloaded'); p.add(tap('UP', 20), tap('A')); p.check('menu in reloaded battle')
    p.add(tap('B', 30), tap('B', 30), tap('SELECT', 40), tap('UP', 20), tap('A', 60), tap('A', 1500)); p.check('turn played after reload')

def scene_training(c):
    """Field Training lesson 1: briefing, tutorial battle, then random play"""
    c.add(st('unl_menu'), w(5)); c.fill(); c.add(tap('A', 200)); c.check('Field Training lesson list')
    for _ in range(40): c.add(tap('A', 90))
    c.check('tutorial battle'); c.monkey(11, 600 if c.full else 150, 'Field Training', endturn=False)
    for _ in range(20): c.add(tap('A', 60))
    c.check('tutorial end of script')

def scene_campaign(c):
    """Campaign mission 1 (menu unlocked by poking 0x02012289=3)"""
    c.add(st('unl_menu'), w(5)); c.fill(); c.add(tap('UP'), tap('A', 200)); c.check('Campaign: New')
    for _ in range(14): c.add(tap('A', 100))
    c.check('Campaign map briefing')
    for _ in range(40): c.add(tap('A', 100))
    c.check('mission battle'); c.monkey(22, 800 if c.full else 200, 'Campaign')

def scene_warroom(c):
    """War Room: map select, CO select, battle"""
    c.add(st('unl_menu'), w(5)); c.fill(); c.add(tap('UP'), tap('UP'), tap('A', 200)); c.check('War Room map select')
    c.add(tap('A', 250)); c.check('War Room CO select'); c.add(tap('A', 250), tap('A', 250)); c.check('War Room battle')
    c.add(tap('B', 60)); c.monkey(33, 800 if c.full else 200, 'War Room')

def scene_design_editor(c):
    """Design Maps editor: fill, place 4 HQs and 4 units (30x20), save the map (needs states from mkstates.py)"""
    from mkstates import design_editor
    c.add(st('unl_menu'), w(5)); c.fill(); design_editor(c)

def scene_design_battle(c):
    """Vs battle on the 30x20 four-army design map, fog off and fog on, CPU turns"""
    from mkstates import BIG_SELECT
    c.add(st('dsn_saved'), w(5)); c.fill(); c.add(BIG_SELECT.split('; ')); c.check('rules screen for the design map')
    c.add(tap('DOWN', 30), tap('A', 700)); c.check('30x20 4-army battle'); c.monkey(44, 500 if c.full else 120, '30x20')
    c.add(st('big_fog'), w(5)); c.fill(); c.check('30x20 fog battle'); c.monkey(45, 500 if c.full else 120, '30x20 fog')

def scene_fog(c):
    c.add(st('bat_fog'), w(5)); c.fill(); c.check('fog battle'); c.monkey(55, 1000 if c.full else 250, 'fog Vs')

def scene_3p(c):
    c.add(st('pyr_idle'), w(5)); c.fill(); c.check('3-army battle'); c.monkey(56, 1000 if c.full else 200, '3P Vs')

def scene_menus(c):
    """Battle Maps shop, Stats, Link Mode screens (no second GBA: no transfer can happen)"""
    c.add(st('unl_menu'), w(5)); c.fill()
    for i, name in ((4, 'Battle Maps shop'), (5, 'Stats')):
        c.add(st('unl_menu'), w(5)); c.fill()
        for _ in range(i): c.add(tap('DOWN'))
        c.add(tap('A', 200)); c.check(name)
        for k in ['A', 'A', 'DOWN', 'A', 'A', 'R', 'A']: c.add(tap(k, 90))
        c.check(name + ', inside');
    for d, name in ((0, 'Link: Multi-Pak'), (1, 'Link: Single-Pak'), (2, 'Link: Trade Maps')):
        c.add(st('unl_menu'), w(5)); c.fill(); c.add(tap('DOWN'), tap('DOWN'), tap('A', 200))
        for _ in range(d): c.add(tap('DOWN'))
        c.add(tap('A', 400)); c.check(name + ' waiting screen'); c.add(w(900)); c.check(name + ', after 15 s')

SCENES = dict(boot=scene_boot, animation=scene_animation, copower=scene_copower, save=scene_save, training=scene_training,
              campaign=scene_campaign, warroom=scene_warroom, design_editor=scene_design_editor, design_battle=scene_design_battle,
              fog=scene_fog, three_armies=scene_3p, menus=scene_menus)

def run_scene(name, pat, out, full, ramdump):
    c = Scene(pat, out, name, full); c.part2 = None
    SCENES[name](c)
    parts, res, digest = [c] + ([c.part2] if c.part2 else []), [], hashlib.sha1()
    for p in parts:
        L = list(p.L)
        if ramdump:
            fe, fi = f'{out}/{p.name}.e', f'{out}/{p.name}.i'
            L += [f'dump 0x02000000 0x3E000 {fe}', f'dump 0x03000000 0x8000 {fi}', f'shot {out}/{p.name}_last.ppm']
        scr = f'{out}/{p.name}.txt'; open(scr, 'w').write('\n'.join(L) + '\n')
        r = subprocess.run([G, BASE, scr], capture_output=True, text=True)
        got = re.findall(r'checkfill \w+ \w+: (\d+) changed first=(\w+) last=(\w+)', r.stdout)
        if r.returncode or len(got) != len(p.labels) or 'FAIL' in r.stdout:
            res.append((p.name, 'harness', -1, f'gbarun exit {r.returncode}: {r.stdout[-300:]}{r.stderr[-300:]}'))
        for lab, (n, a, b) in zip(p.labels, got): res.append((p.name, lab, int(n), f'{a}..{b}'))
        if ramdump:
            for f in (fe, fi, f'{out}/{p.name}_last.ppm'):
                if os.path.exists(f): digest.update(open(f, 'rb').read()); os.remove(f)
    return res, digest.hexdigest(), parts

def sheet(out, name, n):
    try: from PIL import Image, ImageDraw
    except ImportError: return
    ims = []
    for i in range(1, n + 1):
        f = f'{out}/{name}_{i:02d}.ppm'
        if os.path.exists(f): ims.append(Image.open(f).convert('RGB')); os.remove(f)
    if not ims: return
    cols = min(4, len(ims)); S = Image.new('RGB', (cols * 244, (len(ims) + cols - 1) // cols * 164), (40, 40, 40))
    for i, im in enumerate(ims): S.paste(im, ((i % cols) * 244 + 2, (i // cols) * 164 + 2))
    S.save(f'{out}/sheet_{name}.png')

def main():
    ap = argparse.ArgumentParser(); ap.add_argument('scenes', nargs='*'); ap.add_argument('--full', action='store_true')
    ap.add_argument('--jobs', type=int, default=os.cpu_count()); ap.add_argument('--out')
    a = ap.parse_args()
    out = a.out or tempfile.mkdtemp(prefix='ramfill-'); os.makedirs(out, exist_ok=True)
    names = a.scenes or list(SCENES)
    def one(n):
        r, d, parts = run_scene(n, 0xA5, out, a.full, a.full)
        for p in parts: sheet(out, p.name, len(p.labels))
        read = False
        if a.full:
            o2 = os.path.join(out, 'pattern2'); os.makedirs(o2, exist_ok=True)
            r2, d2, _ = run_scene(n, 0x5A, o2, a.full, True)
            r += [(x, y + ' (pattern 5A)', z, t) for x, y, z, t in r2]; read = d != d2
        return n, r, read
    bad = 0
    with ThreadPoolExecutor(a.jobs) as ex:
        for n, r, read in ex.map(one, names):
            worst = [x for x in r if x[2] != 0]; bad += bool(worst) + read
            print(f'{"FAIL" if worst or read else "PASS"} {n}: {len(r)} checkpoints, ' +
                  (f'WRITTEN {worst[:3]}' if worst else '0 changed') +
                  (', RAM/screen differ between fill patterns (block is read?)' if read else ''), flush=True)
    print(f'RAMFILL {"FAILED" if bad else "ALL PASS"} ({len(names)} scenes, screenshots in {out})')
    sys.exit(1 if bad else 0)
if __name__ == '__main__':
    main()
