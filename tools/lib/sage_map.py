"""Lossless SAGE chunk handling; format reference: OpenSAGE (LGPL-3.0)."""
import struct
from pathlib import Path
def decompress(data):
    if data[:4]==b'CkMp': return data
    assert data[:4]==b'EAR\0'
    src=data[8:]; flags=src[0]; assert src[1]==0xfb
    width=4 if flags&0x80 else 3
    pos=2+(width if flags&1 else 0)
    size=int.from_bytes(src[pos:pos+width],'big'); pos+=width
    out=bytearray()
    while True:
        a=src[pos]; pos+=1; count=dist=0
        if a<0x80:
            b=src[pos];pos+=1;lit=a&3;count=((a&28)>>2)+3;dist=((a&96)<<3)+b+1
        elif a<0xc0:
            b,c=src[pos:pos+2];pos+=2;lit=b>>6;count=(a&63)+4;dist=((b&63)<<8)+c+1
        elif a<0xe0:
            b,c,d=src[pos:pos+3];pos+=3;lit=a&3;count=((a&12)<<6)+d+5;dist=((a&16)<<12)+(b<<8)+c+1
        elif a<0xfc: lit=((a&31)+1)*4
        else: lit=a&3
        out.extend(src[pos:pos+lit]);pos+=lit
        if count:
            assert 0<dist<=len(out)
            segment=out[len(out)-dist:len(out)-dist+min(dist,count)]
            out.extend((segment*((count+len(segment)-1)//len(segment)))[:count])
        if a>=0xfc:break
    assert len(out)==size==struct.unpack_from('<I',data,4)[0]
    return bytes(out)
class Reader:
    def __init__(self,data): self.data=data;self.p=0
    def read(self,n): b=self.data[self.p:self.p+n];self.p+=n;assert len(b)==n;return b
    def unpack(self,fmt): return struct.unpack('<'+fmt,self.read(struct.calcsize('<'+fmt)))
    def u32(self):return self.unpack('I')[0]
    def u16(self):return self.unpack('H')[0]
    def string(self):return self.read(self.u16()).decode('latin1')
def string(s):
    b=s.encode('latin1');return struct.pack('<H',len(b))+b
def chunks(data):
    r=Reader(data);out=[]
    while r.p<len(data):
        idx,ver,size=r.unpack('IHI');out.append([idx,ver,r.read(size)])
    return out
def packchunks(cs):return b''.join(struct.pack('<IHI',i,v,len(d))+d for i,v,d in cs)
class Map:
    def __init__(self,data):
        self.data=decompress(data);r=Reader(self.data);assert r.read(4)==b'CkMp'
        self.names={}
        for _ in range(r.u32()):
            n=r.read(1)[0]; assert n<128
            s=r.read(n).decode('latin1');self.names[r.u32()]=s
        self.header=self.data[:r.p];self.chunks=chunks(self.data[r.p:])
    def chunk(self,name): return next(c for c in self.chunks if self.names[c[0]]==name)
    def nameid(self,name):
        for i,n in self.names.items():
            if n==name:return i
        i=max(self.names,default=0)+1;self.names[i]=name;return i
    def bytes(self):
        head=b'CkMp'+struct.pack('<I',len(self.names))
        for i,n in sorted(self.names.items(),reverse=True):
            b=n.encode('latin1');assert len(b)<128;head+=bytes([len(b)])+b+struct.pack('<I',i)
        return head+packchunks(self.chunks)
    def castle(self):
        c=self.chunk('CastleTemplates');r=Reader(c[2]);key=r.read(4);rows=[]
        for _ in range(r.u32()):
            rows.append([r.string(),r.string(),*r.unpack('ffff'),*(r.unpack('II') if c[1]>=4 else [])])
        return key,rows,r.data[r.p:]
    def setcastle(self,key,rows,tail):
        c=self.chunk('CastleTemplates')
        c[2]=key+struct.pack('<I',len(rows))+b''.join(string(x[0])+string(x[1])+struct.pack('<ffff'+('II' if c[1]>=4 else ''),*x[2:]) for x in rows)+tail
if __name__=='__main__':
    import sys,json
    m=Map(Path(sys.argv[1]).read_bytes())
    print([(m.names[i],v,len(d)) for i,v,d in m.chunks])
    print(json.dumps(m.castle(),default=lambda x:x.hex(),indent=2))
