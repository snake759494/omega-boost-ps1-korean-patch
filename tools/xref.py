import struct,sys
d=open(sys.argv[1],'rb').read()
def xref(a):
    hi=(a+0x8000)>>16; lo=a&0xffff; res=[]
    n=len(d)//4; W=struct.unpack('<%dI'%n,d)
    for i,w in enumerate(W):
        if (w>>26)==0x0f and (w&0xffff)==hi:
            rt=(w>>16)&31
            for j in range(i+1,min(n,i+12)):
                v=W[j]
                if (v>>26) in (0x09,0x23,0x20,0x24,0x21,0x25,0x2b,0x28,0x29,0x0d) and ((v>>21)&31)==rt and (v&0xffff)==lo:
                    res.append(0x80000000+j*4); break
    return res
if __name__=='__main__':
    for a in sys.argv[2:]: print(a,[hex(x) for x in xref(int(a,16))])
