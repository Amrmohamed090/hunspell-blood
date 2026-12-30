#!/usr/bin/env python3
"""Compares hunzip on good, encrypted, cut and damaged files.

usage: parity_hzip.py REF_BIN BLOOD_BIN TEXT_FILE   (a large .dic file will do)
"""
import subprocess,random,os,sys,tempfile
if len(sys.argv)!=4: sys.exit(__doc__)
R,L,T=map(os.path.abspath,sys.argv[1:]); r=random.Random(5); tmp=tempfile.TemporaryDirectory(); f=tmp.name+'/x'; bad=n=0
A,B=R+'/hunzip',L+'/hunzip'
src=open(T,'rb').read()
def cmp(args,what):
    global bad,n
    o=[subprocess.run(['timeout','10',p]+args,capture_output=True) for p in (A,B)]; n+=1
    if [(x.returncode,x.stdout,x.stderr) for x in o][0]!=(o[1].returncode,o[1].stdout,o[1].stderr): bad+=1; print('DIFF',what,[(x.returncode,len(x.stdout),x.stderr[:80]) for x in o])
for i in range(150):
    k=r.choice([200,70000,140000,300000]); at=r.randrange(len(src)-k); t=b'\n'.join(sorted(src[at:at+k].split(b'\n'))) if r.random()<.6 else bytes(r.choice(b'abc \n\t') for _ in range(k))
    open(f,'wb').write(t+b'\n'); key=['-P','pw'] if r.random()<.3 else []
    subprocess.run([R+'/hzip']+key+[f],capture_output=True); z=open(f+'.hz','rb').read(); pw=['pw'] if key else []
    cmp([f+'.hz']+pw,'good')
    for _ in range(3):
        y=bytearray(z)
        if r.random()<.5: y=y[:r.randrange(len(y))]
        else:
            for _ in range(r.randrange(1,6)): y[r.randrange(len(y) if r.random()<.5 else min(len(y),900))]=r.randrange(256)
        open(f+'.hz','wb').write(y); cmp([f+'.hz']+pw,'damaged')
print(n,'runs',bad,'differ')
sys.exit(bad>0)
