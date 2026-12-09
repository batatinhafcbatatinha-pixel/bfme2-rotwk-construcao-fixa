"""Gate periodic AI foundation orders on the native occupancy status."""
from pathlib import Path
import sys, json, struct, shutil, hashlib

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / 'work'))
from sage_map import Map, Reader, chunks, packchunks
from fixed_sites import content
from script_map import scriptheader, walk
from build_prototype import bigwrite
from inspect_big import entries

AI = 'libraries/ai_men of the west/ai_men of the west.map'


def guard_ai(data, manifest):
    m = Map(data)
    lists = chunks(m.chunk('PlayerScriptsList')[2])
    scripts = chunks(lists[1][2])
    changed = 0
    for ch in scripts:
        if m.names[ch[0]] != 'Script':
            continue
        header, names, flags, sub = scriptheader(ch[2], ch[1])
        if not (names[0].startswith('FP_AI_') and names[0].endswith('_Purchase')):
            continue
        ref = names[0].removesuffix('_Purchase')
        parts = chunks(sub)
        groups = [p for p in parts if m.names[p[0]] == 'OrCondition']
        assert len(groups) == 1
        group = groups[0]
        # BFME adds UNIT_USING_STANCE before this condition: native index 80,
        # rather than the Generals index 79 in the shared reference enum.
        guard = content(m, 'Condition', 80, 'UNIT_HAS_OBJECT_STATUS',
                        [(14, ref), (41, 'UNSELECTABLE')])
        # Native condition version 6: argument payload followed by enabled and
        # inverted uint32 flags. Existing stock conditions use this version.
        guard[1] = 6
        guard[2] += struct.pack('<II', 1, 1)
        group[2] += packchunks([guard])
        ch[2] = header + packchunks(parts)
        changed += 1
    assert changed == 12 * len(manifest['factions'])
    lists[1][2] = packchunks(scripts)
    m.chunk('PlayerScriptsList')[2] = packchunks(lists)
    result = m.bytes()
    check = Map(result)
    added = [r for r in walk(check, check.chunk('PlayerScriptsList'))
             if r[0].startswith('/FP_AI_') and r[4] == 'UNIT_HAS_OBJECT_STATUS']
    assert len(added) == changed
    assert all(r[2:5] == (6, 80, 'UNIT_HAS_OBJECT_STATUS') and
               r[5] == [(14, 0, 0.0, r[0][1:].removesuffix('_Purchase')),
                         (41, 0, 0.0, 'UNSELECTABLE')] for r in added)
    # Existing conditions/actions and every unrelated script remain intact.
    original = Map(data)
    before = list(walk(original, original.chunk('PlayerScriptsList')))
    after = [r for r in walk(check, check.chunk('PlayerScriptsList')) if r not in added]
    assert before == after
    for ch in scripts:
        if m.names[ch[0]] != 'Script':
            continue
        _, names, _, sub = scriptheader(ch[2], ch[1])
        if names[0].startswith('FP_AI_') and names[0].endswith('_Purchase'):
            group = next(p for p in chunks(sub) if m.names[p[0]] == 'OrCondition')
            assert chunks(group[2])[-1][2][-8:] == struct.pack('<II', 1, 1)
    return result, changed


def run(game):
    dest = HERE / game
    manifest = json.loads((dest / 'manifest-v13.json').read_text())
    old, source = dest / 'source-v13', dest / 'source-v14'
    aidata, count = guard_ai((old / AI).read_bytes(), manifest)
    files = {}
    for name in manifest['files']:
        p = source / name
        p.parent.mkdir(parents=True, exist_ok=True)
        if name == AI:
            p.write_bytes(aidata)
        else:
            if not p.exists() or p.stat().st_size != (old / name).stat().st_size:
                shutil.copy2(old / name, p)
        files[name] = p
    package = dest / 'FixedPlots-EXPERIMENTAL-v14.big'
    bigwrite(package, files)
    with package.open('rb') as f:
        for name, offset, size in entries(package):
            key = name.replace('\\', '/')
            f.seek(offset)
            assert f.read(size) == files[key].read_bytes()
            if key != AI:
                assert files[key].read_bytes() == (old / key).read_bytes()
    with package.open('rb') as f:
        digest = hashlib.file_digest(f, 'sha256').hexdigest()
    manifest.update(revision=14, source_directory='source-v14',
                    status='CANDIDATE - ARCHIVE VERIFIED; LIVE GAMEPLAY PENDING',
                    AI_foundation_occupancy_guard={
                        'condition': 'NOT UNIT_HAS_OBJECT_STATUS UNSELECTABLE',
                        'scripts': count,
                        'purpose': 'Do not repeat construction on an occupied foundation',
                        'rebuild': 'Native FoundationAIUpdate clears UNSELECTABLE after child disappears'})
    (dest / 'manifest-v14.json').write_text(json.dumps(manifest, indent=2), encoding='utf-8')
    report = dict(revision=14, guarded_orders=count, maps=len(manifest['activated_maps']),
                  archive_roundtrip='PASS', only_AI_library_changed='PASS',
                  existing_script_conditions_and_actions_preserved='PASS',
                  native_condition_flags='enabled=1; inverted=1; version=6',
                  sha256=digest, playtest='NOT RUN')
    (dest / 'validation-v14.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
    print(game, json.dumps(report), flush=True)


if __name__ == '__main__':
    for game in ('BFME2', 'RotWK'):
        run(game)
