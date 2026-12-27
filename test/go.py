#!/usr/bin/env python3
"""go.py IN_STATE OUT_STATE 'cmd; cmd; ...'  [--rom ROM]
Loads test/states/IN.st (or '-' for cold boot), runs commands (';' separated, gbarun syntax;
'shot' with no arg auto-names), saves test/states/OUT.st ('-' = don't save), builds /tmp/s.png sheet."""
import sys,subprocess,os
TD=os.environ.get('TMPDIR','/tmp')
T=os.path.dirname(os.path.abspath(__file__)); rom=os.path.join(T,'..','base.gba')
a=sys.argv[1:]
if '--rom' in a: i=a.index('--rom'); rom=a[i+1]; del a[i:i+2]
i,o,cmds=a
L=[]
if i!='-': L+=[f'state_load {T}/states/{i}.st','wait 2']
n=0
for c in cmds.split(';'):
    c=c.strip()
    if not c: continue
    if c=='shot': n+=1; c=f'shot {T}/shots/g{n:02d}.ppm'
    L.append(c)
if o!='-': L.append(f'state_save {T}/states/{o}.st')
open(f'{TD}/go.txt','w').write('\n'.join(L)+'\n')
r=subprocess.run(['python3',os.path.join(T,'..','tools','run.py'),rom,f'{TD}/go.txt','--sheet',f'{TD}/s.png'],capture_output=True,text=True)
print(r.stdout[-6000:],r.stderr[-2000:])
