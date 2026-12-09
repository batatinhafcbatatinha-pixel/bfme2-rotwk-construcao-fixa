from pathlib import Path
import struct,json
ROOT=Path(__file__).resolve().parent
def entries(p):
    with open(p,'rb') as f:
        head=f.read(16)
        if head[:4] not in (b'BIGF',b'BIG4'): return []
        count=struct.unpack('>I',head[8:12])[0]
        out=[]
        for _ in range(count):
            off,size=struct.unpack('>II',f.read(8)); name=bytearray()
            while (c:=f.read(1)) not in (b'\0',b'') : name.extend(c)
            out.append((name.decode('latin1'),off,size))
        return out
def extract(p,out):
    es=entries(p)
    with open(p,'rb') as f:
        for name,off,size in es:
            if not name.lower().endswith(('.ini','.bse','.str','.map','.lua','.inc','.scb')): continue
            dest=out/Path(name.replace('\\','/'))
            if not dest.resolve().is_relative_to(out.resolve()): raise ValueError(name)
            dest.parent.mkdir(parents=True,exist_ok=True)
            f.seek(off); dest.write_bytes(f.read(size))
if __name__=='__main__':
    for game in ['BFME1','BFME2','RotWK']:
        base=Path('E:/')/game
        inventory={p.name:entries(p) for p in base.glob('*.big')}
        (ROOT/(game+'_index.json')).write_text(json.dumps(inventory,indent=2))
        for name in inventory:
            if name.lower() in ('ini.big','bases.big') or ('patch' in name.lower() and 'maps' not in name.lower() and 'textures' not in name.lower()):
                extract(base/name,ROOT/'extracted'/game/name)
        print(game, len(inventory), 'archives indexed')
