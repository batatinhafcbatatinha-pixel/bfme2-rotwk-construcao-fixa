"""Repair neutral sites, enable outpost heroes, and use installed maximum income."""
from pathlib import Path
import sys, re, json, shutil, hashlib

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / 'work'))
from revision9 import Snapshot, modules
from build_prototype import VFS, block, objectblock, bigwrite, clean
from inspect_big import entries

def scalar(text, field):
    return re.search(r'(?im)^\s*' + field + r'\s*=\s*(\S+)', text)[1]

def run(game):
    dest = HERE / game
    old = dest / 'source-v12'
    src = dest / 'source-v13'
    man = json.loads((dest / 'manifest-v12.json').read_text())
    snap, vfs = Snapshot(game), VFS(game)
    macros = dict(re.findall(r'(?m)^\s*#define\s+(\w+)\s+([^\s;]+)', vfs.text('data/ini/gamedata.ini')))
    cb = (old / 'data/ini/commandbutton.ini').read_text(encoding='latin1')
    cs = (old / 'data/ini/commandset.ini').read_text(encoding='latin1')
    edits, income, menus = {}, {}, {}
    for obj in man['fixed_income']['buildings']:
        full = snap.effective(obj)
        producer = [m for m in modules(full) if m[2] == 'TerrainResourceBehavior'][-1]
        amount, interval = scalar(producer[0], 'MaxIncome'), scalar(producer[0], 'IncomeInterval')
        income[obj] = dict(amount_expression=amount, interval_expression=interval,
                           amount=int(macros.get(amount, amount)), interval_ms=int(macros.get(interval, interval)))
        native_path = snap.defs[obj][0]
        assert clean(vfs.text(native_path)).replace('\r\n', '\n') == clean(snap.files[native_path].read_text(encoding='latin1')), native_path

    if game == 'BFME2':
        reference = json.loads((dest / 'income-reference-1.09.json').read_text())
        for row in income.values():
            assert row['amount'] == reference['macros'][row['amount_expression']]
            assert row['interval_ms'] == reference['macros'][row['interval_expression']]

    for side, faction in man['factions'].items():
        path = faction['fortress_file']
        text = edits.get(path, (old / path).read_text(encoding='latin1'))
        main = objectblock(text, faction['citadel'])
        main_menu = block(cs, 'CommandSet', scalar(main, 'CommandSet'))
        commands = re.findall(r'(?m)^\s*(\d+)\s*=\s*(\w+)', main_menu)
        heroes = [cmd for _, cmd in commands if re.search(r'(?m)^\s*Command\s*=\s*REVIVE\b', block(cb, 'CommandButton', cmd))]
        assert len(heroes) >= 7, (game, side, heroes)
        selector = next(cmd for _, cmd in commands if 'SelectRevivables' in cmd)
        new_button = 'Command_FP_OutpostHeroes_' + side
        button = block(cb, 'CommandButton', selector).replace('CommandButton ' + selector, 'CommandButton ' + new_button, 1)
        button = re.sub(r'(CommandRangeStart\s*=)\s*\d+', r'\1 2', button)
        button = re.sub(r'(CommandRangeCount\s*=)\s*\d+', lambda m: m[1] + ' ' + str(len(heroes) + 1), button)
        cb += '\n' + button
        menu = 'FP_OutpostHeroes_' + side
        cs += '\nCommandSet ' + menu + '\n  InitialVisible = 2\n  1 = ' + new_button + '\n  2 = Command_Sell\n'
        cs += ''.join(f'  {i} = {cmd}\n' for i, cmd in enumerate(heroes, 3))
        cs += f'  {len(heroes)+3} = Command_RadialBack\nEnd\n'
        keep = 'FP_' + side + 'OutpostKeep'
        body = objectblock(text, keep)
        assert 'CommandSet = EmptyCommandSet' in body
        updated = body.replace('CommandSet = EmptyCommandSet', 'CommandSet = ' + menu)
        # Replace this child only; production/exit modules stay inherited from its citadel.
        text = text.replace(body, updated, 1)
        assert text != edits.get(path, (old / path).read_text(encoding='latin1'))
        edits[path] = text
        menus[side] = dict(object=keep, commandset=menu, hero_buttons=heroes)

    civilian = 'data/ini/object/civilian/civilianbuildings.ini'
    text = (old / civilian).read_text(encoding='latin1')
    for flag in ('FP_OutpostFlag0', 'FP_OutpostFlag1', 'FP_SettlementFlag'):
        body = objectblock(text, flag)
        assert body.count('KeepDeathKillsEverything = Yes') == 1
        updated = body.replace('KeepDeathKillsEverything = Yes', 'KeepDeathKillsEverything = No\n    FadeTime = 1.0')
        text = text.replace(body, updated, 1)
    edits[civilian] = text
    edits['data/ini/commandbutton.ini'] = cb
    edits['data/ini/commandset.ini'] = cs

    econ_children = {'FP_' + side + 'SettlementBuilding': f['AI_plan'][0] for side, f in man['factions'].items()}
    changed_maps = 0
    for name in man['files']:
        out = src / name
        out.parent.mkdir(parents=True, exist_ok=True)
        if name in edits:
            out.write_bytes(edits[name].encode('latin1'))
        elif name.endswith('/map.ini'):
            source = (old / name).read_text(encoding='latin1')
            parts = re.split(r'(?m)(?=^(?:Object|ChildObject|CommandSet|PlayerTemplate|GameData)\s)', source)
            found = set()
            for i, part in enumerate(parts):
                match = re.match(r'Object\s+(\w+)', part)
                if not match or 'Behavior = AutoDepositUpdate FP_V9_FixedIncome' not in part:
                    continue
                obj = match[1]
                native = econ_children.get(obj, obj)
                row = income[native]
                # Preserve bonus/upgrade fields and replace only the two income values.
                part, n = re.subn(r'(DepositTiming\s*=)\s*6000\b', lambda m: m[1] + ' ' + row['interval_expression'], part)
                assert n == 1, (name, obj, 'timing', n)
                part, n = re.subn(r'(DepositAmount\s*=)\s*15\b', lambda m: m[1] + ' ' + row['amount_expression'], part)
                assert n == 1, (name, obj, 'amount', n)
                parts[i] = part
                found.add(obj)
            assert found == set(income) | set(econ_children), (name, found)
            out.write_bytes(''.join(parts).encode('latin1'))
            changed_maps += 1
        else:
            shutil.copy2(old / name, out)

    files = {name: src / name for name in man['files']}
    package = dest / 'FixedPlots-EXPERIMENTAL-v13.big'
    bigwrite(package, files)
    # Verify actual package content, unchanged binary maps, and every neutral faction template.
    with package.open('rb') as f:
        for name, offset, size in entries(package):
            key = name.replace('\\', '/')
            f.seek(offset)
            assert f.read(size) == files[key].read_bytes()
    for name in man['activated_maps']:
        assert (src / name).read_bytes() == (old / name).read_bytes()
    for side, faction in man['factions'].items():
        for base in [f'FP_Outpost_{side}_0', f'FP_Outpost_{side}_1', f'FP_Settlement_{side}']:
            assert (src / 'bases' / base / (base + '.bse')).exists()
        assert scalar(objectblock(edits[faction['fortress_file']], menus[side]['object']), 'CommandSet') == menus[side]['commandset']
        assert 'ProductionUpdate' in snap.effective(faction['citadel'].removeprefix('FP_'))
        for cmd in menus[side]['hero_buttons']:
            assert re.search(r'Command\s*=\s*REVIVE\b', block(cb, 'CommandButton', cmd))
    man.update(revision=13, source_directory='source-v13', status='FILES VERIFIED; GAMEPLAY VALIDATION PENDING',
               fixed_income={'reference':'Installed patch TerrainResourceBehavior at 100%', 'buildings':income},
               neutral_sites={'KeepDeathKillsEverything':False, 'FadeTime':1.0, 'reason':'Preserve native site instead of deleting it with the keep', 'recapture':'Native rules; remaining buildings must be destroyed'},
               outpost_hero_menus=menus)
    man['fixed_income']['reference'] = 'BFME2 1.09v3 source, maximum income' if game == 'BFME2' else 'Installed RotWK 2.02, maximum income'
    if game == 'BFME2':
        man['fixed_income']['source'] = reference['source']
        man['launcher_active_patch_observed'] = reference['launcher_active_patch_observed']
        man['patch_switch_performed'] = False
    (dest / 'manifest-v13.json').write_text(json.dumps(man, indent=2), encoding='utf-8')
    report = dict(revision=13, maps=changed_maps, factions=len(menus), income=income,
                  binary_maps_preserved='PASS', archive_roundtrip='PASS',
                  hero_buttons_resolve='PASS', hero_production_inherited='PASS',
                  installed_income_sources_match='PASS',
                  sha256=hashlib.sha256(package.read_bytes()).hexdigest(), playtest='NOT RUN')
    (dest / 'validation-v13.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
    print(game, changed_maps, 'maps;', len(menus), 'hero menus;', income, flush=True)

if __name__ == '__main__':
    for game in ('BFME2', 'RotWK'):
        run(game)
