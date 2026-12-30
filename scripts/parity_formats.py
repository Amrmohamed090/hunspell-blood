#!/usr/bin/env python3
"""Compares list mode, and the line count of pipe mode, on random HTML, XML, TeX and nroff text.

usage: parity_formats.py REF_BIN BLOOD_BIN [FILES]
"""
import subprocess,random,os,sys,tempfile
if len(sys.argv)<3: sys.exit(__doc__)
from concurrent.futures import ThreadPoolExecutor
A,B=(os.path.abspath(x)+'/hunspell' for x in sys.argv[1:3]); tmp=tempfile.TemporaryDirectory(); d=tmp.name
env=dict(os.environ,LC_ALL='C.utf8',HOME=d)
src=open(os.path.dirname(os.path.abspath(__file__))+'/../src/parsers/parsers.blood').read()
import re
bits=[m.encode().decode('unicode_escape').replace('$$','$') for m in re.findall(r'"((?:[^"\\\n]|\\.)*)"',src) if m]+['<p>','</p>',' alt="tst ok"',' title=\'wrng\'','&amp;','&eacute;','http://a.b/c','a@b.c',"don't",'l’art','é','{','}','[',']','%','$','\\','"',"'",'>','<','&',';','\n','\n','.','-']+['hello','wrld','Tst','naïve','the','recieve']*8
def one(i):
    r=random.Random(i); t=''.join(r.choice(bits)+r.choice(['',' ',' ']) for _ in range(r.randrange(20,300)))
    if r.random()<.2: t=''.join(x.upper() if r.random()<.3 else x for x in t)
    f=f'{d}/{i}'; open(f,'w').write(t+'\n'); bad=0
    for m in ('-H','-X','-t','-n'):
        for q in (['-l',f],['-a']) :
            o=[subprocess.run(['timeout','20',p,m,'-d','en_US']+q,stdin=open(f),capture_output=True,env=env) for p in (A,B)]
            if (o[0].returncode,o[0].stdout,o[0].stderr)!=(o[1].returncode,o[1].stdout,o[1].stderr) and '-l' in q: bad+=1; print('DIFF',i,m,q)
            elif '-a' in q and o[0].stdout.count(b'\n')!=o[1].stdout.count(b'\n'): bad+=1; print('DIFF',i,m,q)
    os.remove(f); return bad
with ThreadPoolExecutor(4) as e: x=list(e.map(one,range(int(sys.argv[3]) if len(sys.argv)>3 else 60)))
print(8*len(x),'runs',sum(x),'differ')
sys.exit(sum(x)>0)
