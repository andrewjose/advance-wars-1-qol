#!/usr/bin/env python3
"""soak.py ROM [STEPS=3000] [SEED=1] [STATE=bat_nofog] : random-input soak test on the patched ROM.
Random taps (dirs, A, B, R weighted high, L, START, SELECT) from a battle state. Every 50 steps it checks:
 - the game is alive: frame counter 0x03004358 advanced, PC in ROM/IWRAM/BIOS;
 - hack header sane: magic 'THR1' (after first use), pref/valid/active in {0,1};
 - when cursor state (0x030035EC) is 0 and no overlay is up: palette-10 shadow (0x03001EF0+0x140) == ROM 0x08094E2C
   and flood army (0x03004870) == current army (0x030036AC) and T.valid == 0;
 - visible unit plane agrees with the unit records (every unit id on the plane sits on its own x,y).
Env VIEW=1: threat view forced on (pref poked); every checkpoint first tries to select the next own unit (B B L A), and
whenever a unit is selected with a finished mask it is compared with threat_model.py. MINSHOWN=n: fail if fewer such checks.
Map/army checks run only at checkpoints where the battle map loop is running; the state is reloaded every 200 steps.
Exit code 1 on the first violation (prints the step and the input history tail)."""
import sys,random,subprocess,os,struct
TD=os.environ.get('TMPDIR','/tmp')
T=os.path.dirname(os.path.abspath(__file__)); ROM=sys.argv[1]; STEPS=int(sys.argv[2]) if len(sys.argv)>2 else 3000
SEED=int(sys.argv[3]) if len(sys.argv)>3 else 1; STATE=sys.argv[4] if len(sys.argv)>4 else 'bat_nofog'
G=os.path.join(T,'..','tools','gbarun'); base=open(os.path.join(T,'..','base.gba'),'rb').read()
sys.path.insert(0,T); import threat_model as tm
r=random.Random(SEED); KEYS=['UP','DOWN','LEFT','RIGHT']*3+['A']*5+['B']*3+['R']*4+['L','START','SELECT']
VIEW=os.environ.get('VIEW')=='1'; MINSHOWN=int(os.environ.get('MINSHOWN','0')); shown_n=0
LOAD=[f'state_load {T}/states/{STATE}.st','wait 10']; hist=[]; marks=[]; ends=[]
if VIEW: LOAD+=['poke32 0x0203E000 0x31524854','poke32 0x0203E004 1','poke32 0x0203E008 0']; KEYS=[k for k in KEYS if k!='R']+['R']
L=list(LOAD)
for i in range(STEPS):
    if i and i%200==0: L+=LOAD   # random input can quit the battle; start it again
    k=r.choice(KEYS); hist.append(k); L+=[f'tap {k}',f'wait {r.choice([2,6,12,30])}']
    if i%50==49:
        if VIEW:
            for q in ['B','B','B','L','A']: L+=[f'tap {q}','wait 40']
            L+=['wait 400']
        L+=['wait 40','break 0x0801F7F8 NONE 8 100000',f'dump 0x02000000 0x40000 {TD}/soak_e_{len(marks)}.bin',f'dump 0x03000000 0x8000 {TD}/soak_i_{len(marks)}.bin']; marks.append(i); ends.append(len(L))
p=subprocess.run([G,ROM,'-'],input='\n'.join(L)+'\n',text=True,capture_output=True)
if p.returncode: print('gbarun failed',p.returncode,p.stderr[-300:]); sys.exit(1)
M=0x157F8; U=0x19F34; last=-1
# The unpatched game also leaves the flood army behind for a moment while a turn starts (seen on the Day banner),
# so a mismatch only counts if it is still there 120 frames later. Replaying keeps the input sequence unchanged.
def army_stays_wrong(end):
    f=f'{TD}/soak_army_{os.getpid()}.bin'
    q=L[:end]+['wait 120',f'dump 0x03000000 0x8000 {f}']
    subprocess.run([G,ROM,'-'],input='\n'.join(q)+'\n',text=True,capture_output=True,check=True)
    w=open(f,'rb').read(); os.remove(f)
    return w[0x4870:0x4872]!=w[0x36AC:0x36AE]
# is the battle map loop (0x0801F7F8) running? If not (menus after quitting a battle, a cutscene...) map data is stale
hits=[int(l.split('hits=')[1]) for l in p.stdout.splitlines() if l.startswith('break ')]
assert len(hits)==len(marks); live_n=0
for n,i in enumerate(marks):
    ew=open(f'{TD}/soak_e_{n}.bin','rb').read(); iw=open(f'{TD}/soak_i_{n}.bin','rb').read(); os.remove(f'{TD}/soak_e_{n}.bin'); os.remove(f'{TD}/soak_i_{n}.bin')
    fc=struct.unpack_from('<I',iw,0x4358)[0]; st=struct.unpack_from('<H',iw,0x35EC)[0]; err=[]
    live=hits[n]>0; live_n+=live
    if fc==last: err.append('frame counter stuck')
    last=fc
    magic,pref,valid,shown,pald,active=struct.unpack_from('<IBBBBB',ew,0x3E000)
    if magic not in (0,0x31524854): err.append('magic %08x'%magic)
    if magic and (pref>1 or valid>1 or active>1): err.append('header flags')
    if st==0 and live:
        if valid: err.append('valid set in idle state')
        # the game's own screens (overview map etc.) also use palette 10, so only a palette the hack still claims counts
        if pald and iw[0x1EF0+0x140:0x1EF0+0x160]!=base[0x94E2C:0x94E4C]: err.append('palette 10 not restored')
        if iw[0x4870:0x4872]!=iw[0x36AC:0x36AE] and army_stays_wrong(ends[n]): err.append('flood army != current army')
    if VIEW and live and st==1 and valid and pref:
        W_,H_,m,info=tm.threat_mask(ew,iw,base)
        got={(k%W_,k//W_) for k in range(W_*H_) if ew[0x3E014+k]}
        if got!=m: err.append(f'mask differs from model: model-only {sorted(m-got)[:6]} rom-only {sorted(got-m)[:6]}')
        else: shown_n+=1
    W,H=struct.unpack_from('<HH',ew,M)
    for c in range(W*H if live else 0):
        v=ew[M+0x12+c]
        if v:
            u=ew[U+v*12:U+v*12+4]
            if u[0]==0 or u[2]!=c%W or u[3]!=c//W: err.append(f'unit plane cell {c%W},{c//W} id {v:#x} mismatch'); break
    if err: print(f'SOAK FAIL at step {i} (state {st}):',err,'last inputs:',hist[max(0,i-30):i+1]); sys.exit(1)
if not live_n: print('SOAK FAIL: never on the battle map at a checkpoint'); sys.exit(1)
if shown_n<MINSHOWN: print(f'SOAK FAIL: view compared only {shown_n} times (< {MINSHOWN})'); sys.exit(1)
print(f'SOAK OK: {STEPS} random inputs, seed {SEED}, {len(marks)} checkpoints ({live_n} on the battle map)'+(f', mask checked against the model {shown_n} times' if VIEW else ''))
