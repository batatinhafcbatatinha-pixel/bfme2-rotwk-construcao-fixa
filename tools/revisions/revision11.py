"""Targeted rollback of v9 camera overrides; preserve other v10 changes."""
from revision9 import OUT, Map, bigwrite
from inspect_big import entries
import hashlib, json, re, shutil

for game in ('BFME2', 'RotWK'):
    dest = OUT / game
    before = dest / 'source-v10'
    baseline = dest / 'source-v8'
    source = dest / 'source-v11'
    man = json.loads((dest / 'manifest-v10.json').read_text())
    files = {}
    maps = inis = 0
    for name in man['files']:
        target = source / name
        target.parent.mkdir(parents=True, exist_ok=True)
        if name in man['activated_maps']:
            old = Map((before / name).read_bytes())
            original = Map((baseline / name).read_bytes())
            chunk = old.chunk('WorldInfo')
            # Existing name IDs were retained by v9; don't transplant data
            # without verifying its string-table references remain valid.
            assert all(old.names[k] == v for k, v in original.names.items())
            chunk[1:] = original.chunk('WorldInfo')[1:]
            target.write_bytes(old.bytes())
            check = Map(target.read_bytes())
            previous = Map((before / name).read_bytes())
            assert check.names == previous.names
            assert len(check.chunks) == len(previous.chunks)
            for a, b in zip(check.chunks, previous.chunks):
                if check.names[a[0]] != 'WorldInfo':
                    assert a == b, name
            assert check.chunk('WorldInfo') == original.chunk('WorldInfo')
            maps += 1
        elif name.endswith('/map.ini'):
            data = (before / name).read_bytes()
            pattern = rb'GameData\r?\n  DefaultCameraMinHeight = 120\r?\n  DefaultCameraMaxHeight = 650\r?\nEnd\r?\n\Z'
            corrected, removed = re.subn(pattern, b'', data)
            assert removed == 1, name
            target.write_bytes(corrected)
            assert corrected.startswith((baseline / name).read_bytes())
            inis += 1
        else:
            shutil.copy2(before / name, target)
        files[name] = target
    assert maps == inis == len(man['activated_maps'])
    package = dest / 'FixedPlots-EXPERIMENTAL-v11.big'
    bigwrite(package, files)  # Includes full archive-to-source byte comparison.
    assert {n.replace('\\', '/') for n, _, _ in entries(package)} == set(files)
    with package.open('rb') as f:
        digest = hashlib.file_digest(f, 'sha256').hexdigest()
    man.update(revision=11, source_directory='source-v11', camera_height_range='restored per-map v8 values', camera_rollback='Original WorldInfo restored; v9 appended GameData camera block removed', status='CANDIDATE FIX - NOT PLAYTESTED')
    (dest / 'manifest-v11.json').write_text(json.dumps(man, indent=2), encoding='utf-8')
    report = dict(revision=11, maps=maps, camera_worldinfo_restored_to_v8='PASS', appended_camera_block_removed='PASS', other_map_chunks_preserved='PASS', archive_roundtrip='PASS', sha256=digest, playtest='NOT RUN - user will test', root_cause='Not confirmed; isolates v9 camera overrides')
    (dest / 'validation-v11.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
    print(game, report, flush=True)
