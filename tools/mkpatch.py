#!/usr/bin/env python3
"""mkpatch.py SOURCE.gba TARGET.gba OUTBASE : writes OUTBASE.ips and OUTBASE.bps, then self-checks both by applying them.
IPS: classic 'PATCH'...'EOF' records (no RLE, offsets < 16 MB). BPS: 'BPS1', SourceRead/TargetRead actions, CRC32 footer."""
import sys,zlib,struct
def make_ips(src,dst):
    assert len(src)==len(dst)<=0xFFFFFF
    out=bytearray(b'PATCH'); i=0;n=len(dst)
    while i<n:
        if src[i]==dst[i]: i+=1; continue
        j=i
        while j<n and j-i<0xFFFF and (src[j]!=dst[j] or (j+8<n and src[j:j+8]!=dst[j:j+8])): j+=1
        while j>i and src[j-1]==dst[j-1]: j-=1
        if i==0x454F46: i-=1          # offset must not spell 'EOF'
        out+=i.to_bytes(3,'big')+(j-i).to_bytes(2,'big')+dst[i:j]; i=j
    return bytes(out+b'EOF')
def apply_ips(src,p):
    assert p[:5]==b'PATCH'; d=bytearray(src); o=5
    while p[o:o+3]!=b'EOF':
        a=int.from_bytes(p[o:o+3],'big'); l=int.from_bytes(p[o+3:o+5],'big'); o+=5
        assert l, 'RLE not used'
        d[a:a+l]=p[o:o+l]; o+=l
    return bytes(d)
def vnum(n):
    o=bytearray()
    while True:
        x=n&0x7F; n>>=7
        if n==0: o.append(0x80|x); return bytes(o)
        o.append(x); n-=1
def make_bps(src,dst):
    out=bytearray(b'BPS1')+vnum(len(src))+vnum(len(dst))+vnum(0); i=0;n=len(dst)
    while i<n:
        same=i<len(src) and src[i]==dst[i]; j=i
        if same:
            while j<n and j<len(src) and src[j]==dst[j]: j+=1
            out+=vnum(((j-i-1)<<2)|0)                         # SourceRead
        else:
            while j<n and not (j<len(src) and src[j:j+16]==dst[j:j+16] and j+16<=n): j+=1
            out+=vnum(((j-i-1)<<2)|1)+dst[i:j]                # TargetRead
        i=j
    out+=struct.pack('<II',zlib.crc32(src),zlib.crc32(dst)); out+=struct.pack('<I',zlib.crc32(bytes(out)))
    return bytes(out)
def apply_bps(src,p):
    assert p[:4]==b'BPS1' and zlib.crc32(p[:-4])==struct.unpack('<I',p[-4:])[0]
    o=4
    def rd():
        nonlocal o; n=0;s=1
        while True:
            x=p[o]; o+=1; n+=(x&0x7F)*s
            if x&0x80: return n
            s<<=7; n+=s
    ss=rd(); ts=rd(); m=rd(); o+=m; assert ss==len(src) and zlib.crc32(src)==struct.unpack('<I',p[-12:-8])[0]
    d=bytearray()
    while o<len(p)-12:
        v=rd(); a=v&3; l=(v>>2)+1
        if a==0: d+=src[len(d):len(d)+l]
        elif a==1: d+=p[o:o+l]; o+=l
        else: raise SystemExit('unexpected BPS action')
    assert len(d)==ts and zlib.crc32(bytes(d))==struct.unpack('<I',p[-8:-4])[0]
    return bytes(d)
if __name__=='__main__':
    s=open(sys.argv[1],'rb').read(); t=open(sys.argv[2],'rb').read(); b=sys.argv[3]
    ips=make_ips(s,t); bps=make_bps(s,t)
    assert apply_ips(s,ips)==t and apply_bps(s,bps)==t
    open(b+'.ips','wb').write(ips); open(b+'.bps','wb').write(bps)
    print(f'{b}.ips {len(ips)} bytes, {b}.bps {len(bps)} bytes; source crc32 {zlib.crc32(s):08x}, target crc32 {zlib.crc32(t):08x}; self-check OK')
