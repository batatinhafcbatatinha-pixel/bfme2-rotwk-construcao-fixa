from build_prototype import *
from sage_map import chunks
from script_map import objects,walk,scriptheader

for game in ('BFME2','RotWK'):
    v=VFS(game);dest=OUT/game;source=dest/'source'
    man=json.loads((dest/'manifest-v8.json').read_text());source=dest/man['source_directory']
    class Sources:
        def __getitem__(self,name):return (source/name).read_bytes()
        def get(self,name,default):return self[name] if name in man['files'] else default
        def items(self):
            for n in man['files']:
                if n.endswith('.bse'):yield n,self[n]
        def __len__(self):return len(man['files'])
    files=Sources()
    definitions={}
    for name in v.files:
        if name.startswith('data/ini/object/') and name.endswith('.ini'):
            raw=files.get(name,v.read(name)).decode('latin1')
            for match in re.finditer(r'(?im)^(Object|ChildObject)\s+(\w+)(?:[ \t]+(\w+))?',clean(raw)):
                definitions[match[2]]=(name,match[3],match.start())
    custom=clean(files['data/ini/object/fixedplots_experimental.ini'].decode('latin1'))
    for match in re.finditer(r'(?im)^Object\s+(\w+)',custom):definitions[match[1]]=('new',None,match.start())
    for obj,(file,parent,pos) in definitions.items():
        if obj.startswith('FP_') and parent:
            assert parent in definitions,(obj,parent)
            assert definitions[parent][0]==file and definitions[parent][2]<pos,(obj,parent,'order')
    buttons=clean(files['data/ini/commandbutton.ini'].decode('latin1'))
    sets=clean(files['data/ini/commandset.ini'].decode('latin1'))
    buttonnames=set(re.findall(r'(?im)^CommandButton\s+(\w+)',buttons))
    newsets=re.findall(r'(?im)^CommandSet\s+(FP_\w+)',sets)
    assert len(newsets)==len(set(newsets)), 'Duplicate menus'
    for name in newsets:
        for cmd in re.findall(r'(?m)^\s*\d+\s*=\s*(\w+)',block(sets,'CommandSet',name)):
            assert cmd in buttonnames,(name,cmd)
            btn=block(buttons,'CommandButton',cmd)
            if name.startswith('FP_NoBuilder_'):
                assert not re.search(r'(?im)^\s*Object\s*=\s*\w*Porter\s*$',btn),(name,cmd)
    for name in re.findall(r'(?im)^CommandButton\s+(FP_\w+)',buttons):
        btn=block(buttons,'CommandButton',name)
        obj=re.search(r'(?im)^\s*Object\s*=\s*(\w+)',btn)[1]
        assert obj in definitions and 'FOUNDATION_CONSTRUCT' in btn
    for name,data in files.items():
        if name.endswith('.bse'):
            m=Map(data);key,rows,tail=m.castle();assert m.bytes()==m.data
            assert m.names[int.from_bytes(key[1:4],'little')]==Path(name).stem
            for row in rows:assert row[1] in definitions,(name,row[1])
            nplots=sum(bool(re.match(r'FP_\w+Plot\d+$',r[1])) for r in rows)
            assert nplots==(6 if '/FP_fortress_' in name else 0 if '/FP_Settlement_' in name else 3),(name,nplots)
            if '/FP_fortress_' in name:
                for r in rows:
                    if re.match(r'FP_\w+Plot\d+$',r[1]):assert abs(math.hypot(r[2],r[3])-260)<.01
    for side,fac in man['factions'].items():
        assert files[fac['fortress_file']].startswith(v.read(fac['fortress_file']))
        assert fac['plots']==6 and len(fac['AI_plan'])==12
        assert all(x in fac['buildings'] for x in fac['AI_plan'])
        section=objectblock(files[fac['fortress_file']].decode('latin1'),fac['citadel'])
        assert 'CommandSet = FP_NoBuilder_' in section
    for name in man['activated_maps']:
        before=Map(v.read(name));after=Map(files[name])
        assert all(after.names[i]==n for i,n in before.names.items())
        for a,b in zip(before.chunks,after.chunks):
            assert a[:2]==b[:2]
            if before.names[a[0]]=='ObjectsList':assert b[2].startswith(a[2])
            else:assert a==b,(name,before.names[a[0]])
        added_count=len(man['external_sites'][name])
        assert len(objects(after))==len(objects(before))+added_count
        additions=objects(after)[len(objects(before)):]
        assert sum(t.startswith('FP_OutpostFlag') for t,xyz,angle,p,c in additions)==min(2,added_count)
        assert sum(t=='FP_SettlementFlag' for t,xyz,angle,p,c in additions)==max(0,added_count-2)
        assert all(x['nearest_start_distance']>=620 for x in man['external_sites'][name])
        ini=files[name.rsplit('/',1)[0]+'/map.ini'].decode('latin1')
        original_ini=name.rsplit('/',1)[0]+'/map.ini'
        if original_ini in v.files:assert ini.startswith(v.text(original_ini))
        # Original map overrides load first; the appended revision overrides win.
        ini=ini.split('; FIXED PLOTS EXPERIMENTAL V8 - restart game after this map.\n',1)[1]
        assert not re.search(r'(?m)^ExperienceLevel\s',ini), (name,'XP tables must load globally, never per map')
        tags=[]
        for replacement in re.finditer(r'ReplaceModule\s+(\w+)\s+Behavior\s*=\s*\w+\s+(\w+)',ini):
            old,new=replacement.groups()
            assert old!=new,(name,old,'replacement must have a NEW identifier')
            assert new not in tags,(name,new,'duplicate replacement identifier')
            assert new.startswith('FP_Auto_'),(name,new)
            tags.append(new)
        assert tags,(name,'missing replacements')
        assert 'DisableBaseBuilding = Yes' in ini and 'DisableEconomyBuilding = Yes' in ini
        assert 'DisableUnitBuilding = No' in ini and 'DisableTeamBuilding = No' in ini
        for side,fac in man['factions'].items():
            player=block(ini,'PlayerTemplate','Faction'+side)
            assert re.search(r'StartingUnit0\s*=\s*NONE',player)
            assert re.search(r'StartingUnit1\s*=\s*NONE',player)
            assert re.search(r'Buildable\s*=\s*No',block(ini,'Object',fac['porter']))
    ainame='libraries/ai_men of the west/ai_men of the west.map'
    orig=Map(v.read(ainame));new=Map(files[ainame])
    oldlists=chunks(orig.chunk('PlayerScriptsList')[2]);newlists=chunks(new.chunk('PlayerScriptsList')[2])
    assert newlists[0]==oldlists[0]
    assert newlists[1][2].startswith(oldlists[1][2])
    for a,b in zip(orig.chunks,new.chunks):
        if orig.names[a[0]]!='PlayerScriptsList':assert a==b
    added=chunks(newlists[1][2][len(oldlists[1][2]):])
    assert len(added)==man['AI_scripts_added']==len(man['factions'])*24+8
    found=0
    for c in added:
        h,ns,flags,sub=scriptheader(c[2],c[1])
        assert flags==bytes([1,0,1,1,1,0]),(ns,flags)
        items=list(walk(new,c))
        build=[x for x in items if x[4]=='BUILD_BUILDING_ON_FOUNDATION']
        if build:
            found+=1
            assert any(x[4]=='NAMED_OWNED_BY_PLAYER' for x in items)
            assert build[0][3]==386 and [a[0] for a in build[0][5]]==[15,14]
            assert build[0][5][0][3] in definitions
        for idx,ver,d in chunks(sub):
            if new.names[idx]=='ScriptAction':assert struct.unpack_from('<I',d,4)[0]&255==3
    assert found==len(man['factions'])*12
    for name in ('FP_OutpostFlag0','FP_OutpostFlag1','FP_SettlementFlag'):
        flag=objectblock(files['data/ini/object/civilian/civilianbuildings.ini'].decode('latin1'),name)
        assert re.search(r'RadarPriority\s*=\s*STRUCTURE',flag)
        assert len(re.findall('CastleToUnpackForFaction',flag))==len(man['factions'])
    assert len(man['activated_maps'])==len(json.loads((ROOT/'skirmish_inventory.json').read_text())[game])
    for obj,details in man['automatic_levels'].items():
        assert len(details['experience'])==2
        assert f'Object {obj}\n' in ini and 'GiveNoXP = No' in ini
        for oldset in details['menus']:
            section=block(sets,'CommandSet','FP_Auto_'+oldset)
            for cmd in re.findall(r'(?m)^\s*\d+\s*=\s*(\w+)',section):
                btn=block(buttons,'CommandButton',cmd)
                for upgrade in details['paid_rank_upgrades'].values():
                    assert not re.search(r'(?im)^\s*Upgrade\s*=\s*'+upgrade+r'\b',btn),(obj,cmd)
    package=dest/'FixedPlots-EXPERIMENTAL-v8.big'
    assert len(entries(package))==len(files)
    with package.open('rb') as f:
        for name,offset,size in entries(package):
            f.seek(offset);assert f.read(size)==files[name.replace('\\','/')]
    with package.open('rb') as stream:digest=hashlib.file_digest(stream,'sha256').hexdigest()
    report={'revision':8,'structural_checks':'PASS','parent_load_order':'PASS','six_main_plots_radius_260':'PASS','unique_fortress_menus_without_builder':'PASS','skirmish_maps':len(man['activated_maps']),'maps_with_fewer_than_8_external_sites':{n:len(s) for n,s in man['external_sites'].items() if len(s)<8},'automatic_level_buildings':len(man['automatic_levels']),'paid_rank_menu_removal':'PASS','original_map_objects_terrain_scripts_preserved':'PASS','original_AI_scripts_preserved':'PASS','native_free_building_planners_disabled':'PASS','AI_foundation_orders':found,'archive_roundtrip':'PASS','playtest':'NOT RUN - user will test','sha256':digest}
    (dest/'validation-v8.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    print(game,json.dumps(report))
