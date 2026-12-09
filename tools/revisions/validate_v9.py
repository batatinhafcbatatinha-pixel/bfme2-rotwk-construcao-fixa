from revision9 import *
from inspect_big import entries
from script_map import scriptheader

for game in ('BFME2','RotWK'):
    dest=OUT/game;src=dest/'source-v9';oldsrc=dest/'source-v8'
    man=json.loads((dest/'manifest-v9.json').read_text());count=0
    for name in man['activated_maps']:
        before=Map((oldsrc/name).read_bytes());after=Map((src/name).read_bytes())
        assert all(after.names[k]==v for k,v in before.names.items())
        assert len(before.chunks)==len(after.chunks)
        for old,new in zip(before.chunks,after.chunks):
            assert old[:2]==new[:2]
            kind=before.names[old[0]]
            if kind=='ObjectsList':assert new[2].startswith(old[2])
            elif kind!='WorldInfo':assert old==new,(name,kind)
        world={n:v for n,t,v in props(Reader(after.chunk('WorldInfo')[2]),after)}
        assert world['cameraGroundMinHeight']==120 and world['cameraGroundMaxHeight']==650
        waypoints={v for t,pos,a,p,c in objects(after) for n,ty,v in p if n=='waypointName'}
        for site in man['external_sites'][name]:assert 'FP_V9_Visit_'+site['name'] in waypoints
        ini=(src/name).with_name('map.ini').read_text(encoding='latin1')
        oldini=(oldsrc/name).with_name('map.ini').read_text(encoding='latin1');assert ini.startswith(oldini)
        patch=ini.split('; FIXED PLOTS V9\n',1)[1]
        assert not re.search(r'(?m)^ExperienceLevel\s',patch)
        assert 'MinCameraHeight = 120' in patch and 'MaxCameraHeight = 650' in patch
        for obj in man['fixed_income']['buildings']+[f'FP_{side}SettlementBuilding' for side in man['factions']]:
            part=patch.split('Object '+obj+'\n',1)[1].split('\nObject ',1)[0]
            assert part.count('Behavior = AutoDepositUpdate FP_V9_FixedIncome')==1
            assert 'DepositTiming = 6000' in part and 'DepositAmount = 15' in part
            assert 'TerrainResourceBehavior' not in part
            assert ('+CASTLE_KEEP' if obj.startswith('FP_') else '-CASTLE_KEEP') in part
        count+=1
    for side,fac in man['factions'].items():
        text=(src/fac['fortress_file']).read_text(encoding='latin1')
        part=objectblock(text,'FP_'+side+'OutpostKeep')
        assert 'MaxHealth = 2700' in part and 'MaxHealthReallyDamaged = 900' in part
    ainame='libraries/ai_men of the west/ai_men of the west.map'
    old=Map((oldsrc/ainame).read_bytes());new=Map((src/ainame).read_bytes())
    oldlists=chunks(old.chunk('PlayerScriptsList')[2]);newlists=chunks(new.chunk('PlayerScriptsList')[2])
    def stock(m,data):return [c for c in chunks(data) if m.names[c[0]]!='Script' or not scriptheader(c[2],c[1])[1][0].startswith('FP_')]
    assert oldlists[0]==newlists[0]
    assert stock(old,oldlists[1][2])==stock(new,newlists[1][2])
    found=0;scout=0;recruit=0
    buttons=clean((src/'data/ini/commandbutton.ini').read_text(encoding='latin1'))
    for ch in chunks(newlists[1][2]):
        if new.names[ch[0]]!='Script':continue
        name=scriptheader(ch[2],ch[1])[1][0]
        if not name.startswith('FP_'):continue
        rows=list(walk(new,ch));names=[r[4] for r in rows]
        assert 'BUILD_BUILDING_ON_FOUNDATION' not in names
        assert not any(x in names for x in ('NAMED_BASE_UNPACK_FREE','CREATE_OBJECT','SET_PLAYER_MONEY'))
        if name.endswith('_Purchase'):
            found+=1;assert names.count('NAMED_NOT_DESTROYED')>=1
            index=int(name.split('_')[-2])
            if index<6:assert names.count('NAMED_NOT_DESTROYED')==2 and names.count('NAMED_OWNED_BY_PLAYER')==2
        if '_Explore_' in name:
            scout+=1;assert 'MOVE_NAMED_UNIT_TO' in names and 'NAMED_OWNED_BY_PLAYER' in names
        if name.startswith('FP_V9_Train_') and not name.endswith('_Find'):
            recruit+=1;assert 'PLAYER_HAS_CREDITS' in names
        for row in rows:
            if row[4]=='NAMED_USE_COMMANDBUTTON_ABILITY':
                assert [a[0] for a in row[5]]==[14,34]
                block(buttons,'CommandButton',row[5][1][3])
    assert found==12*len(man['factions']) and scout==8*len(man['factions']) and recruit>0
    # Preserve the v8 crash fix exactly.
    assert (src/'data/ini/experiencelevels.ini').read_bytes()==(oldsrc/'data/ini/experiencelevels.ini').read_bytes()
    package=dest/'FixedPlots-EXPERIMENTAL-v9.big'
    with package.open('rb') as stream:
        for name,offset,size in entries(package):
            stream.seek(offset)
            with (src/name.replace('\\','/')).open('rb') as f:
                while size:
                    amount=min(size,1048576);assert stream.read(amount)==f.read(amount);size-=amount
        stream.seek(0);digest=hashlib.file_digest(stream,'sha256').hexdigest()
    report={'revision':9,'maps':count,'fixed_income_base':'15 / 6000ms','outpost_health':2700,'camera_height_range':[120,650],'paid_foundation_orders_with_keep_guard':found,'scout_orders_to_neutral_sites':scout,'supplementary_paid_recruitment_orders':recruit,'terrain_and_existing_objects_preserved':'PASS','original_AI_scripts_preserved':'PASS','v8_XP_crash_fix_preserved':'PASS','archive_roundtrip':'PASS','playtest':'NOT RUN - user will test','sha256':digest}
    (dest/'validation-v9.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    print(game,report,flush=True)
