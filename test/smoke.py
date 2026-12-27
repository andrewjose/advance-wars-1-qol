#!/usr/bin/env python3
"""smoke.py ROM [--update] : quick smoke tests (about 10 s). For each scenario: load state, poke units, press R, wait,
then check (1) mask == expected literal below, (2) mask == threat_model.py, (3) invariants after the computation:
unit planes unchanged, row table restored, flood army restored; (4) after B: BG palette 10 shadow == ROM 0x08094E2C.
Mask location and layout are fixed by SPEC section 8 (0x0203E014, 1 byte per cell, row-major, W*H bytes).
--update prints the model's masks (used once by the spec author to create the literals)."""
import sys,subprocess,os,struct
TD=os.environ.get('TMPDIR','/tmp')
T=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,T)
import threat_model as tm
ROM=sys.argv[1]; UPDATE='--update' in sys.argv
G=os.path.join(T,'..','tools','gbarun'); base=open(os.path.join(T,'..','base.gba'),'rb').read()
M=0x020157F8; U=0x02019F34; MASK=0x0203E014
def scn(W,*specs): return subprocess.run(['python3',os.path.join(T,'scn.py'),str(W)]+list(specs),capture_output=True,text=True).stdout.split('; ')
def clear_enemies(state,armies):
    subprocess.run([G,os.path.join(T,'..','base.gba'),'-'],input=f'state_load {T}/states/{state}.st\nwait 2\ndump 0x02000000 0x40000 {TD}/sm0.bin\n',text=True,capture_output=True)
    e=open(f'{TD}/sm0.bin','rb').read(); W,H=struct.unpack_from('<HH',e,M-0x02000000); L=[]
    for i in range(W*H):
        v=e[M-0x02000000+0x12+i]
        if v and (v>>6)+1 in armies: L+=[f'poke8 {M+0x12+i:#x} 0',f'poke8 {M+0x51A+i:#x} 0']
    for a in armies:
        for s in range(1,51): L.append(f'poke8 {U+(((a-1)<<6)|s)*12:#x} 0')
    return L
SC={}
# S1: stock near1 (enemy infantry at 4,5; tank at 5,7; rest of Blue Moon in the north-east). Selected: infantry (1,6).
SC['S1_near1']=dict(state='near1',pokes=[],expect='''
..........#####
..........#####
.......#.######
...##.#########
..#############
..#######.#####
...############
....###########
.....##########
.....##########''')
# S2: 3 armies, armies 1+2 allied. Enemy army 3: tanks (10,9),(12,10), artillery (10,7), B-copter (14,6). Selected infantry (10,3).
SC['S2_pyr_teams']=dict(state='pyr_scn',pokes=[],expect='''
.............###.....
............#####....
..........########...
.........##########..
........############.
.......##############
.......##############
......###############
.....###############.
.....##############..
....################.
.....##############..
......##.....#####...
.............####....
.............###.....
..............#......
.....................
.....................''')
# S3: selected unit becomes a B-copter (type 19). Enemies: anti-air (6,4), artillery (10,5), infantry (12,8), fighter (13,1), mech with 0 ammo (9,1).
#     Expected: anti-air, infantry MG, fighter and mech MG threaten the copter; the artillery ring (2..3 around 10,5) adds nothing.
SC['S3_copter_vs_aa_arty']=dict(state='near1',clear=[2],pokes=scn(15,'2,1,14,6,4','2,2,10,10,5','2,3,1,12,8','2,4,16,13,1','2,5,2,9,1,0')+[f'poke8 {U+12:#x} 19'],expect=None)
# S4: same enemies, selected unit stays infantry: now the artillery ring counts, the fighter does not.
SC['S4_inf_vs_aa_arty']=dict(state='near1',clear=[2],pokes=scn(15,'2,1,14,6,4','2,2,10,10,5','2,3,1,12,8','2,4,16,13,1','2,5,2,9,1,0'),expect=None)
# S5: artillery with 0 ammo, tank with 0 ammo (MG still works), APC, lander: only the tank threatens infantry.
SC['S5_no_ammo']=dict(state='near1',clear=[2],pokes=scn(15,'2,1,10,6,5,0','2,2,5,10,2,0','2,3,7,12,8','2,4,23,13,5'),expect=None)
# S6: hidden units (true plane only: fogged, dived or loaded) must be ignored: tank (5,5) hidden, infantry (12,2) visible.
SC['S6_hidden_ignored']=dict(state='near1',clear=[2],pokes=scn(15,'2,1,5,5,5,9,70,0,1','2,2,1,12,2'),expect=None)
# S7: no fuel: tank with fuel 0 threatens only its 4 neighbours; tank with fuel 2 reaches 2 tiles.
SC['S7_fuel']=dict(state='near1',clear=[2],pokes=scn(15,'2,1,5,6,2,9,0','2,2,5,11,7,9,2'),expect=None)
# S8: dived submarine selected (type 24, flag 0x20): cruiser (22) and submarine (24) threaten it, battleship (21) and bomber (17) do not.
SC['S8_dived_sub']=dict(state='near1',clear=[2],pokes=scn(15,'2,1,22,6,5','2,2,24,11,5','2,3,21,8,1','2,4,17,12,8')+[f'poke8 {U+12:#x} 24',f'poke8 {U+13:#x} 0x20'],expect=None)
# S9: Max (CO 2) artillery has range 2..2; with CO effects the ring is the distance-2 diamond only.
SC['S9_max_artillery']=dict(state='near1',clear=[2],pokes=scn(15,'2,1,10,7,4'),expect=None)
EXP=os.path.join(T,'expected')
bad=0
for name,s in SC.items():
    L=[f'state_load {T}/states/{s["state"]}.st','wait 4']
    if s.get('clear'): L+=clear_enemies(s['state'],s['clear'])
    L+=s['pokes']+['wait 2',f'dump 0x02000000 0x3E000 {TD}/sm_pre.bin','tap R','wait 150',f'dump 0x02000000 0x40000 {TD}/sm_e.bin',f'dump 0x03000000 0x8000 {TD}/sm_i.bin',
        f'shot {T}/shots/{name}.ppm','tap B','wait 40',f'dump 0x03001EF0 0x200 {TD}/sm_pal.bin','peek16 0x030035EC']
    p=subprocess.run([G,ROM,'-'],input='\n'.join(L)+'\n',text=True,capture_output=True)
    pre=open(f'{TD}/sm_pre.bin','rb').read(); ew=open(f'{TD}/sm_e.bin','rb').read(); iw=open(f'{TD}/sm_i.bin','rb').read()
    W,H,m,info=tm.threat_mask(ew,iw,base); model=tm.render(W,H,m)
    got='\n'.join(''.join('#' if ew[MASK-0x02000000+y*W+x] else '.' for x in range(W)) for y in range(H))
    f=os.path.join(EXP,name+'.txt')
    if UPDATE: os.makedirs(EXP,exist_ok=True); open(f,'w').write(model+'\n'); print('wrote',f); continue
    exp=(s['expect'] or open(f).read()).strip()
    mo=M-0x02000000
    checks={'mask==expected':got==exp,'mask==model':got==model,
      'unit planes unchanged':pre[mo+0x12:mo+0x12+0xA10]==ew[mo+0x12:mo+0x12+0xA10],
      'units unchanged':pre[0x19F34:0x1AB34]==ew[0x19F34:0x1AB34],
      'row table restored':all(struct.unpack_from('<I',iw,0x3600+4*y)[0]==M+0x2852+y*W for y in range(H)),
      'flood army restored':iw[0x4870:0x4872]==iw[0x36AC:0x36AE],
      'valid flag set':ew[0x3E005]==1,
      'palette 10 restored after B':open(f'{TD}/sm_pal.bin','rb').read()[0x140:0x160]==base[0x94E2C:0x94E4C],
      'back to idle after B':'= 0000' in p.stdout.splitlines()[-2]}
    ok=all(checks.values()); bad+=not ok
    print(('PASS ' if ok else 'FAIL ')+name,info,'' if ok else [k for k,v in checks.items() if not v])
    if not ok: print('got:\n'+got+'\nexpected:\n'+exp)
if not UPDATE: print('SMOKE FAILED' if bad else 'SMOKE ALL PASS'); sys.exit(1 if bad else 0)
