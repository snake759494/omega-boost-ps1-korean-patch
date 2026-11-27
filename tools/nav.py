import sys,os
sys.path.insert(0,os.path.dirname(__file__))
from emu import Emu
from PIL import Image
e=Emu(46612)
SH=os.path.join(os.path.dirname(__file__),'..','work','shots')
def shot(n): p=os.path.join(SH,n+'.png'); e.shot(p); return p
def sheet(names,out,cols=4):
    ims=[Image.open(os.path.join(SH,n+'.png')).convert('RGB') for n in names]
    w=max(i.width for i in ims);h=max(i.height for i in ims);r=(len(ims)+cols-1)//cols
    m=Image.new('RGB',(w*cols,h*r))
    for k,im in enumerate(ims): m.paste(im,((k%cols)*w,(k//cols)*h))
    m.save(os.path.join(SH,out+'.png'))
def st(p): return 'D:/ps1/오메가부스트/work/'+p
FN=[0x80039758,0x800398a8,0x80039a34,0x80039bc0,0x80039ed4,0x8003a060]
def modetest(tag,frames=3):
    import struct
    orig={a:e.read(a,8) for a in FN}
    shot(tag+'_all')
    for m,a in enumerate(FN):
        e(cmd='write',addr='%x'%a,hex=struct.pack('<II',0x03e00008,0).hex())
        e.run(frames); shot('%s_m%d'%(tag,m))
        e(cmd='write',addr='%x'%a,hex=orig[a].hex())
    e.run(frames)
    sheet([tag+'_all']+['%s_m%d'%(tag,m) for m in range(6)],tag+'_mt',4)
import struct
LOGB=0x80118000
def inject():
    e(cmd='write',addr='%x'%LOGB,hex='00'*16)
    e(cmd='write',addr='%x'%logger.CAVE,hex=logger.code.hex())
    e(cmd='write',addr='8003a5bc',hex=logger.hook.hex())
def rstr(a):
    if not (0x80000000<=a<0x80200000): return None
    b=e.read(a,64); return b.split(b'\0')[0]
def getlog():
    n=struct.unpack('<I',e.read(LOGB,4))[0]; n=min(n,0x400)
    raw=e.read(LOGB+8,n*16); res={}
    for i in range(n):
        a0,m,a1,a2=struct.unpack_from('<4I',raw,i*16)
        res.setdefault((a0,m),(rstr(a0),a1,a2))
    e(cmd='write',addr='%x'%LOGB,hex='00'*4)
    return res
def plog(tag,res,f=None):
    for (a0,m),(s,a1,a2) in sorted(res.items()):
        extra=''
        if s and b'%s' in s: extra=' | %s'%rstr(a1)
        line='%s %x m%d %r%s'%(tag,a0,m,s,extra)
        print(line); 
        if f: f.write(line+'\n')
