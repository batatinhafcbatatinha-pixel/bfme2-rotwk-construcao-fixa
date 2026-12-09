from build_prototype import *
from sage_map import Map
for game in ('BFME2','RotWK'):
    v=VFS(game);dest=OUT/game
    source=dest/'source';man=json.loads((dest/'manifest.json').read_text())
    object_names=set()
    for name in v.files:
        if name.startswith('data/ini/object/') and name.endswith('.ini'):
            object_names.update(re.findall(r'(?im)^\s*(?:Object|ChildObject)\s+(\w+)',clean(v.text(name))))
    custom=clean((source/'data/ini/object/fixedplots_experimental.ini').read_text())
    object_names.update(re.findall(r'(?im)^\s*(?:Object|ChildObject)\s+(\w+)',custom))
    assert not re.search(r'(?im)^ChildObject\s',custom), 'Dependent children must stay beside their parents'
    for fac in man['factions'].values():
        raw=(source/fac['fortress_file']).read_bytes()
        original=v.read(fac['fortress_file'])
        assert raw.startswith(original), 'Original fortress contents must be preserved'
        txt=clean(raw.decode('latin1'))
        parent=re.search(r'(?im)^Object\s+'+re.escape(fac['parent_object'])+r'\s*$',txt)
        child=re.search(r'(?im)^ChildObject\s+'+re.escape(fac['child_object'])+r'\s+'+re.escape(fac['parent_object'])+r'\s*$',txt)
        assert parent and child and parent.end()<child.start(), fac['parent_object']
        assert fac['child_object'] in raw[len(original):].decode('latin1')
        object_names.add(fac['child_object'])
    for parent in re.findall(r'(?im)^ChildObject\s+\w+\s+(\w+)',custom):assert parent in object_names,parent
    buttons=clean((source/'data/ini/commandbutton.ini').read_text(encoding='latin1'))
    command_names=set(re.findall(r'(?im)^CommandButton\s+(\w+)',buttons))
    custom_commands=re.findall(r'(?im)^CommandButton\s+(FP_\w+)',buttons)
    assert len(custom_commands)==len(set(custom_commands))
    for name in custom_commands:
        b=block(buttons,'CommandButton',name)
        obj=re.search(r'(?im)^\s*Object\s*=\s*(\w+)',b)[1]
        assert obj in object_names,obj
        assert 'FOUNDATION_CONSTRUCT' in b
    commandsets=clean((source/'data/ini/commandset.ini').read_text(encoding='latin1'))
    for name in re.findall(r'(?im)^CommandSet\s+(FP_\w+)',commandsets):
        b=block(commandsets,'CommandSet',name)
        for c in re.findall(r'=\s*(FP_\w+)',b):assert c in command_names,c
    for path in (source/'bases').rglob('*.bse'):
        m=Map(path.read_bytes());assert m.data==m.bytes()
        key,rows,tail=m.castle()
        assert m.names[int.from_bytes(key[1:4],'little')]==path.stem
        assert sum(x[1].startswith('FP_') for x in rows)==14
        for x in rows:assert x[1] in object_names,x[1]
    for model in ('OBBFoundationX','GBFoundationX'):
        assert any(k.endswith('/'+model.lower()+'.w3d') for k in v.files),model
    assert not (source/'data/ini/playertemplate.ini').exists()
    assert not any('/campaign' in p.lower() for p in man['files'])
    for side,fac in man['factions'].items():
        assert all(x in fac['buildings'] for x in fac['AI_plan'])
        assert not any('Porter' in x for x in fac['buildings'])
    assert len(man['activated_maps'])==(2 if game=='RotWK' else 1)
    for name in man['activated_maps']:
        assert (source/name).read_bytes()==v.read(name)
        mapini=(source/name).parent/'map.ini'
        txt=mapini.read_text(encoding='latin1')
        # Check EVERY numbered map CommandSet slot, including inherited stock
        # buttons and the disabled-builder slot; existence-only object tests
        # did not catch the invalid literal 'None' used in revisions 1-3.
        for setname in re.findall(r'(?im)^CommandSet\s+(\w+)',clean(txt)):
            section=block(txt,'CommandSet',setname)
            for cmd in re.findall(r'(?m)^\s*\d+\s*=\s*(\S+)',section):
                assert cmd in command_names,(name,setname,cmd)
                btn=block(buttons,'CommandButton',cmd)
                assert not re.search(r'(?im)^\s*Object\s*=\s*\w+Porter\s*$',btn),(setname,cmd)
        disabled=block(buttons,'CommandButton','Command_FPDisabledBuilder')
        assert re.search(r'(?m)^\s*Command\s*=\s*NONE\s*$',disabled)
        assert not re.search(r'(?m)^\s*Object\s*=',disabled)
        for side in man['factions']:
            b=block(txt,'PlayerTemplate','Faction'+side)
            assert re.search(r'StartingUnit0\s*=\s*NONE',b)
            assert re.search(r'StartingUnit1\s*=\s*NONE',b)
            assert re.search(r'StartingBuilding\s*=\s*FP_',b)
    report={'revision':4,'parent_before_child_same_file':'PASS','original_fortress_definitions_preserved':'PASS','available_fords_maps_configured':'PASS','original_map_binaries_preserved':'PASS','archive_roundtrip':'PASS','base_chunk_roundtrip':'PASS','base_object_references':'PASS','construction_button_references':'PASS','foundation_models_present':'PASS','global_player_template_unchanged':'PASS','playtest':'NOT RUN - Windows UI tool failed to initialize','AI_building_and_rebuilding':'UNVERIFIED','custom_construction_buttons':len(custom_commands),'factions':len(man['factions']),'sha256':hashlib.sha256((dest/'FixedPlots-EXPERIMENTAL-v4.big').read_bytes()).hexdigest()}
    (dest/'validation.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    print(game,json.dumps(report))
