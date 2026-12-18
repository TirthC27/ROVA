# Capture a screenshot from the connected device/emulator: ./android/scripts/shot.ps1 <name> [before|after|tmp]
param([Parameter(Mandatory)][string]$Name, [string]$Set = 'tmp')
$adb = "$env:LOCALAPPDATA\Android\Sdk\platform-tools\adb.exe"
$root = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
$dir = if ($Set -eq 'tmp') { Join-Path $env:TEMP 'rova-shots' } else { Join-Path $root "docs\android\ui-verification\screenshots\$Set" }
New-Item -ItemType Directory -Force $dir | Out-Null
$out = Join-Path $dir "$Name.png"
& $adb exec-out screencap -p > $null
cmd.exe /c "`"$adb`" exec-out screencap -p > `"$out`""
Write-Output $out
