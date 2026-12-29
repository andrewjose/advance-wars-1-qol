#!/usr/bin/env python3
"""suite_runner.py WORK MODE ROM RESULTS KNOWN_ISSUES JOBS  (called by run_suite.sh, not meant to be run by hand).
WORK holds private copies: test/, tools/ (gbarun built), base.gba, rom.gba.  Everything it writes is below WORK and RESULTS."""
import os, re, sys, time, signal, shutil, tarfile, hashlib, datetime, subprocess
from concurrent.futures import ThreadPoolExecutor, as_completed

WORK, MODE, ROM_NAME, RESULTS, KNOWN, NJOBS = sys.argv[1:7]
NJOBS = int(NJOBS); FULL = MODE == 'full'
TEST = os.path.join(WORK, 'test'); ROM = os.path.join(WORK, 'rom.gba'); LOGS = os.path.join(WORK, 'logs')
PY = sys.executable
PROCS = set()

class Job:
    def __init__(s, name, argv, marker=None, env=None, weight=1.0, stress=None):
        s.name, s.argv, s.marker, s.env, s.weight, s.stress = name, argv, marker, env or {}, weight, stress
        s.sigs, s.seconds, s.log, s.note = [], 0, os.path.join(LOGS, name + '.log'), ''

def sh(script, *a): return ['bash', os.path.join(TEST, script)] + list(a)
def py(script, *a): return [PY, os.path.join(TEST, script)] + [str(x) for x in a]

def has_rewind(rom):
    """the build hooks the turn start (H5, word at 0x08035034), so the rewind checks apply to it"""
    at = lambda path: open(path, 'rb').read()[0x35034:0x35038]
    return at(rom) != at(os.path.join(WORK, 'base.gba'))

def rw(*a, weight):
    name = 'rw-' + '-'.join(str(x) for x in a)
    return Job(name, py('rw_tests.py', ROM, *a), r'(?m)^RW .+ PASS$', weight=weight)

def rewind_jobs():
    """turn rewind, spec/SPEC-v0.2.md section 11.3; weights are rough seconds, only used to start long jobs first"""
    scen = ('sp', 'cpow', 'fog', 'wr', 'cp', 'big')
    J = [Job('rw-debugload', py('rw_debugload.py'), r'RW DEBUGLOAD PASS', weight=3)]
    J += [rw('eq', s, weight=6) for s in scen + ('tall', 'hq', 'join', 'snow')]
    J += [Job('fuzz-32x39-seed400001', py('fuzz_diff.py', ROM, '0x0203E014', 1000 if FULL else 40, 400001), r'ALL OK',
              {'STATE': 'tall_sel', 'ENEMY': '2,3,4', 'WAIT': '900'}, weight=300 if FULL else 14)]
    J += [Job(f'stress-32x39-{t}-seed7', py('stress.py', ROM, 'tall_sel', et, st, 50, '2,3,4'), r'valid=', {'FRAMES': '900', 'SEED': '7'}, 1, stress=900)
          for t, et, st in (('fighter', 16, 19), ('tank', 5, 1))]
    J += [rw('veq', s, weight=5) for s in (scen if FULL else ('sp', 'cpow'))]
    J += [rw('screen', s, weight=30) for s in (scen if FULL else ('sp',))]
    J += [rw(c, weight=w) for c, w in (('ui', 20), ('training', 10), ('garbage', 5), ('timing', 8), ('place', 4))]
    if FULL:
        J += [rw('continue', weight=15), rw('hold', weight=5), rw('long', weight=120)]
    seeds, inputs = (60, 400) if FULL else (3, 150)
    J += [rw('monkey', s, seed, inputs, weight=inputs / 25) for s in (scen if FULL else ('sp', 'fog', 'big')) for seed in range(1, seeds + 1)]
    return J

def jobs():
    J = []
    J.append(Job('vanilla-equivalence', sh('vanilla_equiv.sh', ROM), r'VANILLA-EQUIVALENT: OK', weight=6))
    J.append(Job('smoke', py('smoke.py', ROM), r'SMOKE ALL PASS', weight=2))
    J.append(Job('draw-scroll', py('drawcheck.py', ROM), r'DRAWCHECK OK', weight=2))
    # --- random scenarios against the independent Python model
    sets = [('15x10', {'WAIT': '200'}, 1, 120, 10000, 0.13), ('21x18-3armies', {'STATE': 'pyr_scn', 'ENEMY': '3,4', 'WAIT': '400'}, 100001, 60, 10000, 0.23),
            ('30x20-4armies', {'STATE': 'big_sel', 'ENEMY': '2,3,4', 'WAIT': '600'}, 200001, 40, 10000, 0.21)]
    if FULL: sets.append(('30x20-fog', {'STATE': 'big_fog_sel', 'ENEMY': '2,3,4', 'WAIT': '600'}, 300001, 0, 2000, 0.21))
    for label, env, seed, nq, nf, cost in sets:
        total, chunk = (nf, 250) if FULL else (nq, nq // 2)
        for i in range(0, total, chunk):
            J.append(Job(f'fuzz-{label}-seed{seed+i}', py('fuzz_diff.py', ROM, '0x0203E014', chunk, seed + i), r'ALL OK', env, chunk * cost))
    # --- timing
    maps = [('15x10', 'near1', '2', '300'), ('21x18-2armies', 'pyr_scn', '3,4', '300'), ('30x20-3armies', 'big_sel', '2,3,4', '900')]
    types = [('fighter', 16, 19), ('bomber', 17, 1), ('bcopter', 19, 1), ('tank', 5, 1), ('recon', 6, 1), ('infantry', 1, 1), ('rockets', 11, 1)]
    for mname, state, armies, frames in maps:
        for tname, et, st in types:
            if not FULL and tname not in ('fighter', 'tank'): continue
            for seed in ((7, 11, 23, 41) if FULL else (7,)):
                J.append(Job(f'stress-{mname}-{tname}-seed{seed}', py('stress.py', ROM, state, et, st, 50, armies), r'valid=',
                             {'FRAMES': frames, 'SEED': str(seed)}, 1, stress=int(frames)))
    # --- random input soak
    if FULL:
        for state in ('bat_nofog', 'bat_fog', 'pyr_idle', 'big_nofog', 'big_fog'):
            for seed in (1, 2, 3, 4):
                J.append(Job(f'soak-{state}-seed{seed}', py('soak.py', ROM, 20000, seed, state), r'SOAK OK', weight=260))
                J.append(Job(f'soak-view-{state}-seed{seed+10}', py('soak.py', ROM, 20000, seed + 10, state), r'SOAK OK',
                             {'VIEW': '1', 'MINSHOWN': '0' if state == 'pyr_idle' else '10'}, 270))
    else:
        for view, state, seed, steps in (('', 'bat_nofog', 1, 2000), ('1', 'bat_fog', 6, 2000), ('1', 'big_fog', 7, 1500), ('1', 'big_nofog', 8, 1500)):
            J.append(Job(f'soak-{"view-" if view else ""}{state}-seed{seed}', py('soak.py', ROM, steps, seed, state), r'SOAK OK',
                         {'VIEW': view or '0', 'MINSHOWN': '1' if view else '0'}, steps * 0.013))
    # --- is the hack's RAM block really unused?  (runs the unpatched ROM)
    for sc in ('boot', 'animation', 'copower', 'save', 'training', 'campaign', 'warroom', 'design_editor', 'design_battle', 'fog', 'three_armies', 'menus'):
        J.append(Job(f'ramfill-{sc}', py('ramfill.py', sc, '--jobs', 1, '--out', os.path.join(WORK, 'ramfill', sc), *(['--full'] if FULL else [])),
                     r'RAMFILL ALL PASS', weight=20 if FULL else 4))
    if has_rewind(ROM): J += rewind_jobs()
    return J

def run(job, timeout):
    tmp = os.path.join(WORK, 'tmp', job.name); os.makedirs(tmp, exist_ok=True)
    env = dict(os.environ, TMPDIR=tmp, **job.env)
    t0 = time.time()
    with open(job.log, 'w') as out:
        p = subprocess.Popen(job.argv, cwd=TEST, env=env, stdout=out, stderr=subprocess.STDOUT, start_new_session=True)
        PROCS.add(p)
        try: rc = p.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            os.killpg(p.pid, signal.SIGKILL); p.wait(); rc = 'timeout'
        PROCS.discard(p)
    job.seconds = time.time() - t0
    judge(job, rc)
    if not job.sigs: shutil.rmtree(tmp, ignore_errors=True)
    return job

def judge(job, rc):
    text = open(job.log, errors='replace').read(); lines = [l for l in text.splitlines() if l.strip()]
    n = job.name
    if job.stress:
        m = re.search(r'valid=(\w+) max_tick_cycles=(\d+) .*dropped=(-?\d+)', text)
        if rc != 0 or not m: job.sigs.append(f'{n}: stress run broke (exit {rc}): {lines[-1] if lines else "no output"}'); return
        valid, mx, dropped = m.group(1), int(m.group(2)), int(m.group(3))
        job.note = f'max_tick={mx} dropped={dropped}/{job.stress} ' + (re.search(r'frames=\d+', text) or [''])[0]
        if valid != '01': job.sigs.append(f'{n}: the mask never finished within {job.stress} frames')
        if dropped > job.stress // 10: job.sigs.append(f'{n}: severe slowdown, {dropped} of {job.stress} logic frames lost')
        elif dropped > 0: job.sigs.append(f'{n}: dropped {dropped} logic frames')
        if mx > 300000: job.sigs.append(f'{n}: one tick took {mx} cycles (over 300000)')
        return
    if rc == 0 and re.search(job.marker, text):
        job.note = next((l for l in lines if l.startswith('SKIP:')), '')
        return
    found = [l[len('FAILSIG: '):] for l in lines if l.startswith('FAILSIG: ')]
    found += [l[:200] for l in lines if re.match(r'(FAIL |SOAK FAIL|FAILED |gbarun failed|mkstates:)', l)]
    diffs = [l for l in lines if re.match(r'seed \d+: DIFF', l)]
    if diffs: found.append(f'mask differs from the model in {len(diffs)} scenarios, first: {diffs[0][:120]}')
    if not found: found = [f'exit {rc}: ' + (lines[-1][:200] if lines else 'no output')]
    job.sigs = [f'{n}: {s}' for s in found[:6]]

def known_list():
    out = []
    if os.path.isfile(KNOWN):
        for l in open(KNOWN, encoding='utf-8', errors='replace'):
            l = l.strip()
            if not l or l.startswith('#'): continue
            rx, _, why = l.partition('##')
            try: out.append((re.compile(rx.strip()), why.strip() or rx.strip()))
            except re.error as e: sys.exit(f'known-issues.txt: bad regular expression {rx!r}: {e}')
    return out

def main():
    t_start = time.time(); os.makedirs(LOGS, exist_ok=True); os.makedirs(RESULTS, exist_ok=True)
    known = known_list(); done = []
    print(f'suite: mode={MODE} workers={NJOBS}')
    setup = [Job('setup-states', sh('make_states.sh'), r'done-pyr'), Job('setup-states-2', py('mkstates.py'), r'mkstates OK')]
    rewind = has_rewind(ROM)
    if rewind: setup.append(Job('setup-states-rewind', py('rw_states.py'), r'rw_states OK'))
    else: print('this ROM has no turn rewind: rewind checks are left out')
    for j in setup:
        print(f'building save states ({j.name}) ...', flush=True); run(j, 1800); done.append(j)
        if j.sigs: break
    if not any(j.sigs for j in done):
        J = sorted(jobs(), key=lambda j: -j.weight)
        with ThreadPoolExecutor(NJOBS) as ex:
            futs = [ex.submit(run, j, 4 * 3600) for j in J]
            for i, f in enumerate(as_completed(futs), 1):
                j = f.result(); done.append(j)
                tag = 'PASS' if not j.sigs else ('KNOWN' if all(any(r.search(s) for r, _ in known) for s in j.sigs) else 'FAIL')
                el = int(time.time() - t_start)
                print(f'[{i:3}/{len(J)}] {el//60:3}m{el%60:02}s {tag:5} {j.name}  ({j.seconds:.0f}s) {j.note}', flush=True)
    new, old = [], []
    for j in done:
        if not j.sigs: continue
        hits = [next((why for r, why in known if r.search(s)), None) for s in j.sigs]
        if all(hits): old.append((j, hits))
        else: new.append(j)
    npass = len(done) - len(new) - len(old)
    el = int(time.time() - t_start); stamp = datetime.datetime.now().strftime('%Y%m%d-%H%M%S')
    sha = hashlib.sha1(open(ROM, 'rb').read()).hexdigest()
    S = [f'AW1 QoL (threat range, turn rewind) - test suite ({MODE})', f'date      {datetime.datetime.now():%Y-%m-%d %H:%M}', f'ROM       {ROM_NAME}',
         f'ROM SHA-1 {sha}', f'host      {" ".join(os.uname()[::2])}  workers={NJOBS}  libmgba={os.environ.get("MGBA_VERSION","?")}',
         f'duration  {el//60}m{el%60:02}s', '', f'PASS: {npass} of {len(done)} jobs']
    groups = {}
    for j in done:
        if not j.sigs:
            g = '-'.join(j.name.split('-')[:2 if j.name.startswith('rw-') else 1]); groups[g] = groups.get(g, 0) + 1
    S.append('  ' + ', '.join(f'{g} {c}' for g, c in sorted(groups.items())))
    S += ['', f'NEW FAILURES: {len(new)}']
    for j in new:
        S += [f'  {s}' for s in j.sigs] + [f'    log: logs/{j.name}.log (in the .tgz)']
    if any(j.name.startswith('setup') for j in new): S.append('  Setup failed, so no tests ran.')
    skipped = [j for j in done if j.name.startswith('rw-') and j.note.startswith('SKIP:') and not j.sigs]
    if skipped:
        S += ['', f'MONKEY RUNS THAT COULD NOT BE JUDGED (not counted as failures): {len(skipped)}']
        S += [f'  {j.name}: {j.note}' for j in skipped]
    if not rewind: S += ['', 'This ROM has no turn rewind: the rewind checks were not run.']
    S += ['', f'KNOWN ISSUES: {len(old)}']
    by = {}
    for j, hits in old: by.setdefault(hits[0], []).append(j.sigs[0])
    for why, sigs in by.items():
        S.append(f'  {why}'); S += [f'    {s}' for s in sigs[:4]] + ([f'    ... and {len(sigs)-4} more'] if len(sigs) > 4 else [])
    stress = [j for j in done if j.stress and j.note]
    if stress:
        S += ['', 'TIMING (worst per map and unit type; frame = 280896 cycles)']
        best = {}
        for j in stress:
            key = j.name.rsplit('-seed', 1)[0][len('stress-'):]
            v = [int(x) for x in re.search(r'max_tick=(\d+) dropped=(\d+)', j.note).groups()]
            w = best.get(key, [0, 0]); best[key] = [max(w[0], v[0]), max(w[1], v[1])]
        S += [f'  {k:28} max tick {v[0]:7}  dropped frames {v[1]}' for k, v in sorted(best.items())]
    S += ['', 'RESULT: ' + ('PASS (no new failures)' if not new else f'FAIL ({len(new)} new)')]
    base = os.path.join(RESULTS, f'suite-{stamp}')
    text = '\n'.join(S) + '\n'
    open(base + '-summary.txt', 'w').write(text)
    with tarfile.open(base + '-logs.tgz', 'w:gz') as t:
        t.add(LOGS, 'logs')
        if os.path.isdir(os.path.join(WORK, 'ramfill')):
            t.add(os.path.join(WORK, 'ramfill'), 'ramfill', filter=lambda i: i if i.isdir() or i.name.endswith('.png') else None)
        for j in new + [j for j, _ in old]:
            d = os.path.join(WORK, 'tmp', j.name)
            if os.path.isdir(d): t.add(d, f'failed/{j.name}', filter=lambda i: i if i.size < 2_000_000 else None)
    print('\n' + text)
    print(f'summary: {base}-summary.txt\nlogs:    {base}-logs.tgz')
    sys.exit(1 if new else 0)

if __name__ == '__main__':
    try: main()
    except KeyboardInterrupt:
        for p in list(PROCS):
            try: os.killpg(p.pid, signal.SIGKILL)
            except OSError: pass
        print('\ninterrupted'); os._exit(130)
