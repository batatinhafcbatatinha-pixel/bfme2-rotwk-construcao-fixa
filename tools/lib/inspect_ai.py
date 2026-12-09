from build_prototype import VFS
from script_map import *
import json
v=VFS('RotWK')
print([n for n in v.files if ('script' in n and not n.endswith(('.map','.wav','.w3d','.tga','.dds')))][:90])
n='libraries/ai_men of the west/ai_men of the west.map';m=Map(v.read(n)); print('lists',[(m.names[i],ver,len(d)) for i,ver,d in chunks(m.chunk('PlayerScriptsList')[2])]);print(list(walk(m,m.chunk('PlayerScriptsList')))[:9])
for mapname in ('map mp fords of isen','map mp fords of isen ii'):
 m=Map(v.read('maps/'+mapname+'/'+mapname+'.map'))
 print(mapname)
 for t,xyz,a,p,c in objects(m):
  d={n:v for n,typ,v in p}
  if any('Player_' in str(val) and 'Start' in str(val) for val in d.values()) or t in ('CaptureFlag','SignalFire','OutpostFlag','EconomyPlotFlag') or 'Outpost' in t: print(t,xyz,d)
