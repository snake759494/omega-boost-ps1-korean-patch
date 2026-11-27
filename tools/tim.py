import struct
from PIL import Image
def c15(v,stp=False):
    r=(v&31)<<3; g=((v>>5)&31)<<3; b=((v>>10)&31)<<3
    a=0 if v==0 else 255
    return (r,g,b,a)
LASTCL=[tuple(range(0,65536,4096))]
def parse_omt(d):
    n=struct.unpack_from('<I',d,0)[0]; p=4; out=[]
    for i in range(n):
        t=parse_tim(d,p); out.append(t); p=t['end']
    return out
def parse_tim(d,p):
    st=p; assert struct.unpack_from('<I',d,p)[0]==0x10,(hex(p))
    fl=struct.unpack_from('<I',d,p+4)[0]; p+=8; t={'off':st,'flag':fl,'bpp':fl&7}
    if fl&8:
        bn=struct.unpack_from('<I',d,p)[0]
        if bn>=12:
            bn,x,y,w,h=struct.unpack_from('<I4H',d,p); t['clut']=(p,x,y,w,h); t['cl']=struct.unpack_from('<%dH'%(w*h),d,p+12)
        else: t['cl']=LASTCL[0]
        LASTCL[0]=t['cl']; p+=bn
    bn,x,y,w,h=struct.unpack_from('<I4H',d,p); t['img']=(p,x,y,w,h); t['pix']=p+12; p+=bn; t['end']=p
    return t
def to_image(d,t,pal=0):
    p0,x,y,w,h=t['img']; raw=d[t['pix']:t['pix']+w*h*2]; b=t['bpp']
    if b==0:
        W=w*4; idx=[]
        for c in raw: idx+=[c&15,c>>4]
        cl=t['cl'][pal*16:pal*16+16]
    elif b==1:
        W=w*2; idx=list(raw); cl=t['cl'][pal*256:pal*256+256]
    elif b==2:
        W=w; im=Image.new('RGBA',(W,h)); im.putdata([c15(v) for v in struct.unpack('<%dH'%(w*h),raw)]); return im
    else: return None
    im=Image.new('RGBA',(W,h)); im.putdata([c15(cl[i]) if i<len(cl) else (255,0,255,255) for i in idx]); return im
