#!/usr/bin/env python3
"""run.py ROM SCRIPT [--sheet out.png]: run gbarun, turn every shot into PNG, optional contact sheet."""
import sys,subprocess,os,re
from PIL import Image
rom,script=sys.argv[1:3]; sheet=sys.argv[sys.argv.index('--sheet')+1] if '--sheet' in sys.argv else None
r=subprocess.run([os.path.join(os.path.dirname(os.path.abspath(__file__)),'gbarun'),rom,script],capture_output=True,text=True)
print(r.stdout[-20000:],r.stderr); ims=[]
for f in re.findall(r'shot (\S+)',r.stdout):
    im=Image.open(f).convert('RGB'); im.save(os.path.splitext(f)[0]+'.png'); ims.append(im)
if sheet and ims:
    n=len(ims);c=min(4,n);R=(n+c-1)//c;S=Image.new('RGB',(c*488,R*328),(40,40,40))
    for i,im in enumerate(ims): S.paste(im.resize((480,320),0),((i%c)*488+4,(i//c)*328+4))
    S.save(sheet)
sys.exit(r.returncode)
