import sys,os,glob
sys.path.insert(0,os.path.dirname(__file__))
from tim import *
out=sys.argv[2]; os.makedirs(out,exist_ok=True)
for f in sorted(glob.glob(sys.argv[1]+'/**/*.OMT',recursive=True)):
    d=open(f,'rb').read(); ims=[]
    try: ts=parse_omt(d)
    except Exception as e: print('FAIL',f,e); continue
    for i,t in enumerate(ts):
        im=to_image(d,t)
        if im: ims.append((i,t,im))
    # sheet
    W=1024; x=y=rh=0; pos=[]
    for i,t,im in ims:
        if x+im.width>W: x=0;y+=rh+2;rh=0
        pos.append((x,y));x+=im.width+2;rh=max(rh,im.height)
    sh=Image.new('RGB',(W,y+rh),(60,0,60))
    for (i,t,im),(px,py) in zip(ims,pos): sh.paste(im,(px,py),im)
    nm=os.path.basename(f)[:-4]; sh.save(f'{out}/{nm}.png')
    print(nm,len(ts),sh.size)
