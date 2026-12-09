"""Skirmish fixes built from the saved v8 package; never launches the games."""
from build_prototype import ROOT,OUT,clean,block,objectblock,bigwrite
from sage_map import Map,Reader,chunks,packchunks,string
from script_map import objects,props,walk
from fixed_sites import content,script,chunk,encode_props
from pathlib import Path
import re,json,shutil,struct,hashlib

class Snapshot:
    def __init__(self,game):
        self.files={};self.defs={}
        for g in (['BFME2'] if game=='BFME2' else ['BFME2','RotWK']):
            for archive in sorted((ROOT/'extracted'/g).iterdir(),key=lambda p:p.name.lower(),reverse=True):
                for p in archive.rglob('*.ini'):self.files[p.relative_to(archive).as_posix().lower()]=p
        for name,p in self.files.items():
            if not name.startswith('data/ini/object/'):continue
            t=clean(p.read_text(encoding='latin1'))
            for m in re.finditer(r'(?im)^(Object|ChildObject)[ \t]+(\w+)(?:[ \t]+(\w+))?[ \t\r]*$',t):
                self.defs[m[2]]=(name,m[3] if m[1].lower()=='childobject' else None,objectblock(t,m[2]))
    def effective(self,obj):
        _,parent,body=self.defs[obj]
        return (self.effective(parent)+'\n' if parent else '')+body

def modules(text):
    # These module types have no nested blocks. Do not use for Draw/Contain.
    return list(re.finditer(r'(?ims)^\s*(Behavior|ClientBehavior|Body)\s*=\s*(\w+)\s+(\w+).*?^\s*End\b',text))

def prepare(game):
    base=OUT/game/'source-v8';man=json.loads((OUT/game/'manifest-v8.json').read_text());snap=Snapshot(game)
    cb=clean((base/'data/ini/commandbutton.ini').read_text(encoding='latin1'))
    cs=clean((base/'data/ini/commandset.ini').read_text(encoding='latin1'))
    config=[];object_config={};economy=[];death=[];outposts=[];production={};scouts={};edits={}
    buildings=sorted({b for f in man['factions'].values() for b in f['buildings']})
    for obj in buildings:
        full=snap.effective(obj);own=snap.defs[obj][2];out=[f'Object {obj}','  KindOf = +NEED_BASE_FOUNDATION -CASTLE_KEEP']
        mods={m[3]:m for m in modules(full)}
        if not any(m[2]=='CastleMemberBehavior' for m in mods.values()):
            out+=['  AddModule','    Behavior = CastleMemberBehavior FP_V9_CastleMember','    End','  End']
        for tag,m in mods.items():
            if m[2]=='KeepObjectDie' and 'DestroyObjectWhenDone' in full:
                out.append('  RemoveModule '+tag);death.append([obj,tag])
            if m[2]=='TerrainResourceBehavior' and re.search(r'MaxIncome\s*=\s*(?!0\b)\w+',m[0]):
                out+=['  RemoveModule '+tag,'  AddModule','    Behavior = AutoDepositUpdate FP_V9_FixedIncome','      DepositTiming = 6000','      DepositAmount = 15','      InitialCaptureBonus = 0']
                for key in ('Upgrade','UpgradeBonusPercent','UpgradeMustBePresent'):
                    f=re.search(r'(?im)^\s*'+key+r'\s*=\s*([^\r\n]+)',m[0])
                    if f:out.append('      '+key+' = '+f[1].strip())
                out+=['    End','  End'];economy.append(obj)
        if obj in economy:
            for tag,m in mods.items():
                if m[2]=='TerrainResourceClientBehavior':out.append('  RemoveModule '+tag)
        out.append('End\n');object_config[obj]='\n'.join(out);config.append(object_config[obj])
        setnames=re.findall(r'(?m)^\s*CommandSet\s*=\s*(\w+)',full)
        commands=[]
        for name in setnames:
            try:menu=block(cs,'CommandSet',name)
            except AssertionError:continue
            for cmd in re.findall(r'(?m)^\s*\d+\s*=\s*(\w+)',menu):
                if cmd in commands:continue
                b=block(cb,'CommandButton',cmd)
                if re.search(r'Command\s*=\s*UNIT_BUILD\b',b) and not re.search(r'NeededUpgrade|NeededScience',b):
                    unit=re.search(r'(?m)^\s*Object\s*=\s*(\w+)',b)
                    if unit and not any(x in unit[1] for x in ('Porter','Worker','Hero','CreateAHero')):commands.append(cmd)
        if commands:production[obj]=commands[:3]
    for side,fac in man['factions'].items():
        original=fac['citadel'].removeprefix('FP_');full=snap.effective(original)
        body=[m for m in modules(full) if m[1]=='Body'][-1]
        path=fac['fortress_file'];txt=edits.get(path,(base/path).read_text(encoding='latin1'))
        old=objectblock(txt,'FP_'+side+'OutpostKeep')
        new=old[:old.rfind('End')]+f'  Body = {body[2]} {body[3]}\n    MaxHealth = 2700\n    MaxHealthDamaged = 1800\n    MaxHealthReallyDamaged = 900\n  End\nEnd\n'
        assert old in txt;edits[path]=txt.replace(old,new,1);outposts.append('FP_'+side+'OutpostKeep')
        # Settlement keeps are intentionally the sole keep of their own base.
        econ=fac['AI_plan'][0]
        settlement=object_config[econ].replace('Object '+econ+'\n',f'Object FP_{side}SettlementBuilding\n',1).replace('-CASTLE_KEEP','+CASTLE_KEEP')
        config.append(settlement)
        for obj in fac['AI_plan']:
            if obj in production:
                for cmd in production[obj]:
                    b=block(cb,'CommandButton',cmd);unit=re.search(r'(?m)^\s*Object\s*=\s*(\w+)',b)[1]
                    if any(x in unit.lower() for x in ('fighter','warrior','soldier','orc','goblin','guardian','thrall')):
                        scouts[side]=unit;break
            if side in scouts:break
    assert len(scouts)==len(man['factions']),scouts
    return man,snap,cb,cs,config,economy,death,outposts,production,scouts,edits

def ai_update(data,man,cb,production,scouts):
    m=Map(data);lists=chunks(m.chunk('PlayerScriptsList')[2]);old=chunks(lists[1][2]);kept=[]
    from script_map import scriptheader
    for c in old:
        if m.names[c[0]]=='Script' and scriptheader(c[2],c[1])[1][0].startswith('FP_'):continue
        kept.append(c)
    new=[]
    def a(n,t,args):return content(m,'ScriptAction',t,n,args)
    def c(n,t,args):return content(m,'Condition',t,n,args)
    def owned(ref,player='<This Player>'):return c('NAMED_OWNED_BY_PLAYER',30,[(14,ref),(11,player)])
    def alive(ref):return c('NAMED_NOT_DESTROYED',16,[(14,ref)])
    def find(obj,ref):return a('SET_REF_TO_NEREST_TEAM_OF_TYPE_OWNED_BY_PLAYER',491,[(61,obj),(11,'<This Player>'),(3,'PlyrCivilian/teamPlyrCivilian'),(54,ref)])
    def buy(ref,cmd):return a('NAMED_USE_COMMANDBUTTON_ABILITY',244,[(14,ref),(34,cmd)])
    always=[c('CONDITION_TRUE',3,[])]
    for side,fac in man['factions'].items():
        keep='FP_V9_'+side+'_Keep';new.append(script(m,keep+'_Find',always,[find(fac['citadel'],keep)],10))
        for i,obj in enumerate(fac['AI_plan']):
            ref=f'FP_AI_{side}_{i}';plot=f'FP_{side}Plot{i}'
            buttons=[b for b in re.finditer(r'(?ims)^CommandButton\s+(FP_\w+)\s*\n.*?^End\b',cb) if re.search(r'(?m)^\s*Object\s*=\s*'+obj+r'\s*$',b[0])]
            assert len(buttons)==1,(side,obj,len(buttons))
            new.append(script(m,ref+'_Find',always,[find(plot,ref)],12))
            conditions=[owned(ref),alive(ref)]
            if i<6:conditions += [owned(keep),alive(keep)]
            new.append(script(m,ref+'_Purchase',conditions,[buy(ref,buttons[0][1])],20))
        for obj in set(fac['AI_plan']):
            if obj not in production:continue
            ref='FP_V9_Train_'+obj
            new.append(script(m,ref+'_Find',always,[find(obj,ref)],12))
            for j,cmd in enumerate(production[obj]):
                # Supplement stock recruitment through paid native queues. Keep
                # a resource reserve for expansion; normal queue/CP checks apply.
                conditions=[owned(ref),alive(ref),c('PLAYER_HAS_CREDITS',26,[(0,650),(6,4),(11,'<This Player>')])]
                new.append(script(m,ref+'_'+str(j),conditions,[buy(ref,cmd)],25+j*11))
        if side in scouts:
            ref='FP_V9_Scout_'+side
            new.append(script(m,ref+'_Find',always,[find(scouts[side],ref)],20))
            for i in range(8):
                site='FP_Outpost'+str(i) if i<2 else 'FP_Settlement'+str(i-2)
                conditions=[owned(ref),alive(ref),owned(site,'PlyrNeutral'),c('COUNTER',1,[(4,'FP_V9_ExpansionChoice'),(6,2),(0,i)])]
                new.append(script(m,ref+'_Explore_'+str(i),conditions,[a('MOVE_NAMED_UNIT_TO',38,[(14,ref),(7,'FP_V9_Visit_'+site)])],35))
    new.append(script(m,'FP_V9_ChooseExpansion',always,[a('SET_RANDOM_COUNTER',373,[(4,'FP_V9_ExpansionChoice'),(0,0),(0,7)])],35))
    for i in range(8):
        site='FP_Outpost'+str(i) if i<2 else 'FP_Settlement'+str(i-2)
        new.append(script(m,'FP_Claim_'+str(i),[c('NAMED_BASE_UNPACKABLE_FOR_PLAYER',121,[(14,site),(11,'<This Player>')]),c('PLAYER_HAS_CREDITS',26,[(0,799 if i<2 else 299),(6,4),(11,'<This Player>')])],[a('NAMED_BASE_UNPACK',381,[(14,site),(54,'FP_AI_Claimed'+str(i))])],6))
    lists[1][2]=packchunks(kept+new);m.chunk('PlayerScriptsList')[2]=packchunks(lists)
    result=m.bytes();actions=list(walk(Map(result),Map(result).chunk('PlayerScriptsList')))
    assert not any(x[4]=='BUILD_BUILDING_ON_FOUNDATION' and x[0].startswith('/FP_') for x in actions)
    return result,len(new)

def map_update(data,sites):
    m=Map(data);world=m.chunk('WorldInfo');values=props(Reader(world[2]),m)
    camera={'cameraMaxHeight':650.,'cameraGroundMinHeight':120.,'cameraGroundMaxHeight':650.}
    values=[(n,t,camera.pop(n,v)) for n,t,v in values]+[(n,2,v) for n,v in camera.items()]
    world[2]=encode_props(m,values)
    obs=objects(m);sample=next(row for row in obs if row[0]=='*Waypoints/Waypoint')
    nextid=max(v for _,_,_,pr,_ in obs for n,t,v in pr if n=='waypointID')+1
    for i,site in enumerate(sites):
        name='FP_V9_Visit_'+site['name'];pr=[]
        for n,t,v in sample[3]:
            if n in ('uniqueID','waypointName'):v=name
            elif n=='waypointID':v=nextid+i
            pr.append((n,t,v))
        payload=struct.pack('<ffffI',*site['position'],0.,0)+string('*Waypoints/Waypoint')+encode_props(m,pr)
        m.chunk('ObjectsList')[2]+=packchunks([chunk(m,'Object',sample[4][1],payload)])
    return m.bytes()

def run(game):
    man,snap,cb,cs,config,economy,death,outposts,production,scouts,edits=prepare(game)
    dest=OUT/game;oldsource=dest/'source-v8';source=dest/'source-v9';files={}
    ainame='libraries/ai_men of the west/ai_men of the west.map'
    aidata,n=ai_update((oldsource/ainame).read_bytes(),man,cb,production,scouts)
    for name in man['files']:
        p=source/name;p.parent.mkdir(parents=True,exist_ok=True);original=oldsource/name
        if name==ainame:p.write_bytes(aidata)
        elif name in edits:p.write_bytes(edits[name].encode('latin1'))
        elif name in man['external_sites']:p.write_bytes(map_update(original.read_bytes(),man['external_sites'][name]))
        elif name.endswith('/map.ini'):
            old=original.read_text(encoding='latin1')
            camera='GameData\n  DefaultCameraMinHeight = 120\n  DefaultCameraMaxHeight = 650\n  MinCameraHeight = 120\n  MaxCameraHeight = 650\nEnd\n'
            p.write_bytes((old+'\n; FIXED PLOTS V9\n'+'\n'.join(config)+'\n'+camera).encode('latin1'))
        else:shutil.copy2(original,p)
        files[name]=p
    package=dest/'FixedPlots-EXPERIMENTAL-v9.big';bigwrite(package,files)
    man.update(revision=9,source_directory='source-v9',fixed_income={'amount':15,'interval_ms':6000,'buildings':economy},outpost_health=2700,removed_rubble_modules=death,AI_scripts_added=n,AI_supplementary_production=production,AI_scout_types=scouts,camera_height_range=[120,650])
    (dest/'manifest-v9.json').write_text(json.dumps(man,indent=2),encoding='utf-8')
    print(game,'v9 generated',len(economy),'income buildings;',len(production),'recruitment buildings;',scouts,flush=True)

if __name__=='__main__':
    for game in ('BFME2','RotWK'):run(game)
