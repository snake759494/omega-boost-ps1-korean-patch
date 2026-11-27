import struct,sys,os
sys.path.insert(0,os.path.dirname(__file__))
from iso import Disc
from cdecc import fix_sector_mode2form1
def write_sector_data(f,lba,chunk,off=0):
    f.seek(lba*2352); sec=bytearray(f.read(2352))
    if sec[24+off:24+off+len(chunk)]==chunk: return
    sec[24+off:24+off+len(chunk)]=chunk; fix_sector_mode2form1(sec)
    f.seek(lba*2352); f.write(sec)
def patch_files(binpath,new):
    d=Disc(binpath); ents={n:(l,s,dl,dp) for n,l,s,dl,dp in d.walk()}; d.f.close()
    with open(binpath,'r+b') as f:
        for n,data in new.items():
            l,s,dl,dp=ents[n]
            assert (len(data)+2047)//2048 <= (s+2047)//2048, (n,len(data),s)
            for k in range((len(data)+2047)//2048):
                write_sector_data(f,l+k,data[k*2048:(k+1)*2048])
            if len(data)!=s:
                rec_lba=dl+dp//2048; o=dp%2048
                f.seek(rec_lba*2352+24); blk=bytearray(f.read(2048))
                struct.pack_into('<I',blk,o+10,len(data)); struct.pack_into('>I',blk,o+14,len(data))
                write_sector_data(f,rec_lba,bytes(blk))
