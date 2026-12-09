"""Map-scoped production XP and removal of paid building ranks."""
import re
from pathlib import Path

def add_progression(v, factions, commandbuttons, commandsets, clean, block, objectblock):
    wanted={b for f in factions.values() for b in f['buildings']}
    definitions={}
    for path in v.files:
        if path.startswith('data/ini/object/') and path.endswith('.ini'):
            txt=clean(v.text(path))
            for match in re.finditer(r'(?im)^(?:Object|ChildObject)\s+(\w+)',txt):
                if match[1] in wanted:definitions[match[1]]=objectblock(txt,match[1])
    updates=[];menus={};modified={};rank_upgrades={}
    for obj,body in sorted(definitions.items()):
        modules=re.findall(r'(?ims)^\s*Behavior\s*=\s*LevelUpUpgrade\s+\w+.*?^\s*End\b',body)
        if not modules:continue
        upgrades={}
        for module in modules:
            upgrade=re.search(r'TriggeredBy\s*=\s*(\w+)',module)[1]
            rank=int(re.search(r'(\d)$',upgrade)[1])
            upgrades[rank]=upgrade
        rank_upgrades[obj]=upgrades
        out=[f'Object {obj}']
        for module in modules:
            out.append('  RemoveModule '+re.search(r'LevelUpUpgrade\s+(\w+)',module)[1])
        production=re.findall(r'(?ims)^\s*Behavior\s*=\s*ProductionUpdate\s+\w+.*?^\s*End\b',body)
        assert len(production)==1,(obj,'production module')
        prod=production[0];production_tag=re.search(r'ProductionUpdate\s+(\w+)',prod)[1]
        prod=re.sub(r'(ProductionUpdate\s+)'+re.escape(production_tag)+r'\b',lambda m:m[1]+'FP_Auto_'+obj+'_'+production_tag,prod,count=1)
        if re.search('GiveNoXP',prod):prod=re.sub(r'GiveNoXP\s*=\s*\w+','GiveNoXP = No',prod)
        else:prod=prod[:prod.rfind('End')]+'  GiveNoXP = No\n  End'
        out.append(f'  ReplaceModule {production_tag}\n{prod}\n  End')
        setnames=re.findall(r'CommandSet\s*=\s*(\w+)',body)
        for setname in setnames:
            menu=block(commandsets,'CommandSet',setname)
            for cmd in re.findall(r'(?m)^\s*\d+\s*=\s*(\w+)',menu):
                btn=block(commandbuttons,'CommandButton',cmd)
                if any(re.search(r'(?im)^\s*Upgrade\s*=\s*'+u+r'\s*$',btn) for u in upgrades.values()):
                    menu=re.sub(r'(?m)^\s*\d+\s*=\s*'+re.escape(cmd)+r'\s*$', '',menu)
            menus[setname]=menu.replace('CommandSet '+setname,'CommandSet FP_Auto_'+setname,1)
        assert setnames,obj
        out.append('  CommandSet = FP_Auto_'+setnames[0])
        for module in re.findall(r'(?ims)^\s*Behavior\s*=\s*CommandSetUpgrade\s+\w+.*?^\s*End\b',body):
            tag=re.search(r'CommandSetUpgrade\s+(\w+)',module)[1]
            module=re.sub(r'(CommandSetUpgrade\s+)'+re.escape(tag)+r'\b',lambda m:m[1]+'FP_Auto_'+obj+'_'+tag,module,count=1)
            module=re.sub(r'(CommandSet\s*=\s*)(\w+)',r'\1FP_Auto_\2',module)
            out.append(f'  ReplaceModule {tag}\n{module}\n  End')
        out.append('End\n');updates.append('\n'.join(out))
        can_train=any(re.search(r'Command\s*=\s*UNIT_BUILD\b',block(commandbuttons,'CommandButton',cmd))
                      for setname in setnames for cmd in re.findall(r'(?m)^\s*\d+\s*=\s*(\w+)',block(commandsets,'CommandSet',setname)))
        modified[obj]={'paid_rank_upgrades':upgrades,'production_module':production_tag,'menus':setnames,'trains_units':can_train}
    # Retain native level bonuses and visuals, but grant every faction-specific
    # rank token directly. This also fixes the shared Gondor/Angmar XP profile.
    xp=clean(v.text('data/ini/experiencelevels.ini'))
    sections=re.split(r'(?im)(?=^ExperienceLevel\s+)',xp)[1:]
    level_replacements={}
    bfme1=Path(__file__).parent/'extracted/BFME1/INI.big/data/ini/gamedata.ini'
    constants=dict(re.findall(r'(?m)^#define\s+(\w+)\s+(\d+)\b',bfme1.read_text(encoding='latin1')))
    for section in sections:
        targets=re.search(r'(?im)^\s*TargetNames\s*=\s*(.+)$',section)
        rank=re.search(r'(?im)^\s*Rank\s*=\s*(\d+)',section)
        if not targets or not rank:continue
        names=set(targets[1].split()) & modified.keys();rank=int(rank[1])
        if not names or rank not in (2,3):continue
        original=re.search(r'RequiredExperience\s*=\s*(\w+)',section)[1]
        train=any(modified[n]['trains_units'] for n in names)
        threshold=int(constants.get(original,600 if rank==2 else 1800)) if train else (300 if rank==2 else 1000)
        section=re.sub(r'(RequiredExperience\s*=\s*)\w+',lambda m:m[1]+str(threshold),section,count=1)
        grant={rank_upgrades[n][rank] for n in names if rank in rank_upgrades[n]}
        field=re.search(r'(?im)^\s*Upgrades\s*=\s*([^\r\n]+)',section)
        if field:
            grant.update(field[1].split())
            section=section[:field.start()]+'\n  Upgrades = '+' '.join(sorted(grant))+section[field.end():]
        else:
            pos=section.rfind('End');section=section[:pos]+'  Upgrades = '+' '.join(sorted(grant))+'\n'+section[pos:]
        level_replacements[re.match(r'ExperienceLevel\s+(\w+)',section)[1]]=section
        for n in names:modified[n].setdefault('experience',{})[rank]=threshold
    for obj,details in modified.items():assert len(details.get('experience',{}))==2,(obj,'missing XP ranks')
    # Disable only the free-placement planners. Otherwise their unfulfillable
    # construction requests can outrank unit production indefinitely.
    updates.append('''SkirmishAIData TheSkirmishAIData
  DisableBaseBuilding = Yes
  DisableEconomyBuilding = Yes
  DisableUnitBuilding = No
  DisableUnitUpgrading = No
  DisableTeamBuilding = No
  DisableTacticalAI = No
End
''')
    # RequiredExperience cannot safely be overridden by map.ini. The engine's
    # next-level lookup can disagree with the current-level lookup and repeatedly
    # queue the same level until allocation fails. Load the complete table once.
    parts=re.split(r'(?im)(?=^ExperienceLevel\s+)',xp)
    for i in range(1,len(parts)):
        name=re.match(r'ExperienceLevel\s+(\w+)',parts[i])[1]
        if name in level_replacements:parts[i]=level_replacements[name]
    return updates,list(menus.values()),modified,''.join(parts)
