#!/usr/bin/env python3
"""scn.py W 'army,slot,type,x,y[,ammo[,fuel[,flags[,hidden]]]]' ... : emit gbarun poke commands (';'-joined) that create units.
Writes the 12-byte unit record and both occupancy planes (visible plane skipped when hidden=1).
Defaults: full ammo and fuel from the unit type table, hp 100, flags 0. Use with go.py / gbarun scripts."""
import sys,os
rom=open(os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','base.gba'),'rb').read()
W=int(sys.argv[1]); M=0x020157F8; U=0x02019F34; out=[]
for spec in sys.argv[2:]:
    f=[int(v,0) for v in spec.split(',')]; a,s,t,x,y=f[:5]; ut=0x282FCC+t*0x70
    ammo=f[5] if len(f)>5 else rom[ut+0xD]; fuel=f[6] if len(f)>6 else rom[ut+0x12]; flags=f[7] if len(f)>7 else 0; hidden=f[8] if len(f)>8 else 0
    uid=((a-1)<<6)|s; ua=U+uid*12; c=y*W+x
    out+=[f'poke8 {ua:#x} {t}',f'poke8 {ua+1:#x} {flags}',f'poke8 {ua+2:#x} {x}',f'poke8 {ua+3:#x} {y}',f'poke16 {ua+4:#x} {100|(ammo<<7)}',
          f'poke8 {ua+6:#x} {fuel}',f'poke8 {ua+7:#x} 0',f'poke8 {ua+8:#x} 0',f'poke8 {M+0x51A+c:#x} {uid}']
    if not hidden: out.append(f'poke8 {M+0x12+c:#x} {uid}')
print('; '.join(out),end='')
