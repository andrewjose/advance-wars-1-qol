#!/usr/bin/env python3
"""mv.py ARMY SLOT X Y [W=15] [oldx oldy]: emit gbarun poke commands moving a unit (both unit planes) on current map.
Reads nothing; caller supplies old position. Map base 0x020157F8, units 0x02019F34."""
import sys
a,s,x,y,ox,oy=map(int,sys.argv[1:7]); W=int(sys.argv[7]) if len(sys.argv)>7 else 15
uid=((a-1)<<6)|s; u=0x02019F34+uid*12; M=0x020157F8
print(f'poke8 {u+2:#x} {x}; poke8 {u+3:#x} {y}; poke8 {M+0x12+oy*W+ox:#x} 0; poke8 {M+0x51A+oy*W+ox:#x} 0; poke8 {M+0x12+y*W+x:#x} {uid}; poke8 {M+0x51A+y*W+x:#x} {uid}',end='')
