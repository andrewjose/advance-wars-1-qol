#!/usr/bin/env python3
"""stress.py ROM STATE ETYPE STYPE [N=50] [ARMIES=2] : worst-case timing.
STATE = a state in cursor state 1 (near1 = 15x10 map, pyr_scn = 21x18 map). Env FRAMES (default 300) = window length.
Removes all units of ARMIES, then gives each
army in ARMIES (comma list, e.g. 3 or 2,3,4) N units of ETYPE (full ammo/fuel) on random free cells, sets the selected unit's
type to STYPE, presses R and reports: frames the computation took, max cycles of one ThreatTick call, and how many of the
next 300 frames ran the cursor handler (300 = no dropped logic frame).
Hook-site addresses are fixed by the spec: tick call at 0x0802F1BA returns to 0x0802F1BE; handler entry 0x0802F164."""
import sys,random,subprocess,os,struct
TD=os.environ.get('TMPDIR','/tmp')
T=os.path.dirname(os.path.abspath(__file__)); rom,state,et,stype=sys.argv[1],sys.argv[2],int(sys.argv[3]),int(sys.argv[4])
NF=int(os.environ.get('FRAMES','300'))
n=int(sys.argv[5]) if len(sys.argv)>5 else 50; armies=[int(a) for a in (sys.argv[6] if len(sys.argv)>6 else '2').split(',')]
base=open(os.path.join(T,'..','base.gba'),'rb').read(); G=os.path.join(T,'..','tools','gbarun')
M=0x020157F8; U=0x02019F34; st=os.path.join(T,'states',state+'.st')
subprocess.run([G,os.path.join(T,'..','base.gba'),'-'],input=f'state_load {st}\nwait 2\ndump 0x02000000 0x40000 {TD}/st_e0.bin\ndump 0x03000000 0x8000 {TD}/st_i0.bin\n',text=True,capture_output=True)
e0=open(f'{TD}/st_e0.bin','rb').read(); i0=open(f'{TD}/st_i0.bin','rb').read()
W,H=struct.unpack_from('<HH',e0,M-0x02000000); vis0=e0[M-0x02000000+0x12:][:W*H]
sel=(struct.unpack_from('<I',i0,0x4464)[0]-U)//12
r=random.Random(int(os.environ.get('SEED','7'))); P=[]; occ={e0[U-0x02000000+sel*12+3]*W+e0[U-0x02000000+sel*12+2]}   # never drop an enemy onto the selected unit
for i in range(W*H):
    v=vis0[i]
    if v and (v>>6)+1 in armies: P+=[f'poke8 {M+0x12+i:#x} 0',f'poke8 {M+0x51A+i:#x} 0']
    elif v: occ.add(i)
ut=0x282FCC+et*0x70
for a in armies:
    for s in range(1,51):
        uid=((a-1)<<6)|s; ua=U+uid*12
        if s>n: P.append(f'poke8 {ua:#x} 0'); continue
        while True:
            c=r.randrange(W*H)
            if c not in occ: occ.add(c); break
        P+=[f'poke8 {ua:#x} {et}',f'poke8 {ua+1:#x} 0',f'poke8 {ua+2:#x} {c%W}',f'poke8 {ua+3:#x} {c//W}',f'poke16 {ua+4:#x} {100|(base[ut+0xD]<<7)}',
            f'poke8 {ua+6:#x} {base[ut+0x12]}',f'poke8 {M+0x12+c:#x} {uid}',f'poke8 {M+0x51A+c:#x} {uid}']
P.append(f'poke8 {U+sel*12:#x} {stype}')
pre=[f'state_load {st}','wait 4']+P+['wait 2']
L=pre+['maxcycles 0x0802F1BA 0x0802F1BE R %d'%NF,'peek16 0x0203E00E','peek16 0x0203E012','peek8 0x0203E005']+pre+['tap R','break 0x0802F164 NONE %d 100000'%NF]
p=subprocess.run([G,rom,'-'],input='\n'.join(L)+'\n',text=True,capture_output=True)
o=p.stdout; g=lambda k:[l for l in o.splitlines() if k in l]
mx=g('maxcycles')[0].split('max=')[1].split()[0]; pk=g('peek')
print(f'{state} {W}x{H} etype={et} x{n} armies={armies} stype={stype}: floods={int(pk[0].split()[-1],16)} frames={int(pk[1].split()[-1],16)} valid={pk[2].split()[-1]} max_tick_cycles={mx} handler_runs_in_{NF}_frames={g("hits=")[0].split("hits=")[1]} dropped={NF-int(g("hits=")[0].split("hits=")[1])}')
