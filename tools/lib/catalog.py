from build_prototype import VFS
from script_map import *
import json
v=VFS('RotWK'); out={}; active={}
for n in v.files:
 if n.startswith('libraries/') and n.endswith('.map'):
  m=Map(v.read(n))
  try: items=list(walk(m,m.chunk('PlayerScriptsList')))
  except StopIteration: continue
  for p,kind,ver,typ,internal,args in items:
   if any(s in internal for s in ('BUILD','FIND','NEAREST','REF','PLAYER_HAS_CREDITS','MODEL_CONDITION','NAMED_OWNED')):out.setdefault(internal,[n,p,kind,ver,typ,args])
  if n in ('libraries/ai_men of the west/ai_men of the west.map','libraries/ai_elf/ai_elf.map'):
   active[n]=items[:18]
Path('work/action_catalog.json').write_text(json.dumps(out,indent=2))
print(json.dumps(out,indent=2))
print('AI libs', [n for n in v.files if n.startswith('libraries/ai_') and '__old' not in n and n.endswith('.map')])
