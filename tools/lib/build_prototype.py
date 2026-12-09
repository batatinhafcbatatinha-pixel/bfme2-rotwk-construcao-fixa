from pathlib import Path
import re,struct,json,math,hashlib,shutil
from inspect_big import entries
from sage_map import Map
from fixed_sites import add_sites, ai_library
from progression import add_progression
ROOT=Path(__file__).resolve().parent
OUT=ROOT.parent/'outputs'/'ConstrucaoFixa-Experimental'
REVISION=8

def clean(s):return re.sub(r'(?m);.*$|//.*$','',s)
def block(text,kind,name):
    m=re.search(r'(?im)^\s*'+kind+r'\s+'+re.escape(name)+r'\s*$',clean(text));assert m,(kind,name)
    # CommandButton and CommandSet have no nested subblocks.
    c=clean(text);end=re.search(r'(?im)^\s*End\s*$',c[m.end():]);assert end
    return c[m.start():m.end()+end.end()].strip()+'\n'
def objectblock(text,name):
    c=clean(text)
    match=re.search(r'(?im)^(?:Object|ChildObject)[ \t]+'+re.escape(name)+r'(?:[ \t]+\w+)?[ \t\r]*$',c);assert match,name
    after=re.search(r'(?im)^(?:Object|ChildObject)\s+',c[match.end():])
    section=c[match.start():match.end()+after.start() if after else len(c)].strip()
    # Top-level sections end at their last End (comments have already gone).
    ends=list(re.finditer(r'(?im)^\s*End\s*$',section));assert ends
    return section[:ends[-1].end()]+'\n'

def append_child(v,files,parent,name,body):
    candidates=[k for k in v.files if k.startswith('data/ini/object/') and k.endswith('.ini')]
    path=next(k for k in candidates if re.search(r'(?im)^(?:Object|ChildObject)\s+'+re.escape(parent)+r'(?:\s|$)',v.text(k)))
    files[path]=files.get(path,v.read(path))+f'\nChildObject {name} {parent}\n{body}\nEnd\n'.encode('latin1')
    return path,objectblock(v.text(path),parent)

def base_clone(v,files,original,newname,rows):
    m=Map(v.read(original));key,old,tail=m.castle()
    m.names[int.from_bytes(key[1:4],'little')]=newname
    expected=8 if m.chunk('CastleTemplates')[1]>=4 else 6
    rows=[(r+[40,1])[:expected] for r in rows]
    m.setcastle(key,rows,tail)
    files[f'bases/{newname}/{newname}.bse']=m.bytes()
class VFS:
    def __init__(self,game):
        self.files={};self._text_cache={}
        for base in ([Path('E:/BFME2')] if game=='BFME2' else [Path('E:/BFME2'),Path('E:/RotWK')]):
            for p in sorted(base.glob('*.big'),key=lambda x:x.name.lower(),reverse=True):
                for n,o,s in entries(p):self.files[n.lower().replace('\\','/')]=(p,o,s)
    def read(self,name):
        p,o,s=self.files[name.lower().replace('\\','/')]
        with p.open('rb') as f:f.seek(o);return f.read(s)
    def text(self,name):
        if name not in self._text_cache:self._text_cache[name]=self.read(name).decode('latin1')
        return self._text_cache[name]
def bigwrite(path,files):
    files={k.replace('/','\\'):v for k,v in files.items()}
    indexsize=16+sum(8+len(k.encode('latin1'))+1 for k in files)
    pos=indexsize;idx=bytearray()
    for name,data in files.items():
        size=data.stat().st_size if isinstance(data,Path) else len(data)
        idx.extend(struct.pack('>II',pos,size)+name.encode('latin1')+b'\0');pos+=size
    with path.open('wb') as output:
        output.write(b'BIGF'+struct.pack('<I',pos)+struct.pack('>II',len(files),indexsize)+idx)
        for data in files.values():
            if isinstance(data,Path):
                with data.open('rb') as source:shutil.copyfileobj(source,output)
            else:output.write(data)
    es=entries(path);assert len(es)==len(files)
    with path.open('rb') as f:
        for name,o,s in es:
            f.seek(o);data=files[name]
            if isinstance(data,Path):
                with data.open('rb') as source:
                    while chunk:=source.read(1024*1024):assert f.read(len(chunk))==chunk
            else:assert f.read(s)==data
def run(game):
    v=VFS(game);dest=OUT/game;dest.mkdir(parents=True,exist_ok=True);source_root=dest/f'source-v{REVISION}'
    cb=v.text('data/ini/commandbutton.ini');cs=v.text('data/ini/commandset.ini')
    newbuttons=['''CommandButton Command_FPDisabledBuilder
  Command = NONE
  Options = NONPRESSABLE
  InPalantir = No
  Radial = No
End
'''];newsets=[];objects=[];mapini=[];files={};manifest={'game':game,'status':'EXPERIMENTAL - NOT PLAYTESTED','factions':{},'sources':{}}
    factions=[('Men','Men','Men'),('Elves','Elven','Elven'),('Dwarves','Dwarven','Dwarven'),('Isengard','Isengard','Isengard'),('Mordor','Mordor','Mordor'),('Wild','Wild','Wild')]
    if game=='RotWK':factions.append(('Angmar','Angmar','Angmar'))
    for side,prefix,fort in factions:
        porter=prefix+'Porter';cmdset=block(cs,'CommandSet',porter+'CommandSet')
        commands=re.findall(r'=\s*(Command_\w+)',cmdset)
        choices=[]
        for cmd in commands:
            b=block(cb,'CommandButton',cmd)
            if not re.search(r'Command\s*=\s*DOZER_CONSTRUCT',b,re.I):continue
            obj=re.search(r'(?im)^\s*Object\s*=\s*(\w+)',b)[1]
            if 'WallHub' in obj or 'Fortress' in obj:continue
            name='FP_'+cmd
            b=b.replace('CommandButton '+cmd,'CommandButton '+name)
            b=re.sub(r'(Command\s*=\s*)DOZER_CONSTRUCT',r'\1FOUNDATION_CONSTRUCT',b,flags=re.I)
            newbuttons.append(b);choices.append((name,obj))
        assert 5<=len(choices)<=12,(side,choices)
        newsets.append('CommandSet FP_'+side+'PlotCommands\n'+''.join(f'  {i+1} = {cmd}\n' for i,(cmd,obj) in enumerate(choices))+'End\n')
        main_econ=choices[0]
        military=[x for x in choices if any(k in x[1].lower() for k in ['barrack','archerrange','archeryrange','stable','workshop','greenpasture','entmoot','forge','armory','treasuretrove','marketplace','cave','fissure','spiderpit','urukpit','wargpit','siegeworks','orc','palace','trollcage','mumakil','tavern','hallof','temple','den'])]
        military=military or choices[1:]
        ai_plan=[main_econ,main_econ,military[0],main_econ,military[1],military[min(2,len(military)-1)]]
        advanced=military[3:] or military
        for site in range(2):ai_plan += [main_econ,advanced[site%len(advanced)],advanced[(site+1)%len(advanced)]]
        for i,(aicmd,aiobj) in enumerate(ai_plan):
            plot=f'FP_{side}Plot{i}'
            newsets.append(f'CommandSet {plot}AI\n  1 = {aicmd}\nEnd\n')
            objects.append(f'''Object {plot}
  SelectPortrait = BPGCamp_Plot
  Draw = W3DScriptedModelDraw FP_Draw
    DefaultModelConditionState
      Model = OBBFoundationX
    End
    ModelConditionState = CONSTRUCTION_COMPLETE
      Model = None
    End
  End
  Draw = W3DFloorDraw FP_Floor
    ModelName = GBFoundationX
  End
  DisplayName = OBJECT:GondorBuildingFoundation
  Side = {side}
  EditorSorting = STRUCTURE
  BuildCost = 0
  BuildTime = 1
  VisionRange = 100
  ShroudClearingRange = 100
  CommandSet = FP_{side}PlotCommands
  VoiceSelect = Gui_PlotSelect2
  RadarPriority = NOT_ON_RADAR
  KindOf = STRUCTURE SELECTABLE IMMOBILE BASE_FOUNDATION UNATTACKABLE NO_COLLIDE DO_NOT_CLASSIFY
  Behavior = FoundationAIUpdate FP_Foundation
  End
  Behavior = CastleMemberBehavior FP_CastleMember
  End
  Body = ImmortalBody FP_Body
    MaxHealth = 15000
  End
  Geometry = BOX
  GeometryMajorRadius = 32
  GeometryMinorRadius = 32
  GeometryHeight = 1
  GeometryIsSmall = No
  BuildCompletion = PLACED_BY_PLAYER
End
''')
        # Clone the existing fortress wrapper, preserving its original base and defensive pads.
        basekey='fortress_'+('elves' if side=='Elves' else 'dwarven' if side=='Dwarves' else side.lower())
        original=next(k for k in v.files if k==f'bases/{basekey}/{basekey}.bse')
        m=Map(v.read(original));assert m.bytes()==m.data
        key,rows,tail=m.castle();newbase='FP_'+basekey
        # Change only the base's registered name in the string table.
        oldname=m.names[int.from_bytes(key[1:4],'little')]
        nameidx=int.from_bytes(key[1:4],'little');m.names[nameidx]=newbase
        m.header=b'CkMp'+struct.pack('<I',len(m.names))+b''.join(bytes([len(n.encode('latin1'))])+n.encode('latin1')+struct.pack('<I',i) for i,n in sorted(m.names.items(),reverse=True))
        citadel=next(row[1] for row in rows if 'Citadel' in row[1])
        for row in rows:
            if row[1]==citadel:row[1]='FP_'+row[1]
        for i in range(6):
            theta=2*math.pi*i/6+math.pi/6
            rows.append(['',f'FP_{side}Plot{i}',round(260*math.cos(theta),3),round(260*math.sin(theta),3),0.0,theta,40,1])
        m.setcastle(key,rows,tail);data=m.bytes();check=Map(data);assert len(check.castle()[1])==len(rows)
        files[f'bases/{newbase}/{newbase}.bse']=data
        # CastleBehavior tag must match the inherited module so it replaces it.
        fortress_name=fort+'Fortress'
        fortpath=None
        for name in v.files:
            if name.endswith('.ini') and '/object/' in name and ('fortress' in name or side=='Men' and name.endswith('/fortress.ini')):
                txt=v.text(name)
                if re.search(r'(?im)^Object\s+'+fortress_name+r'\s*$',txt):fortpath=name;break
        assert fortpath,fortress_name
        txt=v.text(fortpath);section=re.split(r'(?im)^Object\s+'+fortress_name+r'\s*$',txt)[1]
        tag=re.search(r'Behavior\s*=\s*CastleBehavior\s+(\w+)',section)[1]
        child_definition=f'''ChildObject FP_{fortress_name} {fortress_name}
  Behavior = CastleBehavior {tag}
    CastleToUnpackForFaction = {side} {newbase}
    FilterValidOwnedEntries = ANY +STRUCTURE +WALK_ON_TOP_OF_WALL +BASE_FOUNDATION +TACTICAL_MARKER
    MaxCastleRadius = 370
    InstantUnpack = Yes
    KeepDeathKillsEverything = No
    EvaEnemyCastleSightedEvent = EnemyFortressSighted
  End
End
'''
        # SAGE resolves ChildObject immediately. Append to the same virtual
        # file as its parent, keeping relative includes and load order intact.
        files[fortpath]=v.read(fortpath)+b'\n; Fixed plots: parent must be parsed first.\n'+child_definition.encode('latin1')
        # Give only the fixed-site citadel its own menus, avoiding cached map
        # overrides and preserving the regular fortress outside these maps.
        citadeltext=objectblock(txt,citadel)
        replacements={}
        for setname in set(re.findall(r'CommandSet\s*=\s*(\w+)',citadeltext)):
            section=block(cs,'CommandSet',setname)
            for cmd in re.findall(r'(?m)^\s*\d+\s*=\s*(\w+)',section):
                btn=block(cb,'CommandButton',cmd)
                if re.search(r'(?im)^\s*Object\s*=\s*\w*Porter\s*$',btn):
                    section=re.sub(r'(?m)^\s*\d+\s*=\s*'+re.escape(cmd)+r'\s*$', '', section)
            replacements[setname]='FP_NoBuilder_'+setname
            section=section.replace('CommandSet '+setname,'CommandSet '+replacements[setname])
            newsets.append(section)
        primary=re.search(r'CommandSet\s*=\s*(\w+)',citadeltext)[1]
        childbody='  CommandSet = '+replacements[primary]+'\n'
        for behavior in re.findall(r'(?ims)^\s*Behavior\s*=\s*CommandSetUpgrade\s+\w+.*?^\s*End\b',citadeltext):
            for old,new in replacements.items():behavior=re.sub(r'\b'+re.escape(old)+r'\b',new,behavior)
            childbody+=behavior+'\n'
        files[fortpath]+=f'\nChildObject FP_{citadel} {citadel}\n{childbody}End\n'.encode('latin1')
        # A smaller version of this faction's own citadel anchors each outpost.
        files[fortpath]+=f'\nChildObject FP_{side}OutpostKeep FP_{citadel}\n  Scale = 0.55\n  CommandSet = EmptyCommandSet\nEnd\n'.encode('latin1')
        for site in range(2):
            outrows=[['',f'FP_{side}OutpostKeep',0.,0.,0.,0.]]
            for slot in range(3):
                angle=2*math.pi*slot/3+math.pi/2
                outrows.append(['',f'FP_{side}Plot{6+site*3+slot}',185*math.cos(angle),185*math.sin(angle),0.,angle])
            base_clone(v,files,original,f'FP_Outpost_{side}_{site}',outrows)
        # Settlement inherits the faction's resource building, including income.
        econ=main_econ[1]
        econpath=next(k for k in v.files if '/object/' in k and k.endswith('.ini') and re.search(r'(?im)^(?:Object|ChildObject)\s+'+econ+r'(?:\s|$)',v.text(k)))
        econtext=objectblock(v.text(econpath),econ)
        append_child(v,files,econ,f'FP_{side}SettlementBuilding','  KindOf = +CASTLE_KEEP +NEED_BASE_FOUNDATION -AUTO_RALLYPOINT -MP_COUNT_FOR_VICTORY')
        base_clone(v,files,original,f'FP_Settlement_{side}',[['',f'FP_{side}SettlementBuilding',0.,0.,0.,0.]])
        mapini.append(f'PlayerTemplate Faction{side}\n  StartingBuilding = FP_{fortress_name}\n  StartingUnit0 = NONE\n  StartingUnit1 = NONE\nEnd\n')
        mapini.append(f'Object {porter}\n  Buildable = No\nEnd\n')
        # Map-only removal of recruitment of constructors, including fortress variants.
        portercommands=[]
        for b in re.findall(r'(?ims)^CommandButton\s+\w+\s*\n.*?^End\b',clean(cb)):
            if re.search(r'(?im)^\s*Object\s*=\s*'+porter+r'\s*$',b):portercommands.append(b.split()[1])
        for b in re.findall(r'(?ims)^CommandSet\s+\w+\s*\n.*?^End\b',clean(cs)):
            if any(re.search(r'=\s*'+re.escape(c)+r'\b',b) for c in portercommands):
                b=re.sub(r'(?m)^(\s*\d+\s*=)\s*(?:'+'|'.join(portercommands)+r')\s*$',r'\1 Command_FPDisabledBuilder',b)
                mapini.append(b+'\n')
        manifest['factions'][side]={'buildings':[o for c,o in choices],'plots':6,'plot_radius':260,'outpost_plots_each':3,'AI_plan':[o for c,o in ai_plan],'source_base':original,'fortress_file':fortpath,'parent_object':fortress_name,'child_object':'FP_'+fortress_name,'citadel':'FP_'+citadel,'porter':porter}
    # Native BFME base-site flags provide claiming and minimap structure markers.
    civilian='data/ini/object/civilian/civilianbuildings.ini'
    flagdefs=[]
    for site in range(3):
        economy=site==2
        parent='EconomyPlotFlag' if economy else 'ExpansionFlag'
        name='FP_SettlementFlag' if economy else f'FP_OutpostFlag{site}'
        originalflag=objectblock(v.text(civilian),parent)
        tag=re.search(r'Behavior\s*=\s*CastleBehavior\s+(\w+)',originalflag)[1]
        # Full native object clone removes economy-choice upgrades that point
        # back to legacy factions while retaining flag animations and selection.
        flag=originalflag.replace('Object '+parent,'Object '+name,1)
        flag=re.sub(r'(?ims)^\s*Behavior\s*=\s*CommandSetUpgrade\s+\w+.*?^\s*End\b','',flag)
        factionlines=''.join(f'    CastleToUnpackForFaction = {side} FP_'+(f'Settlement_{side} 300' if economy else f'Outpost_{side}_{site} 800')+'\n' for side,_,_ in factions)
        castle=f'  Behavior = CastleBehavior {tag}\n'+factionlines+'    FilterValidOwnedEntries = ANY +STRUCTURE +WALK_ON_TOP_OF_WALL +BASE_FOUNDATION +TACTICAL_MARKER\n    MaxCastleRadius = '+('100' if economy else '290')+'\n    KeepDeathKillsEverything = Yes\n  End'
        flag=re.sub(r'(?ims)^\s*Behavior\s*=\s*CastleBehavior\s+\w+.*?^\s*End\b',castle,flag)
        flag=re.sub(r'\bMP_COUNT_FOR_VICTORY\b','',flag)
        flagdefs.append(flag)
    files[civilian]=v.read(civilian)+'\n'.join(flagdefs).encode('latin1')
    ainame,aidata,scriptcount=ai_library(v,manifest['factions']);files[ainame]=aidata
    manifest['AI_scripts_added']=scriptcount
    progression,levelmenus,details,experience_table=add_progression(v,manifest['factions'],cb,cs,clean,block,objectblock)
    files['data/ini/experiencelevels.ini']=experience_table.encode('latin1')
    mapini.extend(progression);newsets.extend(levelmenus);manifest['automatic_levels']=details
    # New assets do not replace faction rosters, heroes, powers, stats or costs.
    files['data/ini/commandbutton.ini']=(cb+'\n'+'\n'.join(newbuttons)).encode('latin1')
    files['data/ini/commandset.ini']=(cs+'\n'+'\n'.join(newsets)).encode('latin1')
    files['data/ini/object/fixedplots_experimental.ini']='\n'.join(objects).encode('latin1')
    # Both similarly named maps must activate the same prototype. Include the
    # unchanged map alongside map.ini so map-folder resolution is self-contained.
    inventory=json.loads((ROOT/'skirmish_inventory.json').read_text())[game]
    candidates=[row['map'] for row in inventory]
    assert len(candidates)==len(set(candidates))
    for mapfile in candidates:
        inipath=mapfile.rsplit('/',1)[0]+'/map.ini'
        existing=v.text(inipath) if inipath in v.files else ''
        originalmap=v.read(mapfile)
        converted,sites=add_sites(originalmap,mapfile)
        # Stream map payloads from source files when packaging hundreds of maps.
        path=source_root/mapfile;path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(converted)
        files[mapfile]=path
        manifest.setdefault('external_sites',{})[mapfile]=sites
        manifest['sources'][mapfile]={'archive':str(v.files[mapfile][0]),'sha256':hashlib.sha256(originalmap).hexdigest()}
        files[inipath]=(existing+f'\n; FIXED PLOTS EXPERIMENTAL V{REVISION} - restart game after this map.\n'+'\n'.join(mapini)).encode('latin1')
        if len(manifest['external_sites'])%25==0:print(game,'maps prepared',len(manifest['external_sites']),'/',len(candidates),flush=True)
    manifest['activated_maps']=candidates;manifest['files']=list(files)
    manifest['revision']=REVISION;manifest['source_directory']=source_root.name
    for name in ('data/ini/commandbutton.ini','data/ini/commandset.ini'):
        p,o,s=v.files[name];manifest['sources'][name]={'archive':str(p),'sha256':hashlib.sha256(v.read(name)).hexdigest()}
    # Keep source tree reviewable and verify BIG roundtrip.
    for name,data in files.items():
        if isinstance(data,Path):continue
        path=source_root/name;path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(data)
    bigwrite(dest/f'FixedPlots-EXPERIMENTAL-v{REVISION}.big',files)
    (dest/f'manifest-v{REVISION}.json').write_text(json.dumps(manifest,indent=2),encoding='utf-8')
    print(game,len(files),'files;',len(factions),'factions;',len(candidates),'Skirmish maps',flush=True)
if __name__=='__main__':
    for game in ('BFME2','RotWK'):run(game)
