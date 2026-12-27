#!/usr/bin/env python3
"""Advance Wars 1 (USA Rev 0) map reader. Maps: LZ77, u16 w, u16 h, then w*h u16 tiles. Tile to terrain table 0x0E39C8."""
import struct,hashlib
from aw2_maps import lz77
SHA1='d0a0a4cfe9b95ac7118f7ef476f014ca0242eb65'; LUT=0xE39C8
def rom(p):
    r=open(p,'rb').read(); assert hashlib.sha1(r).hexdigest()==SHA1; return r
def blobs(r):
    ptr={}
    for o in range(0,len(r)-3,4):
        v=struct.unpack_from('<I',r,o)[0]
        if 0x8000000<=v<0x8400000 and r[v-0x8000000]==0x10: ptr.setdefault(v-0x8000000,[]).append(o)
    out=[]
    for o in sorted(ptr):
        n=struct.unpack_from('<I',r,o)[0]>>8
        if not 40<=n<=6000: continue
        try: b=lz77(r,o)
        except Exception: continue
        w,h=struct.unpack_from('<2H',b)
        if not(5<=w<=64 and 5<=h<=64 and len(b)>=4+2*w*h and len(b)-4-2*w*h<=4): continue
        t=struct.unpack_from('<%dH'%(w*h),b,4)
        if max(t)>=0x400: continue
        out.append(dict(off=o,refs=ptr[o],w=w,h=h,tiles=t,terr=[[r[LUT+v]&31 for v in t[y*w:y*w+w]] for y in range(h)]))
    return out
