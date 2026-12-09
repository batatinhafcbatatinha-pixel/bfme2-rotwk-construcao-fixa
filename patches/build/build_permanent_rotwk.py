"""Build a same-size executable patch in verified trailing .text padding."""
import hashlib,json,struct
from pathlib import Path
from launch_patched_rotwk import prepare
ROOT=Path(__file__).resolve().parent
original=ROOT/'lotrbfme2ep1-original.exe'
manifest=json.loads((ROOT/'habilidades-direito-experimental'/'manifest.json').read_text())
b=bytearray(original.read_bytes())
assert hashlib.sha256(b).hexdigest()==manifest['source_sha256']
base=0x400000;cave=0xbcf700;offset=cave-base
payload,hooks=prepare(cave)
# The final original function ends in RET at BCF6F1; all remaining .text
# bytes are zero fill. VA equals file offset + image base in this section.
assert b[0x7cf6f1]==0xc3
assert b[0x7cf6f2:0x7d0000]==bytes(0x7d0000-0x7cf6f2)
assert offset+len(payload)<=0x7d0000
changed=[]
for address,old,patch in hooks:
    at=address-base
    assert b[at:at+len(old)]==old,hex(address)
    b[at:at+len(old)]=patch
    changed.append({'address':hex(address),'offset':at,'old':old.hex(),'new':patch.hex()})
b[offset:offset+len(payload)]=payload
out=ROOT/'permanente-rotwk';out.mkdir(exist_ok=True)
dest=out/'lotrbfme2ep1.exe';dest.write_bytes(b)
source=original.read_bytes()
allowed=set(range(offset,offset+len(payload)))
for h in changed: allowed.update(range(h['offset'],h['offset']+len(bytes.fromhex(h['old']))))
assert len(b)==len(source)
assert all(a==z or i in allowed for i,(a,z) in enumerate(zip(source,b)))
assert b[:0x1000]==source[:0x1000], 'PE headers changed'
report={'status':'built; awaiting game test','source_sha256':hashlib.sha256(source).hexdigest(),
    'patched_sha256':hashlib.sha256(b).hexdigest(),'bytes':len(b),'payload_base':hex(cave),
    'payload_size':len(payload),'headers_unchanged':True,'hooks':changed}
(out/'manifest.json').write_text(json.dumps(report,indent=2))
print(json.dumps(report,indent=2))
