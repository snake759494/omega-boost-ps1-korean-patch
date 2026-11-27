import struct,sys
sys.path.insert(0,'tools')
import capstone
md=capstone.Cs(capstone.CS_ARCH_MIPS,capstone.CS_MODE_MIPS32+capstone.CS_MODE_LITTLE_ENDIAN)
def classify(ram, addrs, codelo=0x10000, codehi=0x180000):
    n=len(ram)//4; W=struct.unpack('<%dI'%n,ram)
    res={}
    for a in addrs:
        hi=((a+0x8000)>>16)&0xffff; lo=a&0xffff; found=[]
        for i in range(codelo//4,min(n,codehi//4)):
            w=W[i]
            if (w>>26)==0x0f and (w&0xffff)==hi:
                rt=(w>>16)&31
                for j in range(i+1,min(n,i+16)):
                    v=W[j]
                    if (v>>26)==9 and ((v>>21)&31)==rt and (v&0xffff)==lo:
                        # backward scan for font select jal 0x8003ad08
                        mode=None
                        for k in range(j,max(0,j-80),-1):
                            if W[k]==0x0c00eb42:  # jal 0x8003ad08
                                ds=W[k+1]; prev=W[k-1]
                                for x in (ds,prev,W[k-2],W[k-3]):
                                    if (x>>16)==0x2404: mode=x&0xffff;break   # addiu a0,zero,N
                                    if x==0x00002021 or x==0x00002025 or (x&0xffff07ff)==0x00002021: mode=0;break
                                if mode is None: mode='?'
                                break
                        found.append((0x80000000+j*4,mode))
                        break
        res[a]=found
    return res
