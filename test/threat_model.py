#!/usr/bin/env python3
"""Reference model of the AW1 threat mask (independent of the ROM hack code).
Usage as a module: threat_mask(ew, iw, rom, opts) -> (W, H, set((x,y)), info)
  ew = 0x40000 bytes dumped from 0x02000000, iw = 0x8000 bytes from 0x03000000, rom = base.gba bytes.
CLI: threat_model.py EW.bin IW.bin [--rom base.gba] [--sel UNITID]  -> prints the mask as text.
Semantics = SPEC-v0.1 decision table defaults (D1..D9)."""
import struct, sys, heapq, os
MAP=0x157F8; UNITS=0x19F34; ARM=0x1AB34
UT=0x282FCC; SUPPLIER=0x282E59; HOME=0x282E72; DAY=0x4420; PRI=0x283ABC; SEC=0x283CFC; DIVE=0x283F3C; COTAB=0x284980
def u16(b,o): return struct.unpack_from('<H',b,o)[0]
def u32(b,o): return struct.unpack_from('<I',b,o)[0]
def s8(v): return v-256 if v>127 else v
# enemy_power_expires: treat the CO power of every army except the current one (0x030036AC) as already over, because the
# game clears it at the start of its owner's next turn (0x0801BFBC). The ROM does the same.
# resupply: an enemy the game refills at the start of its turn counts with full ammo and fuel (test/README.md, "Rules").
# snow_expires: Olaf's snow is over for the enemies that move after the activating army's next turn has begun.
# crash: a plane, copter or ship that will crash at the start of its turn. 'count' = v0.1 behaviour (not refilled, but its tiles are
#   still marked: over-warns, safe side). True = the exact rule (no threat at all); switch to it when the ROM skips such units.
DEFAULT=dict(self_blocks=False, stop_on_occupied=False, enemy_power_expires=True, resupply=True, snow_expires=True, crash='count')
def threat_mask(ew, iw, rom, sel=None, opts=None):
    o=dict(DEFAULT); o.update(opts or {})
    W=u16(ew,MAP); H=u16(ew,MAP+2)
    vis=bytearray(ew[MAP+0x12:MAP+0x12+W*H]); ter=ew[MAP+0x1432:MAP+0x1432+W*H]
    settings=iw[0x4310:0x4350]; weather=settings[0x2C]; co_on=settings[8]
    if sel is None: sel=(u32(iw,0x4464)-0x02000000-UNITS)//12
    def unit(i): return ew[UNITS+i*12:UNITS+i*12+12]
    def army(a): return ew[ARM+a*0x68:ARM+(a+1)*0x68]
    def coblock(a):
        A=army(a); power=0 if o['enemy_power_expires'] and a!=u16(iw,0x36AC) else A[0x1E]
        return COTAB+(A[0x1D] if co_on else 1)*0x124+power*0x80
    def mod(a,t): return rom[u32(rom,coblock(a)+0x40+4*t)-0x08000000:][:12]
    S=unit(sel); sarmy=(sel>>6)+1; steam=army(sarmy)[0x26]; scell=S[3]*W+S[2]
    if not o['self_blocks']: vis[scell]=0
    mask=set(); info=dict(units=0,floods=0,rings=0,refill=0,snow=0,crash=0)
    cur=u16(iw,0x36AC)
    def supplied(E,a,ex,ey):
        t=ter[ey*W+ex]
        if rom[UT+E[0]*0x70+0x24+(t&0x1F)] and t>>5==a: return True      # its own supplying property (game: 0x0802A308)
        for dx,dy in((0,-1),(0,1),(-1,0),(1,0)):                          # its own visible APC next to it (0x0802A6D0)
            nx,ny=ex+dx,ey+dy
            if 0<=nx<W and 0<=ny<H:
                v=vis[ny*W+nx]
                if v and (v>>6)+1==a and rom[SUPPLIER+unit(v)[0]]: return True
        return False
    def crashes(E,a,ex,ey,fuel):                                          # fuel burn at turn start (0x0802394C), before APCs
        T=UT+E[0]*0x70; t=ter[ey*W+ex]
        if u16(iw,DAY)+(a<cur)<=1 or not rom[T+0x14]&0x30 or E[1]&8: return False
        if t>>5==a and rom[HOME+E[0]]==t&0x1F: return False               # own airport / port
        burn=((5 if E[1]&0x20 else rom[T+0x38+(t&0x1F)])+mod(a,E[0])[10])&0xFF
        return fuel<=(burn if burn<128 else 0)
    def turn_dist(a): return (a-cur)%4 or 4                               # turns until army a starts a turn
    olaf=[]                                                               # armies whose active power made this snow
    if o['snow_expires'] and weather==1 and settings[0x2F]!=1 and settings[0x2D]!=2:
        olaf=[a for a in range(1,5) if army(a)[0x1E]==1 and co_on and army(a)[0x1D]==3]
    def can_damage(E,indirect,ammo):
        et,st=E[0],S[0]; idx=(et-1)*24+(st-1)
        pri=rom[DIVE+et-1] if S[1]&0x20 else rom[PRI+idx]
        if indirect: return bool(ammo and pri)
        if rom[SEC+idx]: return True
        return rom[UT+et*0x70+0x10]==1 and bool(ammo) and bool(pri)
    for a in range(1,5):
        if army(a)[0x26]==steam: continue
        emask=army(a)[0x28]
        for i in range(1,51):
            uid=((a-1)<<6)|i; E=unit(uid)
            if E[0]==0: continue
            ex,ey=E[2],E[3]
            if ex>=W or ey>=H or vis[ey*W+ex]!=uid: continue
            info['units']+=1
            T=UT+E[0]*0x70; ammo=(u16(E,4)>>7)&15; fuel=E[6]&0x7F
            doomed=bool(o['crash']) and crashes(E,a,ex,ey,fuel)
            if doomed:
                info['crash']+=1
                if o['crash']!='count': continue      # 'count' (diagnosis only): still a threat with what it has now
            if o['resupply'] and not doomed and supplied(E,a,ex,ey):
                info['refill']+=(ammo,fuel)!=(rom[T+0xD],rom[T+0x12])
                ammo,fuel=rom[T+0xD],rom[T+0x12]
            wx=weather
            if olaf and all(turn_dist(p)<=turn_dist(a) for p in olaf): wx=settings[0x2F]; info['snow']+=1   # the latest activation decides
            minr,maxr=rom[T+0x10],rom[T+0x11]
            m=mod(a,E[0])
            if maxr>1: maxr+=s8(m[9])
            if maxr>1:
                if not can_damage(E,True,ammo): continue
                info['rings']+=1
                for y in range(H):
                    for x in range(W):
                        d=abs(x-ex)+abs(y-ey)
                        if minr<=d<=maxr: mask.add((x,y))
                continue
            if not can_damage(E,False,ammo): continue
            info['floods']+=1
            move=min(fuel, rom[T+0xC]+s8(m[7]))
            costp=u32(rom,coblock(a)+0x34+4*wx)-0x08000000
            mt=rom[T+0x60]
            dist={(ex,ey):0}; pq=[(0,ex,ey)]
            while pq:
                c,x,y=heapq.heappop(pq)
                if dist[(x,y)]<c: continue
                for dx,dy in((0,-1),(0,1),(-1,0),(1,0)):
                    nx,ny=x+dx,y+dy
                    if not(0<=nx<W and 0<=ny<H): continue
                    t=ter[ny*W+nx]&0x1F
                    assert t<20, 'terrain code >=20 not modelled'
                    nc=c+rom[costp+mt*20+t]
                    if nc>move: continue
                    v=vis[ny*W+nx]
                    if v and (emask>>(v>>6))&1: continue
                    if nc<dist.get((nx,ny),999): dist[(nx,ny)]=nc; heapq.heappush(pq,(nc,nx,ny))
            for (x,y) in dist:
                v=vis[y*W+x]
                if (x,y)!=(ex,ey) and v and not o['stop_on_occupied']: continue
                for dx,dy in((0,-1),(0,1),(-1,0),(1,0)):
                    nx,ny=x+dx,y+dy
                    if 0<=nx<W and 0<=ny<H: mask.add((nx,ny))
    return W,H,mask,info
def render(W,H,mask): return '\n'.join(''.join('#' if (x,y) in mask else '.' for x in range(W)) for y in range(H))
if __name__=='__main__':
    a=sys.argv[1:]; romp=os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','base.gba'); sel=None
    if '--rom' in a: i=a.index('--rom'); romp=a[i+1]; del a[i:i+2]
    if '--sel' in a: i=a.index('--sel'); sel=int(a[i+1],0); del a[i:i+2]
    W,H,m,info=threat_mask(open(a[0],'rb').read(),open(a[1],'rb').read(),open(romp,'rb').read(),sel)
    print(info); print(render(W,H,m))
