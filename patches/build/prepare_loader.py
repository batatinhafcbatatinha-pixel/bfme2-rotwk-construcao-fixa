import json, sys, struct, hashlib
from pathlib import Path
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parents[2]/'work'/'debugdeps'))
from capstone import Cs, CS_ARCH_X86, CS_MODE_32
out=ROOT/'habilidades-direito-experimental'
m=json.loads((out/'manifest.json').read_text())
data=(out/'runtime-payload.bin').read_bytes()
base=int(m['hooks'][0]['wrapper'],16)
md=Cs(CS_ARCH_X86,CS_MODE_32);md.detail=True
rel=[]
instructions=list(md.disasm(data,base))
assert sum(i.size for i in instructions)==len(data)
for i in instructions:
    if i.mnemonic not in ('call','jmp','je','jne','jb'): continue
    if not (i.bytes[0] in (0xe8,0xe9) or i.bytes[:1]==b'\x0f'): continue
    target=i.operands[0].imm
    if not base<=target<base+len(data):
        rel.append({'offset':i.address-base+i.size-4,'target':target})
result={'base':base,'payload_sha256':hashlib.sha256(data).hexdigest(),'external':rel}
(out/'loader-relocations.json').write_text(json.dumps(result,indent=2))
print('Verified',len(instructions),'instructions;',len(rel),'external relocations')
