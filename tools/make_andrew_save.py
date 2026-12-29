#!/usr/bin/env python3
"""make_andrew_save.py OUT.sav [BASE.gba] : Advance Wars (USA Rev 0) battery save, player "Andrew", all 14 Field Training
missions cleared with rank A (the highest that mode has: 0x0803978C only gives S when the mode byte 0x03004311 != 0).
Cold boot -> types the name -> starts Field Training -> in every mission forces the game's own "battle won" state
(enemy armies marked defeated the way 0x080286E8 does, control state 0x0300357C = 0xE) -> the game itself shows Victory,
computes the rank, updates progress and writes the flash when "Save? Yes" is answered. No progress/rank/unlock byte is poked.
Needs the USA Rev 0 ROM (MD5 27f322f5cd535297ab21bc4a41cbfc12; default <project>/base.gba), tools/gbarun (built from gbarun.c), Pillow.
Expected output MD5: 25348f3947a7a391739982d73990988a"""
import subprocess,os,sys,hashlib,tempfile
from PIL import Image
R=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))+'/'; W=tempfile.mkdtemp(prefix='aw1save-')+'/'; BASE=sys.argv[2] if len(sys.argv)>2 else R+'base.gba'
class G:
    def __init__(s,rom=BASE,sav=None):
        s.p=subprocess.Popen([R+'tools/gbarun',rom,'-'],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True,bufsize=1); s.n=0; s.shots=[]
        if sav: s.c(f'save {sav}'); print(s.p.stdout.readline().strip())
    def c(s,x): s.p.stdin.write(x+'\n'); s.p.stdin.flush()
    def ask(s,x):
        s.c(x); l=s.p.stdout.readline()
        assert l,x
        return l.strip()
    def pk(s,a,b=8): return int(s.ask(f'peek{b} {a:#x}').split('= ')[1],16)
    def po(s,a,v,b=8): s.c(f'poke{b} {a:#x} {v:#x}')
    def wait(s,n): s.c(f'wait {n}')
    def tap(s,k,n=1,w=20):
        for _ in range(n): s.c(f'tap {k}'); s.c(f'wait {w}')
    def shot(s,name=None):
        s.n+=1; f=W+(name or f'x{s.n:03d}')+'.ppm'; s.ask('shot '+f); im=Image.open(f).convert('RGB'); s.shots.append(im); return im
    def sheet(s,f=W+'s.png',cols=5,k=(240,160)):
        n=len(s.shots); r=(n+cols-1)//cols; S=Image.new('RGB',(cols*(k[0]+4),r*(k[1]+4)))
        for i,im in enumerate(s.shots): S.paste(im.resize(k,0),(i%cols*(k[0]+4),i//cols*(k[1]+4)))
        S.save(f); s.shots=[]
    def save_state(s,f): return s.ask(f'state_save {W}{f}.st')
    def load(s,f): return s.ask(f'state_load {W}{f}.st')
    def dump(s,a,n):
        s.c(f'dump {a:#x} {n:#x} {W}d.bin'); s.pk(0x02000000); return open(W+'d.bin','rb').read()
    def sav(s,f): return s.ask(f'sav_out {f}')
B=0x0201226C
def hx(b):
    return '\n'.join(f'{i:04x} '+b[i:i+16].hex(' ') for i in range(0,len(b),16))
OUT=sys.argv[1]; ARMY=0x0201AB34
g=G()
def st(): return g.pk(0x0300357C,16),g.pk(0x03004312)
def prog(): s=g.dump(B,0x1D4); return s[0x1D],s[0x1F],s[0x1C4:0x1D2].hex()
def flash(): g.sav(W+'cur.sav'); return open(W+'cur.sav','rb').read()
# --- title, name entry
g.wait(300); g.tap('START',1,200); g.tap('START',1,200); g.tap('A',1,200); g.tap('A',1,150)
rows=["ABCDEFGHIJKLMNO","PQRSTUVWXYZ!?,.","abcdefghijklmno","pqrstuvwxyz:/&-"]; cx=cy=0
for ch in "Andrew":
    y=[i for i,r in enumerate(rows) if ch in r][0]; x=rows[y].index(ch)
    g.tap('DOWN' if y>cy else 'UP',abs(y-cy)); g.tap('RIGHT' if x>cx else 'LEFT',abs(x-cx)); cx,cy=x,y; g.tap('A',1,30)
g.tap('START'); g.tap('A',1,100)
for i in range(120):                       # talk, Field Training, mission 1
    g.tap('A',1,60)
    if st()==(5,0x74): break
else: raise SystemExit('mission 1 not reached')
def win():
    d=g.pk(0x03004420,16)
    for i in (2,3,4):
        a=ARMY+0x68*i
        if g.pk(a+0x1B): g.po(a+0x14,d,16); g.po(a+0x12,2)      # defeated on this day, "no units left"
    g.po(ARMY+0x68+0x18,10,16)                                    # best kills in one day (Power)
    for q in range(10): g.po(0x03001D50+24*q,0,32)                # drop the waiting tutorial events
    g.po(0x0300357C,0xE,16)                                       # battle over
for m in range(0x74,0x82):
    g.tap('A',6,60); assert st()==(5,m),(hex(m),st())
    old=flash(); saved=False; win()
    for i in range(150):
        g.tap('LEFT',1,6); g.tap('A',1,50)                         # LEFT = "Yes" at the save question
        if m>=0x80 and i<60: g.shot()
        elif i==5: g.shot()
        if not saved and flash()!=old: saved=True; print(f'{m-0x73:2} saved',prog(),flush=True); g.wait(300)
        if saved and m==0x81: break
        if st()[0]==5 and st()[1]!=m: break
    assert saved,hex(m)
open(OUT,'wb').write(flash()); g.sheet(W+'make.png',cols=10)
d=open(OUT,'rb').read(); print('screens:',W+'make.png'); print(len(d),'MD5',hashlib.md5(d).hexdigest())
