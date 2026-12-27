import re,glob,os,json,bisect
R='/home/claude/aw1/ref/Mad-Man-Dan_aw2bhr/'
fj=sorted(f['addr'] for f in json.load(open(R+'data/functions.json')))
def names():
    m={}
    for p in glob.glob(R+'src/**/*.c',recursive=True):
        t=open(p,errors='replace').read(); t=re.sub(r'/\*.*?\*/','',t,flags=re.S); t=re.sub(r'//.*','',t)
        d=re.findall(r'^(?!static inline|typedef|extern|#|\s)[\w\s\*]*?\b(\w+)\s*\([^;{}]*\)\s*\n?\{',t,re.M)
        q=re.search(r'c_([0-9A-F]{8})\.c$',p)
        if q:
            i=bisect.bisect_left(fj,int(q.group(1),16))
            for k,n in enumerate(d): m.setdefault(n,fj[i+k] if i+k<len(fj) else None)
    return m
