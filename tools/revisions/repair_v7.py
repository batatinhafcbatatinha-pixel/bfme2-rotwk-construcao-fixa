"""Repair replacement-module identifiers without regenerating terrain or AI."""
from build_prototype import OUT, VFS, clean, objectblock, bigwrite
from inspect_big import entries
from pathlib import Path
import re, json, shutil, hashlib

pattern=re.compile(r'(?m)(^[ \t]*ReplaceModule[ \t]+(\w+)[ \t]*\r?\n\s*Behavior\s*=\s*(\w+)[ \t]+)(\w+)')
for game in ('BFME2','RotWK'):
    dest=OUT/game
    manifest=json.loads((dest/'manifest-v6.json').read_text())
    oldsource=dest/'source-v6';newsource=dest/'source-v7'
    v=VFS(game)
    definitions={}
    for name in v.files:
        if name.startswith('data/ini/object/') and name.endswith('.ini'):
            txt=clean(v.text(name))
            for obj in manifest['automatic_levels']:
                if re.search(r'(?im)^(?:Object|ChildObject)\s+'+obj+r'\b',txt):
                    definitions[obj]=objectblock(txt,obj)
    count=0;permap={};changes=[]
    files={}
    for name in manifest['files']:
        source=oldsource/name;target=newsource/name
        target.parent.mkdir(parents=True,exist_ok=True)
        if name.endswith('/map.ini'):
            original=source.read_text(encoding='latin1')
            marker='; FIXED PLOTS EXPERIMENTAL V6 - restart game after this map.\n'
            prefix,body=original.split(marker,1)
            seen=set();replacements=[]
            def fix(match):
                obj=list(re.finditer(r'(?m)^Object (\w+)\s*$',body[:match.start()]))[-1][1]
                old,kind,current=match[2],match[3],match[4]
                assert old==current,(game,name,obj,old,current)
                assert obj in definitions
                base=definitions[obj]
                assert re.search(r'Behavior\s*=\s*'+kind+r'\s+'+old+r'\b',base),(obj,old)
                new='FP_Auto_'+obj+'_'+old
                assert new not in base and new not in body and new not in prefix
                assert new not in seen
                seen.add(new);replacements.append({'object':obj,'kind':kind,'old':old,'new':new})
                return match[1]+new
            fixed=pattern.sub(fix,body)
            assert len(replacements)>0
            assert all(m[2]!=m[4] for m in pattern.finditer(fixed))
            # Prove only module identifiers changed, preserving all other settings.
            restored=fixed
            for row in replacements:restored=restored.replace(row['new'],row['old'])
            assert restored==body
            target.write_bytes((prefix+marker.replace('V6','V7')+fixed).encode('latin1'))
            permap[name]=len(replacements);count+=len(replacements)
            if not changes:changes=replacements
        else:shutil.copy2(source,target)
        files[name]=target
    package=dest/'FixedPlots-EXPERIMENTAL-v7.big'
    bigwrite(package,files)
    # The writer checks every byte against source files; additionally compare all
    # unaffected package entries directly with the previous archive.
    oldentries={n:(o,s) for n,o,s in entries(dest/'FixedPlots-EXPERIMENTAL-v6.big')}
    with package.open('rb') as new,(dest/'FixedPlots-EXPERIMENTAL-v6.big').open('rb') as old:
        for name,offset,size in entries(package):
            if name.lower().endswith('\\map.ini'):continue
            oldoffset,oldsize=oldentries[name];assert size==oldsize
            new.seek(offset);old.seek(oldoffset)
            remaining=size
            while remaining:
                length=min(1048576,remaining)
                assert new.read(length)==old.read(length),name
                remaining-=length
    manifest.update(revision=7,source_directory='source-v7',replacement_module_repairs=changes)
    (dest/'manifest-v7.json').write_text(json.dumps(manifest,indent=2),encoding='utf-8')
    with package.open('rb') as f:digest=hashlib.file_digest(f,'sha256').hexdigest()
    report={'revision':7,'unique_replacement_tags':'PASS','replacement_targets_exist':'PASS','no_collision_with_original_tags':'PASS','only_map_module_tags_changed':'PASS','unaffected_archive_entries_identical_to_v6':'PASS','archive_roundtrip':'PASS','maps':len(permap),'replacements_per_map':sorted(set(permap.values())),'total_replacements':count,'repaired_modules':changes,'playtest':'NOT RUN - user will test','sha256':digest}
    (dest/'validation-v7.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    print(game,len(permap),'maps;',count,'replacement tags repaired; archive verified',flush=True)
