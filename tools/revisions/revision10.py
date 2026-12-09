"""Remove unsupported GameData camera fields, preserving all other v9 bytes."""
from revision9 import OUT, ROOT, bigwrite
import json, re, shutil

for game in ('BFME2', 'RotWK'):
    dest = OUT / game
    old = dest / 'source-v9'
    source = dest / 'source-v10'
    manifest = json.loads((dest / 'manifest-v9.json').read_text())
    original = next((ROOT / 'extracted' / game).rglob('gamedata.ini')).read_text(encoding='latin1')
    for field in ('DefaultCameraMinHeight', 'DefaultCameraMaxHeight'):
        assert re.search(r'(?m)^\s*' + field + r'\s*=', original)
    files = {}
    changed = 0
    for name in manifest['files']:
        target = source / name
        target.parent.mkdir(parents=True, exist_ok=True)
        if name.endswith('/map.ini'):
            data = (old / name).read_bytes()
            corrected, count = re.subn(rb'(?m)^[ \t]*(?:MinCameraHeight|MaxCameraHeight)[ \t]*=[^\r\n]*\r?\n', b'', data)
            assert count == 2, (game, name, count)
            target.write_bytes(corrected)
            changed += 1
        else:
            shutil.copy2(old / name, target)
        files[name] = target
    assert changed == len(manifest['activated_maps'])
    bigwrite(dest / 'FixedPlots-EXPERIMENTAL-v10.big', files)
    manifest.update(revision=10, source_directory='source-v10', camera_parser_fix='Removed unsupported MinCameraHeight and MaxCameraHeight; retained original-game DefaultCamera fields')
    (dest / 'manifest-v10.json').write_text(json.dumps(manifest, indent=2), encoding='utf-8')
    print(game, 'v10 generated;', changed, 'map configurations corrected', flush=True)
