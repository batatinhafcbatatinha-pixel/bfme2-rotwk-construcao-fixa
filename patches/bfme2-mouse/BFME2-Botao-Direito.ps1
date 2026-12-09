param([switch]$CheckOnly, [string]$GameDirectory)
$ErrorActionPreference = 'Stop'
try {
    $game = if ($GameDirectory) { $GameDirectory } else { Split-Path -Parent $PSScriptRoot }
    $engine = Join-Path $game 'game.dat'
    $launcher = Join-Path $game 'lotrbfme2.exe'
    $big = Join-Path $PSScriptRoot 'FixedPlots-EXPERIMENTAL-v16.big'
    foreach ($path in @($engine, $launcher, $big)) {
        if (-not (Test-Path -LiteralPath $path -PathType Leaf)) { throw 'Copy the entire mod folder into your BFME2 game folder / Copie a pasta inteira do mod para dentro da pasta do BFME2.' }
    }
    $manifest = Get-Content -LiteralPath (Join-Path $PSScriptRoot 'bfme2-mouse.json') -Raw | ConvertFrom-Json
    if ((Get-FileHash -LiteralPath $engine -Algorithm SHA256).Hash.ToLowerInvariant() -ne $manifest.source_sha256) {
        throw 'This BFME2 version does not support the right-click fix. Use JOGAR-PLAY.cmd for the mod with normal controls / Versao incompativel com esta correcao. Use JOGAR-PLAY.cmd para jogar com os controles normais.'
    }
    $payloadPath = Join-Path $PSScriptRoot 'bfme2-mouse.bin'
    if ((Get-FileHash -LiteralPath $payloadPath -Algorithm SHA256).Hash.ToLowerInvariant() -ne $manifest.payload_sha256) { throw 'Damaged mod files. Extract the ZIP again / Extraia o ZIP novamente.' }
    if (-not $CheckOnly) {
        $principal = [Security.Principal.WindowsPrincipal]::new([Security.Principal.WindowsIdentity]::GetCurrent())
        if (-not $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
            $arguments = '-NoProfile -ExecutionPolicy Bypass -File "' + $PSCommandPath + '"'
            if ($GameDirectory) { $arguments += ' -GameDirectory "' + $GameDirectory + '"' }
            $elevated = Start-Process powershell.exe -ArgumentList $arguments -Verb RunAs -WindowStyle Hidden -PassThru -Wait
            exit $elevated.ExitCode
        }
        if (Get-Process -Name 'game.dat',lotrbfme2 -ErrorAction SilentlyContinue) { throw 'Close BFME2 before using this launcher / Feche o BFME2 antes de usar este iniciador.' }
    }
    Add-Type -TypeDefinition @'
using System;
using System.ComponentModel;
using System.Runtime.InteropServices;
public static class BFME2Mouse {
    [DllImport("kernel32.dll",SetLastError=true)] public static extern IntPtr OpenProcess(uint access,bool inherit,uint pid);
    [DllImport("kernel32.dll")] public static extern bool CloseHandle(IntPtr h);
    [DllImport("kernel32.dll",SetLastError=true)] public static extern IntPtr VirtualAllocEx(IntPtr h,IntPtr a,UIntPtr n,uint type,uint protection);
    [DllImport("kernel32.dll",SetLastError=true)] static extern bool ReadProcessMemory(IntPtr h,IntPtr a,byte[] b,UIntPtr n,out UIntPtr count);
    [DllImport("kernel32.dll",SetLastError=true)] static extern bool WriteProcessMemory(IntPtr h,IntPtr a,byte[] b,UIntPtr n,out UIntPtr count);
    [DllImport("kernel32.dll",SetLastError=true)] static extern bool VirtualProtectEx(IntPtr h,IntPtr a,UIntPtr n,uint protection,out uint old);
    [DllImport("kernel32.dll",SetLastError=true)] public static extern bool FlushInstructionCache(IntPtr h,IntPtr a,UIntPtr n);
    [DllImport("ntdll.dll")] public static extern int NtSuspendProcess(IntPtr h);
    [DllImport("ntdll.dll")] public static extern int NtResumeProcess(IntPtr h);
    [DllImport("kernel32.dll")] public static extern bool TerminateProcess(IntPtr h,uint code);
    public static byte[] Read(IntPtr h,long a,int n) {
        byte[] b=new byte[n]; UIntPtr count;
        if(!ReadProcessMemory(h,new IntPtr(a),b,(UIntPtr)n,out count)||count.ToUInt64()!=(ulong)n) throw new Win32Exception();
        return b;
    }
    public static void Equal(byte[] a,byte[] b) {
        if(a.Length!=b.Length) throw new Exception("Size mismatch");
        for(int i=0;i<a.Length;i++) if(a[i]!=b[i]) throw new Exception("Game memory did not verify");
    }
    public static void Write(IntPtr h,long a,byte[] b) {
        UIntPtr count;
        if(!WriteProcessMemory(h,new IntPtr(a),b,(UIntPtr)b.Length,out count)||count.ToUInt64()!=(ulong)b.Length) throw new Win32Exception();
        Equal(Read(h,a,b.Length),b);
    }
    public static uint Protect(IntPtr h,long a,int n,uint protection) {
        uint old;
        if(!VirtualProtectEx(h,new IntPtr(a),(UIntPtr)n,protection,out old)) throw new Win32Exception();
        return old;
    }
}
'@
    function HexBytes([string]$text) {
        $bytes = New-Object byte[] ($text.Length / 2)
        for ($i=0; $i -lt $bytes.Length; $i++) { $bytes[$i]=[Convert]::ToByte($text.Substring($i*2,2),16) }
        return ,$bytes
    }
    function Relocate([long]$base) {
        $payload = [IO.File]::ReadAllBytes($payloadPath)
        $hooks = @()
        foreach ($item in $manifest.hooks) {
            $relative = [int]([long]$item.target - ($base + [long]$item.external + 4))
            [Array]::Copy([BitConverter]::GetBytes($relative),0,$payload,[int]$item.external,4)
            $old = HexBytes $item.old
            $patch = New-Object byte[] $old.Length
            for ($i=0; $i -lt $patch.Length; $i++) { $patch[$i]=0x90 }
            $patch[0]=0xe9
            $jump = [int]($base + [long]$item.wrapper - [long]$item.address - 5)
            [Array]::Copy([BitConverter]::GetBytes($jump),0,$patch,1,4)
            $hooks += [pscustomobject]@{Address=[long]$item.address;Old=$old;Patch=$patch}
        }
        return [pscustomobject]@{Payload=$payload;Hooks=$hooks}
    }
    if ($CheckOnly) {
        foreach ($base in @(0x10000000,0x5a000000,0x6f000000)) {
            $check = Relocate $base
            if ($base -eq $manifest.base) { [BFME2Mouse]::Equal($check.Payload,[IO.File]::ReadAllBytes($payloadPath)) }
            foreach ($hook in $check.Hooks) {
                $entry = @($manifest.hooks | Where-Object address -eq $hook.Address)[0]
                if (($hook.Address + 5 + [BitConverter]::ToInt32($hook.Patch,1)) -ne ($base + $entry.wrapper)) { throw 'Jump mismatch' }
                if (($base + $entry.external + 4 + [BitConverter]::ToInt32($check.Payload,$entry.external)) -ne $entry.target) { throw 'Return mismatch' }
            }
        }
        Write-Output 'PASS: game hash, payload hash, native helper compilation, relocation and all jumps at three addresses.'
        exit 0
    }
    $started = Start-Process -FilePath $launcher -ArgumentList ('-mod "' + $big + '"') -WorkingDirectory $game -PassThru
    $deadline = (Get-Date).AddSeconds(30)
    $child = $null
    while (-not $child) {
        $child = Get-CimInstance Win32_Process -Filter ("ParentProcessId=" + $started.Id + " AND Name='game.dat'") | Select-Object -First 1
        if ((Get-Date) -gt $deadline) { throw 'BFME2 did not start / BFME2 nao iniciou.' }
        if (-not $child) { Start-Sleep -Milliseconds 100 }
    }
    $handle = [BFME2Mouse]::OpenProcess(0x1fffff,$false,$child.ProcessId)
    if ($handle -eq [IntPtr]::Zero) { throw 'Could not access BFME2 / Nao foi possivel acessar o BFME2.' }
    $suspended = $false
    try {
        if ([BFME2Mouse]::NtSuspendProcess($handle) -ne 0) { throw 'Could not pause game initialization.' }
        $suspended = $true
        $base = 0
        for ($candidate=0x10000000; $candidate -lt 0x70000000; $candidate+=0x01000000) {
            $allocation = [BFME2Mouse]::VirtualAllocEx($handle,[IntPtr]$candidate,[UIntPtr]::new([uint64]4096),0x3000,4)
            if ($allocation -ne [IntPtr]::Zero) { $base=$allocation.ToInt64(); break }
        }
        if ($base -eq 0) { throw 'Could not allocate mouse fix.' }
        $patch = Relocate $base
        foreach ($hook in $patch.Hooks) { [BFME2Mouse]::Equal([BFME2Mouse]::Read($handle,$hook.Address,$hook.Old.Length),$hook.Old) }
        [BFME2Mouse]::Write($handle,$base,$patch.Payload)
        $null = [BFME2Mouse]::Protect($handle,$base,4096,0x20)
        foreach ($hook in $patch.Hooks) {
            $protection = [BFME2Mouse]::Protect($handle,$hook.Address,$hook.Patch.Length,0x40)
            try { [BFME2Mouse]::Write($handle,$hook.Address,$hook.Patch) }
            finally { $null=[BFME2Mouse]::Protect($handle,$hook.Address,$hook.Patch.Length,$protection) }
        }
        if (-not [BFME2Mouse]::FlushInstructionCache($handle,[IntPtr]::Zero,[UIntPtr]::Zero)) { throw 'Could not refresh game instructions.' }
        if ([BFME2Mouse]::NtResumeProcess($handle) -ne 0) { throw 'Could not resume BFME2.' }
        $suspended = $false
        Start-Sleep -Seconds 3
        foreach ($hook in $patch.Hooks) { [BFME2Mouse]::Equal([BFME2Mouse]::Read($handle,$hook.Address,$hook.Patch.Length),$hook.Patch) }
        [BFME2Mouse]::Equal([BFME2Mouse]::Read($handle,$base,$patch.Payload.Length),$patch.Payload)
        Write-Output 'BFME2 started with the mod and right-click powers / BFME2 aberto com o mod e poderes no botao direito.'
    } finally {
        # Only terminate the child created by this invocation if patching failed
        # while it was suspended; never leave an incompletely patched game running.
        if ($suspended) { $null=[BFME2Mouse]::TerminateProcess($handle,1) }
        $null=[BFME2Mouse]::CloseHandle($handle)
    }
    exit 0
} catch {
    Write-Host $_.Exception.Message -ForegroundColor Red
    if (-not $CheckOnly) {
        $shell=New-Object -ComObject WScript.Shell
        $null=$shell.Popup($_.Exception.Message,0,'BFME2 - Right click / Botao direito',16)
    }
    exit 1
}
