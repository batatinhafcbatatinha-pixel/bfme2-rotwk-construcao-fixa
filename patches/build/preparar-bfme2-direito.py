from pathlib import Path
import ast, struct, hashlib, json, sys
ROOT=Path(__file__).resolve().parent
src=(ROOT/'build_right_abilities.py').read_text()
tree=ast.parse(src)
cls=next(n for n in tree.body if isinstance(n,ast.ClassDef) and n.name=='Code')
exec(compile(ast.Module(body=[cls],type_ignores=[]),str(ROOT/'build_right_abilities.py'),'exec'))
sys.path.insert(0,str(ROOT.parents[2]/'work/debugdeps'))
import pefile
data=Path('E:/BFME2/game.dat').read_bytes();pe=pefile.PE(data=data)
assert hashlib.sha256(data).hexdigest()=='f008b587570bad693981dc7218588c81d192a1e064b0f7f861539c51156a7640'
assert pe.OPTIONAL_HEADER.ImageBase==0x400000
assert not pe.OPTIONAL_HEADER.DllCharacteristics & 0x40
def off(a): return pe.get_offset_from_rva(a-0x400000)
def name(a):
    o=off(a);return data[o:data.index(0,o)].decode('ascii')
table=0xdbfc50-24*4
types={i:name(struct.unpack_from('<I',data,off(table)+i*4)[0]) for i in (24,32,38)}
assert types=={24:'SPECIAL_POWER',32:'SPECIAL_POWER_FROM_COMMAND_CENTER',38:'SPELL_BOOK'},types
base=0x10000000;payload=bytearray();hooks=[]
for target,original in [(0x82b0de,bytes.fromhex('b89c75b800')),(0x83003c,bytes.fromhex('b8807ab800')),(0x8314b1,bytes.fromhex('558bec83ec3c'))]:
    assert data[off(target):off(target)+len(original)]==original
    c=Code(base+len(payload));wrapper=c.va
    c.emit('55 8bec 8b4508 ff7010 9c 60')
    c.emit('8b0df0eddf00 85c9');c.branch('0f84','unchanged')
    c.emit('8b01 ff90c0000000 85c0');c.branch('0f84','unchanged')
    c.emit('8b4014')
    for t in types:
        c.emit('83f8'+f'{t:02x}');c.branch('0f84','map')
    c.branch('e9','unchanged');c.label('map');c.emit('8b5508 8b4210')
    pairs=((4,14),(5,15),(6,16),(8,18),(23,27),(24,28))
    mapping={a:b for a,b in pairs}|{b:a for a,b in pairs}
    for a,b in mapping.items():
        c.emit('83f8'+f'{a:02x}');c.branch('0f84',f'event{a}')
    c.branch('e9','unchanged')
    for a,b in mapping.items():
        c.label(f'event{a}');c.emit('c74210'+struct.pack('<I',b).hex());c.branch('e9','unchanged')
    c.label('unchanged');c.emit('61 9d ff7508');c.branch('e8','original')
    c.emit('8b5508 59 894a10 5d c20400')
    c.label('original');c.b.extend(original);c.branch('e9',target+len(original))
    body=c.finish();payload.extend(body)
    hooks.append(dict(address=target,old=original.hex(),wrapper=wrapper-base,size=len(body),external=len(payload)-4,target=target+len(original)))
out=ROOT/'bfme2-direito';out.mkdir(exist_ok=True)
(out/'payload.bin').write_bytes(payload)
m=dict(source_sha256=hashlib.sha256(data).hexdigest(),payload_sha256=hashlib.sha256(payload).hexdigest(),base=base,command_types=types,hooks=hooks)
(out/'manifest.json').write_text(json.dumps(m,indent=2))
runtime=(ROOT/'launch_patched_rotwk.py').read_text()
runtime=runtime.replace("OUT=ROOT/'habilidades-direito-experimental'","OUT=ROOT/'bfme2-direito'")
runtime=runtime.replace("GAME=Path(r'E:\\RotWK\\lotrbfme2ep1.exe')","GAME=Path(r'E:\\BFME2\\game.dat')")
runtime=runtime.replace("ROOT.parent/'RotWK'","ROOT.parent/'BFME2'")
runtime=runtime.replace("LOG=ROOT/'launch-no-debugger.json'","LOG=OUT/'launch.json'")
start=runtime.index('def prepare(');end=runtime.index('class STARTUPINFO',start)
runtime=runtime[:start]+'''def prepare(base, include_guard=True):
    m=json.loads((OUT/'manifest.json').read_text())
    payload=bytearray((OUT/'payload.bin').read_bytes())
    assert hashlib.sha256(payload).hexdigest()==m['payload_sha256']
    hooks=[]
    for h in m['hooks']:
        struct.pack_into('<i',payload,h['external'],h['target']-(base+h['external']+4))
        old=bytes.fromhex(h['old']);a=h['address']
        patch=b'\\xe9'+struct.pack('<i',base+h['wrapper']-a-5)+b'\\x90'*(len(old)-5)
        hooks.append((a,old,patch))
    return bytes(payload),hooks

'''+runtime[end:]
start=runtime.index("    permanent_file=");end=runtime.index("    assert digest==manifest['source_sha256']",start)
runtime=runtime[:start]+runtime[end:]
runtime=runtime.replace("'apt_guard_experimental':include_guard","'apt_guard_experimental':False")
runtime=runtime.replace("print('Started RotWK'","print('Started BFME2'")
# The installed personal launcher has BFME2-specific normal-launcher handling.
# Preserve it on subsequent payload rebuilds.
if not (ROOT/'iniciar-bfme2-direito.py').exists():
    (ROOT/'iniciar-bfme2-direito.py').write_text(runtime)
print(json.dumps(m,indent=2))
