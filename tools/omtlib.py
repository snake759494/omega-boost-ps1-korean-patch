import struct
def split_omt(d):
    n=struct.unpack_from('<I',d,0)[0]; p=4; tims=[]
    for i in range(n):
        st=p; fl=struct.unpack_from('<I',d,p+4)[0]; q=p+8
        clut=None
        if fl&8:
            bn=struct.unpack_from('<I',d,q)[0]; clut=d[q:q+bn]; q+=bn
        bn,x,y,w,h=struct.unpack_from('<I4H',d,q)
        tims.append({'flag':fl,'clut':clut,'x':x,'y':y,'w':w,'h':h,'pix':bytearray(d[q+12:q+bn])}); p=q+bn
    return tims,d[p:]
def join_omt(tims,tail=b''):
    out=bytearray(struct.pack('<I',len(tims)))
    for t in tims:
        out+=struct.pack('<II',0x10,t['flag'])
        if t['flag']&8: out+=t['clut']
        out+=struct.pack('<I4H',12+len(t['pix']),t['x'],t['y'],t['w'],t['h'])+t['pix']
    return bytes(out)+tail
def resize(t,h):
    rb=t['w']*2; t['pix']=bytearray(t['pix'][:rb*h].ljust(rb*h,b'\0')); t['h']=h
