import sys,os
sys.path.insert(0,os.path.dirname(__file__))
from iso import Disc
d=Disc(sys.argv[1]); out=sys.argv[2]
for n,l,sz,_,_ in d.walk():
    if n.endswith(('.IKI','.XA')): continue
    p=os.path.join(out,n.lstrip('/')); os.makedirs(os.path.dirname(p),exist_ok=True)
    open(p,'wb').write(d.readfile(l,sz))
