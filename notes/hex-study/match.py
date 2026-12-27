import re,sys,glob,collections,difflib,json
R='/home/claude/aw1/ref/'
def load(files,start):
    F={};cur=None
    for f in files:
        for l in open(f,errors='replace'):
            l=l.split('@')[0].rstrip()
            m=re.match(start,l)
            if m: cur=m.group(1);F[cur]=[];continue
            if cur is None or not l.strip(): continue
            s=l.strip()
            if s.endswith(':') or s.startswith('.') or re.match(r'\w+:\s*\.4byte',s): continue
            s=re.sub(r'\b(sub_|_|gUnknown_|gFunc_)?0?[238]?0?[0-9A-Fa-f]{6,8}\b','X',s)
            s=re.sub(r'^(ldr \w+,)\s*(?!\[).*',r'\1 X',s); s=re.sub(r'^(bl|b|beq|bne|b\w\w)\s+\S+',r'\1 X',s)
            F[cur].append(re.sub(r'\s+',' ',s))
    return F
A2=load(sorted(glob.glob(R+'Mad-Man-Dan_aw2bhr/asm/*.s')),r'\s*(?:thumb|arm)_func_start (\S+)')
A1=load([R+'ketsuban_advancewars/asm/crt0.s',R+'ketsuban_advancewars/asm/main.s',R+'ketsuban_advancewars/asm/libraries.s'],r'\s*(?:THUMB|ARM)_FUNC_START\w* (\S+)')
def sh(x,k=4): return collections.Counter(tuple(i.split()[0] for i in x[j:j+k]) for j in range(max(1,len(x)-k+1)))
S1={n:sh(v) for n,v in A1.items() if len(v)>=3}
def best(v,top=6):
    s=sh(v);c=[]
    for n,t in S1.items():
        if not(.4*len(v)<=len(A1[n])<=2.5*len(v)): continue
        i=sum((s&t).values());u=sum((s|t).values())
        c.append((i/u,n))
    c.sort(reverse=True);r=[(difflib.SequenceMatcher(None,v,A1[n],autojunk=False).ratio(),n) for _,n in c[:top]]
    return max(r) if r else (0,None)
if __name__=='__main__':
    print(len(A1),'AW1 funcs',len(A2),'AW2 funcs',sum(map(len,A1.values())),sum(map(len,A2.values())))
    fj=json.load(open(R+'Mad-Man-Dan_aw2bhr/data/functions.json')); nm={}
    for f in fj:
        nm[f['name']]=f['addr']
    import names; nm2=names.names()
    asm={int(re.search(r'([0-9A-Fa-f]{8})$',n).group(1),16):n for n in A2 if re.search(r'[0-9A-Fa-f]{8}$',n)}
    B=[0]*5;out=[];miss=[]
    for h in open('hooked.txt').read().split():
        a=nm2.get(h) or nm.get(h) or (int(h[-8:],16) if re.search(r'[0-9A-Fa-f]{8}$',h) else None); k=h if h in A2 else asm.get(a)
        if not k: miss.append(h);continue
        r,n=best(A2[k]); out.append((r,h,k,n,len(A2[k]),len(A1.get(n,[])))) 
    out.sort(reverse=True)
    for o in out: print('%.2f %-38s %-14s %-14s %d/%d'%o)
    print('missing',miss)
    import statistics
    for t in (.95,.8,.6): print('>=',t,sum(o[0]>=t for o in out),'of',len(out))
