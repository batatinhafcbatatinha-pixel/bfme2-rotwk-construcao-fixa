from revision9 import OUT
from inspect_big import entries
import hashlib, json, re

for game in ('BFME2', 'RotWK'):
    dest = OUT / game
    manifest = json.loads((dest / 'manifest-v10.json').read_text())
    count = 0
    for name in manifest['files']:
        old = (dest / 'source-v9' / name).read_bytes()
        new = (dest / 'source-v10' / name).read_bytes()
        if name.endswith('/map.ini'):
            expected, removed = re.subn(rb'(?m)^[ \t]*(?:MinCameraHeight|MaxCameraHeight)[ \t]*=[^\r\n]*\r?\n', b'', old)
            assert removed == 2 and new == expected, name
            assert not re.search(rb'(?m)^\s*(MinCameraHeight|MaxCameraHeight)\s*=', new)
            assert b'DefaultCameraMinHeight = 120' in new and b'DefaultCameraMaxHeight = 650' in new
            count += 1
        else:
            assert new == old, name
    assert count == len(manifest['activated_maps'])
    package = dest / 'FixedPlots-EXPERIMENTAL-v10.big'
    records = list(entries(package))
    assert {name.replace('\\', '/') for name, _, _ in records} == set(manifest['files'])
    with package.open('rb') as stream:
        for name, offset, size in records:
            stream.seek(offset)
            with (dest / 'source-v10' / name.replace('\\', '/')).open('rb') as f:
                assert f.seek(0, 2) == size
                f.seek(0)
                while size:
                    amount = min(size, 1048576)
                    assert stream.read(amount) == f.read(amount)
                    size -= amount
        stream.seek(0)
        digest = hashlib.file_digest(stream, 'sha256').hexdigest()
    report = dict(revision=10, maps=count, unsupported_camera_fields_removed='PASS', all_other_v9_content_preserved='PASS', archive_roundtrip='PASS', sha256=digest, playtest='NOT RUN - user will test')
    (dest / 'validation-v10.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
    print(game, report, flush=True)
