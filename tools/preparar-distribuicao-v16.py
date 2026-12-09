"""Build portable release ZIPs and verify every archived file."""
from pathlib import Path
import hashlib
import json
import zipfile
import shutil

ROOT = Path(__file__).resolve().parent
OUT = ROOT / 'publicacao-v16'
OUT.mkdir(exist_ok=True)

def digest(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()

def write(path, text):
    path.write_bytes(text.replace('\r\n', '\n').replace('\n', '\r\n').encode('utf-8-sig'))

PATCH_SCRIPT = r'''param([switch]$Restore)
$ErrorActionPreference = 'Stop'
try {
    $target = Join-Path (Split-Path -Parent $PSScriptRoot) 'lotrbfme2ep1.exe'
    $backup = $target + '.bfme1-construction-original.bak'
    $temp = $target + '.bfme1-construction-new.tmp'
    $patch = Get-Content -LiteralPath (Join-Path $PSScriptRoot 'rotwk-fixes.json') -Raw | ConvertFrom-Json
    function HashFile($path) { (Get-FileHash -LiteralPath $path -Algorithm SHA256).Hash.ToLowerInvariant() }
    if (Get-Process -Name lotrbfme2ep1,game.dat -ErrorAction SilentlyContinue) { throw 'Close the game first / Feche o jogo primeiro.' }
    if (-not (Test-Path -LiteralPath $target -PathType Leaf)) { throw 'Copy this mod folder into the RotWK game folder first.' }
    $hash = HashFile $target
    if ($Restore) {
        if ($hash -ne $patch.patched_sha256) { throw 'Different executable: restore cancelled.' }
        if ((HashFile $backup) -ne $patch.source_sha256) { throw 'Original backup did not verify.' }
        Copy-Item -LiteralPath $backup -Destination $target -Force
        if ((HashFile $target) -ne $patch.source_sha256) { throw 'Restore verification failed.' }
        Write-Host 'Original restored / Original restaurado.'
        exit 0
    }
    if ($hash -eq $patch.patched_sha256) { Write-Host 'Fixes already installed / Correcoes ja instaladas.'; exit 0 }
    if ($hash -ne $patch.source_sha256) { throw 'Unsupported executable version. No files changed / Versao incompativel. Nada alterado.' }
    if (Test-Path -LiteralPath $temp) { throw 'Temporary file already exists; nothing changed.' }
    if ((Test-Path -LiteralPath $backup) -and (HashFile $backup) -ne $patch.source_sha256) { throw 'Existing backup differs; nothing changed.' }
    $bytes = [IO.File]::ReadAllBytes($target)
    foreach ($change in $patch.changes) {
        $old = [Convert]::FromBase64String($change.old)
        $new = [Convert]::FromBase64String($change.new)
        for ($i = 0; $i -lt $old.Length; $i++) {
            if ($bytes[$change.offset + $i] -ne $old[$i]) { throw 'Original bytes mismatch.' }
        }
        [Array]::Copy($new, 0, $bytes, [int]$change.offset, $new.Length)
    }
    $sha = [Security.Cryptography.SHA256]::Create()
    try { $result = ([BitConverter]::ToString($sha.ComputeHash($bytes))).Replace('-', '').ToLowerInvariant() } finally { $sha.Dispose() }
    if ($result -ne $patch.patched_sha256) { throw 'Patch verification failed before writing.' }
    if (-not (Test-Path -LiteralPath $backup)) { Copy-Item -LiteralPath $target -Destination $backup }
    if ((HashFile $backup) -ne $patch.source_sha256) { throw 'Backup verification failed.' }
    [IO.File]::WriteAllBytes($temp, $bytes)
    if ((HashFile $temp) -ne $patch.patched_sha256) { throw 'Temporary output failed verification.' }
    [IO.File]::Replace($temp, $target, [NullString]::Value)
    if ((HashFile $target) -ne $patch.patched_sha256) { throw 'Installed output failed verification.' }
    Write-Host 'Fixes installed; original backed up / Correcoes instaladas; backup preservado.'
    exit 0
} catch {
    Write-Host $_.Exception.Message -ForegroundColor Red
    Write-Host 'If access was denied, run the CMD as administrator / Se acesso negado, execute o CMD como administrador.'
    exit 1
}
'''

def build():
    results = []
    for game, exe, maps, base in (
        ('BFME2', 'lotrbfme2.exe', 46, 'BFME2 1.06'),
        ('RotWK', 'lotrbfme2ep1.exe', 303, 'RotWK 2.02'),
    ):
        name = f'BFME1-Construction-{game}-v16'
        folder = OUT / name
        folder.mkdir(exist_ok=True)
        package = ROOT / game / 'FixedPlots-EXPERIMENTAL-v16.big'
        report = json.loads((ROOT / game / 'validation-v16.json').read_text())
        assert digest(package) == report['sha256']
        launch = f'''@echo off
setlocal DisableDelayedExpansion
if not exist "%~dp0..\\{exe}" (
  echo Copy this entire mod folder into the {game} game folder.
  echo Copie esta pasta inteira para dentro da pasta do jogo {game}.
  pause
  exit /b 1
)
if not exist "%~dp0FixedPlots-EXPERIMENTAL-v16.big" (
  echo Missing BIG file / Arquivo BIG ausente. Extract the entire ZIP.
  pause
  exit /b 1
)
pushd "%~dp0.."
if errorlevel 1 exit /b 1
start "" ".\\{exe}" -mod "%~dp0FixedPlots-EXPERIMENTAL-v16.big"
set "launchResult=%errorlevel%"
popd
exit /b %launchResult%
'''
        # CMD intentionally uses ASCII with CRLF, without a BOM.
        (folder / 'JOGAR-PLAY.cmd').write_bytes(launch.replace('\n', '\r\n').encode('ascii'))
        extra_pt = ''
        extra_en = ''
        if game == 'RotWK':
            import base64
            original = (ROOT / 'diagnostico-20261005/lotrbfme2ep1-original.exe').read_bytes()
            patched = (ROOT / 'diagnostico-20261005/permanente-rotwk/lotrbfme2ep1.exe').read_bytes()
            manifest = json.loads((ROOT / 'diagnostico-20261005/permanente-rotwk/manifest.json').read_text())
            assert hashlib.sha256(original).hexdigest() == manifest['source_sha256']
            assert hashlib.sha256(patched).hexdigest() == manifest['patched_sha256']
            assert len(original) == len(patched)
            changes = []
            i = 0
            while i < len(original):
                if original[i] == patched[i]:
                    i += 1
                    continue
                start = i
                while i < len(original) and original[i] != patched[i]:
                    i += 1
                changes.append(dict(offset=start, old=base64.b64encode(original[start:i]).decode(), new=base64.b64encode(patched[start:i]).decode()))
            patch = dict(source_sha256=manifest['source_sha256'], patched_sha256=manifest['patched_sha256'], changes=changes)
            (folder / 'rotwk-fixes.json').write_text(json.dumps(patch, indent=2), encoding='utf-8')
            write(folder / 'RotWK-Fixes.ps1', PATCH_SCRIPT)
            for cmd, flag in [('INSTALAR-FIXES-ROTWK.cmd', ''), ('RESTAURAR-EXE-ROTWK.cmd', ' -Restore')]:
                (folder / cmd).write_bytes(('@echo off\r\nsetlocal DisableDelayedExpansion\r\npowershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0RotWK-Fixes.ps1"' + flag + '\r\nset "result=%errorlevel%"\r\npause\r\nexit /b %result%\r\n').encode('ascii'))
            extra_pt = '''
CORRECOES ADICIONAIS DO ROTWK
O BIG nao contem as correcoes do executavel: poderes com alvo no botao
direito e protecao contra uma falha do interpretador APT da interface.
Com a pasta do mod dentro da pasta do RotWK e o jogo fechado, execute
INSTALAR-FIXES-ROTWK.cmd uma vez. Se houver acesso negado, use Executar
como administrador. O instalador so aceita o executavel exato verificado
no desenvolvimento; outra versao sera recusada sem alterar o jogo.
Nao troque seu patch para forcar a instalacao. O BIG pode ser carregado
separadamente, mas nao inclui essas correcoes e pode repetir o crash.
O instalador guarda lotrbfme2ep1.exe.bfme1-construction-original.bak.
RESTAURAR-EXE-ROTWK.cmd restaura esse backup apos conferir os hashes.
As correcoes afetam tambem o jogo aberto sem o mod ate serem restauradas.
Nao ha executavel do jogo incluido: o pacote aplica apenas as diferencas
ao arquivo compativel do usuario. Nao altera game.dat. Uma atualizacao
pode substituir o executavel e remover as correcoes.
'''
            extra_en = '''
ADDITIONAL ROTWK EXECUTABLE FIXES
The BIG does not include the targeted-power right-click changes or the
APT interface crash guard. With this mod folder inside the RotWK game
folder and the game closed, run INSTALAR-FIXES-ROTWK.cmd once. If access
is denied, run that CMD as administrator. It accepts only the exact
executable verified during development; other builds are refused.
Do not change patches just to force installation. The BIG can load
separately, but these fixes will be absent and the crash may recur.
The original is saved as lotrbfme2ep1.exe.bfme1-construction-original.bak.
Run RESTAURAR-EXE-ROTWK.cmd to restore the verified original. These fixes
also affect normal play until restored. No game executable is bundled;
only binary differences are applied to a matching user-owned file.
game.dat is unchanged. Game updates may replace the patched executable.
'''
        compat_pt = ('Base: dados BFME2 1.06. Apenas a renda foi comparada ao 1.09v3;\ncompatibilidade completa com 1.09 nao foi validada.' if game == 'BFME2' else 'Base: dados da instalacao RotWK 2.02 usada no desenvolvimento.\nOutras instalacoes, subversoes e executaveis nao foram validados.')
        compat_en = ('Built from BFME2 1.06 data. Only resource income was compared with\n1.09v3; full 1.09 compatibility has not been validated.' if game == 'BFME2' else 'Built from the development installation of RotWK 2.02. Other\ninstallations, subversions and executable builds have not been validated.')
        write(folder / 'LEIA-ME.txt', f'''BFME1 Construction - {game} v16 (Experimental)
Autor: ddelux19

ESCOLHA UMA DAS DUAS FORMAS DE ABRIR

1. SEM EDITAR ATALHO (PASTA COM INICIADOR)
Extraia o ZIP. Copie a pasta {name} inteira para dentro
da pasta do jogo, ao lado de {exe}. Exemplo de estrutura:
  Pasta do jogo\\{exe}
  Pasta do jogo\\{name}\\JOGAR-PLAY.cmd
  Pasta do jogo\\{name}\\FixedPlots-EXPERIMENTAL-v16.big
Abra JOGAR-PLAY.cmd com dois cliques. Ele passa o BIG automaticamente.
Voce pode criar um atalho para esse CMD sem editar seu campo Destino.
O atalho normal do jogo continua abrindo sem o BIG. Apenas copiar a
pasta nao ativa o mod no atalho normal: abra pelo iniciador incluido.

2. BIG PELO ATALHO
Extraia a pasta para qualquer local. Copie o atalho normal do jogo.
Em Propriedades > Destino, preserve o executavel e acrescente:
  -mod "C:\\Mods\\{name}\\FixedPlots-EXPERIMENTAL-v16.big"
Substitua o caminho acima pelo caminho real do BIG extraido.
Exemplo completo, ajustando ambos os caminhos para o seu computador:
  "C:\\Jogos\\{game}\\{exe}" -mod "C:\\Mods\\{name}\\FixedPlots-EXPERIMENTAL-v16.big"
Mantenha as aspas. Em Iniciar em, use a pasta do jogo. Nao adicione
um segundo -mod a um atalho que ja carrega outro mod.

RECURSOS
Seis terrenos na base; postos conquistaveis com tres terrenos;
assentamentos de recursos; evolucao de edificios por producao e pesquisa;
renda fixa; menus de herois nos postos; scripts de construcao e expansao
da IA adaptados; {maps} mapas de Skirmish convertidos; zoom ampliado.
A v16 adiciona terrenos aos castelos especiais, desativa a neblina
atmosferica e ajusta as bandeiras neutras para visibilidade no minimapa.
A iluminacao original e a nevoa de guerra sao preservadas.

REQUISITOS E ESTADO
{compat_pt}
Requer o jogo instalado. Pacote exclusivo para {game}.
Uso experimental em Skirmish local. Comece uma partida NOVA.
Campanha, Guerra do Anel, multiplayer e mapas externos nao validados.
Os arquivos v16 foram conferidos; teste visual dos novos ajustes,
comportamento da IA e estabilidade em partidas longas ainda pendentes.
{extra_pt}
REMOCAO
Feche o jogo e remova a pasta do mod e seu atalho opcional.
No RotWK, restaure primeiro o executavel se instalou os fixes.
Para jogar sem o BIG, use o atalho normal sem -mod.
''')
        write(folder / 'README.txt', f'''BFME1 Construction - {game} v16 (Experimental)
Author: ddelux19

OPTION A - NO SHORTCUT EDITING
Extract the ZIP. Copy the entire {name} folder into
your game installation, next to {exe}. Open JOGAR-PLAY.cmd
inside the mod folder. It supplies the BIG path automatically.
You may create a normal shortcut to this CMD without editing arguments.
Copying the folder alone does not enable the mod through the normal
game shortcut; use the included launcher to play the mod.

OPTION B - BIG THROUGH A SHORTCUT
Extract anywhere and copy your normal game shortcut. In Properties,
append this to Target after the existing executable path:
  -mod "C:\\Mods\\{name}\\FixedPlots-EXPERIMENTAL-v16.big"
Replace that example with the actual extracted BIG path. Keep quotes.
Set Start in to your game folder. Do not use two -mod arguments.

FEATURES
Six main-base plots; capturable outposts with three plots; resource
settlements; building progression through production and research;
fixed income; outpost hero menus; adapted AI construction and expansion;
{maps} converted skirmish maps and expanded camera zoom.
Version 16 adds plots to special castles, disables atmospheric fog and
adjusts neutral flags for minimap visibility. Original lighting and fog
of war are preserved. These newest visual changes await gameplay checks.

REQUIREMENTS / STATUS
{compat_en}
Requires an installed copy of {game}. This package is for that game only.
Experimental local Skirmish release. Start a NEW match. Campaign, War of
the Ring, multiplayer and external maps have not been validated.
Files verified; visual checks, AI behavior and long-match stability still
need further playtesting.
{extra_en}
UNINSTALL
Close the game. If RotWK executable fixes were installed, restore them
first. Remove this mod folder and any shortcut you created. Use your
normal shortcut without -mod to play without the BIG.
''')
        (folder / 'validation-v16.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
        if game == 'BFME2' and (ROOT / 'distribuicao-bfme2').is_dir():
            for asset in (ROOT / 'distribuicao-bfme2').iterdir():
                content = asset.read_text(encoding='utf-8').replace('\r\n', '\n').replace('\n', '\r\n')
                (folder / asset.name).write_bytes(content.encode('ascii' if asset.suffix == '.bat' else 'utf-8-sig'))
            for src, dst in [('manifest.json', 'bfme2-mouse.json'), ('payload.bin', 'bfme2-mouse.bin')]:
                shutil.copyfile(ROOT / 'diagnostico-20261005/bfme2-direito' / src, folder / dst)
        entries = {p.name: p for p in folder.iterdir() if p.is_file() and p.name != 'SHA256SUMS.txt'}
        entries[package.name] = package
        hashes = {key: digest(path) for key, path in entries.items()}
        (folder / 'SHA256SUMS.txt').write_text(''.join(f'{h}  {key}\n' for key, h in sorted(hashes.items())), encoding='ascii')
        entries['SHA256SUMS.txt'] = folder / 'SHA256SUMS.txt'
        archive = OUT / f'{name}.zip'
        print(f'Compressing {game} ({package.stat().st_size:,} bytes)...', flush=True)
        with zipfile.ZipFile(archive, 'w', zipfile.ZIP_DEFLATED, compresslevel=6) as z:
            for key, path in sorted(entries.items()):
                z.write(path, name + '/' + key)
        print(f'Verifying {game} ZIP...', flush=True)
        with zipfile.ZipFile(archive) as z:
            for key, path in entries.items():
                with z.open(name + '/' + key) as f:
                    actual = hashlib.file_digest(f, 'sha256').hexdigest()
                assert actual == digest(path), key
        results.append(dict(game=game, archive=str(archive), bytes=archive.stat().st_size, sha256=digest(archive), all_entries_sha256_and_crc='PASS'))
        (OUT / 'verificacao-zips.json').write_text(json.dumps(results, indent=2), encoding='utf-8')
        print(json.dumps(results[-1]), flush=True)

if __name__ == '__main__':
    build()
