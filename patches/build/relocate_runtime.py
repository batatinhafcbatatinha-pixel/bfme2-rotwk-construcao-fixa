import sys,struct,json
from pathlib import Path
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parents[2]/'work'/'debugdeps'))
from capstone import Cs,CS_ARCH_X86,CS_MODE_32
out=ROOT/'habilidades-direito-experimental'
manifest=json.loads((out/'manifest.json').read_text())
oldbase=int(manifest['hooks'][0]['wrapper'],16);newbase=int(sys.argv[1],16);delta=newbase-oldbase
data=bytearray((out/'runtime-payload.bin').read_bytes())
md=Cs(CS_ARCH_X86,CS_MODE_32);md.detail=True
external=[]
for i in md.disasm(data,oldbase):
    if i.mnemonic not in ('call','jmp','je','jne','jb'): continue
    if not (i.bytes[0] in (0xe8,0xe9) or i.bytes[:1]==b'\x0f'):continue
    dest=i.operands[0].imm
    if not oldbase<=dest<oldbase+len(data):
        off=i.address-oldbase+i.size-4
        struct.pack_into('<i',data,off,dest-(i.address+delta+i.size))
        external.append(dest)
checked=list(md.disasm(data,newbase))
assert sum(i.size for i in checked)==len(data)
file=out/'runtime-relocated.bin';file.write_bytes(data)
commands=[f'.readmem {str(file).replace(chr(92),chr(47))} 0x{newbase:x} L{len(data):x}']
edits=[]
for h in manifest['hooks']:
    target=int(h['address'],16);wrapper=int(h['wrapper'],16)+delta
    patch=b'\xe9'+struct.pack('<i',wrapper-target-5)+b'\x90'*(len(bytes.fromhex(h['old']))-5)
    edits.append(f'eb 0x{target:x} '+patch.hex(' '))
commands.append(f'.if (by(0x{newbase:x}) == 0x55) {{ '+'; '.join(edits)+'; .echo RUNTIME_PATCH_DYNAMIC_ACTIVE } .else { .echo RUNTIME_PATCH_DYNAMIC_FAILED }')
commands.extend([f'db 0x{newbase:x} L10','u 0x81f8d8 L2','u 0xafac21 L2'])
dump_path=str(ROOT/'crash-completo-runtime.dmp').replace('\\','/')
limit=max(0xef0000,newbase+0x1000)
commands.append(f'sxe -c ".if (@eip < 0x{limit:x}) {{ .echo CRASH_MOTOR_CAPTURADO; .dump /ma {dump_path}; r; kv; .detach; q }} .else {{ gn }}" av')
commands.append('g')
(ROOT/'runtime-apply-ready.cdb').write_text('\n'.join(commands)+'\n')
(out/'runtime-active.json').write_text(json.dumps({'base':hex(newbase),'external_branch_targets':external,'status':'pending debugger confirmation'},indent=2))
print('Prepared relocated runtime patch at',hex(newbase))
