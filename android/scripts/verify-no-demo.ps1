<#
.SYNOPSIS
  Verifies that no demo code, demo data or simulated providers can reach a LIVE build.

.DESCRIPTION
  Checks (ADR-A013):
    1. Variant model: no demo staging/release variant and no livePerf variant exists (the only
       demo variants are demoDebug and the local, debug-signed demoPerf build).
    2. Dependency graph: :core:demo is absent from liveDebug, liveStaging and liveRelease
       runtime classpaths.
    3. APK contents (if a live APK was built): no demo seed assets (assets/demo/) and no
       demo backend classes (dex strings, plus the R8 mapping file for release builds).
  Exits non-zero on any finding.
#>
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$gw = Join-Path $PSScriptRoot 'gw.ps1'
$failures = New-Object System.Collections.Generic.List[string]

# 1 + 2: dependency graph per live variant
foreach ($cfg in @('liveDebugRuntimeClasspath', 'liveStagingRuntimeClasspath', 'liveReleaseRuntimeClasspath')) {
    & $gw ':app:dependencies' '--configuration' $cfg -Tail 0 | Out-Null
    $log = (Get-ChildItem $env:TEMP -Filter 'rova-gradle-*.log' | Sort-Object LastWriteTime -Descending | Select-Object -First 1).FullName
    if (Select-String -Path $log -Pattern "project '?:core:demo'?" -Quiet) { $failures.Add("$cfg contains :core:demo") }
    elseif (-not (Select-String -Path $log -Pattern "project '?:core:common'?" -Quiet)) { $failures.Add("$cfg could not be resolved (see $log)") }
    else { Write-Output "OK  $cfg has no :core:demo" }
}
& $gw ':app:tasks' '--all' -Tail 0 | Out-Null
$log = (Get-ChildItem $env:TEMP -Filter 'rova-gradle-*.log' | Sort-Object LastWriteTime -Descending | Select-Object -First 1).FullName
if (Select-String -Path $log -Pattern 'assembleDemoRelease|assembleDemoStaging|assembleLivePerf' -Quiet) { $failures.Add('A demo release/staging variant or a livePerf variant exists') }
else { Write-Output 'OK  no demoRelease / demoStaging / livePerf variants' }

# 3: APK contents
Add-Type -AssemblyName System.IO.Compression.FileSystem
$apks = Get-ChildItem -Path "$env:LOCALAPPDATA\rova-android-build", (Join-Path $root 'app\build') -Recurse -Filter 'app-live-*.apk' -ErrorAction SilentlyContinue
foreach ($apk in $apks) {
    $zip = [System.IO.Compression.ZipFile]::OpenRead($apk.FullName)
    try {
        if ($zip.Entries | Where-Object { $_.FullName -like 'assets/demo/*' }) { $failures.Add("$($apk.Name): contains assets/demo/") }
        foreach ($dex in ($zip.Entries | Where-Object { $_.FullName -like 'classes*.dex' })) {
            $stream = $dex.Open(); $ms = New-Object System.IO.MemoryStream; $stream.CopyTo($ms); $stream.Dispose()
            $text = [System.Text.Encoding]::ASCII.GetString($ms.ToArray())
            if ($text.Contains('Lcom/rova/core/demo/')) { $failures.Add("$($apk.Name): $($dex.FullName) contains com.rova.core.demo classes") }
        }
    } finally { $zip.Dispose() }
    Write-Output "Checked $($apk.Name)"
}
$mappings = Get-ChildItem -Path "$env:LOCALAPPDATA\rova-android-build" -Recurse -Filter 'mapping.txt' -ErrorAction SilentlyContinue | Where-Object { $_.FullName -match 'liveRelease' }
foreach ($m in $mappings) { if (Select-String -Path $m.FullName -Pattern '^com\.rova\.core\.demo\.' -Quiet) { $failures.Add("R8 mapping $($m.FullName) lists demo classes") } }

if ($failures.Count -gt 0) {
    Write-Output 'FAILED:'; $failures | ForEach-Object { Write-Output " - $_" }
    $global:LASTEXITCODE = 1
} else {
    Write-Output 'PASS: no demo code or data can reach LIVE builds.'
    $global:LASTEXITCODE = 0
}
