"""Resolve sequential map module renames before applying mod progression."""
from pathlib import Path
import importlib.util, json, shutil, hashlib
import sys

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parents[1] / 'work'))
from build_prototype import bigwrite
from inspect_big import entries

spec = importlib.util.spec_from_file_location('module_audit', ROOT / 'auditar-modulos-mapas.py')
audit_module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(audit_module)


def run(game):
    dest = ROOT / game
    old, source = dest / 'source-v14', dest / 'source-v15'
    manifest = json.loads((dest / 'manifest-v14.json').read_text())
    defs, effective = audit_module.definitions(game)
    fixes = {}
    for name in manifest['files']:
        if not name.endswith('/map.ini'):
            continue
        text = (old / name).read_text(encoding='latin1')
        updated, repairs, errors = audit_module.audit(text, defs, effective)
        assert not errors, (name, errors)
        if repairs:
            # Retargeted references must resolve on a second independent pass.
            _, remaining, failures = audit_module.audit(updated, defs, effective)
            assert not remaining and not failures, (name, remaining, failures)
            fixes[name] = (updated, repairs)
    if not fixes:
        print(game, 'no affected maps; existing package retained', flush=True)
        return
    files = {}
    for name in manifest['files']:
        target = source / name
        target.parent.mkdir(parents=True, exist_ok=True)
        if name in fixes:
            target.write_bytes(fixes[name][0].encode('latin1'))
        else:
            shutil.copy2(old / name, target)
        files[name] = target
    package = dest / 'FixedPlots-EXPERIMENTAL-v15.big'
    bigwrite(package, files)
    with package.open('rb') as stream:
        for name, offset, size in entries(package):
            name = name.replace('\\', '/')
            stream.seek(offset)
            assert stream.read(size) == files[name].read_bytes()
            if name not in fixes:
                assert files[name].read_bytes() == (old / name).read_bytes()
    with package.open('rb') as stream:
        digest = hashlib.file_digest(stream, 'sha256').hexdigest()
    manifest.update(revision=15, source_directory='source-v15',
                    status='MODULE REFERENCES AND ARCHIVE VERIFIED; GAMEPLAY PENDING',
                    map_module_repairs={name: rows for name, (_, rows) in fixes.items()})
    (dest / 'manifest-v15.json').write_text(json.dumps(manifest, indent=2), encoding='utf-8')
    report = dict(revision=15, affected_maps=len(fixes),
                  corrected_references=sum(len(rows) for _, rows in fixes.values()),
                  sequential_module_audit='PASS', unresolved_module_references=0,
                  archive_roundtrip='PASS', unchanged_files_preserved='PASS',
                  sha256=digest, playtest='NOT RUN')
    (dest / 'validation-v15.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
    print(game, json.dumps(report), flush=True)


if __name__ == '__main__':
    for game in ('BFME2',):
        run(game)
