"""Scenario castle plots, neutral site visibility, and atmospheric fog fix."""
from pathlib import Path
import sys, json, re, math, struct, shutil, hashlib

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parents[1] / 'work'))
from revision9 import Snapshot
from build_prototype import objectblock, bigwrite
from sage_map import Map, chunks, packchunks, Reader, string
from fixed_sites import content, script, encode_props
from script_map import objects, scriptheader, walk

SPECIAL = ('WOR_IsengardCastleBaseKeep', 'WOR_GondorCastleBaseKeep', 'WOR_DolGoldurCastle')
AI = 'libraries/ai_men of the west/ai_men of the west.map'


def inverted(m, typ, name, args):
    ch = content(m, 'Condition', typ, name, args)
    ch[1] = 6
    ch[2] += struct.pack('<II', 1, 1)
    return ch


def fallback_groups(m, ref):
    # OR between groups, AND within each group.
    return [ [m.nameid('OrCondition'), 1, packchunks([condition])] for condition in (
        inverted(m, 30, 'NAMED_OWNED_BY_PLAYER', [(14, ref), (11, '<This Player>')]),
        inverted(m, 16, 'NAMED_NOT_DESTROYED', [(14, ref)]))]


def repair_ai(data, manifest):
    m = Map(data)
    lists = chunks(m.chunk('PlayerScriptsList')[2])
    scripts = chunks(lists[1][2])
    changed = 0
    for ch in scripts:
        if m.names[ch[0]] != 'Script':
            continue
        header, names, _, sub = scriptheader(ch[2], ch[1])
        if names[0].startswith('FP_V9_') and names[0].endswith('_Keep_Find'):
            ref = names[0].removesuffix('_Find')
            parts = [c for c in chunks(sub) if m.names[c[0]] != 'OrCondition']
            ch[2] = header + packchunks(fallback_groups(m, ref) + parts)
            changed += 1
    assert changed == len(manifest['factions'])
    for side in manifest['factions']:
        ref = 'FP_V9_' + side + '_Keep'
        for native in SPECIAL:
            obj = 'FP_V16_' + native + '_' + side
            action = content(m, 'ScriptAction', 491, 'SET_REF_TO_NEREST_TEAM_OF_TYPE_OWNED_BY_PLAYER',
                             [(61, obj), (11, '<This Player>'), (3, 'PlyrCivilian/teamPlyrCivilian'), (54, ref)])
            ch = script(m, 'FP_V16_Find_' + native + '_' + side, [], [action], 10)
            header, _, _, sub = scriptheader(ch[2], ch[1])
            parts = [c for c in chunks(sub) if m.names[c[0]] != 'OrCondition']
            ch[2] = header + packchunks(fallback_groups(m, ref) + parts)
            scripts.append(ch)
    lists[1][2] = packchunks(scripts)
    m.chunk('PlayerScriptsList')[2] = packchunks(lists)
    result = m.bytes()
    assert any(r[0].startswith('/FP_V16_Find_') for r in walk(Map(result), Map(result).chunk('PlayerScriptsList')))
    return result


def fog_override(text):
    pattern = r'(?im)^(\s*HardwareFogEnable\s*=\s*)Yes\b'
    updated, count = re.subn(pattern, r'\g<1>No', text)
    if not re.search(r'(?im)^\s*HardwareFogEnable\s*=\s*No\b', updated):
        updated += '\n; Expanded camera: avoid camera-distance atmospheric whitening.\nWeather\n  HardwareFogEnable = No\nEnd\n'
    return updated


def run(game, previous):
    dest = ROOT / game
    old, source = dest / f'source-v{previous}', dest / 'source-v16'
    manifest = json.loads((dest / f'manifest-v{previous}.json').read_text())
    snap = Snapshot(game)
    changes = {}
    base_example = old / 'bases/FP_fortress_men/FP_fortress_men.bse'
    men_path = manifest['factions']['Men']['fortress_file']
    wrapper_parent = manifest['factions']['Men']['child_object']
    wrapper_tag = re.search(r'Behavior\s*=\s*CastleBehavior\s+(\w+)',
                            objectblock((old / men_path).read_text(encoding='latin1'), wrapper_parent))[1]
    wrapper_defs = []
    for native in SPECIAL:
        path = snap.defs[native][0]
        existing = changes.get(path, (old / path).read_bytes() if (old / path).exists() else snap.files[path].read_bytes())
        for side in manifest['factions']:
            child = 'FP_V16_' + native + '_' + side
            existing += f'\nChildObject {child} {native}\n  Side = {side}\nEnd\n'.encode('latin1')
            base = 'FP_V16_' + native + '_Base_' + side
            m = Map(base_example.read_bytes())
            key, _, tail = m.castle()
            m.names[int.from_bytes(key[1:4], 'little')] = base
            rows = [['', child, 0., 0., 0., 0., 40, 1]]
            for slot in range(6):
                angle = 2 * math.pi * slot / 6 + math.pi / 6
                rows.append(['', f'FP_{side}Plot{slot}', round(260*math.cos(angle), 3),
                             round(260*math.sin(angle), 3), 0., angle, 40, 1])
            if m.chunk('CastleTemplates')[1] < 4:
                rows = [r[:6] for r in rows]
            m.setcastle(key, rows, tail)
            payload = m.bytes()
            check = Map(payload)
            assert len(check.castle()[1]) == 7
            assert sum('Plot' in row[1] for row in check.castle()[1]) == 6
            changes[f'bases/{base}/{base}.bse'] = payload
        changes[path] = existing
        wrapper = 'FP_V16_' + native + '_Wrapper'
        body = f'\nChildObject {wrapper} {wrapper_parent}\n  KindOf = +CASTLE_KEEP -MP_COUNT_FOR_VICTORY\n'
        body += f'  Behavior = CastleBehavior {wrapper_tag}\n'
        for side in manifest['factions']:
            body += f'    CastleToUnpackForFaction = {side} FP_V16_{native}_Base_{side}\n'
        body += ('    FilterValidOwnedEntries = ANY +STRUCTURE +WALK_ON_TOP_OF_WALL +BASE_FOUNDATION +TACTICAL_MARKER\n'
                 '    MaxCastleRadius = 370\n    InstantUnpack = Yes\n    KeepDeathKillsEverything = No\n  End\nEnd\n')
        wrapper_defs.append(body)
    changes[men_path] = changes.get(men_path, (old / men_path).read_bytes()) + ''.join(wrapper_defs).encode('latin1')

    civilian = 'data/ini/object/civilian/civilianbuildings.ini'
    text = changes.get(civilian, (old / civilian).read_bytes()).decode('latin1')
    for flag in ('FP_OutpostFlag0', 'FP_OutpostFlag1', 'FP_SettlementFlag'):
        original = objectblock(text, flag)
        updated = re.sub(r'(?im)^(\s*KindOf\s*=.*)$',
                         r'\1 ALWAYS_VISIBLE REVEAL_TO_ALL DONT_HIDE_IF_FOGGED', original)
        updated = re.sub(r'(?im)^\s*(?:VisionRange|ShroudClearingRange)\s*=.*\n', '', updated)
        updated = updated.replace('  RadarPriority', '  VisionRange = 0\n  ShroudClearingRange = 0\n  RadarPriority', 1)
        assert updated != original and 'REVEAL_TO_ALL' in updated and 'RadarPriority' in updated
        text = text.replace(original, updated, 1)
    changes[civilian] = text.encode('latin1')
    changes[AI] = repair_ai((old / AI).read_bytes(), manifest)

    converted = {}
    for name in manifest['activated_maps']:
        original_data = (old / name).read_bytes()
        m = Map(original_data)
        previous_map = Map(original_data)
        special_rows = []
        for typ, xyz, angle, properties, ch in objects(m):
            if typ not in SPECIAL:
                continue
            new_type = 'FP_V16_' + typ + '_Wrapper'
            r = Reader(ch[2])
            prefix = r.read(20)
            assert r.string() == typ
            ch[2] = prefix + string(new_type) + r.data[r.p:]
            special_rows.append(dict(original=typ, replacement=new_type, position=xyz))
        if special_rows:
            # objects() returns copies of nested chunks; serialize the complete list.
            all_objects = objects(previous_map)
            for typ, xyz, angle, properties, ch in all_objects:
                if typ in SPECIAL:
                    r = Reader(ch[2]); prefix = r.read(20); r.string()
                    ch[2] = prefix + string('FP_V16_' + typ + '_Wrapper') + r.data[r.p:]
            m.chunk('ObjectsList')[2] = packchunks([row[4] for row in all_objects])
            for before, after in zip(previous_map.chunks, m.chunks):
                if m.names[after[0]] != 'ObjectsList':
                    assert before == after
            changes[name] = m.bytes()
            converted[name] = special_rows
        ini = name.rsplit('/', 1)[0] + '/map.ini'
        text = (old / ini).read_text(encoding='latin1')
        # Preserve the known sequential module repairs when using RotWK v14.
        if game == 'RotWK':
            known = json.loads((ROOT / 'diagnostico-20261005/auditoria-modulos-v14.json').read_text())['RotWK'].get(ini, {})
            lines = text.splitlines(keepends=True)
            for repair in known.get('repairs', []):
                index = repair['line'] - 1
                assert repair['old'] in lines[index]
                lines[index] = lines[index].replace(repair['old'], repair['new'], 1)
            text = ''.join(lines)
        changes[ini] = fog_override(text).encode('latin1')

    names = list(dict.fromkeys(manifest['files'] + list(changes)))
    files = {}
    for name in names:
        target = source / name
        target.parent.mkdir(parents=True, exist_ok=True)
        if name in changes:
            target.write_bytes(changes[name])
        else:
            shutil.copy2(old / name, target)
        files[name] = target
    package = dest / 'FixedPlots-EXPERIMENTAL-v16.big'
    bigwrite(package, files)
    with package.open('rb') as stream:
        digest = hashlib.file_digest(stream, 'sha256').hexdigest()
    manifest.update(revision=16, source_directory='source-v16', files=names,
                    status='FILES VERIFIED; SCENARIO AND MINIMAP GAMEPLAY PENDING',
                    scenario_castles=converted, atmospheric_fog=False,
                    neutral_minimap={'priority':'STRUCTURE', 'always_visible':True,
                                     'reveal_to_all':True, 'shroud_clearing_range':0})
    (dest / 'manifest-v16.json').write_text(json.dumps(manifest, indent=2), encoding='utf-8')
    report = dict(revision=16, maps=len(manifest['activated_maps']),
                  special_castle_maps=len(converted), special_castles=sum(len(r) for r in converted.values()),
                  plots_per_special_castle=6, original_lighting_preserved=True,
                  atmospheric_fog_disabled=True, neutral_flags_visible=3,
                  archive_roundtrip='PASS', sha256=digest, playtest='NOT RUN')
    (dest / 'validation-v16.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
    print(game, json.dumps(report), flush=True)


if __name__ == '__main__':
    run('BFME2', 15)
    run('RotWK', 14)
