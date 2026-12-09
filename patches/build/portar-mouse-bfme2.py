from pathlib import Path
import sys, struct, re, json
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parents[2]/'work/debugdeps'))
import pefile
from capstone import Cs, CS_ARCH_X86, CS_MODE_32
md=Cs(CS_ARCH_X86,CS_MODE_32);md.detail=True
old=(ROOT/'lotrbfme2ep1-original.exe').read_bytes()
new=Path('E:/BFME2/game.dat').read_bytes()
op=pefile.PE(data=old);np=pefile.PE(data=new)
def va(p,o): return p.OPTIONAL_HEADER.ImageBase+p.get_rva_from_offset(o)
def offset(p,a): return p.get_offset_from_rva(a-p.OPTIONAL_HEADER.ImageBase)
for addr in (0x81f8d8,0x83c29e,0x83d7ad):
    off=offset(op,addr)
    pattern=bytearray(); masks=[]
    for ins in md.disasm(old[off:off+64],addr):
        begin=len(pattern);pattern.extend(ins.bytes)
        if ins.imm_size: masks.extend(range(begin+ins.imm_offset,begin+ins.imm_offset+ins.imm_size))
        if ins.disp_size: masks.extend(range(begin+ins.disp_offset,begin+ins.disp_offset+ins.disp_size))
        if len(pattern)>=32:break
    pat=b''.join(b'.' if i in masks else re.escape(bytes([b])) for i,b in enumerate(pattern))
    hits=[m.start() for m in re.finditer(pat,new,re.DOTALL)]
    print('HOOK',hex(addr),'matches',[hex(va(np,h)) for h in hits])
    for h in hits:
        for ins in md.disasm(new[h:h+130],va(np,h)):print(hex(ins.address),ins.mnemonic,ins.op_str)
print('SECTIONS',[(s.Name.decode().strip('\0'),hex(s.VirtualAddress),hex(s.Misc_VirtualSize),hex(s.PointerToRawData),hex(s.SizeOfRawData)) for s in np.sections])
for m in re.finditer(b'SPECIAL_POWER\x00',new):
    addr=va(np,m.start());refs=[va(np,x.start()) for x in re.finditer(re.escape(struct.pack('<I',addr)),new)]
    print('SPECIAL_POWER',hex(addr),[hex(x) for x in refs])
for a in (0xdbfc50-24*4,):
    o=offset(np,a)
    for i in range(55):
        ptr=struct.unpack_from('<I',new,o+i*4)[0]
        try:
            s=offset(np,ptr);print(i,new[s:new.index(0,s)].decode('ascii'))
        except Exception: break
for addr in (0x82b0de,0x83003c,0x8314b1):
    o=offset(np,addr);ins=list(md.disasm(new[o:o+3000],addr))
    for i,x in enumerate(ins):
        if '0xc0]' in x.op_str:
            print('GETTER',hex(addr))
            for q in ins[max(0,i-3):i+7]:print(hex(q.address),q.mnemonic,q.op_str)
