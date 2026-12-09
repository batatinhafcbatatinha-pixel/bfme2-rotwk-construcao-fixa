"""Build an isolated, uninstalled RotWK mouse experiment from verified bytes."""
import sys, struct, hashlib, json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[3]/'work'/'debugdeps'))
import pefile
from capstone import Cs, CS_ARCH_X86, CS_MODE_32

ROOT=Path(__file__).resolve().parent
source=ROOT/'lotrbfme2ep1-original.exe'
data=bytearray(source.read_bytes())
pe=pefile.PE(data=data)
BASE=pe.OPTIONAL_HEADER.ImageBase
assert BASE==0x400000
assert not (pe.OPTIONAL_HEADER.DllCharacteristics & 0x40), 'ASLR requires relocations'
HOOKS=[(0x81f8d8,bytes.fromhex('b8fbadb900')),
       (0x83c29e,bytes.fromhex('b885ccb900')),
       (0x83d7ad,bytes.fromhex('558bec83ec3c'))]
# Only command types confirmed from the executable's command-name table.
TYPES=(24,32,38)
PAIRS=((4,14),(5,15),(6,16),(8,18),(23,27),(24,28))

def align(v,a): return (v+a-1)//a*a
class Code:
    def __init__(self,va): self.va=va; self.b=bytearray(); self.labels={}; self.fix=[]
    def emit(self,h): self.b.extend(bytes.fromhex(h))
    def label(self,n): self.labels[n]=self.va+len(self.b)
    def branch(self,opcode,target):
        self.emit(opcode); self.fix.append((len(self.b),target));self.b.extend(b'\0'*4)
    def finish(self):
        for off,t in self.fix:
            dest=self.labels[t] if isinstance(t,str) else t
            struct.pack_into('<i',self.b,off,dest-(self.va+off+4))
        return self.b

section_va=align(max(s.VirtualAddress+s.Misc_VirtualSize for s in pe.sections),0x10000)
section_raw=align(len(data),pe.OPTIONAL_HEADER.FileAlignment)
payload=bytearray(); changes=[]
for target,original in HOOKS:
    off=pe.get_offset_from_rva(target-BASE)
    assert data[off:off+len(original)]==original,hex(target)
    va=BASE+section_va+len(payload)
    c=Code(va)
    # Private stack frame retains the original event. All registers used by
    # the getter and mapping are restored before executing the original body.
    c.emit('55 8bec 8b4508 ff7010 9c 60')
    c.emit('8b0d3048de00 85c9');c.branch('0f84','unchanged')
    c.emit('8b01 ff90c0000000 85c0');c.branch('0f84','unchanged')
    c.emit('8b4014')
    for t in TYPES:
        c.emit('83f8'+f'{t:02x}');c.branch('0f84','map')
    c.branch('e9','unchanged')
    c.label('map');c.emit('8b5508 8b4210')
    mapping={a:b for a,b in PAIRS}|{b:a for a,b in PAIRS}
    for a,b in mapping.items():
        c.emit('83f8'+f'{a:02x}');c.branch('0f84',f'event{a}')
    c.branch('e9','unchanged')
    for a,b in mapping.items():
        c.label(f'event{a}');c.emit('c74210'+struct.pack('<I',b).hex());c.branch('e9','unchanged')
    c.label('unchanged');c.emit('61 9d ff7508');c.branch('e8','original')
    c.emit('8b5508 59 894a10 5d c20400')
    c.label('original');c.b.extend(original);c.branch('e9',target+len(original))
    body=c.finish();payload.extend(body)
    jump=b'\xe9'+struct.pack('<i',va-target-5)+b'\x90'*(len(original)-5)
    data[off:off+len(original)]=jump
    changes.append({'address':hex(target),'old':original.hex(),'new':jump.hex(),'wrapper':hex(va),'size':len(body)})

# APT queue iterator repair. A tail moving backwards can also represent a
# forward circular wrap. Never apply the backwards adjustment if the next
# iterator would fall before the allocation. Ordinary in-range removal keeps
# the exact original arithmetic. Confirmed crash: cursor = pool_start - 24.
target=0xafac21
original=bytes.fromhex('2be88bcdb8555555d5')
off=pe.get_offset_from_rva(target-BASE)
assert data[off:off+len(original)]==original
va=BASE+section_va+len(payload)
c=Code(va)
c.emit('8bce 2bcd 03c8 83c118 3b0b')
c.branch('0f82',0xafac3c)
c.b.extend(original)
c.branch('e9',target+len(original))
body=c.finish();payload.extend(body)
jump=b'\xe9'+struct.pack('<i',va-target-5)+b'\x90'*(len(original)-5)
data[off:off+len(original)]=jump
changes.append({'kind':'apt_queue_bounds','address':hex(target),'old':original.hex(),'new':jump.hex(),'wrapper':hex(va),'size':len(body)})

header=pe.sections[-1].get_file_offset()+40
first_raw=min(s.PointerToRawData for s in pe.sections if s.PointerToRawData)
assert header+40<=first_raw and data[header:header+40]==bytes(40),'No empty section-header slot'
rawsize=align(len(payload),pe.OPTIONAL_HEADER.FileAlignment)
data[header:header+40]=struct.pack('<8sIIIIIIHHI',b'.rskills',len(payload),section_va,rawsize,section_raw,0,0,0,0,0x60000020)
struct.pack_into('<H',data,pe.FILE_HEADER.get_field_absolute_offset('NumberOfSections'),pe.FILE_HEADER.NumberOfSections+1)
struct.pack_into('<I',data,pe.OPTIONAL_HEADER.get_field_absolute_offset('SizeOfImage'),align(section_va+len(payload),pe.OPTIONAL_HEADER.SectionAlignment))
struct.pack_into('<I',data,pe.OPTIONAL_HEADER.get_field_absolute_offset('SizeOfCode'),pe.OPTIONAL_HEADER.SizeOfCode+rawsize)
data.extend(bytes(section_raw-len(data)));data.extend(payload);data.extend(bytes(rawsize-len(payload)))
checksum_off=pe.OPTIONAL_HEADER.get_field_absolute_offset('CheckSum')
struct.pack_into('<I',data,checksum_off,0)
struct.pack_into('<I',data,checksum_off,pefile.PE(data=data).generate_checksum())
out=ROOT/'habilidades-direito-experimental';out.mkdir(exist_ok=True)
output=out/'lotrbfme2ep1.exe';output.write_bytes(data)
(out/'runtime-payload.bin').write_bytes(payload)
runtime_path=str(out/'runtime-payload.bin').replace('\\','/')
runtime_lines=[f'.dvalloc /b 0x{BASE+section_va:x} 0x1000',f'.readmem {runtime_path} 0x{BASE+section_va:x} L{len(payload):x}']
edits='; '.join('eb '+h['address']+' '+' '.join(h['new'][i:i+2] for i in range(0,len(h['new']),2)) for h in changes)
runtime_lines.append(f'.if (poi(0x{BASE+section_va:x}) == 0x{struct.unpack_from("<I",payload)[0]:x}) {{ '+edits+'; .echo PATCH_RUNTIME_APLICADO } .else { .echo PATCH_RUNTIME_FALHOU }')
(out/'runtime-patch.cdb').write_text('\n'.join(runtime_lines)+'\n')
checked=pefile.PE(str(output));assert len(checked.sections)==len(pe.sections)+1
md=Cs(CS_ARCH_X86,CS_MODE_32)
ins=list(md.disasm(payload,BASE+section_va))
assert sum(i.size for i in ins)==len(payload),'Undecodable generated instruction'
assert all(mapping[mapping[x]]==x for x in mapping)
(out/'instructions.asm').write_text('\n'.join(f'{i.address:08x}: {i.bytes.hex():20} {i.mnemonic} {i.op_str}' for i in ins))
manifest={'status':'experimental; not yet tested in game','source_sha256':hashlib.sha256(source.read_bytes()).hexdigest(),
          'output_sha256':hashlib.sha256(data).hexdigest(),'command_types':TYPES,'event_pairs':PAIRS,'hooks':changes,
          'behavior':'Swap left/right events inside three gameplay translators only while a targeted power is selected; restore shared event afterward.'}
manifest['apt_queue_repair']='Reject backwards tail adjustment only when it would move the next iterator before the action pool; keep original step/wrap and ordinary removal.'
(out/'manifest.json').write_text(json.dumps(manifest,indent=2))
print(json.dumps({'output':str(output),'bytes':len(data),'section_va':hex(BASE+section_va),'hooks':changes},indent=2))
