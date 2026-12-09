"""Move building XP profiles out of map.ini, preserving v7 gameplay settings."""
from build_prototype import OUT,ROOT,clean,bigwrite
from inspect_big import entries
import re,json,shutil,hashlib

def profiles(text):
    return {m[1]:m[0].strip() for m in re.finditer(r'(?ms)^ExperienceLevel\s+(\w+)\b.*?(?=^ExperienceLevel\s|^ExperienceScalarTable\s|\Z)',clean(text))}

for game in ('BFME2','RotWK'):
    dest=OUT/game;oldsource=dest/'source-v7';source=dest/'source-v8'
    man=json.loads((dest/'manifest-v7.json').read_text())
    # Use the already-extracted input snapshot from the v7 build. No game files
    # need to be read or modified while the user may have a game open.
    archive='ini.big' if game=='BFME2' else '__patch202.big'
    original_table=(ROOT/'extracted'/game/archive/'data/ini/experiencelevels.ini').read_text(encoding='latin1')
    sample=(oldsource/man['activated_maps'][0]).with_name('map.ini').read_text(encoding='latin1')
    sample=sample.split('; FIXED PLOTS EXPERIMENTAL V7 - restart game after this map.\n',1)[1]
    moved_sample=profiles(sample[re.search(r'(?m)^ExperienceLevel\s',sample).start():re.search(r'(?m)^SkirmishAIData\s',sample).start()])
    details=man['automatic_levels']
    # JSON rank keys are strings in the saved manifest.
    for detail in details.values():detail['experience']={int(k):v for k,v in detail['experience'].items()}
    def replace_profile(match):
        return moved_sample.get(match[1],match[0].strip())+'\n\n'
    table=re.sub(r'(?ms)^ExperienceLevel\s+(\w+)\b.*?(?=^ExperienceLevel\s|^ExperienceScalarTable\s|\Z)',replace_profile,clean(original_table))
    oldprofiles=profiles(original_table);newprofiles=profiles(table)
    assert oldprofiles.keys()==newprofiles.keys()
    changed={n for n in newprofiles if newprofiles[n]!=oldprofiles[n]}
    assert len(changed)>0
    # All changed profiles must be precisely the intended building ranks.
    for name in changed:
        p=newprofiles[name];targets=set(re.search(r'TargetNames\s*=\s*([^\r\n]+)',p)[1].split())
        rank=int(re.search(r'Rank\s*=\s*(\d+)',p)[1])
        assert targets & details.keys() and rank in (2,3),(name,targets,rank)
        xp=int(re.search(r'RequiredExperience\s*=\s*(\d+)',p)[1])
        for obj in targets & details.keys():assert xp==details[obj]['experience'][rank]
    for obj,info in details.items():assert 0<info['experience'][2]<info['experience'][3]
    files={};maps=0
    for name in man['files']:
        target=source/name;target.parent.mkdir(parents=True,exist_ok=True)
        original=oldsource/name
        if name.endswith('/map.ini'):
            text=original.read_text(encoding='latin1');marker='; FIXED PLOTS EXPERIMENTAL V7 - restart game after this map.\n'
            prefix,body=text.split(marker,1)
            start=re.search(r'(?m)^ExperienceLevel\s',body).start()
            end=re.search(r'(?m)^SkirmishAIData\s',body).start()
            moved=profiles(body[start:end]);assert moved.keys()==changed,(game,name)
            for key,value in moved.items():assert value==newprofiles[key],(name,key,'table differs')
            # Preserve original scenario configuration; reject any incompatible
            # overrides of the newly moved profiles instead of silently changing it.
            for key,value in profiles(prefix).items():
                if key in changed:assert not re.search(r'(?im)^\s*RequiredExperience\s*=',value),(name,key,'native map override needs review')
            fixed=body[:start]+body[end:]
            assert not re.search(r'(?m)^ExperienceLevel\s',fixed)
            for match in re.finditer(r'ReplaceModule\s+(\w+)\s+Behavior\s*=\s*\w+\s+(\w+)',fixed):assert match[1]!=match[2]
            target.write_bytes((prefix+marker.replace('V7','V8')+fixed).encode('latin1'));maps+=1
        else:shutil.copy2(original,target)
        files[name]=target
    xpname='data/ini/experiencelevels.ini';p=source/xpname;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(table.encode('latin1'));files[xpname]=p
    package=dest/'FixedPlots-EXPERIMENTAL-v8.big';bigwrite(package,files)
    # Every unrelated entry must remain identical to v7, including AI and maps.
    oldentries={n:(o,s) for n,o,s in entries(dest/'FixedPlots-EXPERIMENTAL-v7.big')}
    with package.open('rb') as new,(dest/'FixedPlots-EXPERIMENTAL-v7.big').open('rb') as old:
        for name,offset,size in entries(package):
            if name.lower().endswith('\\map.ini') or name.replace('\\','/')==xpname:continue
            off,length=oldentries[name];assert length==size
            new.seek(offset);old.seek(off)
            while length:
                amount=min(length,1048576);assert new.read(amount)==old.read(amount),name;length-=amount
    man.update(revision=8,source_directory='source-v8',files=list(files),experience_profiles_location=xpname,experience_profiles_moved=sorted(changed),automatic_levels=details)
    (dest/'manifest-v8.json').write_text(json.dumps(man,indent=2),encoding='utf-8')
    with package.open('rb') as f:digest=hashlib.file_digest(f,'sha256').hexdigest()
    report={'revision':8,'maps':maps,'building_XP_profiles_moved':len(changed),'no_mod_XP_overrides_in_maps':'PASS','XP_values_and_unlocks_preserved':'PASS','increasing_XP_thresholds':'PASS','unrelated_profiles_preserved':'PASS','v7_module_tag_fix_preserved':'PASS','AI_terrain_objects_and_other_archive_entries_unchanged':'PASS','archive_roundtrip':'PASS','playtest':'NOT RUN - user will test','sha256':digest}
    (dest/'validation-v8.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    print(game,report,flush=True)
