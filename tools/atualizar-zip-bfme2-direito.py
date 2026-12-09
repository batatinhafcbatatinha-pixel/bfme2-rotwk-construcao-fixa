from pathlib import Path
import hashlib, json, zipfile, shutil
ROOT=Path(__file__).resolve().parent
out=ROOT/'publicacao-v16'
name='BFME1-Construction-BFME2-v16'
stage=out/name
for p in (ROOT/'distribuicao-bfme2').iterdir():
    # Windows-friendly newlines, ASCII BAT, UTF-8 BOM for PowerShell 5.1.
    text=p.read_text(encoding='utf-8').replace('\r\n','\n').replace('\n','\r\n')
    (stage/p.name).write_bytes(text.encode('ascii' if p.suffix=='.bat' else 'utf-8-sig'))
for source,dest in [('manifest.json','bfme2-mouse.json'),('payload.bin','bfme2-mouse.bin')]:
    shutil.copyfile(ROOT/'diagnostico-20261005/bfme2-direito'/source,stage/dest)
def sha(path):
    with path.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
entries={p.name:p for p in stage.iterdir() if p.is_file() and p.name!='SHA256SUMS.txt'}
big=ROOT/'BFME2/FixedPlots-EXPERIMENTAL-v16.big'
entries[big.name]=big
expected=json.loads((ROOT/'BFME2/validation-v16.json').read_text())['sha256']
assert sha(big)==expected
hashes={k:sha(v) for k,v in entries.items()}
(stage/'SHA256SUMS.txt').write_text(''.join(f'{v}  {k}\n' for k,v in sorted(hashes.items())),encoding='ascii')
entries['SHA256SUMS.txt']=stage/'SHA256SUMS.txt'
archive=out/(name+'-update1.zip')
with zipfile.ZipFile(archive,'w',zipfile.ZIP_DEFLATED,compresslevel=6) as z:
    for k,v in sorted(entries.items()):z.write(v,name+'/'+k)
with zipfile.ZipFile(archive) as z:
    for k,v in entries.items():
        with z.open(name+'/'+k) as f: assert hashlib.file_digest(f,'sha256').hexdigest()==sha(v),k
    assert z.read(name+'/JOGAR-COM-BOTAO-DIREITO.bat').startswith(b'@echo off\r\n')
result=dict(archive=str(archive),bytes=archive.stat().st_size,sha256=sha(archive),big_sha256=expected,all_files_sha256_and_crc='PASS',update='Portable optional BFME2 right-click launcher; BIG unchanged')
(out/'verificacao-bfme2-update1.json').write_text(json.dumps(result,indent=2))
print(json.dumps(result,indent=2))
