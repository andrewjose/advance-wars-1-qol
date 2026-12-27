#!/usr/bin/env python3
"""make_saves.py [spot1..spot6] : rebuild the playtest .sav files (game's own map-menu Save on base.gba).
Needs test/make_states.sh and test/mkstates.py run first, and no spaces in the project path."""
import os,subprocess,struct,sys,random,shutil,tempfile
ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__))); T=ROOT+'/test'; G=ROOT+'/tools/gbarun'; BASE=ROOT+'/base.gba'
rom=open(BASE,'rb').read(); M=0x020157F8; U=0x02019F34; P=tempfile.mkdtemp(prefix='pt-'); OUT=ROOT+'/playtest-saves'
def run(r,L):
    p=subprocess.run([G,r,'-'],input='\n'.join(L)+'\n',text=True,capture_output=True)
    assert p.returncode==0,(p.stdout[-800:],p.stderr[-400:]); return p.stdout
def mapinfo(st):
    run(BASE,[f'state_load {st}','wait 4',f'dump {M:#x} 0x5000 {P}/x.m',f'dump {U:#x} 0xC00 {P}/x.u',f'dump 0x030036A4 4 {P}/x.c'])
    return open(f'{P}/x.m','rb').read(),open(f'{P}/x.u','rb').read(),struct.unpack('<HH',open(f'{P}/x.c','rb').read())
def place(st,units,visible=lambda a,x,y:True):
    """remove every unit, then put units=[(army,type,x,y)] ; returns poke commands"""
    m,u,cur=mapinfo(st); W,H=struct.unpack_from('<HH',m); L=[]
    for a in range(4):
        for s in range(1,51):
            uid=(a<<6)|s; rec=u[uid*12:uid*12+12]
            if rec[0]: L+=[f'poke8 {U+uid*12+i:#x} 0' for i in range(12)]
    for c in range(W*H):
        for off in (0x12,0x51A):
            if m[off+c]: L.append(f'poke8 {M+off+c:#x} 0')
    slot={}; used=set()
    for a,t,x,y in units:
        assert 0<=x<W and 0<=y<H and (x,y) not in used,(x,y); used.add((x,y))
        ter=m[0x1432+y*W+x]&31
        if t in (21,22,24): assert ter in (7,19,11),('ship on land',t,x,y,ter)
        elif t not in (16,17,19,20): assert ter not in (0,7,19,13 if t!=23 else 0),('land unit on water',t,x,y,ter)
        if t in (3,5,6,7,10,11,14,15): assert ter not in (3,2),('wheels/treads on mountain/river',t,x,y)
        slot[a]=slot.get(a,0)+1; uid=((a-1)<<6)|slot[a]; ua=U+uid*12; b=0x282FCC+t*0x70
        L+=[f'poke8 {ua:#x} {t}',f'poke8 {ua+1:#x} 0',f'poke8 {ua+2:#x} {x}',f'poke8 {ua+3:#x} {y}',f'poke16 {ua+4:#x} {100|(rom[b+0xD]<<7)}',
            f'poke8 {ua+6:#x} {rom[b+0x12]}']+[f'poke8 {ua+i:#x} 0' for i in (7,8)]+[f'poke8 {M+0x51A+y*W+x:#x} {uid}']
        if visible(a,x,y): L.append(f'poke8 {M+0x12+y*W+x:#x} {uid}')
    return L,cur
def moves(cur,dst):
    out=[]
    for k,d in (('RIGHT' if dst[0]>cur[0] else 'LEFT',abs(dst[0]-cur[0])),('DOWN' if dst[1]>cur[1] else 'UP',abs(dst[1]-cur[1]))):
        for _ in range(d): out+=[f'tap {k}','wait 16']
    return out
UNLOCK=['poke8 0x02012289 3','poke8 0x02012280 1']
def save(name,st,pokes,cur,park):
    L=[f'state_load {st}','wait 10']+UNLOCK+pokes+['wait 4']+moves(cur,park)+['wait 30','tap A','wait 60',f'shot {P}/{name}_menu.ppm','tap DOWN','wait 20','tap DOWN','wait 20','tap A','wait 60',
        f'shot {P}/{name}_prompt.ppm','tap A','wait 60','tap A','wait 300',f'shot {P}/{name}_saved.ppm',f'sav_out {P}/{name}.sav',
        f'dump {M:#x} 0x5000 {P}/{name}.m0',f'dump {U:#x} 0xC00 {P}/{name}.u0','dump 0x0201AB34 0x208 '+f'{P}/{name}.a0']
    run(BASE,L)
    shutil.copy(f'{P}/{name}.sav',f'{OUT}/{name.replace("_"," ")}.sav')
S=T+'/states'
def stormy():   # War Room map "Point Stormy" played in Vs mode
    st=P+'/stormy.st'
    run(BASE,[f'state_load {S}/c_mapsel.st','wait 10']+['tap R','wait 60']*3+['tap DOWN','wait 40']*3+['tap A','wait 150','tap A','wait 150','tap DOWN','wait 30','tap A','wait 900',f'state_save {st}'])
    return st
def spot1():
    st=S+'/bat_nofog.st'; u=[(1,1,2,1),(1,5,2,3),(2,5,8,2),(2,1,6,3),(2,6,7,4),(2,10,8,0)]
    L,c=place(st,u); save('1_open_field',st,L,c,(2,2))
def spot2():
    st=S+'/bat_nofog.st'; u=[(1,19,3,2),(1,1,2,3),(2,14,8,2),(2,10,6,1),(2,16,14,7)]
    L,c=place(st,u); save('2_copter',st,L,c,(3,3))
def spot3():
    st=stormy(); u=[(1,22,3,13),(1,21,2,12),(1,24,5,13),(2,22,10,13),(2,24,9,11),(2,21,13,13),(2,19,12,10)]
    L,c=place(st,u); save('3_sea',st,L,c,(3,12))
VIS=[(1,5,2,2),(1,1,3,3),(1,6,5,2)]
def spot4():
    st=S+'/bat_fog.st'; en=[(2,5,7,2),(2,1,6,3),(2,10,12,0),(2,5,13,8),(2,19,11,7)]
    seen=lambda a,x,y: a==1 or (x,y) in ((7,2),(6,3))
    L,c=place(st,VIS+en,seen); save('4_fog',st,L,c,(2,3))
def spot5():
    st=S+'/pyr_idle.st'; u=[(1,1,10,3),(1,5,9,3),(2,5,9,9),(3,5,10,9),(3,5,12,10),(3,10,10,7),(3,19,14,6)]
    L,c=place(st,u); save('5_three_players',st,L,c,(10,4))
def spot6():
    st=S+'/big_nofog.st'; r=random.Random(3)
    land=[1]*8+[2]*3+[5]*6+[3]*2+[6]*3+[10]*3+[11]*2+[14]*2+[15]+[19]*2+[16,17]
    boxes={1:(2,12,2,8),2:(17,27,2,8),3:(2,12,11,17),4:(17,27,11,17)}
    mine=[(1,1,10,8),(1,5,11,7),(1,19,9,7)]; used={(x,y) for _,_,x,y in mine}|{(10,9),(2,2),(27,2),(2,17),(27,17)}; u=list(mine)
    for a,(x0,x1,y0,y1) in boxes.items():
        for t in (land if a>1 else land[3:]):
            while True:
                x,y=r.randint(x0,x1),r.randint(y0,y1)
                if (x,y) not in used: break
            used.add((x,y)); u.append((a,t,x,y))
    L,c=place(st,u); save('6_big_map',st,L,c,(10,9))
for f in (spot1,spot2,spot3,spot4,spot5,spot6):
    if len(sys.argv)>1 and f.__name__ not in sys.argv[1:]: continue
    f(); print(f.__name__,'saved')
