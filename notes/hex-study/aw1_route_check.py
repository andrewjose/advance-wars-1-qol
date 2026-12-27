#!/usr/bin/env python3
"""AW1 hex: do any routes open up? python3 aw1_route_check.py ROM (needs ./hs = gcc -O3 hexstats.c)"""
import struct,subprocess,sys,os
from collections import defaultdict
import aw1_maps as M
r=M.rom(sys.argv[1]); maps=[m for m in M.blobs(r) if any(v not in(0,7) for q in m['terr'] for v in q)]
# keep blobs referenced from the map header table or map lists; report distinct
seen=set();u=[]
for m in maps:
    k=(m['w'],m['h'],m['tiles'])
    if k not in seen: seen.add(k);u.append(m)
maps=u
N=('foot','mech','tread','tires','air','ship','lander'); T=[]
for o in range(0x2844bc,0x284804,140):
    rows=[struct.unpack_from('20b',r,o+20*k) for k in range(7)]
    if all(-1<=v<=9 for q in rows for v in q): T.append(rows)
uniq=sorted({(k,t[k]) for t in T for k in range(7)})
def run(recs):
    d=b''.join(struct.pack('<3i',len(g[0]),len(g),mo)+bytes(ct[v]&255 for q in g for v in q) for g,ct,mo in recs)
    return [l.split() for l in subprocess.run([os.path.join(os.path.dirname(os.path.abspath(__file__)),'hs')],input=d,capture_output=True,check=True).stdout.decode().split('\n') if l]
R=('naive hex','walls close','cost 3+ closes','cost 2+ closes')
recs=[];key=[]
for i,m in enumerate(maps):
    for k,ct in uniq: recs.append((m['terr'],ct,0));key.append((i,k))
res=run(recs); print(len(maps),'distinct maps,',len(T),'cost charts,',len(uniq),'distinct cost rows,',len(recs),'checks per rule and stagger')
for i,n in enumerate(R):
    b=[k for k,x in zip(key,res) if int(x[8*i]) or int(x[8*i+1])]; by=defaultdict(set)
    for a,k in b: by[N[k]].add(a)
    print('%-15s differs %d, maps affected %d %s'%(n,len(b),len({k[0] for k in b}),{k:len(v) for k,v in by.items()}))
for k in range(7):
    X=run([(m['terr'],T[0][k],1) for m in maps])
    for i in (1,2,3):
        f=lambda c,t=int:[t(x[8*i+c]) for x in X]; n=sum(f(3)); print('%-7s %-15s corners %5d  trips >1/3 shorter %.2f%%  worst %.0f%%  overall shorter %.1f%%'%(N[k],R[i],sum(f(2)),100*sum(f(4))/max(n,1),100*(1-min(f(5,float))),100*(1-sum(f(7))/max(sum(f(6)),1))))
