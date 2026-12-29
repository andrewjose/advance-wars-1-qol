#!/usr/bin/env python3
"""fuzz_diff.py ROM MASKADDR [N=40] [seed0=1]: differential test, ROM hack mask vs threat_model.py.
Env: STATE (default near1; pyr_scn = 21x18, 3 armies with 1+2 allied), ENEMY (comma list of armies to randomise, default 2;
use 3,4 with pyr_scn), WAIT (frames to wait after R, default 200).
Starts from states/STATE.st (a unit selected, cursor state 1), pokes a random scenario
(enemy types/positions/fuel/ammo/CO/power, weather, selected unit type, dive flag), presses R, waits,
Resupply: about half of the enemies are short of ammo/fuel and many of them stand on (own, foreign, neutral) properties of
the right or wrong kind, or next to / diagonal from own or foreign APCs (some hidden). Olaf snow (sometimes two Olafs): a third
of the scenarios. The day is 1 or later (fuel crash), and some enemy subs are dived.
The last line counts the scenarios in which each rule changes the expected mask.
dumps RAM and compares the mask at MASKADDR (1 byte per cell, row-major, nonzero = threatened)."""
import sys,random,subprocess,os,struct
TD=os.environ.get('TMPDIR','/tmp')
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import threat_model as tm
T=os.path.dirname(os.path.abspath(__file__)); rom_path=sys.argv[1]; MASK=int(sys.argv[2],0)
N=int(sys.argv[3]) if len(sys.argv)>3 else 40; seed0=int(sys.argv[4]) if len(sys.argv)>4 else 1
WAIT=int(os.environ.get('WAIT','200'))
base=open(os.path.join(T,'..','base.gba'),'rb').read()
TYPES=[1,2,3,5,6,7,10,11,14,15,16,17,19,20,21,22,23,24]
M=0x020157F8; U=0x02019F34; A=0x0201AB34
STATE=os.environ.get('STATE','near1'); ENEMY=[int(a) for a in os.environ.get('ENEMY','2').split(',')]
st=os.path.join(T,'states',STATE+'.st')
# read the base scenario once
subprocess.run([os.path.join(T,'..','tools','gbarun'),os.path.join(T,'..','base.gba'),'-'],input=f'state_load {st}\nwait 2\ndump 0x02000000 0x40000 {TD}/fz_e0.bin\ndump 0x03000000 0x8000 {TD}/fz_i0.bin\n',text=True,capture_output=True)
e0=open(f'{TD}/fz_e0.bin','rb').read(); i0=open(f'{TD}/fz_i0.bin','rb').read()
W,H=struct.unpack_from('<HH',e0,M-0x02000000); SEL=(struct.unpack_from('<I',i0,0x4464)[0]-U)//12
vis0=e0[M-0x02000000+0x12:][:W*H]
bad=0; doomed=0; matters={'resupply':0,'snow_expires':0,'crash':0}
for n in range(N):
    r=random.Random(seed0+n); L=[f'state_load {st}','wait 4']
    occ={i for i in range(W*H) if vis0[i] and (vis0[i]>>6)+1 not in ENEMY}       # everyone else stays
    for i in range(W*H):
        if vis0[i] and (vis0[i]>>6)+1 in ENEMY: L+= [f'poke8 {M+0x12+i:#x} 0',f'poke8 {M+0x51A+i:#x} 0']
    ne=r.randint(1,20); apcs={}; extra=[]
    for a in ENEMY:
      for s in range(1,51):
        uid=((a-1)<<6)|s; ua=U+uid*12
        if s>ne: L.append(f'poke8 {ua:#x} 0'); continue
        t=r.choice(TYPES)
        while True:
            c=r.randrange(W*H)
            if c not in occ: occ.add(c); break
        x,y=c%W,c//W; ut=0x282FCC+t*0x70
        ammo=r.choice([0,0,1,base[ut+0xD]]) if base[ut+0xD] else 0
        fuel=r.choice([base[ut+0x12],0,r.randint(1,3),r.randint(0,6)])
        if r.random()<0.4:                  # stand on a property; the right kind for this unit more often than not
            good=[k for k in (6,8,10,11,14) if base[ut+0x24+k]]
            kind=r.choice(good) if good and r.random()<0.75 else r.choice([6,8,10,11,14])
            L.append(f'poke8 {M+0x1432+c:#x} {kind|(r.choice([a,a,a,0,1,r.randint(1,4)])<<5)}')
        if r.random()<0.3 and apcs.get(a,39)<50:     # an APC beside it: own, foreign or diagonal
            dx,dy=r.choice([(1,0),(-1,0),(0,1),(0,-1),(1,1)]); nx,ny=x+dx,y+dy
            b=a if r.random()<0.75 else r.choice([1]+[e for e in ENEMY if e!=a])
            if 0<=nx<W and 0<=ny<H and ny*W+nx not in occ:
                d=ny*W+nx; occ.add(d); apcs[b]=apcs.get(b,39)+1; au=((b-1)<<6)|apcs[b]; aa=U+au*12; at=0x282FCC+7*0x70
                extra.extend([f'poke8 {aa:#x} 7',f'poke8 {aa+1:#x} 0',f'poke8 {aa+2:#x} {nx}',f'poke8 {aa+3:#x} {ny}',
                    f'poke16 {aa+4:#x} 100',f'poke8 {aa+6:#x} {base[at+0x12]}',f'poke8 {aa+7:#x} 0',f'poke8 {aa+8:#x} 0',f'poke8 {M+0x51A+d:#x} {au}'])
                if r.random()>=0.15: extra.append(f'poke8 {M+0x12+d:#x} {au}')
        L+=[f'poke8 {ua:#x} {t}',f'poke8 {ua+1:#x} {0x20 if t==24 and r.random()<0.4 else 0}',f'poke8 {ua+2:#x} {x}',f'poke8 {ua+3:#x} {y}',
            f'poke16 {ua+4:#x} {100|(ammo<<7)}',f'poke8 {ua+6:#x} {fuel}',f'poke8 {ua+7:#x} 0',f'poke8 {ua+8:#x} 0']
        hidden=r.random()<0.15      # present in the true plane only (fogged / dived / loaded stand-in)
        if not hidden: L.append(f'poke8 {M+0x12+c:#x} {uid}')
        L.append(f'poke8 {M+0x51A+c:#x} {uid}')
      L.append(f'poke8 {A+a*0x68+0x1D:#x} {r.randint(1,11)}')        # enemy CO
      L.append(f'poke8 {A+a*0x68+0x1E:#x} {r.randint(0,1)}')         # enemy power state
    stype=r.choice(TYPES); L.append(f'poke8 {U+SEL*12:#x} {stype}')
    L.append(f'poke8 {U+SEL*12+1:#x} {0x20 if (stype==24 and r.random()<0.5) else 0}')
    L+=extra                                                      # after the units, so army clean-up cannot erase APCs
    weather=r.randint(0,2); base_wx,setting=0,1
    if r.random()<0.35:                                           # Olaf's snow: some army other than mine or mine
        p=r.choice(sorted({1}|set(ENEMY)|{(v>>6)+1 for v in vis0 if v})); weather=1
        L+=[f'poke8 {A+p*0x68+0x1D:#x} 3',f'poke8 {A+p*0x68+0x1E:#x} 1','poke8 0x03004318 1']
        if r.random()<0.3:
            p=r.choice(sorted({1}|set(ENEMY)|{(v>>6)+1 for v in vis0 if v}))
            L+=[f'poke8 {A+p*0x68+0x1D:#x} 3',f'poke8 {A+p*0x68+0x1E:#x} 1']
    if r.random()<0.15: base_wx=r.choice([1,2]); setting=3        # fixed snow / rain match
    L+=[f'poke8 0x0300433C {weather}',f'poke8 0x0300433D {setting}',f'poke8 0x0300433F {base_wx}']
    L.append(f'poke16 0x03004420 {r.choice([1,1,2,3,7])}')          # day
    L+=['wait 2',f'dump 0x03003600 0xA0 {TD}/fz_r.bin','tap R',f'wait {WAIT}',f'dump 0x02000000 0x40000 {TD}/fz_e.bin',f'dump 0x03000000 0x8000 {TD}/fz_i.bin']
    p=subprocess.run([os.path.join(T,'..','tools','gbarun'),rom_path,'-'],input='\n'.join(L)+'\n',text=True,capture_output=True)
    ew=open(f'{TD}/fz_e.bin','rb').read(); iw=open(f'{TD}/fz_i.bin','rb').read()
    Wd,Hd,m,info=tm.threat_mask(ew,iw,base)
    got={(i%W,i//W) for i in range(W*H) if ew[MASK-0x02000000+i]}
    for k in matters: matters[k]+=tm.threat_mask(ew,iw,base,opts={k:False})[2]!=m
    ok=(got==m)
    # a difference that is exactly "the ROM still counts units that will crash before they move" is counted on its own
    if iw[0x3600:0x36A0]!=open(f'{TD}/fz_r.bin','rb').read(): ok=False; print('the row pointer table was not put back')
    doom=not ok and got==tm.threat_mask(ew,iw,base,opts={'crash':'count'})[2]
    bad+=not ok and not doom; doomed+=doom
    print(f'seed {seed0+n}: {"OK " if ok else "DOOMED" if doom else "DIFF"} enemies={ne} {info} model={len(m)} rom={len(got)}')
    if not ok and not doom:
        print('model only',sorted(m-got)); print('rom only',sorted(got-m))
print('rule changes the mask in (scenarios):',matters)
if doomed: print(f'FAILSIG: ROM counts enemies that will crash at turn start (over-warning) in {doomed} of {N} scenarios')
print('FAILED' if bad else 'MISMATCH (crash only)' if doomed else 'ALL OK', bad,'of',N); sys.exit(1 if bad or doomed else 0)
