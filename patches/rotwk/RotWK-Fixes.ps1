param([switch]$Restore)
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
