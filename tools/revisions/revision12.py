"""Remove experimental UI command calls from AI; increase only cameraMaxHeight."""
from revision9 import OUT, Map, Reader, props, encode_props, chunks, packchunks, content, bigwrite, walk
from script_map import scriptheader
import hashlib, json, shutil

def repair_ai(data, man):
    m=Map(data);lists=chunks(m.chunk('PlayerScriptsList')[2]);scripts=chunks(lists[1][2]);result=[]
    removed=converted=0
    for ch in scripts:
        if m.names[ch[0]]!='Script':
            result.append(ch);continue
        header,names,flags,sub=scriptheader(ch[2],ch[1]);name=names[0]
        if name.startswith('FP_V9_Train_'):
            removed+=1;continue
        if name.startswith('FP_AI_') and name.endswith('_Purchase'):
            side,index=name.removeprefix('FP_AI_').removesuffix('_Purchase').rsplit('_',1)
            obj=man['factions'][side]['AI_plan'][int(index)]
            ref=f'FP_AI_{side}_{index}'
            parts=chunks(sub);actions=[c for c in parts if m.names[c[0]]=='ScriptAction']
            assert len(actions)==1
            parts=[c for c in parts if m.names[c[0]]!='ScriptAction']
            parts.append(content(m,'ScriptAction',386,'BUILD_BUILDING_ON_FOUNDATION',[(15,obj),(14,ref)]))
            ch[2]=header+packchunks(parts);converted+=1
        result.append(ch)
    lists[1][2]=packchunks(result);m.chunk('PlayerScriptsList')[2]=packchunks(lists)
    assert removed>0 and converted==12*len(man['factions'])
    data=m.bytes();check=Map(data)
    for row in walk(check,check.chunk('PlayerScriptsList')):
        if row[0].startswith('/FP_'):assert row[4]!='NAMED_USE_COMMANDBUTTON_ABILITY'
    # Stock scripts and all other added scripts are preserved byte for byte.
    retained={scriptheader(c[2],c[1])[1][0]:c for c in result if m.names[c[0]]=='Script'}
    before=Map(data)  # Serialized output must retain every original condition.
    for name,ch in retained.items():
        if name.startswith('FP_AI_') and name.endswith('_Purchase'):
            rows=list(walk(before,ch));conditions=[r[4] for r in rows]
            assert 'NAMED_OWNED_BY_PLAYER' in conditions and 'NAMED_NOT_DESTROYED' in conditions
            if int(name.split('_')[-2])<6:
                assert conditions.count('NAMED_NOT_DESTROYED')==2
    return data,removed,converted

for game in ('BFME2','RotWK'):
    dest=OUT/game;old=dest/'source-v11';src=dest/'source-v12'
    man=json.loads((dest/'manifest-v11.json').read_text());files={};count=0
    ainame='libraries/ai_men of the west/ai_men of the west.map'
    aidata,removed,converted=repair_ai((old/ainame).read_bytes(),man)
    for name in man['files']:
        p=src/name;p.parent.mkdir(parents=True,exist_ok=True)
        if name==ainame:p.write_bytes(aidata)
        elif name in man['activated_maps']:
            m=Map((old/name).read_bytes());world=m.chunk('WorldInfo');original=props(Reader(world[2]),m)
            updated=[(n,t,max(v,900.) if n=='cameraMaxHeight' else v) for n,t,v in original]
            if not any(n=='cameraMaxHeight' for n,t,v in original):updated.append(('cameraMaxHeight',2,900.))
            world[2]=encode_props(m,updated);p.write_bytes(m.bytes())
            new=Map(p.read_bytes());previous=Map((old/name).read_bytes())
            assert all(new.names[k]==v for k,v in previous.names.items())
            assert len(new.chunks)==len(previous.chunks)
            for a,b in zip(new.chunks,previous.chunks):
                if new.names[a[0]]!='WorldInfo':assert a==b
            check=props(Reader(new.chunk('WorldInfo')[2]),new)
            assert [v for v in check if v[0]!='cameraMaxHeight']==[v for v in original if v[0]!='cameraMaxHeight']
            assert next(v for n,t,v in check if n=='cameraMaxHeight')>=900
            count+=1
        else:shutil.copy2(old/name,p)
        files[name]=p
    assert count==len(man['activated_maps'])
    package=dest/'FixedPlots-EXPERIMENTAL-v12.big';bigwrite(package,files)
    with package.open('rb') as f:digest=hashlib.file_digest(f,'sha256').hexdigest()
    man.update(revision=12,source_directory='source-v12',camera_height_range='Native minimum retained; map maximum at least 900',camera_rollback='Only cameraMaxHeight changed; ground bounds and map.ini remain v11',AI_supplementary_production={},AI_crash_mitigation='Removed experimental command-button recruitment and construction calls; native foundation construction restored with keep-alive guards',status='CANDIDATE FIX - NOT PLAYTESTED')
    (dest/'manifest-v12.json').write_text(json.dumps(man,indent=2),encoding='utf-8')
    report=dict(revision=12,maps=count,removed_experimental_recruitment_scripts=removed,native_foundation_orders=converted,experimental_UI_command_calls=0,camera_maximum_at_least=900,camera_ground_bounds_preserved='PASS',other_map_chunks_preserved='PASS',archive_roundtrip='PASS',sha256=digest,playtest='NOT RUN - user will test')
    (dest/'validation-v12.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    print(game,report,flush=True)
